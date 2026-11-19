#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-embed-full
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=task5-embed-full-%j.out
#SBATCH --mail-type=BEGIN,END,FAIL

# Supply private scheduler values at submission, outside the repository:
# sbatch --account=<ACCOUNT> --mail-user=<EMAIL> task5_embed_full.sbatch
# Full query embeddings + representative embedding timing. The two-hour limit is
# an allocation cap, not a runtime forecast. No index/search/router/VLM execution.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch --account=<ACCOUNT> --mail-user=<EMAIL> task5_embed_full.sbatch"
    exit 1
fi
set -euo pipefail
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/embed-full-${SLURM_JOB_ID}"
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
test -f "$GEO_T5_ROOT/results/task5/embed-pilot-7159137/completed.txt"
test -f "$GEO_T5_ROOT/data/task4-images-7147482/verified.json"
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
trap 'status=$?; echo "FULL EMBEDDING STOPPED: exit=$status line=$LINENO; keep all outputs and inspect before retrying"; exit "$status"' ERR
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:geocache/index/g3_search.py" > "$GEO_T5_OUT/g3_search_snapshot.py"
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:scripts/pace/checksums.sha256" > "$GEO_T5_OUT/expected-checksums.sha256"
git -C "$GEO_T5_ROOT/code" rev-parse HEAD > "$GEO_T5_OUT/checkout-head.txt"
date -Is > "$GEO_T5_OUT/started.txt"
echo "Outputs: $GEO_T5_OUT"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME PYTHONPATH TRANSFORMERS_CACHE HUGGINGFACE_HUB_CACHE
export HF_HOME="$GEO_T5_ROOT/hf" HF_HUB_CACHE="$GEO_T5_ROOT/hf/hub"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export TMPDIR="$GEO_T5_OUT/tmp"
mkdir "$TMPDIR"
cat > "$GEO_T5_OUT/embed_full.py" <<'PY'
"""Generate reusable full E arrays once, then measure a fixed sample at all batch sizes."""
import csv
import hashlib
import importlib.util
from importlib.metadata import version
import json
import os
from pathlib import Path
import resource
import sys
import time
from datetime import datetime, timezone

import numpy as np
import torch
from PIL import Image

SOURCE_COMMIT = "e491aaf5a466e613f0843c33d5b276bd1029dbb8"
DATASETS = {"im2gps3k": 2997, "yfcc4k": 4536}
PACKAGES = {"numpy": "1.26.4", "faiss-cpu": "1.13.0", "torch": "2.1.1+cu121",
            "transformers": "4.42.0", "pandas": "2.3.3", "Pillow": "11.3.0"}
BATCH_SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
SAMPLE_COUNT = 512
GENERATION_BATCH = 64
WARMUP_BATCHES = 2
SEED = 20261118
ATOL, RTOL = 5e-5, 1e-4
PHASES = ("prepare_s", "host_to_device_s", "model_s", "device_to_host_s")
PREPARE_PARTS = ("decode_rgb_s", "processor_stack_s", "prepare_other_s")


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def append_json(path, value):
    with path.open("a") as stream:
        stream.write(json.dumps(value, allow_nan=False) + "\n")


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def file_state(path):
    info = path.stat()
    return {"bytes": info.st_size, "mtime_ns": info.st_mtime_ns}


def cpu_model():
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return "unavailable"


