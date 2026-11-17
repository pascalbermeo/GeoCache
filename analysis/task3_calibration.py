"""GeoCache Task 3: match saved retrieval and VLM results, calibrate, and evaluate."""

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import zipfile

import numpy as np
from scipy.stats import beta, rankdata

from geocache.contracts import Candidate, Query, RetrievalSpec, coordinates, km, write_json
from geocache.router.calibration import calibrate, photographer_folds
from geocache.router.signals import trust_signals

ALPHA = 0.10
DELTA = 0.05
ERROR_KM = 25
DISTANCES = (1, 25, 100, 200, 750, 1500, 2500)
INDEX_ROWS = 4_122_119
SCORES = {"agreement": range(10), "top1_distance": np.linspace(-3, 3, 241)}
VARIANTS = {
    "im2gps3k": ("im2gps3k", ""),
    "yfcc4k_unfiltered": ("yfcc4k", ""),
    "yfcc4k_own_removed": ("yfcc4k", "_own_removed"),
    "yfcc4k_photographer_removed": ("yfcc4k", "_photographer_removed"),
}
MANIFESTS = {
    "im2gps3k": (2997, "AUTHOR", "0f243d1e23cbb4ab8f0a83fa045ebae642dac2458fb94a1540db6f5f5588031d"),
    "yfcc4k": (4536, "3", "7de78c5d013d99eefa2a970707942166d08f96b4f9da403b8c3c5cab33228d32"),
}
METADATA_SHA = "9c53a91992f7d2d25dd079d36e0317d310b51cb475b52e77ad842c30090ea3cb"


def file_sha(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def check_sha(path, expected):
    observed = file_sha(path)
    if observed != expected:
        raise ValueError(f"Unexpected SHA-256: {path}")
    return observed


def load_manifests(directory):
    sets = {}
    for dataset, (count, author, digest) in MANIFESTS.items():
        path = directory / f"{dataset}_places365.csv"
        check_sha(path, digest)
        with path.open(newline="", encoding="utf-8") as f:
            records = [(Query(r["IMG_ID"], r[author]), coordinates(float(r["LAT"]), float(r["LON"])))
                       for r in csv.DictReader(f)]
        if len(records) != count or len({q.query_id for q, _ in records}) != count:
            raise ValueError(f"Invalid query manifest: {dataset}")
        sets[dataset] = records
    return sets


def load_vlm(path, manifests):
    output = {}
    with path.open() as f:
        for line in f:
            row = json.loads(line)
            key = row["dataset"], row["query_id"]
            if key in output or row["model"] != "Qwen/Qwen3-VL-8B-Instruct":
                raise ValueError(f"Unexpected VLM record: {key}")
            output[key] = row
    required = {(ds, q.query_id) for ds, data in manifests.items() for q, _ in data}
    if required != set(output):
        raise ValueError("VLM and retrieval query IDs differ")
    for ds, data in manifests.items():
        for q, truth in data:
            row = output[ds, q.query_id]
            if tuple(row["truth"]) != truth:
                raise ValueError(f"VLM and retrieval labels differ: {q.query_id}")
            if row["status"] == "ok":
                error = km(coordinates(*row["prediction"]), truth)
                if not math.isclose(row["error_km"], error, rel_tol=1e-10, abs_tol=1e-8):
                    raise ValueError(f"VLM error does not match saved coordinates: {q.query_id}")
            else:
                error = None
            output[ds, q.query_id] = error
    return output


def parse_checksums(body):
    return {ln.split()[1].lstrip("*").removeprefix("./"): ln.split()[0]
            for ln in body.splitlines() if ln.strip()}


def load_retrieval(im2, yfcc_zip):
    arrays, digests = {}, {}
    im2_hashes = parse_checksums((im2 / "SHA256SUMS").read_text())
    with zipfile.ZipFile(yfcc_zip) as archive:
        names = {Path(k).name: k for k in archive.namelist() if not k.endswith("/")}
        yfcc_hashes = parse_checksums(archive.read(names["SHA256SUMS"]).decode())
        for variant, (dataset, suffix) in VARIANTS.items():
            result = []
            for prefix in ("D", "I"):
                name = f"{prefix}_g3_{dataset}{suffix}.npy"
                if dataset == "im2gps3k":
                    path = im2 / name
                    digest = check_sha(path, im2_hashes[name])
                    value = np.load(path, allow_pickle=False)
                else:
                    raw = archive.read(names[name])
                    digest = hashlib.sha256(raw).hexdigest()
                    if digest != yfcc_hashes[name]:
                        raise ValueError(f"ZIP member SHA-256 mismatch: {name}")
                    with archive.open(names[name]) as f:
                        value = np.load(f, allow_pickle=False)
                result.append(value)
                digests[name] = digest
            d, i = result
            shape = (MANIFESTS[dataset][0], 20)
            if d.shape != shape or i.shape != shape or d.dtype != np.float32 or i.dtype != np.int64:
                raise ValueError(f"Invalid retrieval types or shapes: {variant}")
            if (not np.isfinite(d).all() or np.max(np.abs(d)) > 3.0001
                    or not np.all(d[:, :-1] >= d[:, 1:])):
                raise ValueError(f"Unsorted or invalid G3 scores: {variant}")
            if i.min() < 0 or i.max() >= INDEX_ROWS or not np.all(np.diff(np.sort(i, axis=1), axis=1) > 0):
                raise ValueError(f"Invalid or duplicate FAISS neighbors: {variant}")
            arrays[variant] = d, i
    return arrays, digests


def load_metadata(path, rows, im2_authors):
    check_sha(path, METADATA_SHA)
    mapping, count, im2_overlap = {}, 0, 0
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream)
        header = next(reader)
        id_c, who_c, lat_c, lon_c = [header.index(field) for field in ("IMG_ID", "AUTHOR", "LAT", "LON")]
        for idx, r in enumerate(reader):
            who = r[who_c]
            im2_overlap += who in im2_authors
            if idx in rows:
                lat, lon = coordinates(float(r[lat_c]), float(r[lon_c]))
                mapping[idx] = lat, lon, Path(r[id_c]).stem.rsplit("_", 1)[-1], who
            count = idx + 1
    if count != INDEX_ROWS or set(mapping) != rows:
        raise ValueError("MP16-Pro metadata does not cover the exact FAISS row IDs")
    if im2_overlap:
        raise ValueError("Im2GPS3k shares photographers with the MP16-Pro index")
    return mapping


