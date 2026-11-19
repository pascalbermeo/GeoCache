"""CPU-only signal comparisons on frozen Task 4 retrieval and paired VLM records.

The agreement policy remains unchanged. Top-1 similarity reproduces Task 3's
distance-equivalent policy. The distance-margin comparator is a new exploratory
policy with a fixed grid: calibrate on the other Im2 photographer fold, then
transfer a single full-Im2 cutoff to YFCC. No held-out labels select cutoffs.
All bounds remain assumption-conditional; photographer dependence prevents a
new formal 95% guarantee. This module returns scientific aggregates only.
"""

from collections import Counter
from fractions import Fraction
import math

import numpy as np
from scipy.stats import beta, rankdata


RADII_KM = (1, 25, 100, 200, 750, 1500, 2500)
TOP1_GRID = tuple(float(x) for x in np.linspace(-3, 3, 241))
MARGIN_GRID = tuple(i / 100 for i in range(101))
ALPHA = 0.10
DELTA = 0.05
FROZEN_CUTOFFS = {0: 7.0, 1: 8.0}


def select_threshold(scores, wrong, thresholds, delta):
    """Exact beta-quantile equivalent of the repository's fixed-grid calibration.

    Every threshold is examined; risk need not be monotone. Ties are accepted
    together, and equal coverage chooses the smallest qualifying threshold.
    A null threshold means no qualifying acceptance set.
    """
    scores = np.asarray(scores, dtype=float)
    wrong = np.asarray(wrong)
    grid = sorted(set(float(t) for t in thresholds))
    if (scores.ndim != 1 or not len(scores) or wrong.shape != scores.shape
            or wrong.dtype != bool or not np.isfinite(scores).all()
            or not grid or not all(map(math.isfinite, grid)) or not 0 < delta < 1):
        raise ValueError("finite paired scores, Boolean labels and a fixed grid are required")
    rows, best = [], None
    for cutoff in grid:
        use = scores >= cutoff
        n, errors = int(use.sum()), int(wrong[use].sum())
        upper = (None if n == 0 else 1.0 if errors == n
                 else float(beta.isf(delta / len(grid), errors + 1, n - errors)))
        row = {"threshold": cutoff, "accepted": n, "accepted_errors": errors,
               "calibration_n": len(scores), "coverage": n / len(scores),
               "empirical_risk": errors / n if n else None,
               "upper_bound_iid": upper, "delta": delta, "grid_size": len(grid)}
        rows.append(row)
        if upper is not None and upper <= ALPHA and (best is None or n > best["accepted"]):
            best = row
    return {"threshold": None if best is None else best["threshold"], "grid": rows}


def split_membership(records, split):
    """Verify the committed photographer groups and photo counts, not row order."""
    if set(split["halves"]) != {"0", "1"}:
        raise ValueError("exactly the two frozen photographer folds are required")
    mapping, expected = {}, {}
    for fold, detail in split["halves"].items():
        counts = detail["photographer_photo_counts"]
        if sum(counts.values()) != detail["photos"] or len(counts) != detail["photographers"]:
            raise ValueError("inconsistent photographer split counts")
        for group, count in counts.items():
            if group in mapping:
                raise ValueError("photographer appears in both folds")
            mapping[group] = int(fold)
            expected[group] = count
    if (Counter(r["photographer"] for r in records) != Counter(expected)
            or len(records) != split["photos"] or len(mapping) != split["photographers"]):
        raise ValueError("Task 4 records differ from frozen photographer membership")
    return mapping


def fit_signal_policies(records, membership, feature, grid):
    """Fit only on the opposite fold; the transfer fit uses all Im2 records."""
    policies = {}
    for heldout in (0, 1):
        training = [r for r in records if membership[r["photographer"]] != heldout]
        policies[str(heldout)] = select_threshold(
            [r["features"][feature] for r in training],
            [r["errors_km"]["retrieval"] > 25 for r in training], grid, DELTA / 2)
    policies["transfer"] = select_threshold(
        [r["features"][feature] for r in records],
        [r["errors_km"]["retrieval"] > 25 for r in records], grid, DELTA)
    return policies


def auroc(scores, correct):
    """Tie-aware AUROC for retrieval correctness at 25 km; no fitting occurs."""
    good = np.asarray(correct, dtype=bool)
    positive, negative = int(good.sum()), int((~good).sum())
    if not positive or not negative:
        return None
    ranks = rankdata(scores, method="average")
    return float((ranks[good].sum() - positive * (positive + 1) / 2) / (positive * negative))


