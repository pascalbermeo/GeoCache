"""Additive fresh-GPU fixed-policy accuracy analysis using saved paired answers.

Inputs are private per-photo records from the audited GPU job, original Task 4
and the original truth CSVs. Joins use (dataset, query_id), never list position.
No inference, search, calibration or file output occurs here. Returned tables
contain scientific aggregates; the replay helper's per-photo output is private.
"""
import math
from collections import Counter

import numpy as np

from analysis.task5_audit_gpu_numerical import distance, rates
from analysis.task6_accuracy import build_accuracy_tables
from analysis.task6_common import (
    HEADLINES, METHODS, RADII, cluster_weights, interval, keyed, require,
    weighted_mean,
)
from analysis.task6_evidence import check_records, valid_coordinates, valid_number


DATASET_FOR = dict(zip(HEADLINES, ("im2gps3k", "yfcc4k")))


def _dataset_rows(rows, dataset):
    """Attach the enclosing audited dataset when an archive schema omits it."""
    result = []
    for row in rows:
        require(row.get("dataset", dataset) == dataset, "Unexpected source dataset")
        result.append(dict(row, dataset=dataset))
    return keyed(result)


def _truth_records(rows, dataset):
    records = []
    for row in rows:
        require(row.get("dataset", dataset) == dataset, "Unexpected truth dataset")
        try:
            gps = [float(row["LAT"]), float(row["LON"])]
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Invalid truth coordinates") from error
        require(valid_coordinates(gps), "Invalid truth coordinates")
        records.append({"dataset": dataset, "query_id": row["IMG_ID"], "gps": gps})
    return keyed(records)


def replay_gpu_workloads(gpu_records, frozen_workloads, truth_rows, split):
    """Return private fresh workloads and aggregate reconciliation rows.

    gpu_records and truth_rows map the two dataset names to JSONL/CSV row lists.
    frozen_workloads uses the two HEADLINES names (extra diagnostic workloads
    are ignored). split is the unmodified Task 3 photographer split. Archive
    integrity/provenance audits must be completed separately by the caller.
    """
    require(set(gpu_records) == set(DATASET_FOR.values()), "Two GPU datasets required")
    require(set(truth_rows) == set(DATASET_FOR.values()), "Two truth datasets required")
    require(all(name in frozen_workloads for name in HEADLINES), "Frozen headline workloads required")
    workloads, reconciliation = {}, []
    for name, dataset in DATASET_FOR.items():
        frozen = frozen_workloads[name]
        # This verifies the original 7/8 photographer folds and YFCC cutoff 7,
        # paired VLM provenance and the original routed/oracle outcome semantics.
        check_records(frozen, name, split)
        old = keyed(frozen)
        gpu = _dataset_rows(gpu_records[dataset], dataset)
        truth = _truth_records(truth_rows[dataset], dataset)
        require(set(old) == set(gpu) == set(truth), "GPU/frozen/truth identity sets differ")
        positions = [row.get("manifest_row") for row in gpu.values()]
        require(all(type(i) is int for i in positions) and
                set(positions) == set(range(len(gpu))), "GPU manifest positions differ")
        counts = Counter()
        rows = []
        # Canonical identity order also makes output tables invariant to input
        # permutations, including any floating-point resampling reductions.
        for key in sorted(old):
            previous, fresh, target = old[key], gpu[key], truth[key]["gps"]
            require(fresh["threshold"] == previous["threshold"], "Frozen cutoff changed")
            signals = fresh["signals"]
            require(isinstance(signals, dict) and all(valid_number(signals.get(k)) for k in
                    ("agreement", "top1_similarity", "distance_margin")), "Invalid GPU signals")
            require(signals.get("gev_cdf") is None and 0 <= signals["distance_margin"] <= 1 and
                    0 <= signals["agreement"] <= 9 and float(signals["agreement"]).is_integer(),
                    "Invalid GPU agreement/margin or unexpected GEV")
            require(valid_number(fresh["score"]) and fresh["score"] == signals["agreement"],
                    "GPU score differs from agreement")
            route = "retrieval" if fresh["score"] >= previous["threshold"] else "vlm"
            require(fresh["route"] == route, "GPU route differs from frozen cutoff")
            require(valid_coordinates(fresh["retrieval"]), "Invalid GPU retrieval coordinates")
            require(fresh["filtering"].get("complete") is True and
                    fresh["filtering"].get("returned") == 20, "Incomplete GPU retrieval")
            # Use the numerical audit's distance implementation and verify the
            # archived paired errors against truth before using either candidate.
            previous_errors = {
                method: distance(previous["predictions"][method], target)
                for method in ("retrieval", "vlm", "geocache")
            }
            previous_errors["oracle"] = min(previous_errors["retrieval"], previous_errors["vlm"])
            require(all(math.isclose(value, previous["errors_km"][method],
                                     abs_tol=1e-8, rel_tol=1e-9)
                        for method, value in previous_errors.items()),
                    "Frozen paired errors differ from truth replay")
            errors = {"retrieval": distance(fresh["retrieval"], target),
                      "vlm": previous_errors["vlm"]}
            errors["geocache"] = errors[route]
            errors["oracle"] = min(errors["retrieval"], errors["vlm"])
            final = fresh["retrieval"] if route == "retrieval" else previous["predictions"]["vlm"]
            counts["route_changes"] += route != previous["route"]
            counts["retrieval_coordinate_changes"] += fresh["retrieval"] != previous["predictions"]["retrieval"]
            counts["final_geocache_coordinate_changes"] += final != previous["predictions"]["geocache"]
            counts["retrieval_to_vlm"] += previous["route"] == "retrieval" and route == "vlm"
            counts["vlm_to_retrieval"] += previous["route"] == "vlm" and route == "retrieval"
            rows.append({"dataset": dataset, "query_id": key[1],
                         "photographer": previous["photographer"], "route": route,
                         "score": fresh["score"], "threshold": fresh["threshold"],
                         "features": dict(signals), "errors_km": errors,
                         "frozen_errors_km": previous_errors})
        workloads[name] = rows
        reconciliation.append({"workload": name, "photos": len(rows),
            "frozen_retrieval_answers": sum(r["route"] == "retrieval" for r in frozen),
            "gpu_retrieval_answers": sum(r["route"] == "retrieval" for r in rows),
            **dict(counts), "paired_vlm_answers_reused": len(rows),
            "cutoffs_unchanged": True})
    return workloads, reconciliation


