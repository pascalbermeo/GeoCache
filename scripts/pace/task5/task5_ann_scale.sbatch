#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-scale
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=task5-ann-scale-%j.out
#SBATCH --mail-type=BEGIN,END,FAIL

# Supply the private account and notification address through sbatch options.
# See README.md; recipient/account values are not stored in this script.

# CPU only: measure 200k build growth and isolated ANN serving memory.
# The 64G / one-hour allocation is a cap, not a measured runtime/resource forecast.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch --account=ACCOUNT task5_ann_scale.sbatch"
    exit 1
fi
set -euo pipefail
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/ann-scale-${SLURM_JOB_ID}"
GEO_T5_BASE=e491aaf5a466e613f0843c33d5b276bd1029dbb8
# BEGIN TASK5 SOURCE RESOLUTION
# Preserve the historical content reference; a verified HEAD can supply identical
# blobs after branch deletion or a squash merge. Never read mutable working files.
GEO_T5_SOURCE_REFERENCE="$GEO_T5_BASE"
GEO_T5_SOURCE_BLOBS=(
    '7b97f1cb23c34c6cfe7aa9020510759c43d519ad geocache/index/ann.py'
    'bed3d5dc071456ff9b49e1648af1cd6a719e1159 scripts/pace/checksums.sha256'
)
if ! git -C "$GEO_T5_ROOT/code" cat-file -e "${GEO_T5_BASE}^{commit}" 2>/dev/null; then
    GEO_T5_BASE=HEAD
fi
GEO_T5_BASE=$(git -C "$GEO_T5_ROOT/code" rev-parse --verify "${GEO_T5_BASE}^{commit}")
if [[ ! "$GEO_T5_BASE" =~ ^[0-9a-f]{40}$ ]]; then
    echo "STOP: source materialization requires a full commit SHA." >&2
    exit 1
fi
for GEO_T5_SOURCE_ITEM in "${GEO_T5_SOURCE_BLOBS[@]}"; do
    GEO_T5_SOURCE_BLOB="${GEO_T5_SOURCE_ITEM%% *}"
    GEO_T5_SOURCE_PATH="${GEO_T5_SOURCE_ITEM#* }"
    if ! GEO_T5_SOURCE_ACTUAL=$(git -C "$GEO_T5_ROOT/code" rev-parse --verify "${GEO_T5_BASE}:${GEO_T5_SOURCE_PATH}" 2>/dev/null) ||
            [[ "$GEO_T5_SOURCE_ACTUAL" != "$GEO_T5_SOURCE_BLOB" ]]; then
        echo "STOP: source blob differs or is missing: $GEO_T5_SOURCE_PATH" >&2
        exit 1
    fi
done
# END TASK5 SOURCE RESOLUTION

# BEGIN TASK5 SOURCE RECEIPT
# Historical collectors do not include this supplemental future-run receipt;
# preserve it separately with the private evidence. Never overwrite a prior file.
geocache_task5_source_receipt() (
    set -o noclobber
    {
        printf '{\n  "content_reference_commit": "%s",\n' "$GEO_T5_SOURCE_REFERENCE"
        printf '  "materialization_commit": "%s",\n' "$GEO_T5_BASE"
        printf '  "source_content_equivalent": true,\n  "expected_git_blob_sha1": {\n'
        GEO_T5_SOURCE_SEPARATOR=""
        for GEO_T5_SOURCE_ITEM in "${GEO_T5_SOURCE_BLOBS[@]}"; do
            printf '%s    "%s": "%s"' "$GEO_T5_SOURCE_SEPARATOR" "${GEO_T5_SOURCE_ITEM#* }" "${GEO_T5_SOURCE_ITEM%% *}"
            GEO_T5_SOURCE_SEPARATOR=$',\n'
        done
        printf '\n  }\n}\n'
    } > "$GEO_T5_OUT/source-materialization.json"
)
# END TASK5 SOURCE RECEIPT
test -x "$GEO_T5_ROOT/env/bin/python"
test -f "$GEO_T5_ROOT/results/task5/embed-pilot-7159137/completed.txt"
test -f "$GEO_T5_ROOT/results/task5/assets-7158886/completed.txt"
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
trap 'status=$?; echo "ANN SCALE STOPPED: exit=$status line=$LINENO; partial evidence retained"; exit "$status"' ERR
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:geocache/index/ann.py" > "$GEO_T5_OUT/ann_snapshot.py"
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:scripts/pace/checksums.sha256" > "$GEO_T5_OUT/expected-checksums.sha256"
git -C "$GEO_T5_ROOT/code" rev-parse HEAD > "$GEO_T5_OUT/checkout-head.txt"
date -Is > "$GEO_T5_OUT/started.txt"
echo "Outputs: $GEO_T5_OUT"
lscpu > "$GEO_T5_OUT/cpu.txt"
df -h "$GEO_T5_ROOT" > "$GEO_T5_OUT/filesystem.txt"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME PYTHONPATH
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cat > "$GEO_T5_OUT/ann_scale.py" <<'PY'
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