def oracle_accepted_ceiling(correct_count, total_count):
    """Hindsight empirical-risk ceiling, distinct from a deployable guarantee.

    Accept all c correct retrieval answers and at most floor(alpha*c/(1-alpha))
    errors. Exact rational arithmetic handles boundary cases such as c=9.
    """
    if not 0 <= correct_count <= total_count or total_count <= 0:
        raise ValueError("invalid oracle coverage counts")
    alpha = Fraction(str(ALPHA))
    allowed_errors = (alpha * correct_count) // (1 - alpha)
    return correct_count + min(total_count - correct_count, allowed_errors)


def _validate_workload(name, records):
    if not records:
        raise ValueError("empty signal workload")
    expected_dataset = "im2gps3k" if name == "im2gps3k" else "yfcc4k"
    keys = [(r["dataset"], r["query_id"]) for r in records]
    if len(set(keys)) != len(keys) or any(ds != expected_dataset for ds, _ in keys):
        raise ValueError("duplicate query key or inconsistent dataset")
    for row in records:
        for feature, lower, upper in (("agreement", 0, 9), ("top1_similarity", -3.0001, 3.0001),
                                      ("distance_margin", 0, 1)):
            value = row["features"][feature]
            if not isinstance(value, (int, float)) or not math.isfinite(value) or not lower <= value <= upper:
                raise ValueError("incomplete or invalid saved signal")
        if int(row["features"]["agreement"]) != row["features"]["agreement"]:
            raise ValueError("agreement must be an integer count")
        for method in ("retrieval", "vlm"):
            value = row["errors_km"][method]
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError("this analysis requires valid paired Task 4 errors")


