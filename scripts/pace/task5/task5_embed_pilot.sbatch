#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-embed
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:30:00
#SBATCH --output=task5-embed-pilot-%j.out

# Supply the private account and notification address through sbatch options.
# See README.md; recipient/account values are not stored in this script.

# Submit from ~/scratch/geocache. No index load, search, routing or VLM call.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch --account=ACCOUNT task5_embed_pilot.sbatch"
    exit 1
fi
set -euo pipefail
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/embed-pilot-${SLURM_JOB_ID}"
GEO_T5_BASE=e491aaf5a466e613f0843c33d5b276bd1029dbb8
# BEGIN TASK5 SOURCE RESOLUTION
# Preserve the historical content reference; a verified HEAD can supply identical
# blobs after branch deletion or a squash merge. Never read mutable working files.
GEO_T5_SOURCE_REFERENCE="$GEO_T5_BASE"
GEO_T5_SOURCE_BLOBS=(
    '72ce1d649a6903847055309de9c982567fc3bde4 geocache/index/g3_search.py'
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
test -f "$GEO_T5_ROOT/results/task5/g3-setup-7158725/completed.txt"
test -f "$GEO_T5_ROOT/results/task5/assets-7158886/completed.txt"
test -f "$GEO_T5_ROOT/data/task4-images-7147482/verified.json"
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
trap 'status=$?; echo "EMBEDDING PILOT STOPPED: exit=$status line=$LINENO; partial evidence retained"; exit "$status"' ERR
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:geocache/index/g3_search.py" > "$GEO_T5_OUT/g3_search_snapshot.py"
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:scripts/pace/checksums.sha256" > "$GEO_T5_OUT/expected-checksums.sha256"
git -C "$GEO_T5_ROOT/code" rev-parse HEAD > "$GEO_T5_OUT/checkout-head.txt"
date -Is > "$GEO_T5_OUT/started.txt"
echo "Outputs: $GEO_T5_OUT"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv | tee "$GEO_T5_OUT/gpu.txt"

export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME PYTHONPATH TRANSFORMERS_CACHE HUGGINGFACE_HUB_CACHE
export HF_HOME="$GEO_T5_ROOT/hf" HF_HUB_CACHE="$GEO_T5_ROOT/hf/hub"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export TMPDIR="$GEO_T5_OUT/tmp"
mkdir "$TMPDIR"
"$GEO_T5_ROOT/env/bin/python" -I -B - "$GEO_T5_ROOT" "$GEO_T5_OUT" <<'PY'
import csv
import hashlib
import importlib.util
from importlib.metadata import version
import json
from pathlib import Path
import platform
import resource
import sys
import time

import numpy as np
import torch
from PIL import Image

N_IMAGES = 64
BATCH_SIZES = (1, 8)
REPEATS = 3
WARMUP_BATCHES = 2


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def memory():
    return {"process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "cuda_allocated_bytes": torch.cuda.memory_allocated(),
            "cuda_reserved_bytes": torch.cuda.memory_reserved(),
            "cuda_peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "cuda_peak_reserved_bytes": torch.cuda.max_memory_reserved()}


def validate_vectors(vectors, count):
    if vectors.shape != (count, 2304) or vectors.dtype != np.float32 or not np.isfinite(vectors).all():
        raise ValueError("Invalid embedding shape, dtype or values")
    norms = np.linalg.norm(vectors.reshape(count, 3, 768), axis=2)
    if not np.allclose(norms, 1, atol=1e-4, rtol=1e-4):
        raise ValueError("Expected three unit-length embedding blocks")
    return float(np.max(np.abs(norms - 1)))


def timed_batch(model, embed_batch, paths):
    # Deliberately sequential: no loader workers, prefetch, concurrent requests or autocast.
    torch.cuda.synchronize()
    start = time.perf_counter()
    pixels = []
    for path in paths:
        with Image.open(path) as image:
            rgb = image if image.mode == "RGB" else image.convert("RGB")
            try:
                pixels.append(model.vision_processor(images=rgb, return_tensors="pt")
                              ["pixel_values"].reshape(3, 224, 224))
            finally:
                if rgb is not image:
                    rgb.close()
    cpu = torch.stack(pixels)
    prepared = time.perf_counter()
    gpu = cpu.to("cuda")
    torch.cuda.synchronize()
    transferred = time.perf_counter()
    with torch.no_grad():
        output = embed_batch(model, gpu)
    torch.cuda.synchronize()
    embedded = time.perf_counter()
    vectors = output.cpu().numpy().astype(np.float32, copy=False)
    torch.cuda.synchronize()
    finished = time.perf_counter()
    return vectors, {"prepare_s": prepared - start, "host_to_device_s": transferred - prepared,
                     "model_s": embedded - transferred, "device_to_host_s": finished - embedded,
                     "batch_wall_s": finished - start}


def main():
    root, out = map(Path, sys.argv[1:3])
    if Path(sys.prefix).resolve() != (root / "env").resolve() or sys.version_info[:2] != (3, 9):
        raise RuntimeError("Use the G3 Python 3.9 environment")
    setup = root / "results/task5/g3-setup-7158725"
    staged = root / "results/task5/assets-7158886"
    expected_runtime = json.loads((setup / "runtime.json").read_text())
    packages = {name: version(name) for name in expected_runtime["packages"]}
    if packages != expected_runtime["packages"]:
        raise RuntimeError("G3 packages changed after CPU setup")
    completion = json.loads((staged / "completion.json").read_text())
    if (completion.get("all_assets_verified") is not True or completion.get("asset_count") != 10
            or completion.get("g3_revision") != "12d886fc2a1e59b3b52821acee193084420409cc"
            or completion.get("clip_revision") != "32bd64288804d66eefd0ccbe215aa642df71cc41"):
        raise RuntimeError("Unexpected staging receipt")
    assets = [json.loads(line) for line in (staged / "verified-files.jsonl").read_text().splitlines()]
    if len(assets) != 10 or len({(a["repo"], a["filename"]) for a in assets}) != 10:
        raise RuntimeError("Incomplete asset identities")
    clip_cache = root / "hf/hub/models--openai--clip-vit-large-patch14"
    if (clip_cache / "refs/main").read_text().strip() != completion["clip_revision"]:
        raise RuntimeError("Default CLIP cache reference changed after staging")
    # Recheck model/processor bytes. The 38 GB index is not needed or read in this job.
    for asset in assets:
        if asset["filename"] == "g3.index":
            continue
        path = Path(asset["path"])
        if path.stat().st_size != asset["bytes"] or digest(path) != asset["sha256"]:
            raise RuntimeError("Asset changed after staging: " + str(path))
    checkpoint = root / "data/g3/g3.pth"
    expected = dict(line.split(maxsplit=1)[::-1]
                    for line in (out / "expected-checksums.sha256").read_text().splitlines())
    manifest = root / "data/g3/im2gps3k_places365.csv"
    if digest(manifest) != expected["g3/im2gps3k_places365.csv"]:
        raise RuntimeError("Query manifest differs from pinned checksum")
    if digest(checkpoint) != expected["g3/g3.pth"]:
        raise RuntimeError("Checkpoint differs from pinned checksum")
    g3_source = root / "g3-code/utils/G3.py"
    source_lines = (setup / "g3-source.sha256").read_text().splitlines()
    recorded = [line.split()[0] for line in source_lines if line.split(maxsplit=1)[1].endswith("/utils/G3.py")]
    if recorded != [digest(g3_source)]:
        raise RuntimeError("G3 class source changed after setup")
    with manifest.open(newline="") as stream:
        names = [row["IMG_ID"] for row in csv.DictReader(stream)]
    if len(names) != 2997 or len(set(names)) != 2997:
        raise RuntimeError("Unexpected full Im2GPS3k manifest")
    names = names[:N_IMAGES]  # Fixed prefix for instrumentation checks, not representative accuracy.
    if any(not name or Path(name).name != name for name in names):
        raise ValueError("Unsafe or empty image filename")
    photos = root / "data/task4-images-7147482/im2gps3k"
    paths = [photos / name for name in names]
    selection = [{"manifest_row": i, "filename": name, "bytes": path.stat().st_size,
                  "sha256": digest(path)} for i, (name, path) in enumerate(zip(names, paths))]
    write_json(out / "selection.json", {"dataset": "im2gps3k", "manifest_sha256": digest(manifest),
                                       "selection_rule": "first 64 manifest rows", "images": selection})
    identities = {"setup_runtime": setup / "runtime.json", "staging_completion": staged / "completion.json",
                  "staging_files": staged / "verified-files.jsonl",
                  "task4_image_receipt": root / "data/task4-images-7147482/verified.json",
                  "submitted_script": out / "submitted.sbatch", "embedding_source": out / "g3_search_snapshot.py"}
    write_json(out / "provenance.json", {"files": {k: {"path": str(p), "sha256": digest(p)} for k, p in identities.items()},
        "g3_python_sources": {str(p.relative_to(root / "g3-code")): digest(p)
                              for p in sorted((root / "g3-code").rglob("*.py"))},
        "source_commit": "e491aaf5a466e613f0843c33d5b276bd1029dbb8",
        "checkpoint_sha256": expected["g3/g3.pth"], "asset_receipt": completion})
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("Expected one visible CUDA GPU")
    if "A40" not in torch.cuda.get_device_name(0):
        raise RuntimeError("Expected the requested A40")
    torch.set_num_threads(4)
    torch.manual_seed(20261118)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = True
    torch.backends.cudnn.benchmark = False
    torch.zeros(1, device="cuda").add_(1)
    torch.cuda.synchronize()
    runtime = {"python": sys.version.split()[0], "packages": packages, "node": platform.node(),
               "torch_cuda_build": torch.version.cuda, "gpu": torch.cuda.get_device_name(0),
               "gpu_total_bytes": torch.cuda.get_device_properties(0).total_memory,
               "dtype": "float32", "matmul_tf32": False, "cudnn_tf32": True,
               "cudnn_benchmark": False, "threads": torch.get_num_threads(), "loader_workers": 0,
               "batch_sizes": BATCH_SIZES, "repeats": REPEATS, "warmup_batches_per_condition": WARMUP_BATCHES,
               "sample_count": N_IMAGES, "offline": True, "full_index_loaded": False}
    write_json(out / "runtime.json", runtime)
    spec = importlib.util.spec_from_file_location("pilot_g3", out / "g3_search_snapshot.py")
    g3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g3)
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    model = g3.load_model(str(root / "g3-code"), str(checkpoint), "cuda")
    torch.cuda.synchronize()
    if any(p.dtype != torch.float32 for p in model.parameters()):
        raise RuntimeError("Expected FP32 model parameters")
    write_json(out / "model-load.json", {"wall_s": time.perf_counter() - start, "memory": memory(),
        "boundary": "existing G3 constructor, checkpoint load, full model transfer; excludes prior validation/imports"})
    reference = None
    reports = []
    for repeat in range(REPEATS):
        order = BATCH_SIZES if repeat % 2 == 0 else tuple(reversed(BATCH_SIZES))
        for batch_size in order:
            torch.cuda.empty_cache()  # Outside timers, before this shape's warmups.
            for _ in range(WARMUP_BATCHES):
                warm, _ = timed_batch(model, g3.embed_batch, paths[:batch_size])
                validate_vectors(warm, batch_size)
            torch.cuda.reset_peak_memory_stats()
            baseline = memory()
            chunks, records = [], []
            for offset in range(0, N_IMAGES, batch_size):
                vectors, times = timed_batch(model, g3.embed_batch, paths[offset:offset + batch_size])
                norm_error = validate_vectors(vectors, batch_size)
                record = {"repeat": repeat, "batch_size": batch_size, "offset": offset,
                          "max_block_norm_error": norm_error, **times}
                with (out / "batches.jsonl").open("a") as stream:
                    stream.write(json.dumps(record, allow_nan=False) + "\n")
                chunks.append(vectors)
                records.append(record)
            combined = np.concatenate(chunks)
            validate_vectors(combined, N_IMAGES)
            if reference is None:
                reference = combined.copy()
                np.save(out / "E_g3_im2gps3k_pilot.npy", reference, allow_pickle=False)
            difference = float(np.max(np.abs(combined - reference)))
            consistent = bool(np.allclose(combined, reference, atol=5e-5, rtol=1e-4))
            seconds = np.array([r["batch_wall_s"] for r in records])
            report = {"repeat": repeat, "batch_size": batch_size, "measured_batches": len(records),
                      "batch_wall_p50_s": float(np.median(seconds)),
                      "batch_wall_p95_s": float(np.percentile(seconds, 95)),
                      "sum_batch_wall_s": float(seconds.sum()),
                      "amortized_wall_s_per_image": float(seconds.sum() / N_IMAGES),
                      "phase_sums": {key: sum(r[key] for r in records) for key in
                                     ("prepare_s", "host_to_device_s", "model_s", "device_to_host_s")},
                      "max_abs_difference_from_reference": difference, "consistent": consistent,
                      "memory_baseline_after_warmup": baseline, "memory_end": memory()}
            with (out / "conditions.jsonl").open("a") as stream:
                stream.write(json.dumps(report, allow_nan=False) + "\n")
            print("CONDITION", json.dumps(report), flush=True)
            if not consistent:
                raise RuntimeError("Batch/repeat embeddings differ beyond pilot tolerance; inspect retained evidence")
            reports.append(report)
    write_json(out / "summary.json", {"status": "passed", "runtime": runtime, "conditions": reports,
        "embedding_sha256": digest(out / "E_g3_im2gps3k_pilot.npy"),
        "limitations": ["Small fixed prefix; not a full dataset or accuracy evaluation",
            "Sequential batches with warm filesystem cache; no concurrent throughput estimate",
            "Timers exclude validation, file hashing, JSON/NPY writes and model startup",
            "Synchronization makes component timing explicit and adds overhead",
            "RSS is process-lifetime high-water; CUDA peaks reset after each warmup",
            "Torch memory counters are not total device usage; wall times are not active GPU time",
            "No index/search/router/VLM/full-system cost measured"]})
    print("PILOT EMBEDDINGS: shape=(64, 2304), all finite, three unit blocks, batch consistency passed", flush=True)


if __name__ == "__main__":
    main()
PY
date -Is > "$GEO_T5_OUT/completed.txt"
echo "TASK5 EMBEDDING PILOT COMPLETE"