import faiss
import numpy as np

DIM = 2304
SOURCE_N = 4122119
PREFIX_N = 200000
QUERY_N = 64
K = 20
BATCH_SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = 3
SEED = 20261118
BUILD_ARGS = dict(limit=PREFIX_N, chunk_size=1000, seed=SEED,
                  hnsw_m=32, ef_construction=100, nlist=256, pq_m=96,
                  nbits=8, train_size=50000)
SEARCH_VALUES = {"hnsw": (32, 128), "ivfpq": (1, 8, 64, 256)}


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def file_state(path):
    st = path.stat()
    return {"bytes": st.st_size, "mtime_ns": st.st_mtime_ns}


def memory():
    status = Path("/proc/self/status").read_text().splitlines()
    current = next(int(line.split()[1]) * 1024 for line in status if line.startswith("VmRSS:"))
    return {"rss_bytes": current,
            "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


def phase(out, name, **values):
    record = {"phase": name, "memory": memory(), **values}
    with (out / "phases.jsonl").open("a") as stream:
        stream.write(json.dumps(record, allow_nan=False) + "\n")
    print("PHASE", json.dumps(record), flush=True)


def load_ann_module(out):
    spec = importlib.util.spec_from_file_location("scale_ann", out / "ann_snapshot.py")
    ann = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ann)
    return ann


