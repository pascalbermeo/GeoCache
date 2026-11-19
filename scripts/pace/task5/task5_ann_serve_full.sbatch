#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-ann-serve
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=08:00:00
#SBATCH --output=task5-ann-serve-full-%j.out
#SBATCH --mail-type=BEGIN,END,FAIL
#SBATCH --no-requeue

# Submit with task5_submit_ann_serve_full.sh to match the exact measurement node.
# This is a serving sweep over an existing index; it never builds an index.
# Memory and time requests are conservative estimates, not measured requirements.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with task5_submit_ann_serve_full.sh; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with task5_submit_ann_serve_full.sh."
    exit 1
fi
set -euo pipefail
umask 077
if [[ $# != 1 || ( "$1" != hnsw && "$1" != ivfpq ) ]]; then
    echo "Expected one index kind: hnsw or ivfpq."
    exit 1
fi
GEO_T5_KIND="$1"
GEO_T5_MIN_MEM=65536
if [[ "$GEO_T5_KIND" == hnsw ]]; then GEO_T5_MIN_MEM=98304; fi
if [[ "${SLURM_CPUS_PER_TASK:-}" != 16 || ! "${SLURM_MEM_PER_NODE:-}" =~ ^[0-9]+$ ]] ||
   (( SLURM_MEM_PER_NODE < GEO_T5_MIN_MEM )); then
    echo "Expected 16 CPUs and the requested per-node memory."
    exit 1
fi
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_EXACT="$GEO_T5_ROOT/results/task5/exact-full-7164446"
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/ann-serve-full-${GEO_T5_KIND}-${SLURM_JOB_ID}"
GEO_T5_PYTHON="$GEO_T5_ROOT/env/bin/python"
test -x "$GEO_T5_PYTHON"
mkdir "$GEO_T5_OUT"
trap 'status=$?; echo "FULL ANN SERVING STOPPED: preserve partial outputs and inspect private terminal errors"; exit "$status"' ERR
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
# Verify frozen Python source with only the standard library before importing it.
"$GEO_T5_PYTHON" -I -B - "$GEO_T5_EXACT" "$GEO_T5_OUT" <<'FROZEN_SOURCES_PY'
import hashlib
import json
from pathlib import Path
import sys

EXACT_SUMMARY_SHA = "3222a3256ab6f2a78b21c1c576a1166e29c2e3ee1dc4bd052cf38e15628754cb"
EXPECTED_SOURCES = {
    "task5_exact_full.py": "7037345db07b036466ca4e70246f489406d39fe6afe4eb50dfebfe91a76b7ee4",
    "g3_search_snapshot.py": "595caada21d5b7b4e6d0cea7b59f8ab232713b1d80a84880a918720f5d7124d2",
    "code/geocache/__init__.py": "4bb2a2ca6b431c70b5062a41a816125b4c090727358a28f8038c3ee42ceead97",
    "code/geocache/contracts.py": "db36f9e3be00e0943565dda5aef33bb386ddfdda0eae07728d835afa45115660",
    "code/geocache/index/__init__.py": "abeb85005701864af6c7c3aaa3a651f6d4cf78b1fb1c18664fcc460014c35b51",
    "code/geocache/index/results.py": "8ee82d2d80fd7c68aa8a81d7fb4add3cc09a4271a2169d8a8c8a1261231646c9",
    "code/geocache/router/__init__.py": "ad10a93c6821f3ea59c129025a8f6e98ca418e889535cb53c72f0aa3c5123222",
    "code/geocache/router/calibration.py": "6744b84e43d84188475843ec968b390238b67f4c8b9284d745257f8e517d7f5e",
    "code/geocache/router/scoring.py": "90c17856d53ae580ae0e08ebe3332b28b13cc7e48466bf981f80997fc59f1f08",
    "code/geocache/router/signals.py": "c17add2a7e4906d0472b7c70b8836ddbbf9f247efbb41b429c63be0e4c9ed716",
}


def checked_bytes(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular frozen evidence file")
    return path.read_bytes()


def copy_frozen_sources(source, out, expected=EXPECTED_SOURCES, summary_sha=EXACT_SUMMARY_SHA):
    completion = json.loads(checked_bytes(source / "completion.json"))
    if (completion.get("measurement_complete") is not True or
            completion.get("repeated_shape_consistent") is not True or
            completion.get("summary_sha256") != summary_sha or
            hashlib.sha256(checked_bytes(source / "summary.json")).hexdigest() != summary_sha or
            checked_bytes(source / "completed.txt").strip() != b"TASK5 FULL EXACT MEASUREMENTS COMPLETE"):
        raise ValueError("Exact measurement completion/summary receipt differs")
    # All source bytes are checked before any source is copied or executed.
    content = {name: checked_bytes(source / name) for name in expected}
    for name, data in content.items():
        if hashlib.sha256(data).hexdigest() != expected[name]:
            raise ValueError("Frozen exact source checksum differs: " + name)
    for name, data in content.items():
        destination = out / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    copy_frozen_sources(Path(sys.argv[1]), Path(sys.argv[2]))
FROZEN_SOURCES_PY
export PYTHONPATH="$GEO_T5_OUT/code" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME
export OMP_NUM_THREADS=16 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
cat > "$GEO_T5_OUT/task5_ann_serve_full.py" <<'ANN_SERVE_PY'
"""Reuse one full ANN index for CPU recall and serving measurements.

The saved flat index is never loaded. Recall uses audited exact references;
frozen routing thresholds are diagnostic only and imply no new accuracy claim.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

import faiss
import numpy as np

EXACT_JOB = "7164446"
EXACT_HELPER_SHA = "7037345db07b036466ca4e70246f489406d39fe6afe4eb50dfebfe91a76b7ee4"
EXACT_SUMMARY_SHA = "3222a3256ab6f2a78b21c1c576a1166e29c2e3ee1dc4bd052cf38e15628754cb"
SOURCE_SHA = "e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861"
CPU_MODEL = "AMD EPYC 7513 32-Core Processor"
THREADS, INDEX_ROWS, DIMENSION = 16, 4122119, 2304
SIZES = (1, 2, 4, 8, 16, 32, 64)
SEARCH_VALUES = {"hnsw": (32, 64, 128, 256, 512), "ivfpq": (1, 4, 16, 64, 256)}
BUILDS = {
    "hnsw": {"job": "7164448", "bytes": 39111161782,
             "receipt_sha256": "a65fd23813e8c4a66f20131b37928a28ec23a39f6a41375c0bc12df72a525f91",
             "sha256": "074473b49de83ffcbe17e8d2bf8567e4929a5735fc3d0d8a0b92da54fd1777aa"},
    "ivfpq": {"job": "7164449", "bytes": 468841356,
              "receipt_sha256": "ba6c8e0d10143e4aa451373b1e0b800f59bb62754d4ad1cb05946d144eb8ac04",
              "sha256": "c4becd449381b201f1904a8a09204225d24f5355ace5e506948b464882b22b26"}}
REFERENCE_HASHES = {
    "im2gps3k": {
        "full": "b7ff511c25a1cd5f2ffb6f27b8b5a59212530911a8c58ec9ff2d6d98e4c4dd00",
        "small": "d83ffcf3d6fd74b56f6b65a782c34318755ba158880a8857ee65b5231f1bf57c",
        "32": "237b3b9ef3d58297734317c3cd939958b7282b1b65e8c662ca77f80a1dbc8e6e",
        "64": "e8bfa8aef9552eba611f39b78b72f9efa94f8d12ca3324d7fa116b35c70f13c3"},
    "yfcc4k": {
        "full": "40424ac93c1c8c9433ee03acd51b50305ddb0229662eac8b17ca1260cbe28d11",
        "small": "72584b4463dfc0914f110ea5f9af87291b956276fec554299ad875eae84e7d3c",
        "32": "37bf688b39c59b9dc296df6173ce04d2a08ea23de413687087a90f10b883e9dd",
        "64": "01b5b5aee000b8f2ca9a98d44f4d5c550c3ada4682ef2792da27aaa545a5642f"}}


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def append_json(path, value):
    with Path(path).open("a") as stream:
        stream.write(json.dumps(value, allow_nan=False) + "\n")


def save_npz(path, **arrays):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **arrays)


def memory():
    rss = next(int(line.split()[1]) * 1024 for line in
               Path("/proc/self/status").read_text().splitlines() if line.startswith("VmRSS:"))
    return {"rss_bytes": rss, "process_lifetime_peak_rss_bytes":
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "process_cpu_s": time.process_time()}


def check_file(path, expected_hash, expected_bytes=None):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular, non-symlink evidence/index file")
    before = path.stat()
    if expected_bytes is not None and before.st_size != expected_bytes:
        raise ValueError("File byte count differs")
    actual = digest(path)
    after = path.stat()
    if (actual != expected_hash or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
            != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
        raise ValueError("File checksum changed or file changed while reading")


def set_search(index, kind, value):
    if type(value) is not int or value < 1:
        raise ValueError("Positive integer search value required")
    if kind == "hnsw":
        index.hnsw.efSearch = value
    elif kind == "ivfpq" and value <= index.nlist:
        index.nprobe = value
    else:
        raise ValueError("Invalid index kind or nprobe")


def check_index(index, kind, rows=INDEX_ROWS, dimension=DIMENSION,
                hnsw_m=32, ef_construction=100, nlist=4096, pq_m=96, nbits=8):
    if (index.ntotal != rows or index.d != dimension or not index.is_trained
            or index.metric_type != faiss.METRIC_INNER_PRODUCT):
        raise ValueError("ANN count/dimension/metric/training mismatch")
    if kind == "hnsw":
        if (not isinstance(index, faiss.IndexHNSWFlat)
                or index.hnsw.nb_neighbors(0) != 2 * hnsw_m
                or index.hnsw.efConstruction != ef_construction):
            raise ValueError("HNSW type/construction settings mismatch")
    elif kind != "ivfpq" or (not isinstance(index, faiss.IndexIVFPQ)
            or index.nlist != nlist or index.pq.M != pq_m or index.pq.nbits != nbits):
        raise ValueError("IVF-PQ type/construction settings mismatch")


def load_saved_index(path, receipt, out, kind, index_config=None):
    """One ANN file only, before loading E, query metadata or exact references."""
    if (out / "index-load.json").exists():
        raise FileExistsError("Saved index-load measurement already exists")
    before = memory()
    start, cpu = time.perf_counter(), time.process_time()
    check_file(path, receipt["sha256"], receipt["serialized_bytes"])
    hashed = {"wall_s": time.perf_counter() - start, "process_cpu_s": time.process_time() - cpu}
    start, cpu = time.perf_counter(), time.process_time()
    index = faiss.read_index(str(path))
    load = {"wall_s": time.perf_counter() - start, "process_cpu_s": time.process_time() - cpu}
    check_index(index, kind, **(index_config or {}))
    write_json(out / "index-load.json", {"kind": kind, "sha256": receipt["sha256"],
        "serialized_bytes": receipt["serialized_bytes"], "hash": hashed, "load": load,
        "memory_before": before, "memory_after_load_before_inputs": memory(),
        "exact_source_loaded": False,
        "cache_state": "Full saved ANN hash scan precedes load; not a cold-storage load",
        "memory_scope": "One saved ANN plus runtime; before query arrays, exact references and metadata"})
    return index


def safe_exclude(scores, rows, ids, authors, metadata, historical, top_k):
    """Use the exact historical path when complete; mask missing ANN rows otherwise."""
    valid = rows >= 0
    if valid.all():
        variants, own, same = historical["exclude"](
            scores, rows, ids, authors, metadata.photo_ids, metadata.photographers)
        return variants, own, same, False
    # Never look up metadata[-1]. A placeholder lookup is masked before use.
    safe = np.maximum(rows, 0)
    own = valid & (metadata.photo_ids[safe] == ids[:, None])
    same = valid & (metadata.photographers[safe] == authors[:, None])
    variants = {}
    for name, drop in (("as returned", ~valid), ("own photo removed", ~valid | own),
                       ("same photographer removed", ~valid | own | same)):
        kept_scores = np.zeros((len(rows), top_k), dtype=scores.dtype)
        kept_rows = np.full((len(rows), top_k), -1, dtype=rows.dtype)
        for i in range(len(rows)):
            keep = np.flatnonzero(~drop[i])[:top_k]
            kept_scores[i, :len(keep)], kept_rows[i, :len(keep)] = scores[i, keep], rows[i, keep]
        variants[name] = (kept_scores, kept_rows)
    return variants, own, same, True


def measure_batch(index, metadata, data, positions, historical, exact):
    """Exact-stage timing boundaries; recalls and output writes happen afterward."""
    queries = [data["queries"][i] for i in positions]
    vectors = np.ascontiguousarray(data["vectors"][positions], dtype=np.float32)
    ids = np.asarray([q.photo_id for q in queries], dtype=object)
    authors = np.asarray([q.photographer for q in queries], dtype=object)
    phases = {key: 0.0 for key in exact.PHASES}
    cpu_start, start = time.process_time(), time.perf_counter()
    deep_scores, deep_rows = index.search(vectors, data["depth"])
    phases["search_s"] = time.perf_counter() - start
    valid = deep_rows >= 0
    if (deep_rows.shape != (len(positions), data["depth"]) or deep_scores.shape != deep_rows.shape
            or np.any(deep_rows < -1) or np.any(deep_rows >= len(metadata))
            or not np.isfinite(deep_scores[valid]).all()):
        raise ValueError("Invalid ANN neighbors")
    before = time.perf_counter()
    variants, own, same, fallback = safe_exclude(
        deep_scores, deep_rows, ids, authors, metadata, historical, data["spec"].top_k)
    phases["exclusion_s"] = time.perf_counter() - before
    scores, rows = variants["same photographer removed"]
    records = []
    for local, (position, query) in enumerate(zip(positions, queries)):
        before = time.perf_counter()
        candidates, filtering = metadata.candidates(scores[local], rows[local], query, data["spec"])
        phases["metadata_s"] += time.perf_counter() - before
        before = time.perf_counter()
        # PQ scores need not satisfy the exact G3 vector-norm assumption. Do not
        # clamp them or silently treat an incompatible signal path as calibrated.
        invalid_reason = ("incomplete_candidates" if not filtering["complete"] else
            "ann_score_outside_g3_norm" if any(abs(c.similarity) > data["spec"].norm_squared + 1e-4
                                               for c in candidates) else None)
        signals = exact.trust_signals(candidates, data["spec"], data["model"].gev) if invalid_reason is None else None
        phases["signals_s"] += time.perf_counter() - before
        before = time.perf_counter()
        score = data["model"].score(signals) if signals is not None else None
        phases["score_s"] += time.perf_counter() - before
        before = time.perf_counter()
        cutoff = data["thresholds"][position]
        route = "retrieval" if score is not None and cutoff is not None and score >= cutoff else "vlm"
        phases["route_s"] += time.perf_counter() - before
        records.append({"manifest_row": int(position), "query_id": query.query_id,
            "score": score, "threshold": cutoff, "route": route, "signals": signals,
            "retrieval": list(candidates[0].gps) if candidates else None, "filtering": filtering,
            "diagnostic_signal_invalid_reason": invalid_reason,
            "deep_missing": int((~valid[local]).sum()), "deep_own_exclusions": int(own[local].sum()),
            "deep_photographer_exclusions": int((own[local] | same[local]).sum())})
    wall = time.perf_counter() - start
    cpu_wall = time.process_time() - cpu_start
    # Full-list uniqueness is evidence validation, not a serving phase. The
    # downstream Metadata path independently checks the selected candidates.
    if any(len(set(row[row >= 0])) != int((row >= 0).sum()) for row in deep_rows):
        raise ValueError("Duplicate ANN neighbors")
    record = {"count": len(positions), "depth": data["depth"], **phases,
        "batch_wall_s": wall, "process_cpu_s": cpu_wall,
        "other_instrumented_group_s": wall - sum(phases.values()),
        "amortized_batch_wall_s_per_query": wall / len(positions),
        "missing_deep_slots": int((~valid).sum()),
        "incomplete_filtered_queries": sum(not r["filtering"]["complete"] for r in records),
        "norm_incompatible_queries": sum(r["diagnostic_signal_invalid_reason"] == "ann_score_outside_g3_norm"
                                          for r in records),
        "sentinel_safe_exclusion_fallback": fallback}
    return record, {"deep_scores": deep_scores, "deep_rows": deep_rows,
                    "scores": scores, "rows": rows, "records": records}


def recall_counts(actual, reference):
    """Set recall with a fixed exact denominator; missing and duplicate IDs add no credit."""
    if actual.shape != reference.shape or actual.ndim != 2 or np.any(reference < 0):
        raise ValueError("Recall requires equal shapes and complete exact references")
    hits = sum(len(set(a[a >= 0].tolist()) & set(b.tolist())) for a, b in zip(actual, reference))
    return {"hits": hits, "denominator": int(reference.size),
            "recall": hits / reference.size, "top1_matches": int(np.sum(actual[:, 0] == reference[:, 0])),
            "queries": len(reference)}


def compare_reference(output, reference):
    return {"raw_deep": recall_counts(output["deep_rows"], reference["deep_rows"]),
            "filtered_top20": recall_counts(output["rows"], reference["rows"])}


def aggregate(rows, exact):
    result = exact.summarize(rows)
    result.update(missing_deep_slots=sum(r["missing_deep_slots"] for r in rows),
                  incomplete_filtered_queries=sum(r["incomplete_filtered_queries"] for r in rows),
                  norm_incompatible_queries=sum(r["norm_incompatible_queries"] for r in rows),
                  fallback_batches=sum(r["sentinel_safe_exclusion_fallback"] for r in rows))
    result["recall"] = {}
    for key in ("raw_deep", "filtered_top20"):
        hits = sum(r["recall"][key]["hits"] for r in rows)
        denominator = sum(r["recall"][key]["denominator"] for r in rows)
        result["recall"][key] = {"hits": hits, "denominator": denominator,
            "recall": hits / denominator, "top1_matches": sum(r["recall"][key]["top1_matches"] for r in rows),
            "queries": sum(r["recall"][key]["queries"] for r in rows)}
    return result


def read_reference(path, count, depth, selected=None, corpus_rows=INDEX_ROWS):
    with np.load(path, allow_pickle=False) as saved:
        arrays = {key: saved[key].copy() for key in saved.files}
    required = {"deep_rows", "deep_scores", "rows", "scores"} | ({"manifest_rows"} if selected is not None else set())
    if set(arrays) != required:
        raise ValueError("Reference array fields differ")
    for prefix, width in (("deep_", depth), ("", 20)):
        rows, scores = arrays[prefix + "rows"], arrays[prefix + "scores"]
        if (rows.shape != (count, width) or scores.shape != rows.shape or rows.dtype != np.int64
                or scores.dtype != np.float32 or not np.isfinite(scores).all()
                or np.any(rows < 0) or np.any(rows >= corpus_rows)
                or any(len(set(row)) != width for row in rows)):
            raise ValueError("Exact reference shape/dtype/range/uniqueness differs")
    if selected is not None and not np.array_equal(arrays["manifest_rows"], selected):
        raise ValueError("Exact sample row order differs")
    return arrays


def load_references(exact_dir, datasets, out, expected_hashes=None):
    expected_hashes = REFERENCE_HASHES if expected_hashes is None else expected_hashes
    inputs = read_json(exact_dir / "inputs.json")
    own_inputs = read_json(out / "inputs.json")
    if inputs["datasets"] != own_inputs["datasets"]:
        raise ValueError("Exact and ANN query identities differ")
    refs, hashes = {}, {}
    for dataset, data in datasets.items():
        config = expected_hashes[dataset]
        refs[dataset] = {}
        for size in ("full", *SIZES):
            name = "full-reference.npz" if size == "full" else "sample-reference-b%d.npz" % size
            path = exact_dir / dataset / name
            expected = config["full" if size == "full" else "small" if size <= 16 else str(size)]
            check_file(path, expected)
            selected = None if size == "full" else data["timing_rows"]
            count = len(data["queries"]) if selected is None else len(selected)
            refs[dataset][size] = read_reference(path, count, data["depth"], selected)
            hashes[dataset + "/" + name] = expected
    write_json(out / "exact-reference-identities.json", {"exact_job": EXACT_JOB,
        "summary_sha256": EXACT_SUMMARY_SHA, "reference_files_sha256": hashes,
        "frozen_coverage_applicable": False,
        "note": "Fresh exact references are the recall denominator; no frozen coverage/accuracy transfer"})
    return refs


def run_study(index, metadata, datasets, references, historical, exact, out, kind,
              values=None, plan=None, reference_batch=64):
    values = SEARCH_VALUES[kind] if values is None else values
    plan = exact.condition_plan() if plan is None else plan
    conditions, full_reports = [], []
    for value in values:
        set_search(index, kind, value)
        setting = out / ("search-%d" % value)
        setting.mkdir()
        for name, data in datasets.items():
            folder = setting / name
            folder.mkdir()
            packed = {key: [] for key in ("deep_scores", "deep_rows", "scores", "rows")}
            rows = []
            for first in range(0, len(data["queries"]), reference_batch):
                positions = list(range(first, min(first + reference_batch, len(data["queries"]))))
                record, output = measure_batch(index, metadata, data, positions, historical, exact)
                reference = {key: arr[positions] for key, arr in references[name]["full"].items()}
                record.update(offset=first, full_batch=len(positions) == reference_batch,
                              recall=compare_reference(output, reference))
                append_json(folder / "full-batches.jsonl", record)
                rows.append(record)
                for key in packed:
                    packed[key].extend(output[key])
                for item in output["records"]:
                    append_json(folder / "full-records.jsonl", item)
            save_npz(folder / "full-results.npz", **{key: np.asarray(arr) for key, arr in packed.items()})
            report = {"search_value": value, "dataset": name, **aggregate(rows, exact), "memory": memory(),
                "result_sha256": digest(folder / "full-results.npz"),
                "batch_size": reference_batch,
                "scope": "One full-query pass; no repeated full-population latency estimate"}
            write_json(folder / "full-summary.json", report)
            full_reports.append(report)
        for condition in plan:
            data, size = datasets[condition["dataset"]], condition["batch_size"]
            selected = data["timing_rows"]
            folder = setting / data["dataset"]
            for warm in range(exact.WARMUPS):
                positions = selected[warm * size:(warm + 1) * size] or selected[:size]
                record, _ = measure_batch(index, metadata, data, positions, historical, exact)
                append_json(folder / "warmups.jsonl", {**condition, "warmup": warm, **record})
            rows, shapes = [], {key: [] for key in ("deep_scores", "deep_rows", "scores", "rows")}
            for first in range(0, len(selected), size):
                positions = selected[first:first + size]
                record, output = measure_batch(index, metadata, data, positions, historical, exact)
                ref = {key: arr[first:first + len(positions)] for key, arr in references[data["dataset"]][size].items()
                       if key != "manifest_rows"}
                record.update(**condition, sample_offset=first, manifest_rows=positions,
                              full_batch=len(positions) == size, recall=compare_reference(output, ref))
                append_json(folder / "batches.jsonl", record)
                rows.append(record)
                for key in shapes:
                    shapes[key].extend(output[key])
            # Preserve one ANN array per shape and compare later repeats against it.
            path = folder / ("sample-results-b%d.npz" % size)
            if not path.exists():
                save_npz(path, manifest_rows=np.asarray(selected), **{key: np.asarray(v) for key, v in shapes.items()})
                repeat_consistent = True
            else:
                with np.load(path, allow_pickle=False) as saved:
                    repeat_consistent = (np.array_equal(saved["deep_rows"], np.asarray(shapes["deep_rows"]))
                        and np.allclose(saved["deep_scores"], np.asarray(shapes["deep_scores"]),
                                        atol=exact.ATOL, rtol=exact.RTOL))
            report = {"search_value": value, **condition, **aggregate(rows, exact),
                      "same_shape_repeat_consistent": bool(repeat_consistent), "memory": memory()}
            append_json(out / "conditions.jsonl", report)
            conditions.append(report)
            print("ANN CONDITION", kind, value, condition["condition_id"], flush=True)
    summary = {"measurement_complete": True, "kind": kind, "search_values": list(values),
        "conditions": conditions, "full_population": full_reports,
        "conditions_completed": len(conditions), "conditions_planned": len(values) * len(plan),
        "same_shape_repeats_consistent": all(r["same_shape_repeat_consistent"] for r in conditions),
        "memory_end": memory(), "limits": [
            "Set neighbor recall against fresh exact references; not geolocation accuracy or a calibrated ANN router",
            "Frozen thresholds are used only to measure downstream computation; routing outputs are diagnostic",
            "ANN recall/scoring differs from the exact source and requires separate calibration/evaluation for accuracy claims",
            "Search-value settings are requested efSearch/nprobe, not an asserted effective candidate count",
            "YFCC searches depth220 before historical exclusion; Im2 searches depth20",
            "Missing ANN rows are recall misses and trigger sentinel-safe filtering; never metadata[-1]",
            "Repeated sample measurements reuse 512 images/dataset; full-query pass is separately labeled",
            "Amortized batch time differs from serial request latency and concurrent request throughput",
            "Recall, output writes and full-list uniqueness validation are outside batch timers but consume allocation time",
            "Basic neighbor validity checks are in batch overhead, matching the exact-stage boundary",
            "Out-of-norm ANN scores skip incompatible frozen signals/scoring and are counted; downstream cost is conditional",
            "No full exact source was loaded; process RSS includes one ANN, inputs and metadata",
            "Hash scans warm storage; load timing is not cold-cache",
            "CPU process time and allocated core time are distinct; no unspecified CPU/GPU cost sum"]}
    write_json(out / "summary.json", summary)
    return summary


def main(root, out, kind):
    if kind not in BUILDS:
        raise ValueError("Expected hnsw or ivfpq")
    if any((out / name).exists() for name in ("run-start.json", "summary.json", "inputs.json")):
        raise FileExistsError("Existing ANN serving output; preserve before retrying")
    if (sys.version_info[:2] != (3, 9) or Path(sys.prefix).resolve() != (root / "env").resolve()
            or faiss.__version__ != "1.13.0" or np.__version__ != "1.26.4"):
        raise ValueError("Use the verified Python3.9 FAISS1.13.0 NumPy1.26.4 environment")
    cpu_model = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                      if line.startswith("model name")), "unknown")
    minimum_memory = (96 if kind == "hnsw" else 64) * 1024
    if (cpu_model != CPU_MODEL or int(os.environ.get("SLURM_CPUS_PER_TASK", "0")) != THREADS
            or int(os.environ.get("SLURM_MEM_PER_NODE", "0")) < minimum_memory
            or len(os.sched_getaffinity(0)) != THREADS
            or any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise ValueError("Require matched exact CPU model,16allocatedCPUs and declared host-memory/BLAS settings")
    exact_dir = root / ("results/task5/exact-full-" + EXACT_JOB)
    check_file(exact_dir / "summary.json", EXACT_SUMMARY_SHA)
    completion, exact_runtime = read_json(exact_dir / "completion.json"), read_json(exact_dir / "runtime.json")
    if (completion.get("measurement_complete") is not True or completion.get("summary_sha256") != EXACT_SUMMARY_SHA
            or exact_runtime.get("cpu_model") != cpu_model or exact_runtime.get("faiss_threads") != THREADS
            or exact_runtime.get("blas_threads") != 1):
        raise ValueError("Exact completion/runtime comparison differs")
    check_file(out / "task5_exact_full.py", EXACT_HELPER_SHA)
    check_file(out / "g3_search_snapshot.py", exact_runtime["exclusion_source_sha256"])
    for name, expected in exact_runtime["source_hashes"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Invalid pinned code path")
        check_file(out / "code" / name, expected)
    spec = importlib.util.spec_from_file_location("task5_exact_reused", out / "task5_exact_full.py")
    exact = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exact)
    if exact.pd.__version__ != "2.3.3":
        raise ValueError("Verified G3 pandas version differs")
    build = BUILDS[kind]
    build_dir = root / ("results/task5/ann-build-full-" + kind + "-" + build["job"])
    check_file(build_dir / "index.json", build["receipt_sha256"])
    receipt, done = read_json(build_dir / "index.json"), read_json(build_dir / "completed.json")
    config = receipt["config"]
    if (receipt.get("filename") != "index.faiss" or receipt.get("sha256") != build["sha256"]
            or receipt.get("serialized_bytes") != build["bytes"] or receipt.get("source_sha256") != SOURCE_SHA
            or done.get("status") != "passed" or done.get("index_sha256") != build["sha256"]
            or done.get("kind") != kind or config.get("kind") != kind
            or config.get("source_rows") != INDEX_ROWS or config.get("dimension") != DIMENSION):
        raise ValueError("Saved ANN construction receipt differs")
    faiss.omp_set_num_threads(THREADS)
    start = time.perf_counter()
    write_json(out / "run-start.json", {"status": "in_progress", "kind": kind, "build_job": build["job"],
        "exact_job": EXACT_JOB, "search_values": list(SEARCH_VALUES[kind]),
        "note": "Reuse saved index; preserve partial output on failure"})
    write_json(out / "runtime.json", {"python": sys.version.split()[0], "faiss": faiss.__version__,
        "numpy": np.__version__, "pandas": exact.pd.__version__, "cpu_model": cpu_model,
        "faiss_threads": faiss.omp_get_max_threads(), "blas_threads": 1,
        "allocated_cpu_cores": THREADS, "allocated_host_memory_mib": int(os.environ["SLURM_MEM_PER_NODE"]),
        "gpu_used": False, "exact_source_loaded": False, "exact_cpu_model_matched": True,
        "helper_sha256": digest(__file__), "exact_helper_sha256": EXACT_HELPER_SHA,
        "source_hashes": exact_runtime["source_hashes"],
        "submitted_script_sha256": digest(out / "submitted.sbatch"),
        "search_parameter": "efSearch" if kind == "hnsw" else "nprobe"})
    write_json(out / "saved-index.json", receipt)
    index = load_saved_index(build_dir / "index.faiss", receipt, out, kind)
    datasets = exact.prepare_inputs(root, out)
    refs = load_references(exact_dir, datasets, out)
    historical = exact.load_historical(out / "g3_search_snapshot.py")
    metadata_path = root / "data/mp16pro/metadata/MP16_Pro_filtered.csv"
    before_metadata = memory()
    before = time.perf_counter()
    check_file(metadata_path, exact.METADATA_SHA)
    hash_wall = time.perf_counter() - before
    before = time.perf_counter()
    metadata = exact.Metadata.from_csv(metadata_path)
    load_wall = time.perf_counter() - before
    if len(metadata) != INDEX_ROWS:
        raise ValueError("Metadata row count differs")
    for data in datasets.values():
        depth = historical["exclusion_depth"]([q.photo_id for q in data["queries"]],
            [q.photographer for q in data["queries"]], metadata.photo_ids, metadata.photographers)
        if depth != data["depth"]:
            raise ValueError("Historical exclusion depth differs")
    write_json(out / "metadata-load.json", {"sha256": exact.METADATA_SHA, "rows": len(metadata),
        "hash_wall_s": hash_wall, "load_wall_s": load_wall,
        "memory_before_metadata_including_inputs_and_references": before_metadata, "memory": memory(),
        "scope": "One ANN + inputs + exact references + metadata; lifetime peak retains startup transients"})
    write_json(out / "study-manifest.json", {"kind": kind, "search_values": list(SEARCH_VALUES[kind]),
        "batch_sizes": list(SIZES), "condition_plan_per_search_value": exact.condition_plan(),
        "full_reference_batch_size": 64, "timing_sample_count_per_dataset": 512,
        "warmup_batches_per_condition": exact.WARMUPS, "repeats_by_batch_size": exact.REPEATS,
        "timing_boundaries": "Same exact-stage search/exclusion/metadata/signals/score/route timers; recall and writes outside",
        "exact_frozen_reconciliation": read_json(exact_dir / "summary.json")["frozen_coverage_applicable"],
        "accuracy_claim": False})
    result = run_study(index, metadata, datasets, refs, historical, exact, out, kind)
    write_json(out / "completion.json", {"measurement_complete": True, "kind": kind,
        "conditions_completed": result["conditions_completed"], "main_wall_s": time.perf_counter() - start,
        "summary_sha256": digest(out / "summary.json"), "index_sha256": build["sha256"],
        "no_accuracy_claim": True})
    print("TASK5 FULL ANN SERVING COMPLETE", kind, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: task5_ann_serve_full.py ROOT OUT KIND")
    root, out = map(lambda value: Path(value).resolve(), sys.argv[1:3])
    try:
        main(root, out, sys.argv[3])
    except Exception as error:
        if out.is_dir() and not (out / "failure.json").exists():
            write_json(out / "failure.json", {"status": "failed", "error_class": type(error).__name__,
                "instruction": "Preserve saved index and partial output; inspect private error before retrying"})
        raise
ANN_SERVE_PY
"$GEO_T5_PYTHON" -B "$GEO_T5_OUT/task5_ann_serve_full.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" "$GEO_T5_KIND"
"$GEO_T5_PYTHON" -I -B - "$GEO_T5_OUT" "$GEO_T5_KIND" <<'COMPLETE_PY'
import json
import hashlib
from pathlib import Path
import sys

out, kind = Path(sys.argv[1]), sys.argv[2]
completion = json.loads((out / "completion.json").read_text())
if (completion.get("measurement_complete") is not True or completion.get("kind") != kind or
        completion.get("summary_sha256") != hashlib.sha256((out / "summary.json").read_bytes()).hexdigest()):
    raise RuntimeError("ANN serving completion receipt did not pass")
with (out / "completed.txt").open("x") as stream:
    stream.write("TASK5 FULL ANN SERVING COMPLETE " + kind + "\n")
COMPLETE_PY
