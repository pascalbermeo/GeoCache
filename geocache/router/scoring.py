"""Agreement baseline and optional standardized logistic score, fitted on development only."""
import numpy as np
from geocache.contracts import fingerprint
from geocache.router.signals import GEVTail


class ScoreModel:
    def __init__(self, payload):
        self.payload = payload
        if payload.get("version") != 1 or payload.get("kind") not in {"agreement", "logistic"}:
            raise ValueError("unknown score artifact")
        self.gev = GEVTail(payload["gev"]) if payload.get("gev") else None

    @classmethod
    def agreement(cls, spec):
        return cls({"version": 1, "kind": "agreement", "spec_id": spec.identity,
                    "development_ids": [], "development_groups": [], "gev": None})

    @classmethod
    def fit(cls, signals, correct, spec, query_ids, groups, gev=None,
            iterations=2000, learning_rate=0.05, l2=0.01):
        names = ["top1_similarity", "distance_margin", "agreement"]
        if gev is not None:
            names.append("gev_cdf")
        x = np.asarray([[s[n] for n in names] for s in signals], dtype=float)
        y = np.asarray(correct, dtype=float)
        if x.ndim != 2 or x.shape[0] != len(y) or len(y) < 2 or not np.isfinite(x).all() or set(y) != {0.0, 1.0}:
            raise ValueError("logistic development data need finite features and both binary classes")
        if len(query_ids) != len(y) or len(groups) != len(y) or len(set(query_ids)) != len(y):
            raise ValueError("development identities must match feature rows and be unique")
        if iterations < 1 or learning_rate <= 0 or l2 < 0:
            raise ValueError("invalid logistic optimizer settings")
        mean, scale = x.mean(axis=0), x.std(axis=0)
        scale[scale < 1e-12] = 1.0
        z = (x - mean) / scale
        weights, bias = np.zeros(len(names)), 0.0
        for _ in range(iterations):
            p = 1 / (1 + np.exp(-np.clip(z @ weights + bias, -40, 40)))
            error = p - y
            weights -= learning_rate * (z.T @ error / len(y) + l2 * weights)
            bias -= learning_rate * float(error.mean())
        return cls({"version": 1, "kind": "logistic", "spec_id": spec.identity,
                    "features": names, "mean": mean.tolist(), "scale": scale.tolist(),
                    "weights": weights.tolist(), "bias": bias,
                    "gev": None if gev is None else list(gev.parameters),
                    "development_ids": sorted(query_ids), "development_groups": sorted(set(groups)),
                    "fit": {"iterations": iterations, "learning_rate": learning_rate, "l2": l2}})

    @property
    def identity(self):
        return fingerprint(self.payload)

    def check_independent(self, queries):
        if set(q.query_id for q in queries) & set(self.payload["development_ids"]):
            raise ValueError("development query reused in calibration/evaluation")
        if set(q.photographer for q in queries) & set(self.payload["development_groups"]):
            raise ValueError("development photographer reused in calibration/evaluation")

    def score(self, signals):
        if self.payload["kind"] == "agreement":
            return float(signals["agreement"])
        x = np.array([signals[n] for n in self.payload["features"]], dtype=float)
        if not np.isfinite(x).all():
            raise ValueError("score model requires complete finite features")
        z = (x - self.payload["mean"]) / self.payload["scale"]
        return float(1 / (1 + np.exp(-np.clip(z @ self.payload["weights"] + self.payload["bias"], -40, 40))))
