#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-ann
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=task5-ann-pilot-%j.out

# Supply the private account and notification address through sbatch options.
# See README.md; recipient/account values are not stored in this script.

# CPU only. A small prefix still requires loading the full 38 GB source index.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch --account=ACCOUNT task5_ann_pilot.sbatch"
    exit 1
fi
set -euo pipefail
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/ann-pilot-${SLURM_JOB_ID}"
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
trap 'status=$?; echo "ANN PILOT STOPPED: exit=$status line=$LINENO; partial evidence retained"; exit "$status"' ERR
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
cat > "$GEO_T5_OUT/ann_pilot.py" <<'PY'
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
PREFIX_N = 10000
QUERY_N = 64
K = 20
BATCH_SIZES = (1, 8)
REPEATS = 3
SEED = 20261118
BUILD_ARGS = dict(limit=PREFIX_N, chunk_size=1000, seed=SEED,
                  hnsw_m=32, ef_construction=100, nlist=32, pq_m=96,
                  nbits=8, train_size=10000)
SEARCH_VALUES = {"hnsw": (32, 128), "ivfpq": (1, 8, 32)}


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
    spec = importlib.util.spec_from_file_location("pilot_ann", out / "ann_snapshot.py")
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
               "query_count": QUERY_N, "corpus": "first 10000 source rows; not representative",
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


def run_kind(root, parent, kind):
    out = parent / kind
    out.mkdir()  # Exclusive; partial outputs from an earlier attempt are retained.
    inputs = json.loads((parent / "inputs.json").read_text())
    index_path = Path(inputs["source_index"])
    if file_state(index_path) != inputs["source_index_state"]:
        raise RuntimeError("Source changed since preflight")
    if digest(parent / "queries.npy") != inputs["query_sha256"]:
        raise RuntimeError("Query copy changed")
    queries = np.ascontiguousarray(np.load(parent / "queries.npy", allow_pickle=False), dtype=np.float32)
    if queries.shape != (QUERY_N, DIM) or not np.isfinite(queries).all():
        raise ValueError("Invalid query matrix")
    ann_module = load_ann_module(parent)
    phase(out, "before_source_load")
    start = time.perf_counter()
    source = faiss.read_index(str(index_path))
    source_load_s = time.perf_counter() - start
    if (not isinstance(source, faiss.IndexFlatIP) or source.d != DIM or source.ntotal != SOURCE_N
            or source.metric_type != faiss.METRIC_INNER_PRODUCT):
        raise ValueError("Expected full 4122119 x 2304 IndexFlatIP source")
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
    expected, exact_reports = {}, []
    for size in BATCH_SIZES:
        _, rows, report = measure(exact, queries, out, "exact", size, ann_module)
        expected[size] = rows
        exact_reports.append(report)
    phase(out, "ann_build_started", kind=kind, settings=BUILD_ARGS)
    ann, build = ann_module.build(source, kind, **BUILD_ARGS)
    if ann.ntotal != PREFIX_N or ann.d != DIM or ann.metric_type != faiss.METRIC_INNER_PRODUCT:
        raise ValueError("Built ANN index dimensions/count/metric mismatch")
    phase(out, "ann_built", **build)
    saved = out / "index.faiss"
    with saved.open("xb"):
        pass
    start = time.perf_counter()
    faiss.write_index(ann, str(saved))
    write_s = time.perf_counter() - start
    storage = {"serialized_bytes": saved.stat().st_size, "sha256": digest(saved), "write_s": write_s}
    write_json(out / "index.json", storage)
    phase(out, "index_saved", **storage)
    reports = []
    for value in SEARCH_VALUES[kind]:
        set_search(ann, kind, value)
        for size in BATCH_SIZES:
            scores, rows, report = measure(ann, queries, out, kind + "-" + str(value), size,
                                           ann_module, expected=expected[size])
            reports.append(report)
    # Last condition is batch8; verify serialization without contaminating timed searches.
    last_size = BATCH_SIZES[-1]
    reference_rows, reference_scores = rows[:last_size].copy(), scores[:last_size].copy()
    del ann
    start = time.perf_counter()
    loaded = faiss.read_index(str(saved))
    reload_s = time.perf_counter() - start
    set_search(loaded, kind, SEARCH_VALUES[kind][-1])
    scores, rows = loaded.search(queries[:last_size], K)
    if not np.array_equal(rows, reference_rows) or not np.allclose(scores, reference_scores, atol=1e-6, rtol=1e-5):
        raise RuntimeError("Saved index roundtrip differs; inspect retained evidence")
    phase(out, "roundtrip_passed", reload_s=reload_s)
    write_json(out / "summary.json", {"status": "passed", "kind": kind, "source_load_s": source_load_s,
        "exact_build": exact_build, "ann_build": build, "storage": storage,
        "exact_conditions": exact_reports, "ann_conditions": reports, "memory_end": memory(),
        "limitations": ["10k prefix recall is not full-corpus recall or geolocation accuracy",
            "Exact references use matching batch shapes; ties near k can affect set recall",
            "No filtering/router/VLM evaluation or policy recalibration",
            "Sequential warm search calls; batch amortization is not concurrent request latency",
            "Source hash warms filesystem cache; source load is not a cold-storage benchmark",
            "Process RSS includes full source, exact prefix, ANN, training and reload; not isolated index memory",
            "train_s is included in build_s; source load and serialization are separate",
            "PQ remains lossy even with nprobe=nlist; no recall threshold is a pass criterion",
            "Full-build time/memory requirements cannot be inferred from this prefix"]})
    print("ANN KIND COMPLETE:", kind, flush=True)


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
    elif mode in SEARCH_VALUES:
        run_kind(root, out, mode)
    else:
        raise ValueError("Unknown pilot mode")


if __name__ == "__main__":
    main()
PY

"$GEO_T5_ROOT/env/bin/python" -I -B "$GEO_T5_OUT/ann_pilot.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" preflight
# Distinct sequential processes release the full source and reset process RSS history.
for kind in hnsw ivfpq; do
    "$GEO_T5_ROOT/env/bin/python" -I -B "$GEO_T5_OUT/ann_pilot.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" "$kind"
done
date -Is > "$GEO_T5_OUT/completed.txt"
echo "TASK5 ANN PILOT COMPLETE"
