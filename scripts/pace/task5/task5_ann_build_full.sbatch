#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-ann-build
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#SBATCH --output=task5-ann-build-full-%j.out
#SBATCH --mail-type=BEGIN,END,FAIL

# Supply private account/email through sbatch options. Positional kind: hnsw|ivfpq.
# HNSW additionally requires --mem=192G; IVF-PQ uses the default 64G.
# These are unverified resource budgets, not runtime/memory forecasts.
# No GPU, query embeddings, downloads, installations or checkout update required.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with sbatch, private account/email options and kind hnsw or ivfpq."
    exit 1
fi
set -euo pipefail
umask 077
GEO_T5_KIND="${1:-}"
if [[ $# != 1 || ( "$GEO_T5_KIND" != hnsw && "$GEO_T5_KIND" != ivfpq ) ]]; then
    echo "Expected one kind: hnsw or ivfpq."
    exit 1
fi
GEO_T5_MIN_MIB=65536
if [[ "$GEO_T5_KIND" == hnsw ]]; then GEO_T5_MIN_MIB=196608; fi
if [[ ! "${SLURM_MEM_PER_NODE:-}" =~ ^[0-9]+$ || ! "${SLURM_CPUS_PER_TASK:-}" =~ ^[0-9]+$ ]]; then
    echo "Expected explicit node memory and CPU allocation."
    exit 1
fi
if (( SLURM_MEM_PER_NODE < GEO_T5_MIN_MIB || SLURM_CPUS_PER_TASK != 16 )); then
    echo "Use 16 CPUs and at least 192G for hnsw or 64G for ivfpq. Preserve earlier outputs."
    exit 1
fi
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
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
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/ann-build-full-${GEO_T5_KIND}-${SLURM_JOB_ID}"
GEO_T5_PYTHON="$GEO_T5_ROOT/env/bin/python"
test -x "$GEO_T5_PYTHON"
test -f "$GEO_T5_ROOT/data/g3/g3.index"
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
trap 'status=$?; echo "FULL ANN BUILD STOPPED: preserve partial outputs; inspect private error before retrying"; exit "$status"' ERR
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:geocache/index/ann.py" > "$GEO_T5_OUT/ann_snapshot.py"
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:scripts/pace/checksums.sha256" > "$GEO_T5_OUT/expected-checksums.sha256"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME PYTHONPATH
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=16 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cat > "$GEO_T5_OUT/ann_build_full.py" <<'ANN_BUILD_PY'
"""Build one reusable full-corpus ANN index, then validate in a fresh process.

Construction follows the pinned geocache.index.ann builder with explicit phase
timers. Queries for the serialization check are corpus vectors, not evaluation
queries: this stage establishes no retrieval/geolocation accuracy or throughput.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import faiss
import numpy as np

SOURCE_COMMIT = "e491aaf5a466e613f0843c33d5b276bd1029dbb8"
ANN_SOURCE_SHA256 = "10beb6c944a15ae0841faab88827097ea69a163597601b6ce2ff2e016df52c07"
SOURCE_SHA256 = "e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861"
SOURCE_BYTES = 37989448749
SOURCE_ROWS = 4122119
DIMENSION = 2304
SEED = 20261118
THREADS = 16


def default_config(kind):
    if kind not in ("hnsw", "ivfpq"):
        raise ValueError("Expected hnsw or ivfpq")
    return {"kind": kind, "source_rows": SOURCE_ROWS, "dimension": DIMENSION,
            "chunk_size": 10000, "seed": SEED, "hnsw_m": 32,
            "ef_construction": 100, "nlist": 4096, "pq_m": 96,
            "nbits": 8, "train_size": 262144, "roundtrip_queries": 16,
            "roundtrip_k": 20, "roundtrip_search_value": 128 if kind == "hnsw" else 32}


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def append_json(path, value):
    with Path(path).open("a") as stream:
        stream.write(json.dumps(value, allow_nan=False) + "\n")


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def file_state(path):
    value = Path(path).stat()
    # Used only for a local change check; operational identifiers are not saved.
    return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns


def memory():
    # /proc RSS and getrusage high-water are separate, non-atomic kernel counters.
    lines = Path("/proc/self/status").read_text().splitlines()
    return {"rss_bytes": next(int(line.split()[1]) * 1024 for line in lines if line.startswith("VmRSS:")),
            "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


def timed(folder, phase, operation, **details):
    before = memory()
    cpu, wall = time.process_time(), time.perf_counter()
    try:
        result = operation()
    except Exception as error:
        record = {"phase": phase, "status": "failed", "error_class": type(error).__name__,
                  "wall_s": time.perf_counter() - wall, "process_cpu_s": time.process_time() - cpu,
                  "memory_before": before, "memory_after": memory(), **details}
        append_json(folder / "phases.jsonl", record)
        raise
    record = {"phase": phase, "status": "passed", "wall_s": time.perf_counter() - wall,
              "process_cpu_s": time.process_time() - cpu, "memory_before": before,
              "memory_after": memory(), **details}
    append_json(folder / "phases.jsonl", record)
    return result, record


def validate_config(config):
    for key in ("source_rows", "dimension", "chunk_size", "roundtrip_queries", "roundtrip_k"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError("Invalid positive integer setting: " + key)
    if config["roundtrip_queries"] > config["source_rows"] or config["roundtrip_k"] > config["source_rows"]:
        raise ValueError("Roundtrip sample exceeds the corpus")
    if config["kind"] == "hnsw":
        if config["hnsw_m"] < 2 or config["ef_construction"] < 1:
            raise ValueError("Invalid HNSW settings")
    elif config["kind"] == "ivfpq":
        if (not 1 <= config["nbits"] <= 8 or config["pq_m"] < 1
                or config["dimension"] % config["pq_m"] or not 1 <= config["nlist"] <= config["source_rows"]
                or not max(config["nlist"], 2 ** config["nbits"]) <= config["train_size"] <= config["source_rows"]
                or not 1 <= config["roundtrip_search_value"] <= config["nlist"]):
            raise ValueError("Invalid IVF-PQ settings")
    else:
        raise ValueError("Unknown index kind")


def check_index(index, config):
    if (index.ntotal != config["source_rows"] or index.d != config["dimension"]
            or index.metric_type != faiss.METRIC_INNER_PRODUCT or not index.is_trained):
        raise ValueError("ANN count/dimension/metric/training mismatch")
    if config["kind"] == "hnsw":
        if (not isinstance(index, faiss.IndexHNSWFlat)
                or index.hnsw.nb_neighbors(0) != 2 * config["hnsw_m"]
                or index.hnsw.efConstruction != config["ef_construction"]):
            raise ValueError("HNSW type/settings mismatch")
    elif (not isinstance(index, faiss.IndexIVFPQ) or index.nlist != config["nlist"]
          or index.pq.M != config["pq_m"] or index.pq.nbits != config["nbits"]):
        raise ValueError("IVF-PQ type/settings mismatch")


def set_roundtrip_search(index, config):
    if config["kind"] == "hnsw":
        index.hnsw.efSearch = config["roundtrip_search_value"]
    else:
        index.nprobe = config["roundtrip_search_value"]


def validate_results(scores, rows, config):
    shape = (config["roundtrip_queries"], config["roundtrip_k"])
    if (scores.shape != shape or rows.shape != shape or not np.isfinite(scores).all()
            or np.any(rows < 0) or np.any(rows >= config["source_rows"])
            or any(len(set(row)) != len(row) for row in rows)):
        raise ValueError("Invalid serialization-reference results")


def guard_prior_builds(root, out, kind):
    for previous in (root / "results/task5").glob("ann-build-full-" + kind + "-*"):
        if previous.resolve() == out.resolve():
            continue
        if any((previous / name).exists() for name in ("build-start.json", "index.faiss", "index.json")):
            raise RuntimeError("Prior full/partial ANN build exists; inspect for reuse before rebuilding")


def validate_source_file(path, config, expected_hash=None, expected_bytes=None):
    before = file_state(path)
    if expected_bytes is not None and before[2] != expected_bytes:
        raise RuntimeError("Source index byte count changed")
    actual = digest(path)
    if (expected_hash is not None and actual != expected_hash) or file_state(path) != before:
        raise RuntimeError("Source index identity changed during verification")
    return before, actual


def build_index(source_path, out, config, expected_hash=None, expected_bytes=None):
    """Full source only. Small configurations are supplied directly by local tests."""
    source_path, out = Path(source_path), Path(out)
    validate_config(config)
    if any((out / name).exists() or (out / name).is_symlink() for name in
           ("build", "build-start.json", "index.faiss", "index.json", "roundtrip-queries.npy", "roundtrip-reference.npz")):
        raise FileExistsError("Existing full/partial ANN build output")
    folder = out / "build"
    folder.mkdir()
    started = time.perf_counter()
    write_json(out / "build-start.json", {"status": "in_progress", "config": config,
        "note": "Preserve any partial output; do not rebuild automatically"})
    (source_state, source_hash), source_hash_phase = timed(folder, "source_hash",
        lambda: validate_source_file(source_path, config, expected_hash, expected_bytes))
    source, load_phase = timed(folder, "source_load", lambda: faiss.read_index(str(source_path)))
    if (not isinstance(source, faiss.IndexFlatIP) or source.ntotal != config["source_rows"]
            or source.d != config["dimension"] or source.metric_type != faiss.METRIC_INNER_PRODUCT):
        raise ValueError("Expected complete exact inner-product source")
    source_memory = memory()
    build_start = time.perf_counter()

    def create_index():
        if config["kind"] == "hnsw":
            result = faiss.IndexHNSWFlat(source.d, config["hnsw_m"], faiss.METRIC_INNER_PRODUCT)
            result.hnsw.efConstruction = config["ef_construction"]
            result.hnsw.rng = faiss.RandomGenerator(config["seed"])
        else:
            result = faiss.IndexIVFPQ(faiss.IndexFlatIP(source.d), source.d, config["nlist"],
                                    config["pq_m"], config["nbits"], faiss.METRIC_INNER_PRODUCT)
            result.cp.seed = config["seed"]
            result.pq.cp.seed = config["seed"]
        return result

    index, create_phase = timed(folder, "ann_create", create_index)
    sample_phase = train_phase = None
    training_receipt = {"trained": False, "source": "corpus vectors only; no evaluation queries"}
    if config["kind"] == "ivfpq":
        def sample_training():
            ids = np.sort(np.random.default_rng(config["seed"]).choice(
                source.ntotal, config["train_size"], replace=False)).astype(np.int64)
            return ids, source.reconstruct_batch(ids)
        (ids, training), sample_phase = timed(folder, "training_sample", sample_training)
        if training.shape != (len(ids), source.d) or training.dtype != np.float32 or not np.isfinite(training).all():
            raise ValueError("Invalid source training sample")
        ids_path = out / "training-source-rows.npy"
        with ids_path.open("xb") as stream:
            np.save(stream, ids, allow_pickle=False)
        training_receipt.update({"trained": True, "rows": len(ids), "seed": config["seed"],
            "row_order": "sorted unique source row IDs", "row_ids_file": ids_path.name,
            "row_ids_sha256": digest(ids_path), "training_array_bytes": training.nbytes,
            "row_count_scope": "Rows passed to index.train; FAISS can internally subsample individual clustering steps",
            "clustering": {name: {key: getattr(parameters, key) for key in
                ("niter", "nredo", "min_points_per_centroid", "max_points_per_centroid", "seed", "spherical")}
                for name, parameters in (("coarse", index.cp), ("pq", index.pq.cp))}})
        _, train_phase = timed(folder, "train", lambda: index.train(training))
        del training, ids
    chunks = []
    for first in range(0, source.ntotal, config["chunk_size"]):
        count = min(config["chunk_size"], source.ntotal - first)
        vectors, reconstructed = timed(folder, "reconstruct_chunk", lambda: source.reconstruct_n(first, count),
                                       offset=first, count=count)
        validation_start, validation_cpu = time.perf_counter(), time.process_time()
        if vectors.shape != (count, source.d) or vectors.dtype != np.float32 or not np.isfinite(vectors).all():
            raise ValueError("Invalid reconstructed source chunk")
        validation_s, validation_cpu_s = time.perf_counter() - validation_start, time.process_time() - validation_cpu
        _, added = timed(folder, "add_chunk", lambda: index.add(vectors), offset=first, count=count)
        if index.ntotal != first + count:
            raise RuntimeError("ANN row order/count changed during addition")
        del vectors
        record = {"offset": first, "count": count, "reconstruct_wall_s": reconstructed["wall_s"],
                  "reconstruct_process_cpu_s": reconstructed["process_cpu_s"],
                  "validation_wall_s": validation_s, "validation_process_cpu_s": validation_cpu_s,
                  "add_wall_s": added["wall_s"], "add_process_cpu_s": added["process_cpu_s"],
                  "memory_after_chunk_release": memory()}
        append_json(folder / "chunks.jsonl", record)
        chunks.append(record)
        if len(chunks) % 25 == 0 or first + count == source.ntotal:
            print("ANN BUILD ROWS", first + count, "OF", source.ntotal, flush=True)
    build_wall = time.perf_counter() - build_start
    check_index(index, config)
    set_roundtrip_search(index, config)

    # This sample checks serialization only. It is not exact ground truth or recall.
    reference_rows = np.linspace(0, source.ntotal - 1, config["roundtrip_queries"], dtype=np.int64)
    queries = source.reconstruct_batch(reference_rows)
    scores, rows = index.search(queries, config["roundtrip_k"])
    validate_results(scores, rows, config)
    with (out / "roundtrip-queries.npy").open("xb") as stream:
        np.save(stream, queries, allow_pickle=False)
    with (out / "roundtrip-reference.npz").open("xb") as stream:
        np.savez(stream, scores=scores, rows=rows, source_rows=reference_rows)
    saved = out / "index.faiss"
    with saved.open("xb"):
        pass  # Reserve exclusively; a failed FAISS write remains a partial artifact.
    _, save_phase = timed(folder, "index_write", lambda: faiss.write_index(index, str(saved)))
    index_hash, hash_phase = timed(folder, "index_hash", lambda: digest(saved))
    if file_state(source_path) != source_state:
        raise RuntimeError("Source index changed after verification/build")
    storage = {"filename": saved.name, "serialized_bytes": saved.stat().st_size,
               "sha256": index_hash, "config": config, "source_sha256": source_hash,
               "source_bytes": source_state[2], "helper_sha256": digest(__file__),
               "roundtrip_queries_sha256": digest(out / "roundtrip-queries.npy"),
               "roundtrip_reference_sha256": digest(out / "roundtrip-reference.npz"),
               "training": training_receipt}
    write_json(out / "index.json", storage)
    report = {"status": "passed", "config": config, "storage": storage,
              "source_hash": source_hash_phase, "source_load": load_phase,
              "source_loaded_memory": source_memory, "ann_create": create_phase,
              "training_sample": sample_phase, "train": train_phase,
              "chunk_count": len(chunks), "add_wall_s": sum(c["add_wall_s"] for c in chunks),
              "add_process_cpu_s": sum(c["add_process_cpu_s"] for c in chunks),
              "reconstruct_wall_s": sum(c["reconstruct_wall_s"] for c in chunks),
              "build_wall_s_including_sample_reconstruction_validation_and_record_writes": build_wall,
              "index_write": save_phase, "index_hash": hash_phase,
              "total_build_process_wall_s_after_imports": time.perf_counter() - started,
              "memory_end": memory(),
              "memory_scope": "Full exact source plus ANN, training/chunk temporaries and libraries; lifetime high-water, not serving memory",
              "limits": ["Full source is read once into FAISS; no second exact index or full source NumPy copy",
                  "HNSWFlat necessarily stores another vector representation, with possible transient capacity growth",
                  "Train/add CPU and wall timers exclude reconstruction and record writes; overall build includes them",
                  "Hash scan warms filesystem cache; load is not a cold-storage measurement",
                  "Parallel HNSW construction may not be bitwise deterministic despite the fixed RNG seed",
                  "Serialization queries are source corpus vectors, not evaluation accuracy/recall evidence",
                  "Build allocation caps are unverified budgets; allocated time is not active CPU time"]}
    write_json(folder / "summary.json", report)
    print("TASK5 ANN FULL BUILD SAVED", config["kind"], flush=True)
    return report


def reload_index(out, config):
    """Called in a fresh process that never opens the full exact source index."""
    out = Path(out)
    validate_config(config)
    folder = out / "reload"
    folder.mkdir()
    build = json.loads((out / "build/summary.json").read_text())
    storage = json.loads((out / "index.json").read_text())
    if (build.get("status") != "passed" or build["config"] != config or storage != build["storage"]
            or storage["config"] != config or storage["helper_sha256"] != digest(__file__)):
        raise RuntimeError("Build receipt or helper changed before fresh reload")
    saved = out / storage["filename"]
    if storage["filename"] != "index.faiss" or saved.stat().st_size != storage["serialized_bytes"]:
        raise RuntimeError("Saved ANN file identity changed")
    index_hash, hash_phase = timed(folder, "index_hash", lambda: digest(saved))
    if index_hash != storage["sha256"]:
        raise RuntimeError("Saved ANN checksum changed")
    before = memory()
    index, load_phase = timed(folder, "ann_load", lambda: faiss.read_index(str(saved)))
    check_index(index, config)
    loaded = memory()
    for name, key in (("roundtrip-queries.npy", "roundtrip_queries_sha256"),
                      ("roundtrip-reference.npz", "roundtrip_reference_sha256")):
        if digest(out / name) != storage[key]:
            raise RuntimeError("Serialization-reference identity changed")
    queries = np.load(out / "roundtrip-queries.npy", allow_pickle=False)
    if (queries.shape != (config["roundtrip_queries"], config["dimension"])
            or queries.dtype != np.float32 or not np.isfinite(queries).all()):
        raise ValueError("Invalid serialization-query array")
    set_roundtrip_search(index, config)
    (scores, rows), search_phase = timed(folder, "serialization_check_search",
        lambda: index.search(queries, config["roundtrip_k"]))
    validate_results(scores, rows, config)
    with np.load(out / "roundtrip-reference.npz", allow_pickle=False) as reference:
        same_rows = np.array_equal(rows, reference["rows"])
        same_scores = np.allclose(scores, reference["scores"], atol=1e-6, rtol=1e-5)
        max_abs = float(np.max(np.abs(scores - reference["scores"])))
    if not same_rows or not same_scores:
        raise RuntimeError("Saved index differs after fresh-process reload")
    report = {"status": "passed", "config": config, "index_sha256": index_hash,
              "index_hash": hash_phase, "ann_load": load_phase,
              "memory_before_load": before, "memory_after_load_before_queries": loaded,
              "memory_end": memory(), "source_index_loaded": False,
              "serialization_check": {"same_rows": bool(same_rows), "scores_consistent": bool(same_scores),
                  "max_absolute_score_difference": max_abs, "atol": 1e-6, "rtol": 1e-5,
                  "timing": search_phase},
              "memory_scope": "Fresh process: ANN plus libraries; load memory recorded before tiny serialization queries; no full source, metadata or build history",
              "limits": ["Hash scan warms filesystem cache before load",
                  "RSS includes libraries/allocator state and is not serialized storage size",
                  "One corpus-query serialization check is not a serving benchmark or recall/accuracy measurement",
                  "Subsequent serving sweeps must reuse this saved index in fresh processes"]}
    write_json(folder / "summary.json", report)
    return report


def runtime(root, out, config):
    if Path(sys.prefix).resolve() != (root / "env").resolve() or sys.version_info[:2] != (3, 9):
        raise RuntimeError("Use the verified G3 Python 3.9 environment")
    if faiss.__version__ != "1.13.0" or np.__version__ != "1.26.4":
        raise RuntimeError("Expected verified FAISS 1.13.0 / NumPy 1.26.4")
    if digest(out / "ann_snapshot.py") != ANN_SOURCE_SHA256:
        raise RuntimeError("Pinned ANN source snapshot differs")
    checksums = dict(line.split(maxsplit=1)[::-1] for line in (out / "expected-checksums.sha256").read_text().splitlines())
    if checksums["g3/g3.index"] != SOURCE_SHA256:
        raise RuntimeError("Pinned full source checksum differs")
    cpus, mem_mib = int(os.environ["SLURM_CPUS_PER_TASK"]), int(os.environ["SLURM_MEM_PER_NODE"])
    if cpus != THREADS or mem_mib < (192 if config["kind"] == "hnsw" else 64) * 1024:
        raise RuntimeError("Unexpected CPU/memory allocation; use the documented build budget")
    faiss.omp_set_num_threads(THREADS)
    cpu_model = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                      if line.startswith("model name")), "unknown")
    return {"python": sys.version.split()[0], "faiss": faiss.__version__, "numpy": np.__version__,
            "cpu_model": cpu_model, "available_cpu_count": len(os.sched_getaffinity(0)),
            "omp_threads": faiss.omp_get_max_threads(), "blas_threads_requested": 1,
            "faiss_compile_options": faiss.get_compile_options(),
            "distance_compute_blas_threshold": getattr(faiss.cvar, "distance_compute_blas_threshold", None),
            "source_commit": SOURCE_COMMIT, "source_sha256": SOURCE_SHA256,
            "source_bytes": SOURCE_BYTES, "config": config,
            "requested_allocation": {"cpus": cpus, "host_memory_mib": mem_mib, "wall_cap_s": 28800,
                "note": "Unverified budget, not a runtime/memory forecast; actual accounting collected separately"},
            "source_files_sha256": {name: digest(out / name) for name in
                ("submitted.sbatch", "ann_build_full.py", "ann_snapshot.py", "expected-checksums.sha256")}}


def main():
    if len(sys.argv) != 5:
        raise SystemExit("usage: task5_ann_build_full.py ROOT OUT build|reload hnsw|ivfpq")
    root, out = map(Path, sys.argv[1:3])
    mode, kind = sys.argv[3:]
    config = default_config(kind)
    recorded_runtime = runtime(root, out, config)
    if mode == "build":
        guard_prior_builds(root, out, kind)
        write_json(out / "inputs.json", recorded_runtime)
        build_index(root / "data/g3/g3.index", out, config, SOURCE_SHA256, SOURCE_BYTES)
    elif mode == "reload":
        inputs = json.loads((out / "inputs.json").read_text())
        if inputs != recorded_runtime:
            raise RuntimeError("Runtime/source/allocation settings changed before fresh reload")
        report = reload_index(out, config)
        write_json(out / "completed.json", {"status": "passed", "kind": kind,
            "index_sha256": report["index_sha256"], "scope": "Full build and fresh-process serialization/load validation only; serving/recall study pending"})
        with (out / "completed.txt").open("x") as stream:
            stream.write("TASK5 FULL ANN BUILD COMPLETE\n")
        print("TASK5 FULL ANN BUILD COMPLETE", kind, flush=True)
    else:
        raise ValueError("Unknown ANN build stage")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        if len(sys.argv) >= 3:
            out = Path(sys.argv[2])
            if out.is_dir() and not (out / "failure.json").exists():
                write_json(out / "failure.json", {"status": "failed", "error_class": type(error).__name__,
                    "instruction": "Preserve full/partial indexes and receipts; review before any rebuild"})
        raise
ANN_BUILD_PY

# A process boundary releases the full source/training buffers and resets RSS
# high-water before reloading the saved ANN. A serialization check is not recall.
"$GEO_T5_PYTHON" -I -B "$GEO_T5_OUT/ann_build_full.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" build "$GEO_T5_KIND"
"$GEO_T5_PYTHON" -I -B "$GEO_T5_OUT/ann_build_full.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" reload "$GEO_T5_KIND"
