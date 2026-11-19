"""Task 6 matched cost checks and explicitly synthetic serial workload mixtures.

This module reuses Task 5's declared slot-price model. It neither measures a
deployment nor makes an accuracy claim about fresh exact or ANN results. Serial
per-photo costs can be resampled; concurrent group durations cannot be assigned
to individual photos additively and are deliberately not resampled here.
"""
import csv
from collections import defaultdict
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

from analysis.task5_full_report import Bundle, RHOS, REQUEST_HORIZONS, cost_model


DATASETS = ("im2gps3k", "yfcc4k")
MIXES = (0.0, 0.25, 0.5, 0.75, 1.0)
TASK4_WORKLOAD = {"im2gps3k": "im2gps3k", "yfcc4k": "yfcc4k_photographer_removed"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _finite(value, label, positive=False):
    value = float(value)
    require(math.isfinite(value) and (value > 0 if positive else value >= 0),
            "Invalid " + label)
    return value


def _close(actual, expected, label):
    require(math.isclose(float(actual), float(expected), rel_tol=1e-11, abs_tol=1e-12),
            "Published cost differs: " + label)


def _unique(rows, key, label):
    result = {}
    for row in rows:
        k = key(row)
        require(k not in result, "Duplicate " + label)
        result[k] = row
    return result


def verify_published_costs(task5_dir):
    """Recompute every exact/ANN grid cell; return exact h-vs-h* aggregates."""
    directory = Path(task5_dir)
    report_bytes = (directory / "report.json").read_bytes()
    report = json.loads(report_bytes)
    hashes = {"report.json": hashlib.sha256(report_bytes).hexdigest()}

    def read_csv(name):
        data = (directory / name).read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        require(sha == report["files_sha256"][name], "Task 5 table hash differs: " + name)
        hashes[name] = sha
        return list(csv.DictReader(io.StringIO(data.decode())))

    services = read_csv("matched-service.csv")
    service_map = _unique(services, lambda r: (r["dataset"], r["index"], int(r["search_value"]),
                          int(r["embedding_search_batch_size"])), "matched service")
    startup = {r["component"]: float(r["recorded_startup_wall_s"])
               for r in read_csv("startup-components.csv")}
    builds = {r["index"]: float(r["build_allocation_cpu_core_s"])
              for r in read_csv("index-resources.csv")}
    tables = {}
    counts = {}
    for filename, expected_count in (("exact-cost-sensitivity.csv", 224),
                                     ("ann-hypothetical-cost-sensitivity.csv", 2240)):
        rows = read_csv(filename)
        require(len(rows) == expected_count, "Unexpected Task 5 cost grid size")
        seen = set()
        output = []
        for row in rows:
            dataset, kind, search = row["dataset"], row["index"], int(row["search_value"])
            size, rho = int(row["batch_and_concurrency"]), float(row["rho_cpu_core_price_per_gpu_price"])
            session = int(row["session_queries"]) if row["session_queries"] else None
            rebuild = int(row["rebuild_queries"]) if row["rebuild_queries"] else None
            key = (dataset, kind, search, size, rho, session, rebuild)
            require(key not in seen, "Duplicate cost grid cell")
            seen.add(key)
            source = service_map[(dataset, kind, search, size)]
            h = float(source["sample_retrieval_coverage"])
            require(h == (44 / 256 if dataset == "im2gps3k" else 25 / 256),
                    "Historical population coverage substituted into matched cost")
            require(float(row["observed_sample_coverage"]) == h, "Cost coverage differs")
            calculated = cost_model(float(source["embedding_s_per_query"]),
                float(source["retrieval_s_per_query"]),
                float(source["baseline_vlm_group_s_per_original_query"]),
                float(source["escalated_vlm_group_s_per_original_query"]), h, rho,
                startup["embedding"], startup[kind], startup["vlm_shared"], builds[kind], session, rebuild)
            for field, value in calculated.items():
                if value is None:
                    require(row[field] == "", "Cost horizon differs")
                elif isinstance(value, bool):
                    require(row[field] == str(value), "Cost assumption differs")
                elif isinstance(value, (float, int)):
                    _close(row[field], value, field)
                else:
                    require(row[field] == value, "Cost interpretation differs")
            margin = h - calculated["formal_h_star"]
            direct = calculated["modeled_saving_fraction"]
            require((margin > 0) == (direct > 0), "Coverage/cost sign disagreement")
            output.append({"dataset": dataset, "index": kind, "search_value": search,
                "batch_and_concurrency": size, "scope": row["scope"],
                "observed_sample_coverage": h, **calculated,
                "coverage_minus_h_star": margin, "positive_modeled_saving": direct > 0,
                "accuracy_claim": False})
        counts[filename] = len(rows)
        if filename.startswith("exact"):
            tables["cost-coverage.csv"] = output
        else:
            # Retain a small illustrative ANN comparison; the complete validated
            # grid stays in Task 5. Largest tested search settings, not a new fit.
            tables["ann-cost-diagnostic.csv"] = [r for r in output
                if r["search_value"] == {"hnsw": 512, "ivfpq": 256}[r["index"]]
                and r["batch_and_concurrency"] in (1, 64)]
    settings = {"task5_table_sha256": hashes, "verified_grid_rows": counts,
                "startup_wall_s": startup, "build_allocation_cpu_core_s": builds}
    return tables, settings, service_map


def _mean_repeats(values, expected, label):
    require(set(values) == set(range(expected)), "Missing or extra repeat: " + label)
    return float(np.mean([_finite(values[i], label, positive=True) for i in range(expected)]))


def load_serial_photos(roots, task4_workloads, service_map):
    """Join private stages by dataset/query identity; average repeats per photo.

    Returned records contain private join keys and must never be published.
    The VLM's one-request group timer is used, matching the primary Task 5 cost
    boundary, rather than client latency or an additive concurrent approximation.
    """
    bundles = {name: Bundle(roots[name]) for name in ("embedding", "exact", "vlm")}
    eb, xb, vb = (bundles[k] for k in ("embedding", "exact", "vlm"))
    ep, xp, vp = ("results/task5/embed-full-7162800/", "results/task5/exact-full-7164446/",
                  "results/task5/vlm-full-7163423/")
    exact = xb.js(xp + "inputs.json")["datasets"]
    selected = vb.js(vp + "selection.json")["datasets"]
    selected_images = _unique(
        [{"dataset": dataset, **image} for dataset, cell in selected.items() for image in cell["images"]],
        lambda r: (r["dataset"], r["filename"]), "VLM selection identity")
    groups = [r for r in vb.rows(vp + "groups.jsonl")
              if r["phase"] == "measured" and r["client_group_size"] == 1]
    requests = [r for r in vb.rows(vp + "requests.jsonl")
                if r["phase"] == "measured" and r["client_group_size"] == 1]
    group_key = lambda r: (r["condition_id"], r["phase"], r["group_id"])
    group_map = _unique(groups, group_key, "serial VLM group")
    require(len(requests) == len(groups), "Serial VLM request/group count differs")
    seen_requests = set()
    vlm_values = defaultdict(dict)
    for request in requests:
        gkey = group_key(request)
        require(gkey not in seen_requests, "Duplicate serial VLM request")
        seen_requests.add(gkey)
        require(gkey in group_map, "Serial request lacks a matching group")
        group = group_map[gkey]
        image_key = (request["dataset"], request["filename"])
        require(image_key in selected_images, "Serial request outside selected sample")
        image = selected_images[image_key]
        require(request["manifest_row"] == image["manifest_row"]
                and request["frozen_route"] == image["frozen_route"],
                "Serial request manifest/route identity differs")
        require(group["request_count"] == 1 and request["valid_response"] is True
                and request["clean_timing"] is True and request["result"]["attempts"] == 1,
                "Invalid serial VLM evidence")
        for field in ("dataset", "workload", "repeat"):
            require(group[field] == request[field], "VLM group identity differs")
        k = (request["dataset"], request["filename"], request["workload"])
        repeat = request["repeat"]
        require(repeat not in vlm_values[k], "Duplicate serial VLM photo repeat")
        vlm_values[k][repeat] = group["group_wall_s"]
    require(seen_requests == set(group_map), "Unmatched serial VLM group")
    photos = {}
    expected_vlm_keys = set()
    for dataset in DATASETS:
        selection = selected[dataset]
        require(selection["task4_workload"] == TASK4_WORKLOAD[dataset], "Wrong paired workload")
        images = selection["images"]
        require(len(images) == 256, "Expected matched 256-photo sample")
        image_map = _unique(images, lambda r: (dataset, r["filename"]), "sample photo")
        source = exact[dataset]
        timing_rows = source["timing_rows"]
        require(len(timing_rows) == 512 and len(set(timing_rows)) == 512,
                "Invalid timing sample")
        require([r["manifest_row"] for r in images] == timing_rows[:256],
                "VLM is not the matched timing sample prefix")
        all_ids = source["query_ids"]
        require(len(all_ids) == len(set(all_ids)), "Duplicate exact query identity")
        require(all(all_ids[r["manifest_row"]] == r["filename"] for r in images),
                "Manifest row/query identity mismatch")
        es = eb.js(ep + dataset + "/selection.json")
        require(es["timing_rows"] == timing_rows and es["query_ids"] == all_ids,
                "Embedding/exact identity mismatch")
        task4 = _unique(task4_workloads[TASK4_WORKLOAD[dataset]],
                        lambda r: (r["dataset"], r["query_id"]), "Task 4 photo")
        stages = {}
        for name, bundle, prefix, rowfield in (("e", eb, ep, "query_rows"),
                                               ("r", xb, xp, "manifest_rows")):
            values = defaultdict(dict)
            for row in bundle.rows(prefix + dataset + "/batches.jsonl"):
                if row["batch_size"] != 1:
                    continue
                require(row["dataset"] == dataset and row["count"] == 1 and len(row[rowfield]) == 1,
                        "Invalid serial retrieval/embedding batch")
                manifest_row = row[rowfield][0]
                require(0 <= manifest_row < len(all_ids), "Invalid source manifest row")
                key = (dataset, all_ids[manifest_row])
                if key not in image_map:
                    continue
                repeat = row["repeat"]
                require(repeat not in values[key], "Duplicate serial stage photo repeat")
                values[key][repeat] = row["batch_wall_s"]
            require(set(values) == set(image_map), "Serial stage lacks matched photos")
            stages[name] = {k: _mean_repeats(v, 3, name) for k, v in values.items()}
        records = []
        for key in sorted(image_map):
            image = image_map[key]
            require(image["frozen_route"] in ("retrieval", "vlm"), "Invalid frozen route")
            require(key in task4, "Task 4 lacks matched photo identity")
            frozen = task4[key]
            require(image["frozen_route"] == frozen["route"], "Frozen matched route differs")
            require(isinstance(frozen["photographer"], str) and frozen["photographer"],
                    "Missing photographer group")
            baseline = _mean_repeats(vlm_values[(dataset, key[1], "baseline")], 4, "baseline VLM")
            expected_vlm_keys.add((dataset, key[1], "baseline"))
            accepted = image["frozen_route"] == "retrieval"
            if accepted:
                require((dataset, key[1], "escalated") not in vlm_values,
                        "Accepted photo unexpectedly appears in escalated timing")
                escalated = 0.0
            else:
                escalated = _mean_repeats(vlm_values[(dataset, key[1], "escalated")], 4, "escalated VLM")
                expected_vlm_keys.add((dataset, key[1], "escalated"))
            records.append({"dataset": dataset, "query_id": key[1], "photographer": frozen["photographer"],
                            "e": stages["e"][key], "r": stages["r"][key],
                            "vb": baseline, "vs": escalated, "h": float(accepted)})
        sample = service_map[(dataset, "exact", 0, 1)]
        for field, saved in (("e", "embedding_s_per_query"), ("r", "retrieval_s_per_query"),
                            ("vb", "baseline_vlm_group_s_per_original_query"),
                            ("vs", "escalated_vlm_group_s_per_original_query"),
                            ("h", "sample_retrieval_coverage")):
            _close(np.mean([r[field] for r in records]), sample[saved], "serial " + field)
        photos[dataset] = records
    require(set(vlm_values) == expected_vlm_keys, "Unexpected photo in serial VLM timing")
    evidence = {name: {"manifest_sha256": b.manifest_sha256, "payload_sha256": b.reads}
                for name, b in bundles.items()}
    return photos, evidence


def mixture_costs(values, rho, startup, horizon):
    """Vectorized primary cost equation, permitting all-accepted resample draws.

    Columns in values: E, R, baseline VLM, escalated VLM, retrieval fraction.
    Conditional VLM cost and h* are undefined if no photo escalates in a draw.
    """
    values = np.asarray(values, dtype=float)
    require(values.ndim == 2 and values.shape[1] == 5 and np.all(np.isfinite(values)),
            "Invalid mixture values")
    require(np.all(values >= 0) and np.all(values[:, 2] > 0) and np.all(values[:, 4] <= 1),
            "Invalid mixture timing or coverage")
    require((horizon is None or type(horizon) is int and horizon > 0)
            and math.isfinite(rho) and rho >= 0, "Invalid mixture price or horizon")
    e, r, vb, vs, h = values.T
    require(np.all((h == 1) == (vs == 0)), "Escalated workload and coverage disagree")
    inv = 0.0 if horizon is None else 1 / horizon
    baseline = (1 + 8*rho) * (vb + startup["vlm_shared"]*inv)
    fixed = (1 + 4*rho)*(e + startup["embedding"]*inv) + 16*rho*(r + startup["exact"]*inv)
    geocache = fixed + (1 + 8*rho)*(vs + startup["vlm_shared"]*inv)
    conditional = np.full(len(values), np.nan)
    valid = (h < 1) & (vs > 0)
    conditional[valid] = vs[valid] / (1 - h[valid])
    h_star = np.full(len(values), np.nan)
    h_star[valid] = 1 - ((1 + 8*rho)*vb[valid] - fixed[valid]) / ((1 + 8*rho)*conditional[valid])
    return {"observed_coverage": h, "baseline_normalized_cost": baseline,
            "geocache_normalized_cost": geocache, "modeled_saving_fraction": 1 - geocache/baseline,
            "conditional_vlm_s_per_escalated_query": conditional, "formal_h_star": h_star,
            "baseline_vlm_s_per_query": vb, "escalated_vlm_s_per_original_query": vs,
            "embedding_s_per_query": e, "retrieval_s_per_query": r}


def resample_serial_mixtures(photos, startup, replicates=1000, seed=20261119):
    """Synthetic benchmark mixtures with shared photographer-block resampling.

    All repeated timings are first averaged within photo. Each block draw gives
    every photo of one photographer the same multiplicity. Dataset shares are
    then normalized separately, retaining the exact specified mixture weight.
    Percentile ranges describe this resampling, not formal population coverage.
    """
    from analysis.task6_common import cluster_weights
    require(type(replicates) is int and replicates >= 2, "At least two resamples required")
    weights = cluster_weights(photos, replicates, seed)
    fields = ("e", "r", "vb", "vs", "h")
    original, resampled = {}, {}
    for dataset in DATASETS:
        values = np.array([[r[k] for k in fields] for r in photos[dataset]], dtype=float)
        require(len(values) > 0, "Empty matched timing dataset")
        w = np.asarray(weights[dataset], dtype=float)
        require(w.shape == (replicates, len(values)) and np.all(w >= 0)
                and np.all(w.sum(axis=1) > 0), "Invalid photographer multiplicities")
        original[dataset] = np.mean(values, axis=0)
        resampled[dataset] = (w @ values) / w.sum(axis=1, keepdims=True)
    output = []
    for share in MIXES:
        point_values = share*original["im2gps3k"] + (1-share)*original["yfcc4k"]
        draw_values = share*resampled["im2gps3k"] + (1-share)*resampled["yfcc4k"]
        for rho in RHOS:
            for horizon in REQUEST_HORIZONS:
                point = mixture_costs(point_values[None, :], rho, startup, horizon)
                draws = mixture_costs(draw_values, rho, startup, horizon)
                row = {"scenario": "synthetic_matched_sample_benchmark_mixture",
                    "im2gps3k_share": share, "photographer_removed_yfcc_share": 1-share,
                    "embedding_search_batch": 1, "vlm_concurrency_cap": 1,
                    "rho_cpu_core_price_per_gpu_price": rho, "session_queries": horizon,
                    "source_unique_photos_per_dataset": 256, "resamples": replicates,
                    "seed": seed, "accuracy_claim": False, "population_cost_extrapolation": False}
                for field in point:
                    row[field] = float(point[field][0]) if np.isfinite(point[field][0]) else None
                    if field in ("observed_coverage", "modeled_saving_fraction", "formal_h_star",
                                 "conditional_vlm_s_per_escalated_query"):
                        finite = draws[field][np.isfinite(draws[field])]
                        lo, hi = np.percentile(finite, (2.5, 97.5)) if len(finite) else (None, None)
                        row[field + "_resample_p025"] = float(lo) if lo is not None else None
                        row[field + "_resample_p975"] = float(hi) if hi is not None else None
                row["defined_h_star_resamples"] = int(np.isfinite(draws["formal_h_star"]).sum())
                output.append(row)
    return output


def build_cost_tables(task5_dir, roots, task4_workloads, replicates=1000, seed=20261119):
    """Return only public aggregate tables/settings; keep per-photo data private."""
    tables, settings, services = verify_published_costs(task5_dir)
    photos, evidence = load_serial_photos(roots, task4_workloads, services)
    tables["synthetic-serial-cost-mixtures.csv"] = resample_serial_mixtures(
        photos, settings["startup_wall_s"], replicates, seed)
    groups = {dataset: {r["photographer"] for r in rows} for dataset, rows in photos.items()}
    settings.update({"serial_evidence": evidence, "matched_unique_photos_per_dataset": 256,
        "matched_photographer_groups": {d: len(v) for d, v in groups.items()},
        "shared_photographer_groups_between_timing_datasets": len(groups[DATASETS[0]] & groups[DATASETS[1]]),
        "serial_repeats_averaged_per_photo": {"embedding": 3, "retrieval": 3, "vlm_baseline": 4,
                                              "vlm_escalated_when_required": 4},
        "synthetic_im2gps3k_shares": list(MIXES), "resamples": replicates, "seed": seed,
        "resampling_unit": "photographer block; Poisson(1) multiplicities shared across datasets",
        "resampling_ranges": "descriptive 2.5th/97.5th percentiles, not formal confidence guarantees",
        "conditional_cost": "recomputed from sampled escalated photos, separately timed from baseline",
        "cost_scope": "matched256 serial elastic stage-slot model; not full-population deployment cost",
        "concurrent_mixture_cost": "not identified by per-photo additive resampling; no such claim",
        "unmodeled": ["run-to-run timing uncertainty", "dedicated idle resources", "model switching",
                      "RAM/storage tariffs", "unrecorded startup gaps", "original upstream exact-index construction"],
        "price_basis": "illustrative CPU-core-second / A40 GPU-second ratio; not PACE fees",
        "historical_accuracy_binding": "frozen Task4 accuracy remains separate; matched routing alone does not establish fresh accuracy"})
    return tables, settings