def preflight(root, out):
    started = time.perf_counter()
    staged = root / "results/task5/assets-7158886"
    pilot = root / "results/task5/embed-pilot-7159137"
    complete = json.loads((staged / "completion.json").read_text())
    if complete.get("all_assets_verified") is not True:
        raise RuntimeError("Asset staging not verified")
    summary = json.loads((pilot / "summary.json").read_text())
    if summary.get("status") != "passed" or summary["runtime"]["sample_count"] != QUERY_N:
        raise RuntimeError("Expected completed 64-image embedding pilot")
    if len(summary["conditions"]) != 6 or not all(c["consistent"] for c in summary["conditions"]):
        raise RuntimeError("Incomplete embedding consistency evidence")
    query_path = pilot / "E_g3_im2gps3k_pilot.npy"
    if digest(query_path) != summary["embedding_sha256"]:
        raise RuntimeError("Pilot embeddings changed")
    queries = np.load(query_path, allow_pickle=False)
    if (queries.shape != (QUERY_N, DIM) or queries.dtype != np.float32
            or not np.isfinite(queries).all()
            or not np.allclose(np.linalg.norm(queries.reshape(QUERY_N, 3, 768), axis=2), 1, atol=1e-4, rtol=1e-4)):
        raise ValueError("Invalid G3 query embeddings")
    expected = dict(line.split(maxsplit=1)[::-1]
                    for line in (out / "expected-checksums.sha256").read_text().splitlines())
    manifest = root / "data/g3/im2gps3k_places365.csv"
    if digest(manifest) != expected["g3/im2gps3k_places365.csv"]:
        raise RuntimeError("Query manifest changed")
    selection = json.loads((pilot / "selection.json").read_text())
    with manifest.open(newline="") as stream:
        names = [row["IMG_ID"] for row in csv.DictReader(stream)]
    if (len(names) != 2997 or len(set(names)) != 2997
            or selection["manifest_sha256"] != expected["g3/im2gps3k_places365.csv"]
            or [r["filename"] for r in selection["images"]] != names[:QUERY_N]
            or [r["manifest_row"] for r in selection["images"]] != list(range(QUERY_N))):
        raise RuntimeError("Pilot query identity/order differs from manifest prefix")
    index_path = root / "data/g3/g3.index"
    index_state = file_state(index_path)
    hash_start = time.perf_counter()
    index_hash = digest(index_path)  # One streaming verification, outside search/load timers.
    hash_s = time.perf_counter() - hash_start
    if index_hash != expected["g3/g3.index"] or file_state(index_path) != index_state:
        raise RuntimeError("Full source index identity changed")
    with (out / "queries.npy").open("xb") as stream:
        np.save(stream, queries, allow_pickle=False)
    write_json(out / "selection.json", selection)
    runtime = {"python": sys.version.split()[0], "faiss": faiss.__version__, "numpy": np.__version__,
               "platform": platform.platform(), "node": platform.node(),
               "faiss_compile_options": faiss.get_compile_options(),
               "omp_threads": faiss.omp_get_max_threads(), "blas_threads_requested": 1,
               "distance_compute_blas_threshold": getattr(faiss.cvar, "distance_compute_blas_threshold", None),
               "source_commit": "e491aaf5a466e613f0843c33d5b276bd1029dbb8",
               "source_index": str(index_path), "source_index_sha256": index_hash,
               "source_index_state": index_state, "source_hash_s": hash_s,
               "embedding_job": "7159137", "query_sha256": digest(out / "queries.npy"),
               "query_count": QUERY_N, "cpu_affinity": sorted(os.sched_getaffinity(0)),
               "corpus": "first 200000 source rows; not representative",
               "build_settings": BUILD_ARGS, "search_values": SEARCH_VALUES,
               "batch_sizes": BATCH_SIZES, "repeats": REPEATS, "k": K,
               "files": {str(p): digest(p) for p in (pilot / "summary.json", pilot / "selection.json",
                         staged / "completion.json", out / "submitted.sbatch", out / "ann_snapshot.py")}}
    write_json(out / "inputs.json", runtime)
    phase(out, "preflight", wall_s=time.perf_counter() - started, source_hash_s=hash_s)


def validate_results(scores, rows, query_n, index_n, exact=False):
    if scores.shape != (query_n, K) or rows.shape != (query_n, K):
        raise ValueError("Unexpected search output shape")
    if np.any(rows < -1) or np.any(rows >= index_n) or not np.isfinite(scores[rows >= 0]).all():
        raise ValueError("Invalid search scores or row IDs")
    if exact and np.any(rows < 0):
        raise ValueError("Exact reference must return k neighbors")