def extract_features(variant, arrays, records, metadata, vlm):
    dataset, suffix = VARIANTS[variant]
    filter_policy = "photographer" if suffix == "_photographer_removed" else "own" if suffix else "none"
    spec = RetrievalSpec("g3-mp16pro-exact", filter_policy)
    d, i = arrays
    result = []
    for (q, truth), dr, ir in zip(records, d, i, strict=True):
        candidates = [Candidate(int(row), float(score), *metadata[int(row)]) for score, row in zip(dr, ir)]
        own = any(c.photo_id == q.photo_id for c in candidates)
        same_author = any(c.photographer == q.photographer for c in candidates)
        if (dataset == "im2gps3k" or filter_policy != "none") and own:
            raise ValueError(f"Query photo survives required exclusion: {variant}, {q.query_id}")
        if filter_policy == "photographer" and same_author:
            raise ValueError(f"Query photographer survives required exclusion: {q.query_id}")
        signals = trust_signals(candidates, spec)
        similarity = signals["top1_similarity"]
        retrieval_err = km(candidates[0].gps, truth)
        vlm_err = vlm[dataset, q.query_id]
        result.append({
            "workload": variant, "dataset": dataset, "query_id": q.query_id,
            "agreement": int(signals["agreement"]), "top1_similarity": similarity,
            "top1_distance": math.sqrt(max(0, 6 - 2 * similarity)),
            "retrieval_error_km": retrieval_err, "vlm_error_km": vlm_err,
            "oracle_error_km": min(retrieval_err, vlm_err) if vlm_err is not None else retrieval_err,
            "own_photo_in_top20": own, "same_photographer_in_top20": same_author,
        })
    return result


def split_assignments(manifest, path):
    p = json.loads(path.read_text())
    queries = [q for q, _ in manifest]
    expected = {author: int(fold) for fold, values in p["halves"].items()
                for author in values["photographer_photo_counts"]}
    if len(expected) != p["photographers"] or len(queries) != p["photos"]:
        raise ValueError("Committed photographer partition has inconsistent counts")
    computed = photographer_folds(queries, p["seed"])
    assert computed == {q.query_id: expected[q.photographer] for q in queries}
    counts = Counter(computed.values())
    assert counts == Counter({0: 1499, 1: 1498})
    return computed, p["seed"]


