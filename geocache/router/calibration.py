"""Fixed-grid selective-risk calibration and reproducible photographer folds.

For each threshold fixed BEFORE calibration, invert the binomial CDF and use a
Bonferroni delta/grid_size correction. Evaluate every threshold: accepted-set
error need not be monotone. This adapts Geifman & El-Yaniv (2017), Lemma 3.1;
it is neither their binary-search SGR implementation nor conformal risk control.

The bound needs IID calibration examples and the same deployment distribution,
with a frozen score independent of calibration. Photographer-disjoint folds do
not make photos within each fold independent. Thus the draft reports the bound
as assumption-conditional and does not claim a guarantee for grouped datasets.
"""
from collections import Counter
import hashlib
import math


def binomial_upper(errors, count, delta):
    """One-sided Clopper-Pearson upper bound; no acceptance has no defined risk."""
    if not 0 < delta < 1 or count < 0 or not 0 <= errors <= count:
        raise ValueError("invalid binomial counts or delta")
    if count == 0:
        return None
    if errors == count:
        return 1.0
    if errors == 0:
        return -math.expm1(math.log(delta) / count)
    log_choose = [math.lgamma(count + 1) - math.lgamma(j + 1) - math.lgamma(count - j + 1)
                  for j in range(errors + 1)]
    low, high = errors / count, 1.0
    for _ in range(60):
        p = (low + high) / 2
        if p == 1.0:
            break
        terms = [c + j * math.log(p) + (count - j) * math.log1p(-p)
                 for j, c in enumerate(log_choose)]
        largest = max(terms)
        log_cdf = largest + math.log(sum(math.exp(t - largest) for t in terms))
        if log_cdf > math.log(delta):
            low = p
        else:
            high = p
    return high


def calibrate(scores, wrong, thresholds, alpha, delta, min_accepted=1):
    if len(scores) != len(wrong) or not scores or not 0 < alpha < 1 or not 0 < delta < 1 or min_accepted < 1:
        raise ValueError("nonempty paired calibration data, alpha/delta in (0,1) and positive minimum required")
    if any(s is not None and not math.isfinite(s) for s in scores) or any(type(e) is not bool for e in wrong):
        raise ValueError("scores must be finite or None; wrong labels must be booleans")
    grid = sorted(set(float(t) for t in thresholds))
    if not grid or not all(map(math.isfinite, grid)):
        raise ValueError("provide a fixed finite threshold grid")
    report, best = [], None
    for threshold in grid:
        accepted = [e for s, e in zip(scores, wrong) if s is not None and s >= threshold]
        n, errors = len(accepted), sum(accepted)
        bound = binomial_upper(errors, n, delta / len(grid))
        row = {"threshold": threshold, "accepted": n, "errors": errors,
               "coverage": n / len(scores), "empirical_risk": errors / n if n else None,
               "upper_bound_iid": bound}
        report.append(row)
        if n >= min_accepted and bound is not None and bound <= alpha:
            if best is None or n > best["accepted"]:
                best = row
    return {"threshold": None if best is None else best["threshold"], "alpha": alpha,
            "delta": delta, "min_accepted": min_accepted, "grid": report,
            "method": "fixed_grid_bonferroni_binomial", "guarantee_established": False,
            "assumptions": "frozen score/grid; IID calibration queries; unchanged deployment distribution; clustering not accounted for"}


def photographer_folds(queries, seed):
    """Two disjoint folds, greedily balanced by photo count, without reading labels."""
    counts = Counter(q.photographer for q in queries)
    if len(counts) < 2:
        raise ValueError("two-fold evaluation needs at least two photographers")
    key = lambda group: hashlib.sha256(f"{seed}:{group}".encode()).hexdigest()
    ordered = sorted(counts, key=lambda group: (-counts[group], key(group)))
    loads, assigned = [0, 0], {}
    for group in ordered:
        fold = 0 if loads[0] <= loads[1] else 1
        assigned[group] = fold
        loads[fold] += counts[group]
    return {q.query_id: assigned[q.photographer] for q in queries}


def policy_for(model, spec, queries, scores, wrong, alpha, delta, error_km, dataset, min_accepted=1):
    if model.payload["spec_id"] != spec.identity:
        raise ValueError("model and retrieval specification differ")
    model.check_independent(queries)
    if len(queries) != len(scores) or len({q.query_id for q in queries}) != len(queries):
        raise ValueError("calibration identities must match score rows and be unique")
    if not math.isfinite(error_km) or error_km <= 0 or not dataset:
        raise ValueError("positive error distance and calibration dataset identity required")
    grid = range(spec.agreement_k) if model.payload["kind"] == "agreement" else [i / 20 for i in range(21)]
    result = calibrate(scores, wrong, grid, alpha, delta, min_accepted)
    return {"version": 1, "model_id": model.identity, "spec_id": spec.identity,
            "calibration_ids": sorted(q.query_id for q in queries),
            "calibration_groups": sorted(set(q.photographer for q in queries)),
            "dataset": dataset, "error_km": error_km, **result}


def check_policy(policy, model, spec, queries):
    if policy.get("version") != 1 or policy["model_id"] != model.identity or policy["spec_id"] != spec.identity:
        raise ValueError("policy does not match this score model/index/filter configuration")
    model.check_independent(queries)
    if set(q.query_id for q in queries) & set(policy["calibration_ids"]):
        raise ValueError("calibration query reused for held-out evaluation")
    if set(q.photographer for q in queries) & set(policy["calibration_groups"]):
        raise ValueError("calibration photographer reused for held-out evaluation")