def measure(index, queries, out, label, batch_size, ann_module, expected=None):
    for _ in range(2):
        index.search(queries[:batch_size], K)
    elapsed, repeat_times, recalls, missing = [], [], [], []
    first_scores = first_rows = None
    repeat_same_rows = []
    for repeat in range(REPEATS):
        score_parts, row_parts, seconds = [], [], []
        for offset in range(0, len(queries), batch_size):
            batch = queries[offset:offset + batch_size]
            start = time.perf_counter()
            scores, rows = index.search(batch, K)
            took = time.perf_counter() - start
            validate_results(scores, rows, len(batch), index.ntotal, exact=expected is None)
            score_parts.append(scores)
            row_parts.append(rows)
            seconds.append(took)
            with (out / "batches.jsonl").open("a") as stream:
                stream.write(json.dumps({"label": label, "batch_size": batch_size, "repeat": repeat,
                    "query_offset": offset, "query_count": len(batch), "batch_wall_s": took}) + "\n")
        scores, rows = np.concatenate(score_parts), np.concatenate(row_parts)
        with (out / (label + "-b" + str(batch_size) + "-r" + str(repeat) + ".npz")).open("xb") as stream:
            np.savez(stream, scores=scores, rows=rows)
        if first_rows is None:
            first_scores, first_rows = scores, rows
        repeat_same_rows.append(bool(np.array_equal(rows, first_rows)))
        if expected is not None:
            recalls.append(ann_module.recall_at_k(rows, expected))
        missing.append(int(np.sum(rows < 0)))
        elapsed.extend(seconds)
        repeat_times.append(sum(seconds))
    report = {"label": label, "batch_size": batch_size, "queries_per_repeat": len(queries),
              "repeats": REPEATS, "timed_batch_count": len(elapsed),
              "batch_wall_p50_s": float(np.median(elapsed)),
              "batch_wall_p95_s": float(np.percentile(elapsed, 95)),
              "repeat_sum_batch_wall_s": repeat_times,
              "amortized_wall_s_per_query": float(sum(elapsed) / (len(queries) * REPEATS)),
              "recall_at_20_per_repeat": recalls, "missing_slots_per_repeat": missing,
              "same_rows_as_first_repeat": repeat_same_rows, "memory": memory()}
    with (out / "conditions.jsonl").open("a") as stream:
        stream.write(json.dumps(report, allow_nan=False) + "\n")
    print("CONDITION", json.dumps(report), flush=True)
    return first_scores, first_rows, report


def set_search(index, kind, value):
    if kind == "hnsw":
        index.hnsw.efSearch = value
    else:
        index.nprobe = value


def load_queries(parent):
    inputs = json.loads((parent / "inputs.json").read_text())
    if digest(parent / "queries.npy") != inputs["query_sha256"]:
        raise RuntimeError("Query copy changed")
    queries = np.ascontiguousarray(np.load(parent / "queries.npy", allow_pickle=False), dtype=np.float32)
    if queries.shape != (QUERY_N, DIM) or not np.isfinite(queries).all():
        raise ValueError("Invalid query matrix")
    return inputs, queries


def check_ann(index, kind):
    if index.ntotal != PREFIX_N or index.d != DIM or index.metric_type != faiss.METRIC_INNER_PRODUCT:
        raise ValueError("ANN dimensions/count/metric mismatch")
    if kind == "hnsw":
        if (not isinstance(index, faiss.IndexHNSWFlat)
                or index.hnsw.nb_neighbors(0) != 2 * BUILD_ARGS["hnsw_m"]
                or index.hnsw.efConstruction != BUILD_ARGS["ef_construction"]):
            raise ValueError("HNSW type/settings mismatch")
    elif (not isinstance(index, faiss.IndexIVFPQ) or not index.is_trained
          or index.nlist != BUILD_ARGS["nlist"] or index.pq.M != BUILD_ARGS["pq_m"]
          or index.pq.nbits != BUILD_ARGS["nbits"]):
        raise ValueError("IVF-PQ type/settings mismatch")


