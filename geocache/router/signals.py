"""Retrieval trust features; no labels, VLM outputs or test fitting are used here."""
import math
from geocache.contracts import km

FEATURES = ("top1_similarity", "distance_margin", "agreement", "gev_cdf")


def trust_signals(candidates, spec, gev=None):
    if len(candidates) < spec.top_k:
        raise ValueError("incomplete candidate list; escalate before computing trust")
    first, second = candidates[:2]
    for c in candidates:
        if abs(c.similarity) > spec.norm_squared + 1e-4:
            raise ValueError("score exceeds assumed G3 norm; rerank/recalibrate this index")
    # Each G3 vector concatenates three unit embeddings: ||x-y||^2 = 6 - 2<x,y>.
    # A direct ratio of signed similarities is not Lowe's distance ratio.
    d1 = math.sqrt(max(0.0, 2 * spec.norm_squared - 2 * first.similarity))
    d2 = math.sqrt(max(0.0, 2 * spec.norm_squared - 2 * second.similarity))
    ratio = d1 / d2 if d2 > 1e-8 else 1.0  # tied exact matches are ambiguous
    agreement = sum(km(first.gps, c.gps) <= spec.radius_km for c in candidates[1:spec.agreement_k])
    return {"top1_similarity": first.similarity, "distance_margin": 1.0 - min(1.0, ratio),
            "agreement": float(agreement),
            "gev_cdf": None if gev is None else gev.cdf(first.similarity)}


class GEVTail:
    """Optional development-only GEV fit to incorrect top-1 score maxima.

    CDF is a tail-strength feature, NOT a calibrated probability of correctness.
    This is an experimental interpretation, not an OpenMax implementation.
    """
    def __init__(self, parameters):
        self.parameters = tuple(float(x) for x in parameters)
        if len(self.parameters) != 3 or not all(map(math.isfinite, self.parameters)) or self.parameters[2] <= 0:
            raise ValueError("invalid GEV parameters")

    @classmethod
    def fit(cls, incorrect_scores):
        import numpy as np
        from scipy.stats import genextreme
        values = np.asarray(incorrect_scores, dtype=float)
        if values.ndim != 1 or len(values) < 30 or not np.isfinite(values).all() or np.std(values) < 1e-8:
            raise ValueError("GEV fit needs >=30 varying, finite development nonmatch maxima")
        return cls(genextreme.fit(values))

    def cdf(self, score):
        from scipy.stats import genextreme
        value = float(genextreme.cdf(score, *self.parameters))
        if not math.isfinite(value):
            raise ValueError("nonfinite GEV CDF")
        return value