def verify_numerical_replay(workloads, numerical_audit):
    """Cross-check overlapping aggregates against the completed Task 5 audit.

    This checks arithmetic consistency, not archive authenticity; that separate
    audit binds its own source hashes. The paired fresh oracle is new here.
    """
    require(numerical_audit.get("matched_cost_eligibility_independently_reconciled") is True,
            "Completed numerical audit required")
    checked = 0
    for name, dataset in DATASET_FOR.items():
        rows = workloads[name]
        recorded = numerical_audit["datasets"][dataset]
        require(recorded["queries"] == len(rows) and
                recorded["frozen_thresholds_preserved"] == sorted({r["threshold"] for r in rows}),
                "Numerical audit population/cutoffs differ")
        for method, audit_method in (("retrieval", "gpu_retrieval"), ("vlm", "paired_vlm"),
                                     ("geocache", "gpu_geocache")):
            actual = rates(np.array([row["errors_km"][method] for row in rows]))
            require(actual == recorded["accuracy_fixed_policy_saved_vlm_replay"][audit_method],
                    "Numerical audit accuracy differs")
            checked += len(RADII)
        accepted = [row for row in rows if row["route"] == "retrieval"]
        require(recorded["accepted_retrieval_at_25km"] == {
            "count": len(accepted),
            "errors": sum(row["errors_km"]["retrieval"] > 25 for row in accepted)},
            "Numerical audit accepted risk differs")
    return checked


def build_gpu_accuracy_tables(gpu_records, frozen_workloads, truth_rows, split,
                              numerical_audit=None, replicates=1000, seed=20261121):
    """Return aggregate tables/settings; never return private identities or paths.

    The original Task 6 machinery supplies all seven radii, paired VLM/retrieval
    contrasts, coverage/risk, global photographer Poisson resampling and the five
    fixed benchmark mixtures. GPU-vs-frozen paired contrasts are additive.
    """
    workloads, reconciliation = replay_gpu_workloads(
        gpu_records, frozen_workloads, truth_rows, split)
    fractions = verify_numerical_replay(workloads, numerical_audit) if numerical_audit is not None else 0
    result = build_accuracy_tables(workloads, replicates, seed)
    weights = cluster_weights(workloads, replicates, seed)
    comparisons = []
    for name, rows in sorted(workloads.items()):
        for radius in RADII:
            for method in METHODS:
                fresh = np.array([row["errors_km"][method] <= radius for row in rows])
                frozen = np.array([row["frozen_errors_km"][method] <= radius for row in rows])
                gains, losses = int((fresh & ~frozen).sum()), int((~fresh & frozen).sum())
                comparisons.append({"workload": name, "radius_km": radius, "method": method,
                    "frozen_correct": int(frozen.sum()), "gpu_correct": int(fresh.sum()),
                    "both_correct": int((fresh & frozen).sum()),
                    "gains": gains, "losses": losses, "both_wrong": int((~fresh & ~frozen).sum()),
                    "net_correct": gains-losses, "photos": len(rows),
                    "accuracy_difference": (gains-losses)/len(rows),
                    **interval(weighted_mean(fresh.astype(float)-frozen.astype(float), weights[name]))})
    result["tables"]["gpu-vs-frozen"] = comparisons
    result["tables"]["fresh-reconciliation"] = reconciliation
    result["settings"].update({
        "accuracy_source": "Fresh GPU retrieval with frozen Task 4 cutoffs and its saved paired VLM answers",
        "comparison_reference": "Frozen Task 4; original Task 4/6 tables remain separate",
        "numerical_audit_fractions_crosschecked": fractions,
        "identity_join": ["dataset", "query_id"],
        "oracle": "Per-photo minimum of fresh GPU retrieval and the same paired Task 4 VLM error; hindsight only",
        "population": "Both complete headline benchmark cohorts; not the matched256 timing samples",
        "cost_interpretation": "Accuracy mixtures are synthetic full-population photo shares and do not establish cost savings",
        "new_inference": False,
    })
    return result
