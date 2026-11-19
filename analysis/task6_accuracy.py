"""Frozen Task 4 accuracy, paired differences, and synthetic benchmark mixtures."""
from collections import Counter

import numpy as np

from analysis.task6_common import (HEADLINES, METHODS, MIX_SHARES, RADII,
    cluster_weights, interval, require, weighted_mean)


def build_accuracy_tables(workloads, replicates=1000, seed=20261119):
    """Preserve paired outcomes and dependence; never recalibrate any policy.

    Mixture weights are chosen scenario parameters, not inferred scene classes.
    Each cluster draw is normalized within each benchmark before mixing. This
    keeps the declared photo share fixed despite unequal photographer sizes.
    The three YFCC filter variants are diagnostics on the same photos.
    """
    weights = cluster_weights(workloads, replicates, seed)
    accuracy, paired, routing, curves, mixtures = [], [], [], [], []
    values, resamples = {}, {}
    for name, rows in sorted(workloads.items()):
        n = len(rows)
        accepted = np.array([r["route"] == "retrieval" for r in rows])
        wrong = np.array([r["errors_km"]["retrieval"] > 25 for r in rows])
        group_counts = Counter(r["photographer"] for r in rows)
        a, e = int(accepted.sum()), int((accepted & wrong).sum())
        coverage_draws = weighted_mean(accepted, weights[name])
        numerator = weights[name] @ (accepted & wrong).astype(float)
        denominator = weights[name] @ accepted.astype(float)
        defined_risk = denominator > 0
        risk_range = interval(numerator[defined_risk] / denominator[defined_risk]) if defined_risk.any() else {"resample_p025": None,"resample_p975":None}
        routing.append({"workload": name, "photos": n, "photographers": len(group_counts),
            "largest_photographer_photos": max(group_counts.values()),
            "retrieval_answers": a, "retrieval_coverage": a/n,
            "coverage_resample_p025": float(np.quantile(coverage_draws,.025)),
            "coverage_resample_p975": float(np.quantile(coverage_draws,.975)),
            "accepted_errors_gt25km": e, "accepted_risk": e/a if a else None,
            "risk_resample_p025": risk_range["resample_p025"],
            "risk_resample_p975": risk_range["resample_p975"],
            "risk_defined_resamples": int(defined_risk.sum()),
            "guarantee_established": False})
        for radius in RADII:
            for method in METHODS:
                correct = np.array([r["errors_km"][method] <= radius for r in rows])
                draws = weighted_mean(correct, weights[name])
                values[name, radius, method] = float(correct.mean())
                resamples[name, radius, method] = draws
                accuracy.append({"workload":name, "radius_km":radius, "method":method,
                    "correct":int(correct.sum()), "photos":n, "accuracy":float(correct.mean()),
                    **interval(draws)})
            geo = np.array([r["errors_km"]["geocache"] <= radius for r in rows])
            for baseline in ("vlm", "retrieval"):
                other = np.array([r["errors_km"][baseline] <= radius for r in rows])
                gain, loss = int((geo & ~other).sum()), int((~geo & other).sum())
                draws = resamples[name,radius,"geocache"]-resamples[name,radius,baseline]
                paired.append({"workload":name,"radius_km":radius,"baseline":baseline,
                    "gains":gain,"losses":loss,"net_correct":gain-loss,"photos":n,
                    "accuracy_difference":(gain-loss)/n, **interval(draws)})
        scores=np.array([r["features"]["agreement"] for r in rows])
        for threshold in range(10):
            mask=scores>=threshold
            count=int(mask.sum());errors=int((mask&wrong).sum())
            curves.append({"workload":name,"agreement_threshold":threshold,
                "accepted":count,"errors_gt25km":errors,"coverage":count/n,
                "accepted_risk":errors/count if count else None,
                "scope":"descriptive_only_no_threshold_selection"})
    require(all(x in workloads for x in HEADLINES), "Headline workloads required for mixtures")
    im2, yfcc=HEADLINES
    # The two observed benchmark distributions are mixed, not their diagnostic variants.
    for share in MIX_SHARES:
        for radius in RADII:
            for method in METHODS:
                point=share*values[im2,radius,method]+(1-share)*values[yfcc,radius,method]
                draws=share*resamples[im2,radius,method]+(1-share)*resamples[yfcc,radius,method]
                mixtures.append({"scenario":"synthetic_benchmark_mixture", "im2_photo_share":share,
                    "yfcc_photographer_removed_photo_share":1-share,"radius_km":radius,
                    "metric":method+"_accuracy","estimate":point, **interval(draws)})
            delta=(share*(values[im2,radius,"geocache"]-values[im2,radius,"vlm"])
                +(1-share)*(values[yfcc,radius,"geocache"]-values[yfcc,radius,"vlm"]))
            draws=(share*(resamples[im2,radius,"geocache"]-resamples[im2,radius,"vlm"])
                +(1-share)*(resamples[yfcc,radius,"geocache"]-resamples[yfcc,radius,"vlm"]))
            mixtures.append({"scenario":"synthetic_benchmark_mixture","im2_photo_share":share,
                "yfcc_photographer_removed_photo_share":1-share,"radius_km":radius,
                "metric":"geocache_minus_vlm_accuracy","estimate":delta,**interval(draws)})
    return {"tables":{"accuracy":accuracy,"paired-differences":paired,"routing":routing,
                "agreement-risk-coverage":curves,"accuracy-workload-mixes":mixtures},
        "settings":{"seed":seed,"replicates":replicates,"method":"global_photographer_poisson1_multipliers",
            "within_benchmark_normalization":True,"percentiles":[2.5,97.5],
            "interpretation":"descriptive cluster-resampling sensitivity; not formal confidence or calibration guarantee",
            "frozen_policy":True,"accuracy_source":"Task4 paired saved errors; no fresh exact substitution",
            "mixture_axis":"fixed photo share of Im2GPS3k and photographer-removed YFCC; not scene classes"}}