def score(r, method):
    # Increasing inner product is strictly equivalent to decreasing top-1 G3 L2 distance.
    return r["agreement"] if method == "agreement" else r["top1_similarity"]


def wrong(r):
    return r["retrieval_error_km"] > ERROR_KM


def policy(rows, method, delta):
    out = calibrate([score(r, method) for r in rows], [wrong(r) for r in rows],
                    SCORES[method], alpha=ALPHA, delta=delta)
    used_delta = delta / len(out["grid"])
    verified_bounds = 0
    for p in out["grid"]:
        n, e = p["accepted"], p["errors"]
        expected = None if n == 0 else 1.0 if e == n else float(beta.isf(used_delta, e + 1, n - e))
        actual = p["upper_bound_iid"]
        if expected is None:
            assert actual is None
        elif not math.isclose(expected, actual, rel_tol=0, abs_tol=1e-9):
            raise ValueError("Repository Clopper–Pearson bound disagrees with beta quantile")
        else:
            verified_bounds += 1
    out["calibration_n"] = len(rows)
    out["beta_quantile_verified_bounds"] = verified_bounds
    t = out["threshold"]
    out["selected"] = next((r for r in out["grid"] if r["threshold"] == t), None)
    if method == "top1_distance":
        out["max_accepted_l2_distance"] = None if t is None else math.sqrt(max(0, 6 - 2 * t))
    return out


def auroc(rows, method):
    good = np.asarray([not wrong(r) for r in rows], dtype=bool)
    pos, neg = int(good.sum()), int((~good).sum())
    if not pos or not neg:
        return None
    ranks = rankdata([score(r, method) for r in rows], method="average")
    return float((ranks[good].sum() - pos * (pos + 1) / 2) / (pos * neg))


def curve(rows, method):
    counts = Counter((score(r, method), wrong(r)) for r in rows)
    n, e = 0, 0
    for cutoff in sorted({s for s, _ in counts}, reverse=True):
        n += counts[cutoff, False] + counts[cutoff, True]
        e += counts[cutoff, True]
        yield {"threshold": cutoff, "accepted": n, "errors": e,
               "coverage": n / len(rows), "empirical_risk": e / n}


def accuracy(errors):
    return {str(d): sum(e is not None and e <= d for e in errors) / len(errors) for d in DISTANCES}


def summarize(rows):
    n = len(rows)
    out = {
        "queries": n, "oracle_uses_truth": True,
        "accuracy": {m: accuracy([r[f"{m}_error_km"] for r in rows]) for m in ("retrieval", "vlm", "oracle")},
        "leakage_counts_top20": {
            "own_photo": sum(r["own_photo_in_top20"] for r in rows),
            "same_photographer": sum(r["same_photographer_in_top20"] for r in rows),
        },
        "routers": {},
    }
    for m in SCORES:
        accepted = [r for r in rows if r[f"{m}_accept"]]
        e = sum(wrong(r) for r in accepted)
        out["routers"][m] = {
            "auroc_retrieval_correct_at_25km": auroc(rows, m),
            "accepted": len(accepted), "accepted_errors": e, "coverage": len(accepted) / n,
            "empirical_accepted_risk": e / len(accepted) if accepted else None,
            "accuracy": accuracy([r[f"{m}_routed_error_km"] for r in rows]),
        }
    return out