def build_kind(root, parent, kind):
    kind_out = parent / kind
    kind_out.mkdir()  # Exclusive; retain any earlier partial output.
    out = kind_out / "build"
    out.mkdir()
    inputs, queries = load_queries(parent)
    index_path = Path(inputs["source_index"])
    if file_state(index_path) != inputs["source_index_state"]:
        raise RuntimeError("Source changed since preflight")
    ann_module = load_ann_module(parent)
    phase(out, "before_source_load")
    start = time.perf_counter()
    source = faiss.read_index(str(index_path))
    source_load_s = time.perf_counter() - start
    if (not isinstance(source, faiss.IndexFlatIP) or source.d != DIM or source.ntotal != SOURCE_N
            or source.metric_type != faiss.METRIC_INNER_PRODUCT):
        raise ValueError("Expected full exact inner-product source")
    phase(out, "source_loaded", load_s=source_load_s, vectors=source.ntotal,
          dimensions=source.d, index_type=type(source).__name__)
    exact, exact_build = ann_module.build(source, "exact", limit=PREFIX_N, chunk_size=1000)
    phase(out, "exact_prefix_built", **exact_build)
    for first in range(0, PREFIX_N, 1000):
        n = min(1000, PREFIX_N - first)
        a, b = exact.reconstruct_n(first, n), source.reconstruct_n(first, n)
        if not np.array_equal(a, b) or not np.isfinite(a).all():
            raise ValueError("Exact prefix differs from source rows")
    del a, b
    exact_reports, exact_hashes = [], {}
    for size in BATCH_SIZES:
        _, _, report = measure(exact, queries, out, "exact", size, ann_module)
        exact_reports.append(report)
        name = "exact-b" + str(size) + "-r0.npz"
        exact_hashes[name] = digest(out / name)
    # The exact-prefix copy is no longer needed during ANN construction.
    del exact
    phase(out, "ann_build_started", kind=kind, settings=BUILD_ARGS)
    ann, build = ann_module.build(source, kind, **BUILD_ARGS)
    check_ann(ann, kind)
    phase(out, "ann_built", **build)
    saved = kind_out / "index.faiss"
    with saved.open("xb"):
        pass
    start = time.perf_counter()
    faiss.write_index(ann, str(saved))
    write_s = time.perf_counter() - start
    storage = {"serialized_bytes": saved.stat().st_size, "sha256": digest(saved), "write_s": write_s}
    write_json(kind_out / "index.json", storage)
    phase(out, "index_saved", **storage)
    # One untimed search checks the later fresh-process reload; it is not a timing sweep.
    set_search(ann, kind, SEARCH_VALUES[kind][-1])
    scores, rows = ann.search(queries, K)
    validate_results(scores, rows, QUERY_N, PREFIX_N)
    reference = kind_out / "roundtrip-reference.npz"
    with reference.open("xb") as stream:
        np.savez(stream, scores=scores, rows=rows)
    write_json(out / "summary.json", {"status": "passed", "kind": kind,
        "source_load_s": source_load_s, "exact_build": exact_build, "ann_build": build,
        "build_settings": BUILD_ARGS, "storage": storage,
        "exact_conditions": exact_reports, "exact_reference_sha256": exact_hashes,
        "roundtrip_reference_sha256": digest(reference), "memory_end": memory(),
        "memory_scope": "Build process: full source, exact-prefix history, ANN and training; not standalone serving",
        "limitations": ["200k prefix and 64 reused queries; not full-corpus or geolocation accuracy",
            "Exact prefix is released before ANN construction, but RSS high-water retains its history",
            "train_s is included in build_s; source load and serialization are separate",
            "Source hash warms filesystem cache; source load is not a cold-storage measurement",
            "Full-build runtime and memory cannot be inferred reliably from prefix timings"]})
    print("ANN BUILD COMPLETE:", kind, flush=True)