def build_signal_tables(workloads, split, task3_summary):
    """Return ``{'tables': {stem: rows}, 'settings': {...}}`` for CSV/JSON export.

    Inputs are private Task 4 record lists keyed by workload, the committed
    photographer split, and the published Task 3 summary. Historical Task 3
    accuracy is never substituted for the current paired VLM outcomes.
    """
    expected = {"im2gps3k", "yfcc4k_unfiltered", "yfcc4k_own_removed",
                "yfcc4k_photographer_removed"}
    if set(workloads) != expected:
        raise ValueError("all four frozen workloads are required")
    for name, records in workloads.items():
        _validate_workload(name, records)
    membership = split_membership(workloads["im2gps3k"], split)
    policies = {
        "top1_distance_historical": fit_signal_policies(
            workloads["im2gps3k"], membership, "top1_similarity", TOP1_GRID),
        "distance_margin_exploratory": fit_signal_policies(
            workloads["im2gps3k"], membership, "distance_margin", MARGIN_GRID),
    }
    if any(p["threshold"] is not None for p in policies["top1_distance_historical"].values()):
        raise ValueError("top-1 policy no longer reproduces Task 3's null cutoffs")
    tables = {"signal_summary": [], "signal_accuracy": [], "signal_calibration": [],
              "signal_inventory": []}
    for method, scopes in policies.items():
        for scope, policy in scopes.items():
            for grid_row in policy["grid"]:
                tables["signal_calibration"].append({
                    "method": method,
                    "evaluation_scope": "yfcc_transfer" if scope == "transfer" else "im2_test_fold_" + scope,
                    "calibration_scope": "all_im2" if scope == "transfer" else "im2_fold_" + str(1 - int(scope)),
                    "selected_threshold": policy["threshold"], **grid_row})
    features = {"agreement_frozen": "agreement", "top1_distance_historical": "top1_similarity",
                "distance_margin_exploratory": "distance_margin"}
    for name, records in sorted(workloads.items()):
        history = task3_summary["workloads"][name]
        if history["queries"] != len(records) or history["routers"]["top1_distance"]["accepted"] != 0:
            raise ValueError("Task 3 cohort or historical top-1 policy differs")
        retrieval = np.asarray([r["errors_km"]["retrieval"] for r in records])
        vlm = np.asarray([r["errors_km"]["vlm"] for r in records])
        correct = retrieval <= 25
        for method, feature in features.items():
            thresholds = [
                (FROZEN_CUTOFFS[membership[r["photographer"]]] if name == "im2gps3k" else 7.0)
                if method == "agreement_frozen" else
                policies[method][str(membership[r["photographer"]]) if name == "im2gps3k" else "transfer"]["threshold"]
                for r in records]
            scores = np.asarray([r["features"][feature] for r in records])
            accepted = np.asarray([t is not None and s >= t for s, t in zip(scores, thresholds)])
            area = auroc(scores, correct)
            historical = "agreement" if method == "agreement_frozen" else "top1_distance" if method == "top1_distance_historical" else None
            if historical is not None:
                old = history["routers"][historical]
                if (old["accepted"] != int(accepted.sum())
                        or old["accepted_errors"] != int((accepted & ~correct).sum())
                        or area is None or not math.isclose(area, old["auroc_retrieval_correct_at_25km"], abs_tol=1e-12)):
                    raise ValueError("Task 4 signals no longer reproduce Task 3 retrieval diagnostics")
            if method == "agreement_frozen" and any(
                    r["threshold"] != t or (r["route"] == "retrieval") != bool(a)
                    for r, t, a in zip(records, thresholds, accepted)):
                raise ValueError("saved agreement route or cutoff differs from frozen policy")
            n, count = len(records), int(accepted.sum())
            tables["signal_summary"].append({
                "workload": name, "method": method, "queries": n,
                "photographer_groups": len({r["photographer"] for r in records}),
                "accepted": count, "accepted_errors_25km": int((accepted & ~correct).sum()),
                "coverage": count / n,
                "accepted_risk_25km": float((~correct)[accepted].mean()) if count else None,
                "auroc_retrieval_correct_25km": area,
                "oracle_zero_error_retrieval_coverage_25km": float(correct.mean()),
                "oracle_empirical_10pct_risk_accepted_ceiling_25km": oracle_accepted_ceiling(int(correct.sum()), n),
                "oracle_empirical_10pct_risk_coverage_ceiling_25km": oracle_accepted_ceiling(int(correct.sum()), n) / n,
                "frozen_agreement": method == "agreement_frozen",
                "historical_policy_reproduced": historical is not None,
                "guarantee_established": False})
            routed = np.where(accepted, retrieval, vlm)
            for radius in RADII_KM:
                hits, baseline = int((routed <= radius).sum()), int((vlm <= radius).sum())
                tables["signal_accuracy"].append({
                    "workload": name, "method": method, "distance_km": radius,
                    "queries": n, "correct": hits, "accuracy": hits / n,
                    "paired_task4_vlm_correct": baseline,
                    "delta_vs_paired_task4_vlm": (hits - baseline) / n})
    total = sum(map(len, workloads.values()))
    for feature, status, detail in (
            ("agreement", "reused_frozen", "Task 3 and Task 4 evaluated; cutoffs 7/8 on Im2, 7 on YFCC"),
            ("top1_similarity", "reproduced_historical", "Rank-equivalent to negative top-1 distance; no qualifying cutoff"),
            ("distance_margin", "new_exploratory", "Saved Task 4 feature; fixed 0.01 grid with separate crossfit calibration"),
            ("gev_cdf", "not_evaluated", "All saved values null; independent development fit unavailable; a fixed CDF preserves top-1 ranking"),
            ("learned_fusion", "deferred", "No independent development set/model supplied; not trained on held-out evaluation labels")):
        tables["signal_inventory"].append({"signal": feature, "status": status,
                                           "saved_records": total if feature in {"agreement", "top1_similarity", "distance_margin"} else 0,
                                           "detail": detail})
    if any(r["features"].get("gev_cdf") is not None for rows in workloads.values() for r in rows):
        raise ValueError("GEV availability changed; update the signal inventory before reporting")
    settings = {
        "paired_baseline": "Task 4 VLM predictions, distinct from historical Task 2/3 predictions",
        "alpha": ALPHA, "family_delta_per_signal": DELTA,
        "distance_margin_grid": list(MARGIN_GRID), "top1_similarity_grid": list(TOP1_GRID),
        "agreement_cutoffs_by_im2_test_fold": {str(k): v for k, v in FROZEN_CUTOFFS.items()},
        "agreement_yfcc_cutoff": 7,
        "selected_cutoffs": {m: {s: p["threshold"] for s, p in scope.items()} for m, scope in policies.items()},
        "calibration": "Each Im2 test fold uses the other photographer fold, delta/2; YFCC uses all Im2 and delta",
        "exploratory_scope": "Margin grid fixed before its analysis; no joint family guarantee across signal experiments",
        "oracle_coverage_definition": "Truth-dependent fraction retrieval-correct within 25 km; zero-error diagnostic, not a deployable policy or upper bound at 10% allowed risk",
        "oracle_risk_ceiling_definition": "Hindsight maximum accepted with empirical error <=10%: c + min(N-c, floor(c/9)); no deployable or confidence guarantee",
        "guarantee_established": False,
    }
    return {"tables": tables, "settings": settings}