def main():
    p = argparse.ArgumentParser()
    for flag in ("im2", "yfcc-zip", "metadata", "manifests", "vlm", "split", "out"):
        p.add_argument("--" + flag, required=True, type=Path)
    p.add_argument("--im2-retrieval-slurm", type=int, help="Source job for the supplied Im2GPS3k arrays")
    p.add_argument("--vlm-slurm", type=int, help="Source job for the supplied VLM predictions")
    p.add_argument("--yfcc-retrieval-date", help="Date of the supplied YFCC4k archive")
    a = p.parse_args()
    a.out.mkdir()
    datasets = load_manifests(a.manifests)
    vlm = load_vlm(a.vlm, datasets)
    arrays, retrieval_hashes = load_retrieval(a.im2, a.yfcc_zip)
    ids = set(int(i) for _, index in arrays.values() for i in np.unique(index))
    im2_authors = {q.photographer for q, _ in datasets["im2gps3k"]}
    print(f"Resolving {len(ids):,} distinct FAISS row IDs", flush=True)
    mp16 = load_metadata(a.metadata, ids, im2_authors)
    print("Metadata verified; all neighbor rows resolved", flush=True)
    folds, split_seed = split_assignments(datasets["im2gps3k"], a.split)
    rows = {v: extract_features(v, arrays[v], datasets[ds], mp16, vlm)
            for v, (ds, _) in VARIANTS.items()}
    im2 = rows["im2gps3k"]
    policy_book = {}
    for m in SCORES:
        parts = {str(heldout): policy([r for r in im2 if folds[r["query_id"]] != heldout], m, DELTA/2)
                 for heldout in (0, 1)}
        transfer = policy(im2, m, DELTA)
        policy_book[m] = {"im2_policies_by_test_fold": parts, "yfcc_from_all_im2": transfer}
        print(m, "crossfit", [p["threshold"] for p in parts.values()], "transfer", transfer["threshold"], flush=True)
        for variant, group in rows.items():
            for r in group:
                fold = folds[r["query_id"]] if variant == "im2gps3k" else None
                cutoff = parts[str(fold)]["threshold"] if fold is not None else transfer["threshold"]
                accept = cutoff is not None and score(r, m) >= cutoff
                r["heldout_fold"] = fold
                r[f"{m}_accept"] = bool(accept)
                r[f"{m}_threshold_score"] = cutoff
                r[f"{m}_routed_error_km"] = r["retrieval_error_km"] if accept else r["vlm_error_km"]

    meta = {
        "alpha": ALPHA, "family_delta": DELTA, "wrong_if_error_gt_km": ERROR_KM, "split_seed": split_seed,
        "split_test_counts": {"0": 1499, "1": 1498}, "split_photographers_each": 99,
        "im2_calibration": "Fit cutoff on the other photographer fold; delta split in two.",
        "yfcc_calibration": "Cutoff fit once on all Im2GPS3k and transferred unchanged to all three variants.",
        "agreement_score": "Count of neighbors 2–10 within 25 km of the first.",
        "top1_score": "Filter on top-1 G3 inner product, rank-equivalent to negative L2; fixed grid [-3,3], step 0.025.",
        "bound": "Geifman and El-Yaniv (2017) Lemma 3.1; per-threshold one-sided exact binomial bound; frozen-grid Bonferroni adaptation of SGR.",
        "guarantee_established": False,
        "limitations": ["Multiple photos per photographer can violate the IID calibration premise.",
                        "YFCC4k is a transfer test and carries no risk guarantee.",
                        "Saved predictions are used for routing; no live execution cost is estimated."],
        "vlm_model": "Qwen/Qwen3-VL-8B-Instruct",
        "provenance": {"inputs": retrieval_hashes, "metadata_sha256": METADATA_SHA,
                       "vlm_jsonl_sha256": file_sha(a.vlm), "split_sha256": file_sha(a.split),
                       "im2_retrieval_slurm": a.im2_retrieval_slurm, "vlm_slurm": a.vlm_slurm,
                       "yfcc_retrieval_date": a.yfcc_retrieval_date},
    }
    meta["workloads"] = {}
    for variant, group in rows.items():
        stats = summarize(group)
        if variant == "im2gps3k":
            stats["by_heldout_fold"] = {str(k): summarize([r for r in group if r["heldout_fold"] == k])
                                        for k in (0, 1)}
        meta["workloads"][variant] = stats
    write_json(a.out / "task3-summary.json", meta)
    write_json(a.out / "task3-calibration.json", policy_book)
    with (a.out / "task3-per-query.jsonl").open("x") as f:
        for group in rows.values():
            for r in group:
                f.write(json.dumps(r, allow_nan=False) + "\n")
    with (a.out / "task3-risk-coverage.csv").open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["workload", "method", "threshold", "accepted", "errors", "coverage", "empirical_risk"])
        w.writeheader()
        for v, group in rows.items():
            for m in SCORES:
                w.writerows({"workload": v, "method": m, **point} for point in curve(group, m))
    print("TASK3_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