def serve_kind(root, parent, kind):
    kind_out = parent / kind
    out = kind_out / "serve"
    out.mkdir()  # A fresh process loads only ANN plus small query/reference evidence.
    inputs, queries = load_queries(parent)
    build_out = kind_out / "build"
    build = json.loads((build_out / "summary.json").read_text())
    if build.get("status") != "passed" or build["kind"] != kind or build["build_settings"] != BUILD_ARGS:
        raise RuntimeError("Unexpected build receipt")
    storage = json.loads((kind_out / "index.json").read_text())
    saved = kind_out / "index.faiss"
    if (storage != build["storage"] or saved.stat().st_size != storage["serialized_bytes"]
            or digest(saved) != storage["sha256"]):
        raise RuntimeError("Saved ANN index identity changed")
    reference_path = kind_out / "roundtrip-reference.npz"
    if digest(reference_path) != build["roundtrip_reference_sha256"]:
        raise RuntimeError("Reload reference changed")
    expected = {}
    for size in BATCH_SIZES:
        name = "exact-b" + str(size) + "-r0.npz"
        path = build_out / name
        if digest(path) != build["exact_reference_sha256"][name]:
            raise RuntimeError("Exact reference changed")
        with np.load(path, allow_pickle=False) as values:
            validate_results(values["scores"], values["rows"], QUERY_N, PREFIX_N, exact=True)
            expected[size] = values["rows"].copy()
    ann_module = load_ann_module(parent)
    phase(out, "before_ann_load", cpu_affinity=sorted(os.sched_getaffinity(0)),
          memory_scope="Fresh process: ANN plus small query/reference arrays; no full source loaded")
    start = time.perf_counter()
    ann = faiss.read_index(str(saved))
    load_s = time.perf_counter() - start
    check_ann(ann, kind)
    phase(out, "ann_loaded", load_s=load_s, vectors=ann.ntotal, dimensions=ann.d)
    set_search(ann, kind, SEARCH_VALUES[kind][-1])
    scores, rows = ann.search(queries, K)
    validate_results(scores, rows, QUERY_N, PREFIX_N)
    with np.load(reference_path, allow_pickle=False) as reference:
        if (not np.array_equal(rows, reference["rows"])
                or not np.allclose(scores, reference["scores"], atol=1e-6, rtol=1e-5)):
            raise RuntimeError("Saved index roundtrip differs; retained evidence requires review")
    phase(out, "roundtrip_passed")
    reports = []
    for value in SEARCH_VALUES[kind]:
        set_search(ann, kind, value)
        for size in BATCH_SIZES:
            _, _, report = measure(ann, queries, out, kind + "-" + str(value), size,
                                   ann_module, expected=expected[size])
            reports.append(report)
    write_json(out / "summary.json", {"status": "passed", "kind": kind,
        "ann_load_s": load_s, "ann_conditions": reports, "memory_end": memory(),
        "index_sha256": storage["sha256"], "query_sha256": inputs["query_sha256"],
        "memory_scope": "Fresh serving process: ANN, Python/libraries and small query/reference/results arrays; no full source",
        "limitations": ["200k prefix and 64 unique queries, repeated three times; not full-index results",
            "Batch64 has only three timed batches; tail percentiles are descriptive, not a final statistical study",
            "Warm sequential batch calls; amortized per-query time is not concurrent request latency",
            "Index hash warms filesystem cache before loading; load is not cold-storage timing",
            "Exact references were measured separately in the source-inclusive build process",
            "PQ remains lossy even with nprobe=nlist; no minimum recall pass threshold",
            "No filtering/router/VLM evaluation, new accuracy claim, cost savings or h* calculation"]})
    print("ANN SERVE COMPLETE:", kind, flush=True)


def main():
    root, out = map(Path, sys.argv[1:3])
    mode = sys.argv[3]
    if Path(sys.prefix).resolve() != (root / "env").resolve() or sys.version_info[:2] != (3, 9):
        raise RuntimeError("Use the separate G3 Python 3.9 environment")
    if faiss.__version__ != "1.13.0" or np.__version__ != "1.26.4":
        raise RuntimeError("Expected the verified FAISS1.13.0 / NumPy1.26.4 environment")
    faiss.omp_set_num_threads(4)
    if mode == "preflight":
        preflight(root, out)
    elif mode.startswith("build-") and mode[6:] in SEARCH_VALUES:
        build_kind(root, out, mode[6:])
    elif mode.startswith("serve-") and mode[6:] in SEARCH_VALUES:
        serve_kind(root, out, mode[6:])
    else:
        raise ValueError("Unknown scaling mode")


if __name__ == "__main__":
    main()
PY

"$GEO_T5_ROOT/env/bin/python" -I -B "$GEO_T5_OUT/ann_scale.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" preflight
# Separate processes release the source before serving and reset each RSS high-water.
for kind in hnsw ivfpq; do
    "$GEO_T5_ROOT/env/bin/python" -I -B "$GEO_T5_OUT/ann_scale.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" "build-$kind"
    "$GEO_T5_ROOT/env/bin/python" -I -B "$GEO_T5_OUT/ann_scale.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" "serve-$kind"
done
date -Is > "$GEO_T5_OUT/completed.txt"
echo "TASK5 ANN SCALE COMPLETE"
