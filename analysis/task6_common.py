"""Shared CPU-only Task 6 analysis helpers; no per-photo exports.

Photographer multipliers are shared globally across datasets and variants.
The resulting percentile ranges describe sensitivity to observed clusters;
they are not formal confidence or calibration guarantees.
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

RADII = (1, 25, 100, 200, 750, 1500, 2500)
METHODS = ("vlm", "retrieval", "geocache", "oracle")
MIX_SHARES = (0.0, 0.25, 0.5, 0.75, 1.0)
HEADLINES = ("im2gps3k", "yfcc4k_photographer_removed")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def keyed(records):
    """Reject duplicate identities within an experiment; never align by row order."""
    result = {}
    for row in records:
        key = (row["dataset"], row["query_id"])
        require(all(isinstance(x, str) and x for x in key), "Invalid dataset/query identity")
        require(key not in result, "Duplicate dataset/query identity")
        result[key] = row
    require(bool(result), "Empty evidence")
    return result


def cluster_weights(workloads, replicates=1000, seed=20261119):
    """Poisson cluster bootstrap, preserving every photo of each photographer.

    One Poisson(1) multiplicity per global photographer per draw. Shared IDs
    receive the same weight across datasets; separate YFCC variants must not be
    treated as independent samples. Weights map back to input row order, but
    sorted photographer identities make draws invariant to input row order.
    A draw empty in any supplied workload is rejected for all workloads.
    """
    require(type(replicates) is int and replicates > 0, "Positive integer replicates required")
    require(type(seed) is int and seed >= 0, "Nonnegative integer seed required")
    require(bool(workloads), "At least one workload required")
    groups = set()
    for rows in workloads.values():
        keyed(rows)
        require(all(isinstance(r.get("photographer"), str) and r["photographer"] for r in rows),
                "Photographer identity required")
        groups.update(r["photographer"] for r in rows)
    positions = {group: i for i, group in enumerate(sorted(groups))}
    indices = {name: np.array([positions[r["photographer"]] for r in rows])
               for name, rows in workloads.items()}
    rng = np.random.default_rng(seed)
    draws = []
    attempts = 0
    while len(draws) < replicates:
        attempts += 1
        require(attempts < max(10000, replicates * 100), "Too many empty cluster draws")
        draw = rng.poisson(1.0, len(positions))
        if all(draw[index].sum() > 0 for index in indices.values()):
            draws.append(draw)
    matrix = np.array(draws)
    return {name: matrix[:, index] for name, index in indices.items()}


def weighted_mean(values, weights):
    values = np.asarray(values, dtype=float)
    weights = np.asarray(weights, dtype=float)
    require(values.ndim == 1 and weights.ndim == 2 and weights.shape[1] == len(values),
            "Values and resampling weights differ")
    require(np.isfinite(values).all() and np.isfinite(weights).all() and (weights >= 0).all(),
            "Nonfinite values or invalid weights")
    totals = weights.sum(axis=1)
    require((totals > 0).all(), "Empty weighted workload")
    return weights @ values / totals


def interval(values):
    values = np.asarray(values, dtype=float)
    require(values.size > 0 and np.isfinite(values).all(), "Finite resampling values required")
    lo, hi = np.quantile(values, (0.025, 0.975))
    return {"resample_p025": float(lo), "resample_p975": float(hi)}


def write_csv(path, rows):
    require(bool(rows), "Cannot export empty table")
    fields = list(rows[0])
    require(all(set(r) == set(fields) for r in rows), "Inconsistent aggregate columns")
    with Path(path).open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