def memory():
    status = Path("/proc/self/status").read_text().splitlines()
    rss = next(int(line.split()[1]) * 1024 for line in status if line.startswith("VmRSS:"))
    return {"rss_bytes": rss, "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "cuda_allocated_bytes": torch.cuda.memory_allocated(),
            "cuda_reserved_bytes": torch.cuda.memory_reserved(),
            "cuda_peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "cuda_peak_reserved_bytes": torch.cuda.max_memory_reserved()}


def validate_vectors(vectors, count):
    if count < 1 or vectors.shape != (count, 2304) or vectors.dtype != np.float32 or not np.isfinite(vectors).all():
        raise ValueError("Invalid embedding shape, dtype or values")
    norms = np.linalg.norm(vectors.reshape(count, 3, 768), axis=2)
    if not np.allclose(norms, 1, atol=1e-4, rtol=1e-4):
        raise ValueError("Expected three unit-length embedding blocks")
    return float(np.max(np.abs(norms - 1)))


def comparison(actual, expected):
    validate_vectors(actual, len(actual))
    validate_vectors(expected, len(actual))
    return {"max_abs_difference": float(np.max(np.abs(actual - expected))),
            "consistent": bool(np.allclose(actual, expected, atol=ATOL, rtol=RTOL))}


def timing_rows(dataset, names, count=SAMPLE_COUNT):
    if len(names) < count or len(set(names)) != len(names):
        raise ValueError("Timing sample requires enough unique query IDs")
    def key(row):
        text = str(SEED) + "\n" + dataset + "\n" + names[row]
        return hashlib.sha256(text.encode("utf-8")).hexdigest(), names[row]
    return sorted(range(len(names)), key=key)[:count]


def condition_plan():
    plan = []
    for repeat in range(max(REPEATS.values())):
        active = [size for size in BATCH_SIZES if repeat < REPEATS[size]]
        if repeat % 2:
            active.reverse()
        shift = repeat % len(active)
        active = active[shift:] + active[:shift]
        for size in active:
            datasets = list(DATASETS)
            if (repeat + BATCH_SIZES.index(size)) % 2:
                datasets.reverse()
            for dataset in datasets:
                plan.append({"condition": len(plan), "dataset": dataset,
                             "repeat": repeat, "batch_size": size})
    return plan


def assert_images_unchanged(dataset):
    for record in dataset["images"]:
        if file_state(Path(record["path"])) != record["state"]:
            raise RuntimeError("Image changed since manifest: " + record["filename"])


def timed_batch(model, embed_batch, paths):
    # Sequential, blocking, no workers/prefetch/autocast. Force decode before the
    # processor so CPU decode/RGB and processor/stack have separate boundaries.
    torch.cuda.synchronize()
    started_unix_ns = time.time_ns()
    start = time.perf_counter()
    pixels, decode_rgb, processor_stack = [], 0.0, 0.0
    for path in paths:
        decoded_start = time.perf_counter()
        with Image.open(path) as image:
            image.load()
            rgb = image if image.mode == "RGB" else image.convert("RGB")
            decode_rgb += time.perf_counter() - decoded_start
            try:
                processor_start = time.perf_counter()
                pixels.append(model.vision_processor(images=rgb, return_tensors="pt")
                              ["pixel_values"].reshape(3, 224, 224))
                processor_stack += time.perf_counter() - processor_start
            finally:
                if rgb is not image:
                    rgb.close()
    stack_start = time.perf_counter()
    cpu = torch.stack(pixels)
    processor_stack += time.perf_counter() - stack_start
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
    return vectors, {"started_unix_ns": started_unix_ns, "finished_unix_ns": time.time_ns(),
        "decode_rgb_s": decode_rgb, "processor_stack_s": processor_stack,
        "prepare_other_s": prepared - start - decode_rgb - processor_stack,
        "prepare_s": prepared - start, "host_to_device_s": transferred - prepared,
        "model_s": embedded - transferred, "device_to_host_s": finished - embedded,
        "batch_wall_s": finished - start}


def prepare_dataset(root, out, dataset, count, expected, image_receipt):
    manifest = root / "data/g3" / (dataset + "_places365.csv")
    manifest_hash = digest(manifest)
    if (manifest_hash != expected["g3/" + manifest.name]
            or manifest_hash != image_receipt["manifests_sha256"][dataset]
            or image_receipt[dataset] != count):
        raise RuntimeError("Query/image receipt mismatch: " + dataset)
    with manifest.open(newline="") as stream:
        names = [record["IMG_ID"] for record in csv.DictReader(stream)]
    if len(names) != count or len(set(names)) != count:
        raise RuntimeError("Unexpected full manifest row count or duplicate IDs: " + dataset)
    if any(not name or name in {".", ".."} or Path(name).name != name for name in names):
        raise ValueError("Unsafe image filename")
    photos = root / "data/task4-images-7147482" / dataset
    images = []
    for row, name in enumerate(names):
        path = photos / name
        before = file_state(path)
        sha256 = digest(path)
        if file_state(path) != before:
            raise RuntimeError("Image changed while hashing: " + str(path))
        images.append({"manifest_row": row, "filename": name, "path": str(path),
                       "state": before, "sha256": sha256})
    result = {"dataset": dataset, "manifest_sha256": manifest_hash,
              "query_ids": names, "images": images, "timing_rows": timing_rows(dataset, names),
              "timing_selection": "lowest SHA256(seed + newline + dataset + newline + filename), ascending; filename tie-break",
              "seed": SEED, "selection_uses_truth_or_route": False}
    folder = out / dataset
    folder.mkdir()
    # Absolute operational paths and mtimes stay in memory, not scientific
    # selection receipts. Runtime errors/terminal logs still need review before
    # sharing; never commit an entire output directory without an allowlist.
    saved = {**result, "images": [{key: image[key] for key in
             ("manifest_row", "filename", "sha256")} for image in images]}
    write_json(folder / "selection.json", saved)
    return result


def verify_pilot(root, datasets):
    folder = root / "results/task5/embed-pilot-7159137"
    summary = json.loads((folder / "summary.json").read_text())
    selection = json.loads((folder / "selection.json").read_text())
    if summary.get("status") != "passed" or summary["runtime"]["sample_count"] != 64:
        raise RuntimeError("Expected completed 64-query embedding pilot")
    expected = datasets["im2gps3k"]
    if (selection["manifest_sha256"] != expected["manifest_sha256"]
            or [x["filename"] for x in selection["images"]] != expected["query_ids"][:64]
            or [x["manifest_row"] for x in selection["images"]] != list(range(64))
            or [x["sha256"] for x in selection["images"]] != [x["sha256"] for x in expected["images"][:64]]):
        raise RuntimeError("Pilot image identity/order mismatch")
    path = folder / "E_g3_im2gps3k_pilot.npy"
    if digest(path) != summary["embedding_sha256"]:
        raise RuntimeError("Pilot embedding hash mismatch")
    vectors = np.load(path, allow_pickle=False)
    validate_vectors(vectors, 64)
    return vectors, {"array_sha256": digest(path), "summary_sha256": digest(folder / "summary.json"),
                     "selection_sha256": digest(folder / "selection.json")}


def generate_full(model, embed_batch, dataset, out, pilot=None):
    name = dataset["dataset"]
    folder = out / name
    count = len(dataset["images"])
    path = folder / ("E_g3_" + name + ".npy")
    # Reserve the file exclusively. NaN rows and incremental records identify
    # partial output. A generation.json receipt is created only after completion.
    with path.open("xb"):
        pass
    vectors = np.lib.format.open_memmap(path, mode="w+", dtype=np.float32, shape=(count, 2304))
    vectors[:] = np.nan
    vectors.flush()
    write_json(folder / "generation-start.json", {"rows": count, "batch_size": GENERATION_BATCH,
        "array": path.name, "status": "in_progress", "started_utc": datetime.now(timezone.utc).isoformat()})
    assert_images_unchanged(dataset)
    started = time.perf_counter()
    records = []
    for first in range(0, count, GENERATION_BATCH):
        images = dataset["images"][first:first + GENERATION_BATCH]
        batch, times = timed_batch(model, embed_batch, [Path(x["path"]) for x in images])
        norm_error = validate_vectors(batch, len(images))
        vectors[first:first + len(images)] = batch
        vectors.flush()  # Persistence is outside batch component timers.
        record = {"dataset": name, "offset": first, "count": len(images),
                  "max_block_norm_error": norm_error, **times}
        append_json(folder / "generation-batches.jsonl", record)
        records.append(record)
    assert_images_unchanged(dataset)
    validate_vectors(vectors, count)
    pilot_check = comparison(vectors[:64], pilot) if pilot is not None else None
    if pilot_check is not None and not pilot_check["consistent"]:
        write_json(folder / "pilot-comparison-failed.json", pilot_check)
        raise RuntimeError("Full Im2GPS3k embeddings differ from the pilot; keep output and investigate")
    del vectors
    report = {"status": "passed", "dataset": name, "rows": count, "dimension": 2304,
              "dtype": "float32", "batch_size": GENERATION_BATCH, "batches": len(records),
              "array": path.name, "array_sha256": digest(path), "array_bytes": path.stat().st_size,
              "selection_sha256": digest(folder / "selection.json"),
              "generation_wall_s": time.perf_counter() - started,
              "sum_batch_wall_s": sum(r["batch_wall_s"] for r in records),
              "phase_sums": {key: sum(r[key] for r in records) for key in PHASES + PREPARE_PARTS},
              "pilot_comparison": pilot_check, "memory_end": memory(),
              "memory_scope": "CPU process lifetime peak and CUDA peak since the pre-model-load reset, including earlier generation; not a per-dataset peak",
              "boundary": "One full manifest-ordered generation pass; wall includes validation, flush, incremental record writes and final array hashing; excludes initial memmap/setup and final generation receipt write; not representative timing sweep"}
    write_json(folder / "generation.json", report)
    print("FULL ARRAY COMPLETE", name, count, report["array_sha256"], flush=True)
    return report


def measure_condition(model, embed_batch, dataset, full_vectors, condition, out):
    folder = out / dataset["dataset"]
    rows = dataset["timing_rows"]
    size = condition["batch_size"]
    assert_images_unchanged(dataset)
    torch.cuda.empty_cache()
    for warmup in range(WARMUP_BATCHES):
        selected = rows[warmup * size:(warmup + 1) * size]
        vectors, times = timed_batch(model, embed_batch, [Path(dataset["images"][i]["path"]) for i in selected])
        check = comparison(vectors, np.asarray(full_vectors[selected]))
        append_json(folder / "warmups.jsonl", {**condition, "warmup": warmup,
            "query_rows": selected, "count": len(selected), **times, **check})
        if not check["consistent"]:
            raise RuntimeError("Warmup embeddings differ from full reference")
    torch.cuda.reset_peak_memory_stats()
    baseline = memory()
    records = []
    for first in range(0, len(rows), size):
        selected = rows[first:first + size]
        vectors, times = timed_batch(model, embed_batch, [Path(dataset["images"][i]["path"]) for i in selected])
        check = comparison(vectors, np.asarray(full_vectors[selected]))
        record = {**condition, "offset": first, "query_rows": selected, "count": len(selected), **times, **check}
        append_json(folder / "batches.jsonl", record)
        if not check["consistent"]:
            raise RuntimeError("Measured embeddings differ from full reference")
        records.append(record)
    assert_images_unchanged(dataset)
    seconds = [r["batch_wall_s"] for r in records]
    report = {**condition, "measured_images": len(rows), "measured_batches": len(records),
              "sum_batch_wall_s": sum(seconds), "batch_wall_p50_s": float(np.median(seconds)),
              "batch_wall_p95_s": float(np.percentile(seconds, 95)),
              "amortized_wall_s_per_image": sum(seconds) / len(rows),
              "phase_sums": {key: sum(r[key] for r in records) for key in PHASES + PREPARE_PARTS},
              "max_abs_difference_from_reference": max(r["max_abs_difference"] for r in records),
              "consistent": True, "memory_baseline_after_warmup": baseline, "memory_end": memory()}
    append_json(folder / "conditions.jsonl", report)
    print("CONDITION", json.dumps(report), flush=True)
    return report


def preflight(root, out):
    # A prior partial or complete array needs a reuse/recovery decision, never an
    # automatic new full generation under a new Slurm ID.
    for previous in (root / "results/task5").glob("embed-full-*"):
        if previous.resolve() == out.resolve():
            continue
        for name in DATASETS:
            if (previous / name / ("E_g3_" + name + ".npy")).exists():
                raise RuntimeError("Prior full/partial embeddings exist; review and reuse before another generation: " + str(previous))
    if Path(sys.prefix).resolve() != (root / "env").resolve() or sys.version_info[:2] != (3, 9):
        raise RuntimeError("Use the verified G3 Python 3.9 environment")
    setup = root / "results/task5/g3-setup-7158725"
    staged = root / "results/task5/assets-7158886"
    pilot = root / "results/task5/embed-pilot-7159137"
    setup_runtime = json.loads((setup / "runtime.json").read_text())
    pilot_runtime = json.loads((pilot / "runtime.json").read_text())
    packages = {name: version(name) for name in PACKAGES}
    if packages != PACKAGES or setup_runtime["packages"] != PACKAGES or pilot_runtime["packages"] != PACKAGES:
        raise RuntimeError("G3 packages differ from verified setup/pilot")
    pilot_provenance = json.loads((pilot / "provenance.json").read_text())
    for key, path in (("setup_runtime", setup / "runtime.json"),
                      ("staging_completion", staged / "completion.json"),
                      ("staging_files", staged / "verified-files.jsonl"),
                      ("task4_image_receipt", root / "data/task4-images-7147482/verified.json"),
                      ("embedding_source", out / "g3_search_snapshot.py")):
        if digest(path) != pilot_provenance["files"][key]["sha256"]:
            raise RuntimeError("Provenance differs from verified embedding pilot: " + key)
    g3_sources = {str(path.relative_to(root / "g3-code")): digest(path)
                  for path in sorted((root / "g3-code").rglob("*.py"))}
    if g3_sources != pilot_provenance["g3_python_sources"]:
        raise RuntimeError("G3 Python source tree changed after pilot")
    completion = json.loads((staged / "completion.json").read_text())
    if (completion.get("all_assets_verified") is not True or completion.get("asset_count") != 10
            or completion.get("g3_revision") != "12d886fc2a1e59b3b52821acee193084420409cc"
            or completion.get("clip_revision") != "32bd64288804d66eefd0ccbe215aa642df71cc41"):
        raise RuntimeError("Unexpected asset staging receipt")
    assets = [json.loads(line) for line in (staged / "verified-files.jsonl").read_text().splitlines()]
    if len(assets) != 10 or len({(a["repo"], a["filename"]) for a in assets}) != 10:
        raise RuntimeError("Incomplete asset identities")
    clip_cache = root / "hf/hub/models--openai--clip-vit-large-patch14"
    if (clip_cache / "refs/main").read_text().strip() != completion["clip_revision"]:
        raise RuntimeError("Default CLIP cache reference changed after staging")
    for asset in assets:
        if asset["filename"] == "g3.index":
            continue  # Never read/load the full index in this embedding-only job.
        path = Path(asset["path"])
        if path.stat().st_size != asset["bytes"] or digest(path) != asset["sha256"]:
            raise RuntimeError("Asset changed after staging: " + str(path))
    expected = dict(line.split(maxsplit=1)[::-1]
                    for line in (out / "expected-checksums.sha256").read_text().splitlines())
    if digest(root / "data/g3/g3.pth") != expected["g3/g3.pth"]:
        raise RuntimeError("Checkpoint differs from pinned checksum")
    image_receipt = json.loads((root / "data/task4-images-7147482/verified.json").read_text())
    datasets = {name: prepare_dataset(root, out, name, count, expected, image_receipt)
                for name, count in DATASETS.items()}
    pilot_vectors, pilot_identity = verify_pilot(root, datasets)
    identities = {"setup_runtime": setup / "runtime.json", "pilot_runtime": pilot / "runtime.json",
                  "pilot_provenance": pilot / "provenance.json", "staging_completion": staged / "completion.json",
                  "staging_files": staged / "verified-files.jsonl", "image_receipt": root / "data/task4-images-7147482/verified.json",
                  "submitted_script": out / "submitted.sbatch", "measurement_source": out / "embed_full.py",
                  "embedding_source": out / "g3_search_snapshot.py", "expected_checksums": out / "expected-checksums.sha256"}
    write_json(out / "provenance.json", {"source_commit": SOURCE_COMMIT, "g3_python_sources": g3_sources,
        "checkpoint_sha256": expected["g3/g3.pth"], "pilot_reference": pilot_identity,
        "files": {key: {"relative_path": str(path.relative_to(root)), "sha256": digest(path)}
                  for key, path in identities.items()}})
    write_json(out / "study-manifest.json", {"seed": SEED, "generation_batch_size": GENERATION_BATCH,
        "timing_sample_count_per_dataset": SAMPLE_COUNT, "batch_sizes": BATCH_SIZES,
        "repeats_by_batch_size": REPEATS, "warmup_batches_per_condition": WARMUP_BATCHES,
        "condition_plan": condition_plan(), "query_order": "Full arrays preserve original manifest row order",
        "timing_order": "Fixed hash-ranked sample order in every condition; condition sizes/datasets rotated/reversed",
        "datasets": {name: {"rows": len(data["query_ids"]), "query_ids": data["query_ids"],
                    "selection_sha256": digest(out / name / "selection.json"), "timing_rows": data["timing_rows"]}
                     for name, data in datasets.items()}, "consistency_atol": ATOL, "consistency_rtol": RTOL})
    return datasets, pilot_vectors


def main(root, out):
    started = time.perf_counter()
    datasets, pilot_vectors = preflight(root, out)
    write_json(out / "preflight.json", {"status": "passed", "wall_s": time.perf_counter() - started,
        "note": "Includes model/image hash scans; warms filesystem cache, excludes initial Python imports"})
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1 or "A40" not in torch.cuda.get_device_name(0):
        raise RuntimeError("Expected exactly one visible A40")
    torch.set_num_threads(4)
    torch.manual_seed(SEED)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = True
    torch.backends.cudnn.benchmark = False
    torch.zeros(1, device="cuda").add_(1)
    torch.cuda.synchronize()
    runtime = {"python": sys.version.split()[0], "packages": PACKAGES,
        "torch_cuda_build": torch.version.cuda, "gpu": torch.cuda.get_device_name(0),
        "gpu_total_bytes": torch.cuda.get_device_properties(0).total_memory,
        "gpu_identity_scope": "CUDA-visible device ordinal 0; no host GPU ordinal or UUID claim",
        "cpu_model": cpu_model(), "available_cpu_count": len(os.sched_getaffinity(0)),
        "dtype": "float32", "matmul_tf32": False, "cudnn_tf32": True, "cudnn_benchmark": False,
        "threads": torch.get_num_threads(), "loader_workers": 0, "offline": True,
        "full_index_loaded": False, "source_commit": SOURCE_COMMIT}
    write_json(out / "runtime.json", runtime)
    spec = importlib.util.spec_from_file_location("full_g3", out / "g3_search_snapshot.py")
    g3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g3)
    torch.cuda.reset_peak_memory_stats()
    before = time.perf_counter()
    model = g3.load_model(str(root / "g3-code"), str(root / "data/g3/g3.pth"), "cuda")
    torch.cuda.synchronize()
    if any(parameter.dtype != torch.float32 for parameter in model.parameters()):
        raise RuntimeError("Expected FP32 model parameters")
    write_json(out / "model-load.json", {"wall_s": time.perf_counter() - before, "memory": memory(),
        "boundary": "G3 construction/checkpoint load/full model device transfer; excludes validation/imports"})
    generation = {}
    for name, dataset in datasets.items():
        generation[name] = generate_full(model, g3.embed_batch, dataset, out,
                                         pilot_vectors if name == "im2gps3k" else None)
    arrays = {name: np.load(out / name / report["array"], mmap_mode="r", allow_pickle=False)
              for name, report in generation.items()}
    reports = []
    for condition in condition_plan():
        name = condition["dataset"]
        reports.append(measure_condition(model, g3.embed_batch, datasets[name], arrays[name], condition, out))
    for name, report in generation.items():
        if digest(out / name / report["array"]) != report["array_sha256"]:
            raise RuntimeError("Saved full embedding array changed during timing")
    write_json(out / "summary.json", {"status": "passed", "runtime": runtime, "generation": generation,
        "conditions": reports, "main_wall_s": time.perf_counter() - started,
        "limitations": ["Full E arrays cover both complete datasets; timing uses 512 unique images per dataset, repeatedly",
            "Warm sequential batches; amortized time is not serial latency or concurrent throughput",
            "Component timers exclude validation/hashes/NPY/JSON writes and model startup; main/job wall includes other work",
            "prepare_s contains decode_rgb_s, processor_stack_s and prepare_other_s; do not add parent and children",
            "Initial sync is outside batch timer; intermediate syncs and timing instrumentation add overhead",
            "CPU RSS peak is process lifetime; CUDA peaks reset after each condition's warmups",
            "Torch memory is not total GPU device use; allocated GPU-hours are not active GPU-hours",
            "No search/filter/router/VLM/cost/accuracy claim; fresh retrieval still needs reconciliation with frozen inputs"]})
    print("FULL EMBEDDING MEASUREMENTS COMPLETE: 7533 saved queries; 54 timing conditions", flush=True)


if __name__ == "__main__":
    root, out = map(Path, sys.argv[1:3])
    try:
        main(root, out)
    except Exception as error:
        write_json(out / "failure.json", {"status": "failed", "type": type(error).__name__,
            "message": str(error), "utc": datetime.now(timezone.utc).isoformat(),
            "instruction": "Keep all partial/completed arrays and receipts; inspect before reusing or regenerating"})
        raise
PY
"$GEO_T5_ROOT/env/bin/python" -I -B "$GEO_T5_OUT/embed_full.py" "$GEO_T5_ROOT" "$GEO_T5_OUT"
date -Is > "$GEO_T5_OUT/completed.txt"
echo "TASK5 FULL EMBEDDING COMPLETE"
