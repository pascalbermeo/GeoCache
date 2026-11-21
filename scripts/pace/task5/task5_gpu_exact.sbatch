#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-gpu-exact
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=02:00:00
#SBATCH --output=task5-gpu-exact-%j.out
#SBATCH --mail-type=BEGIN,END,FAIL

# Task 5 addendum (2026-11-20): exact G3 search on one A40, plus pipelined embedding timing.
#
# Search phase (runs first): loads the full 4,122,119 x 2,304 FP32 IndexFlatIP payload onto the
# A40 and repeats the Task 5 exact search/exclusion/frozen-router measurement with GPU matrix
# products. It imports the unchanged measurement module from CPU exact job 7164446, so batch
# sizes, repeats, samples, exclusion and routing are identical. Neighbours, routes and retrieval
# coordinates are reconciled against job 7164446 and against the frozen Task 4 records.
# Embedding phase (second): re-times G3 on the same 512-image samples with background decode
# workers. The FP32 model is unchanged, so vectors must match the saved arrays from job 7162800.
#
# Measurement only: no VLM, no recalibration, no new accuracy claim. Frozen Task 2-5 outputs are
# read, never written. Outputs stay private on PACE; do not commit per-photo files.
#
# Check prerequisites on a login node first (seconds, no GPU, no Slurm):
#   GEO_TASK5_ROOT=/path/to/geocache bash task5_gpu_exact.sbatch preflight
# Submit (private account/email on the command line, never in the repository):
#   sbatch --account=<ACCOUNT> --mail-user=<EMAIL> task5_gpu_exact.sbatch
# Two hours is an allocation cap, not a runtime forecast.
#
# Standalone mode (index-only smoke test, needs only env/ and data/g3/g3.index):
#   GEO_TASK5_ROOT=/path/to/geocache bash task5_gpu_exact.sbatch standalone-preflight
#   sbatch --account=<ACCOUNT> --mail-user=<EMAIL> task5_gpu_exact.sbatch standalone
# See "BEGIN STANDALONE MODE" below for what it does and does not show.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_EXACT_JOB=7164446
GEO_T5_REQUIRED=(
    env/bin/python
    code/.git
    g3-code/utils/G3.py
    data/g3/g3.index
    data/g3/g3.pth
    data/mp16pro/metadata/MP16_Pro_filtered.csv
    data/task4-images-7147482/verified.json
    hf/hub/models--openai--clip-vit-large-patch14/refs/main
    results/task4/prepare-7146768/im2gps3k-features.json
    results/task4/prepare-7146768/yfcc4k_photographer_removed-features.json
    results/task4/calibrate-7147078/im2gps3k-crossfit-policy.json
    results/task4/calibrate-7147078/yfcc4k-photographer-transfer-policy.json
    results/task4/full-im2gps3k-7152616/results/evaluation/records.jsonl
    results/task4/full-yfcc4k_photographer_removed-7152619/results/evaluation/records.jsonl
    results/task5/g3-setup-7158725/completed.txt
    results/task5/assets-7158886/completion.json
    results/task5/embed-full-7162800/completed.txt
    results/task5/embed-full-7162800/provenance.json
    results/task5/embed-full-7162800/im2gps3k/batches.jsonl
    results/task5/embed-full-7162800/yfcc4k/batches.jsonl
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/completed.txt"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/completion.json"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/inputs.json"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/task5_exact_full.py"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/im2gps3k/reference.json"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/yfcc4k/reference.json"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/im2gps3k/full-reference.npz"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/im2gps3k/fresh-records.jsonl"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/im2gps3k/batches.jsonl"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/yfcc4k/full-reference.npz"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/yfcc4k/fresh-records.jsonl"
    "results/task5/exact-full-$GEO_T5_EXACT_JOB/yfcc4k/batches.jsonl"
)
GEO_T5_STANDALONE_REQUIRED=(env/bin/python data/g3/g3.index)
geocache_gpu_exact_prerequisites() {
    local missing=0 item
    for item in "$@"; do
        if [[ ! -e "$GEO_T5_ROOT/$item" ]]; then
            echo "MISSING: $item"
            missing=1
        fi
    done
    if (( missing )); then
        echo "STOP: prerequisites are missing under GEO_TASK5_ROOT=$GEO_T5_ROOT" >&2
        return 1
    fi
    echo "All $# listed prerequisites exist (existence only; the job checks hashes)."
}
GEO_T5_MODE=job
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    case "${1:-}" in
        preflight) GEO_T5_MODE=preflight ;;
        standalone-preflight) GEO_T5_MODE=standalone-preflight ;;
        *)
            echo "Submit with: sbatch --account=<ACCOUNT> --mail-user=<EMAIL> task5_gpu_exact.sbatch"
            echo "Check prerequisites first with: bash task5_gpu_exact.sbatch preflight"
            echo "Index-only smoke test: bash task5_gpu_exact.sbatch standalone-preflight, then"
            echo "  sbatch --account=<ACCOUNT> --mail-user=<EMAIL> task5_gpu_exact.sbatch standalone"
            exit 1 ;;
    esac
elif [[ "${1:-}" == standalone ]]; then
    GEO_T5_MODE=standalone
elif [[ -n "${1:-}" ]]; then
    echo "STOP: unknown mode '$1'. Submit with no argument (full addendum) or with 'standalone'." >&2
    exit 1
fi
set -euo pipefail
umask 077

# BEGIN STANDALONE MODE
# Index-only smoke test (added 2026-11-20) for an account without the Task 4/5 job outputs.
# It needs only the G3 environment and data/g3/g3.index. It runs the same Python file as the
# full job, extracted below from this script, with rows of the index as queries. It times GPU
# search on the real index and checks the results against FAISS reading the same file. It
# cannot check routes, photographer exclusion, downstream time or embedding, so it is not the
# addendum result. In these modes nothing after this block runs.
if [[ "$GEO_T5_MODE" == standalone* ]]; then
    geocache_gpu_exact_prerequisites "${GEO_T5_STANDALONE_REQUIRED[@]}"
    # The full job writes this heredoc further down; copy it byte for byte from this file.
    geocache_standalone_python() {
        awk '$0 == "GPU_PY" {copy = 0} copy {print} /^cat > .*<<.GPU_PY.$/ {copy = 1}' "$0"
    }
    if [[ $(grep -c "^cat > .*<<'GPU_PY'\$" "$0") != 1 ]]; then
        echo "STOP: expected exactly one embedded Python block in $0" >&2
        exit 1
    fi
    if [[ "$GEO_T5_MODE" == standalone-preflight ]]; then
        "$GEO_T5_ROOT/env/bin/python" -I -c 'import faiss, numpy, torch; print("Environment imports OK: torch", torch.__version__, "faiss", faiss.__version__)'
        geocache_standalone_python | "$GEO_T5_ROOT/env/bin/python" -I -c 'import ast, sys; ast.parse(sys.stdin.read()); print("Embedded Python parses")'
        for GEO_T5_PARENT in "$GEO_T5_ROOT/results/task5" "$GEO_T5_ROOT/results" "$GEO_T5_ROOT"; do
            [[ -d "$GEO_T5_PARENT" ]] && break
        done
        if [[ ! -w "$GEO_T5_PARENT" ]]; then
            echo "STOP: outputs go under $GEO_T5_ROOT/results/task5, but $GEO_T5_PARENT is not writable" >&2
            exit 1
        fi
        echo "STANDALONE PREFLIGHT PASSED. Submit with: sbatch --account=<ACCOUNT> --mail-user=<EMAIL> task5_gpu_exact.sbatch standalone"
        exit 0
    fi
    GEO_T5_OUT="$GEO_T5_ROOT/results/task5/gpu-standalone-${SLURM_JOB_ID}"
    mkdir -p "$GEO_T5_ROOT/results/task5"
    mkdir "$GEO_T5_OUT"
    trap 'status=$?; echo "GPU STANDALONE STOPPED: exit=$status line=$LINENO; keep all outputs and inspect before retrying"; exit "$status"' ERR
    cp "$0" "$GEO_T5_OUT/submitted.sbatch"
    geocache_standalone_python > "$GEO_T5_OUT/task5_gpu_exact.py"
    date -Is > "$GEO_T5_OUT/started.txt"
    echo "Outputs: $GEO_T5_OUT"
    unset PYTHONHOME PYTHONPATH
    export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
    export CUBLAS_WORKSPACE_CONFIG=:4096:8
    export TMPDIR="$GEO_T5_OUT/tmp"
    mkdir "$TMPDIR"
    "$GEO_T5_ROOT/env/bin/python" -I -B "$GEO_T5_OUT/task5_gpu_exact.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" standalone
    date -Is > "$GEO_T5_OUT/completed.txt"
    echo "TASK5 GPU STANDALONE CHECK COMPLETE"
    exit 0
fi
# END STANDALONE MODE

geocache_gpu_exact_prerequisites "${GEO_T5_REQUIRED[@]}"
GEO_T5_BASE=e491aaf5a466e613f0843c33d5b276bd1029dbb8
# BEGIN TASK5 SOURCE RESOLUTION
# Preserve the historical content reference; a verified HEAD can supply identical
# blobs after branch deletion or a squash merge. Never read mutable working files.
GEO_T5_SOURCE_REFERENCE="$GEO_T5_BASE"
GEO_T5_SOURCE_BLOBS=(
    '27500b39c5a99f18ba11b75ab02cd64ca7e86e71 geocache/__init__.py'
    'a629cd54a373f5141ba208cd8928b2723dc47980 geocache/contracts.py'
    '2a7759d688cc9233341eb3bef2f8ee98f41ac77c geocache/index/__init__.py'
    '72ce1d649a6903847055309de9c982567fc3bde4 geocache/index/g3_search.py'
    '0ffcec622e89214884618fbe32b96afc86e909c9 geocache/index/results.py'
    '5f19c48dbfd9bb468c426a9d0d93f1e2aa8e0a74 geocache/router/__init__.py'
    'ef54b8fd49d506fd5eafde8cf93ad6813337aa11 geocache/router/calibration.py'
    '15dc333f6ea21e6c01549f079872bf5785a77f73 geocache/router/scoring.py'
    '181d78d266722bf0c3713b44529adc15003a30cf geocache/router/signals.py'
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

if [[ "$GEO_T5_MODE" == preflight ]]; then
    "$GEO_T5_ROOT/env/bin/python" -I -c 'import numpy, pandas, PIL, torch; print("Environment imports OK: torch", torch.__version__)'
    echo "PREFLIGHT PASSED: pinned sources resolve at $GEO_T5_BASE. Submit with sbatch."
    exit 0
fi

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
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/gpu-exact-${SLURM_JOB_ID}"
GEO_T5_EXACT="$GEO_T5_ROOT/results/task5/exact-full-$GEO_T5_EXACT_JOB"
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
trap 'status=$?; echo "GPU EXACT STOPPED: exit=$status line=$LINENO; keep all outputs and inspect before retrying"; exit "$status"' ERR
mkdir -p "$GEO_T5_OUT/code/geocache/index" "$GEO_T5_OUT/code/geocache/router"
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
for file in geocache/__init__.py geocache/contracts.py geocache/index/__init__.py geocache/index/results.py geocache/router/__init__.py geocache/router/calibration.py geocache/router/scoring.py geocache/router/signals.py; do
    git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:$file" > "$GEO_T5_OUT/code/$file"
done
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:geocache/index/g3_search.py" > "$GEO_T5_OUT/g3_search_snapshot.py"
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:scripts/pace/checksums.sha256" > "$GEO_T5_OUT/expected-checksums.sha256"
git -C "$GEO_T5_ROOT/code" rev-parse HEAD > "$GEO_T5_OUT/checkout-head.txt"
# The historical CPU measurement module is imported unchanged; Python checks its hash.
cp "$GEO_T5_EXACT/task5_exact_full.py" "$GEO_T5_OUT/task5_exact_full_module.py"
date -Is > "$GEO_T5_OUT/started.txt"
echo "Outputs: $GEO_T5_OUT"
export PYTHONPATH="$GEO_T5_OUT/code" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME TRANSFORMERS_CACHE HUGGINGFACE_HUB_CACHE
export HF_HOME="$GEO_T5_ROOT/hf" HF_HUB_CACHE="$GEO_T5_ROOT/hf/hub"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8
export TMPDIR="$GEO_T5_OUT/tmp"
mkdir "$TMPDIR"
cat > "$GEO_T5_OUT/task5_gpu_exact.py" <<'GPU_PY'
"""Task 5 addendum: exact G3 search on one A40 and pipelined embedding timing.

The search phase loads the full FP32 IndexFlatIP payload onto the GPU and reruns the
Task 5 exact search, exclusion and frozen-router measurement (CPU job 7164446's module,
imported unchanged) with GPU matrix products. Results are reconciled against job 7164446
and the frozen Task 4 records. The embedding phase re-times G3 on the same 512-image
samples with background decode workers; vectors must match job 7162800's FP32 arrays.
No VLM, recalibration or geolocation-accuracy claim.
"""
import csv
import gc
import hashlib
import importlib.util
from importlib.metadata import version
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
from datetime import datetime, timezone

import numpy as np
import torch
from PIL import Image

EMBED_JOB, EXACT_JOB = "7162800", "7164446"
EXACT_MODULE_SHA = "7037345db07b036466ca4e70246f489406d39fe6afe4eb50dfebfe91a76b7ee4"
G3_SNAPSHOT_SHA = "595caada21d5b7b4e6d0cea7b59f8ab232713b1d80a84880a918720f5d7124d2"
PACKAGES = {"numpy": "1.26.4", "faiss-cpu": "1.13.0", "torch": "2.1.1+cu121",
            "transformers": "4.42.0", "pandas": "2.3.3", "Pillow": "11.3.0"}
# FAISS IndexFlatIP serialization: fourcc, d, ntotal, two dummies, is_trained, metric, float count.
HEADER = struct.Struct("<4siqqqBiQ")
GPU_CHUNK_ROWS, STAGE_ROWS = 524288, 32768
# Extra candidates so exact ties at the search depth resolve like FAISS 1.13 IndexFlatIP:
# among equal scores it keeps the smallest rows and lists them by descending row.
TIE_MARGIN = 64
SANITY_QUERIES, SANITY_MIN_TOP1 = 64, 60
EMBED_WORKERS = int(os.environ.get("GEO_EMBED_WORKERS", "3"))
EMBED_PREFETCH, LOADER_TIMEOUT_S = 2, 300
SCOPES = (("first256", 256), ("all512", 512))
DATASETS = ("im2gps3k", "yfcc4k")


def sha256_file(path):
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


def json_lines(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def sync(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def gpu_memory():
    free, total = torch.cuda.mem_get_info()
    return {"torch_allocated_bytes": torch.cuda.memory_allocated(),
            "torch_reserved_bytes": torch.cuda.memory_reserved(),
            "torch_peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "torch_peak_reserved_bytes": torch.cuda.max_memory_reserved(),
            "device_free_bytes": free, "device_total_bytes": total}


def load_exact_module(root, out):
    exact_dir = root / "results/task5" / ("exact-full-" + EXACT_JOB)
    module_path = out / "task5_exact_full_module.py"
    actual = sha256_file(module_path)
    if actual != read_json(exact_dir / "inputs.json")["measurement_source_sha256"]:
        raise RuntimeError("Copied exact module differs from the job 7164446 inputs.json receipt")
    if actual != EXACT_MODULE_SHA:
        raise RuntimeError("Job 7164446 measurement module differs from the reviewed repository copy")
    spec = importlib.util.spec_from_file_location("task5_exact_full", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if (module.INDEX_ROWS, module.DIMENSION, module.EMBED_REL) != (
            4122119, 2304, "results/task5/embed-full-" + EMBED_JOB):
        raise RuntimeError("Unexpected exact-module constants")
    completion = read_json(exact_dir / "completion.json")
    if completion.get("measurement_complete") is not True:
        raise RuntimeError("Job 7164446 did not record a complete measurement")
    return module, exact_dir


# ----------------------------------------------------------------------------- search

def order_by(scores, rows, descending_rows):
    """Stable sort by descending score, with rows ascending or descending inside exact ties."""
    rows, order = torch.sort(rows, dim=1, descending=descending_rows, stable=True)
    scores = torch.gather(scores, 1, order)
    scores, order = torch.sort(scores, dim=1, descending=True, stable=True)
    return scores, torch.gather(rows, 1, order)


class GpuExactIP:
    """Exact inner-product top-k over equal-shape device chunks; FAISS 1.13 IndexFlatIP outputs.

    Equal chunk shapes keep one GEMM configuration per call, so duplicate vectors score as
    exact ties wherever they sit; padded rows are masked out.
    """

    def __init__(self, chunks, valid_rows, dimension):
        if len({tuple(chunk.shape) for chunk in chunks}) != 1 or len(valid_rows) != len(chunks):
            raise ValueError("Chunks must share one shape")
        self.chunks, self.valid_rows, self.d = chunks, valid_rows, dimension
        self.ntotal = sum(valid_rows)
        self.device = chunks[0].device

    def search(self, vectors, k):
        queries = np.ascontiguousarray(vectors, dtype=np.float32)
        if queries.ndim != 2 or queries.shape[1] != self.d or not 0 < k <= self.ntotal:
            raise ValueError("Invalid query shape or search depth")
        q = torch.from_numpy(queries).to(self.device)
        keep = min(k + TIE_MARGIN, self.ntotal)
        best_scores = best_rows = None
        offset = 0
        for chunk, valid in zip(self.chunks, self.valid_rows):
            scores = torch.mm(q, chunk.t())
            if valid < chunk.shape[0]:
                scores[:, valid:] = float("-inf")
            values, rows = torch.topk(scores, min(keep, valid), dim=1, largest=True, sorted=False)
            rows = rows + offset
            if best_scores is not None:
                values = torch.cat((best_scores, values), dim=1)
                rows = torch.cat((best_rows, rows), dim=1)
                values, pick = torch.topk(values, min(keep, values.shape[1]), dim=1, largest=True, sorted=False)
                rows = torch.gather(rows, 1, pick)
            best_scores, best_rows = values, rows
            offset += valid
        # Keep the k best, smallest rows first among exact ties; then list ties by descending row.
        best_scores, best_rows = order_by(best_scores, best_rows, descending_rows=False)
        best_scores, best_rows = order_by(best_scores[:, :k], best_rows[:, :k], descending_rows=True)
        return best_scores.cpu().numpy(), best_rows.cpu().numpy()


def read_header(path, rows, dimension, expected_bytes):
    with Path(path).open("rb") as stream:
        raw = stream.read(HEADER.size)
    fourcc, d, ntotal, _, _, trained, metric, floats = HEADER.unpack(raw)
    size = Path(path).stat().st_size
    if (fourcc != b"IxFI" or d != dimension or ntotal != rows or trained != 1 or metric != 0
            or floats != rows * dimension or size != expected_bytes or size != HEADER.size + 4 * floats):
        raise ValueError("Unexpected IndexFlatIP serialization header")
    return {"fourcc": fourcc.decode(), "dimension": d, "ntotal": ntotal, "is_trained": True,
            "metric_type": metric, "float_count": floats, "payload_offset_bytes": HEADER.size}


def load_to_device(path, rows, dimension, device):
    stage = torch.empty((STAGE_ROWS, dimension), dtype=torch.float32, pin_memory=device.type == "cuda")
    view = stage.numpy()
    chunks, valid_rows = [], []
    with Path(path).open("rb", buffering=0) as stream:
        stream.seek(HEADER.size)
        for first in range(0, rows, GPU_CHUNK_ROWS):
            count = min(GPU_CHUNK_ROWS, rows - first)
            chunk = torch.empty((GPU_CHUNK_ROWS, dimension), dtype=torch.float32, device=device)
            chunk[count:].zero_()
            for start in range(0, count, STAGE_ROWS):
                n = min(STAGE_ROWS, count - start)
                buffer = memoryview(view[:n]).cast("B")
                filled = 0
                while filled < len(buffer):
                    got = stream.readinto(buffer[filled:])
                    if not got:
                        raise EOFError("Index payload ended early")
                    filled += got
                chunk[start:start + n].copy_(stage[:n])
            chunks.append(chunk)
            valid_rows.append(count)
        if stream.read(1):
            raise ValueError("Unexpected bytes after the index payload")
    sync(device)
    return chunks, valid_rows


def validate_device_index(chunks, valid_rows, norm_squared):
    finite, worst = True, 0.0
    for chunk, valid in zip(chunks, valid_rows):
        for start in range(0, valid, STAGE_ROWS):
            part = chunk[start:min(start + STAGE_ROWS, valid)]
            finite = finite and bool(torch.isfinite(part).all())
            norms = torch.einsum("ij,ij->i", part, part)
            worst = max(worst, float((norms - norm_squared).abs().max()))
    return finite, worst


def load_cpu_references(ex, exact_dir, datasets):
    references = {}
    for name, data in datasets.items():
        folder = exact_dir / name
        meta = read_json(folder / "reference.json")
        path = folder / "full-reference.npz"
        if sha256_file(path) != meta["files"]["full-reference.npz"]["sha256"]:
            raise RuntimeError("Job 7164446 full reference hash differs: " + name)
        if meta["query_ids"] != [q.query_id for q in data["queries"]] or meta["depth"] != data["depth"]:
            raise RuntimeError("Job 7164446 reference order or depth differs: " + name)
        with np.load(path, allow_pickle=False) as arrays:
            arrays = {key: arrays[key] for key in ("deep_scores", "deep_rows", "scores", "rows")}
        records = json_lines(folder / "fresh-records.jsonl")
        if [r["query_id"] for r in records] != meta["query_ids"]:
            raise RuntimeError("Job 7164446 fresh-record order differs: " + name)
        references[name] = {**arrays, "records": records, "reference_sha256": sha256_file(path),
                            "records_sha256": sha256_file(folder / "fresh-records.jsonl")}
    return references


def sanity_check(index, data, reference):
    vectors = np.asarray(data["vectors"][:SANITY_QUERIES])
    scores, rows = index.search(vectors, data["depth"])
    agree = int(np.sum(rows[:, 0] == reference["deep_rows"][:SANITY_QUERIES, 0]))
    result = {"queries": SANITY_QUERIES, "top1_row_agreement": agree,
              "top1_score_max_abs_difference": float(np.max(np.abs(scores[:, 0] - reference["deep_scores"][:SANITY_QUERIES, 0])))}
    if agree < SANITY_MIN_TOP1:
        raise RuntimeError("GPU top-1 rows disagree with CPU exact; index payload may be misread: " + json.dumps(result))
    return result


def compare_cpu(ex, gpu_folder, reference):
    with np.load(gpu_folder / "full-reference.npz", allow_pickle=False) as arrays:
        gpu = {key: arrays[key] for key in ("deep_scores", "deep_rows", "scores", "rows")}
    records = json_lines(gpu_folder / "fresh-records.jsonl")
    for key in gpu:
        if gpu[key].shape != reference[key].shape:
            raise RuntimeError("GPU/CPU reference shapes differ: " + key)
    counts = {key: 0 for key in ("deep_order", "deep_set", "top20_order", "top20_set",
                                 "agreement_score", "route", "retrieval_coordinates")}
    mismatches = []
    for i, (fresh, cpu) in enumerate(zip(records, reference["records"])):
        if fresh["query_id"] != cpu["query_id"]:
            raise RuntimeError("GPU/CPU record order differs")
        reasons = []
        if not np.array_equal(gpu["deep_rows"][i], reference["deep_rows"][i]):
            reasons.append("deep_order")
        if set(gpu["deep_rows"][i].tolist()) != set(reference["deep_rows"][i].tolist()):
            reasons.append("deep_set")
        if not np.array_equal(gpu["rows"][i], reference["rows"][i]):
            reasons.append("top20_order")
        if set(gpu["rows"][i].tolist()) != set(reference["rows"][i].tolist()):
            reasons.append("top20_set")
        for key, label in (("score", "agreement_score"), ("route", "route"), ("retrieval", "retrieval_coordinates")):
            if fresh[key] != cpu[key]:
                reasons.append(label)
        for reason in reasons:
            counts[reason] += 1
        if reasons:
            mismatches.append({"manifest_row": fresh["manifest_row"], "query_id": fresh["query_id"],
                "reasons": reasons, "gpu_route": fresh["route"], "cpu_route": cpu["route"],
                "gpu_score": fresh["score"], "cpu_score": cpu["score"],
                "deep_score_max_abs_difference": float(np.max(np.abs(gpu["deep_scores"][i] - reference["deep_scores"][i]))),
                "cpu_adjacent_near_ties": int(np.sum(np.abs(np.diff(reference["deep_scores"][i])) <= ex.ATOL))})
    return {"queries": len(records), "mismatch_counts": counts, "mismatch_queries": len(mismatches),
            "routes_retrieval_gpu": sum(r["route"] == "retrieval" for r in records),
            "routes_retrieval_cpu": sum(r["route"] == "retrieval" for r in reference["records"]),
            "deep_score_max_abs_difference": float(np.max(np.abs(gpu["deep_scores"] - reference["deep_scores"]))),
            "routing_equivalent": counts["route"] == 0 and counts["retrieval_coordinates"] == 0 and counts["agreement_score"] == 0,
            "mismatches": mismatches,
            "note": "Reference batch 64 on both sides. Ordered IDs are strict; near-tie reorderings are reported, not waived."}


def grouped(path, offset_key, fields, skip_first=False):
    groups = {}
    for record in json_lines(path):
        groups.setdefault(int(record["batch_size"]), []).append(record)
    result = {}
    for size, records in sorted(groups.items()):
        result[size] = {}
        for scope, limit in SCOPES:
            chosen = [r for r in records if r[offset_key] < limit and not (skip_first and r[offset_key] == 0)]
            n = sum(int(r["count"]) for r in chosen)
            result[size][scope] = ({"queries": n, **{key: sum(float(r[key]) for r in chosen) / n for key in fields}}
                                   if n else None)
    return result


def search_phase(root, out, ex, exact_dir, device):
    folder = out / "gpu-search"
    folder.mkdir()
    started = time.perf_counter()
    datasets = ex.prepare_inputs(root, folder)
    ex.verify_hash(out / "g3_search_snapshot.py", G3_SNAPSHOT_SHA, "historical exclusion source")
    historical = ex.load_historical(out / "g3_search_snapshot.py")
    references = load_cpu_references(ex, exact_dir, datasets)
    index_path = root / "data/g3/g3.index"
    header = read_header(index_path, ex.INDEX_ROWS, ex.DIMENSION, ex.INDEX_BYTES)
    metadata_path = root / "data/mp16pro/metadata/MP16_Pro_filtered.csv"
    before = time.perf_counter()
    ex.verify_hash(metadata_path, ex.METADATA_SHA, "full index metadata")
    metadata_hash_s = time.perf_counter() - before
    before = time.perf_counter()
    ex.verify_hash(index_path, ex.INDEX_SHA, "full exact index")
    index_hash_s = time.perf_counter() - before
    torch.cuda.reset_peak_memory_stats()
    before = time.perf_counter()
    chunks, valid_rows = load_to_device(index_path, ex.INDEX_ROWS, ex.DIMENSION, device)
    load_s = time.perf_counter() - before
    norm_squared = float(datasets["im2gps3k"]["spec"].norm_squared)
    finite, worst = validate_device_index(chunks, valid_rows, norm_squared)
    if not finite:
        raise RuntimeError("Non-finite values in the device index")
    index = GpuExactIP(chunks, valid_rows, ex.DIMENSION)
    write_json(folder / "index-load.json", {"sha256": ex.INDEX_SHA, "header": header,
        "index_hash_wall_s": index_hash_s, "device_load_wall_s": load_s, "dtype": "float32",
        "chunk_rows": GPU_CHUNK_ROWS, "chunks": len(chunks), "valid_rows": valid_rows,
        "padded_rows": len(chunks) * GPU_CHUNK_ROWS - sum(valid_rows), "tie_margin": TIE_MARGIN,
        "payload_bytes": 4 * header["float_count"],
        "norm_squared_expected": norm_squared, "norm_squared_max_abs_deviation": worst,
        "gpu_memory_after_load": gpu_memory(), "host_memory": ex.memory(),
        "load_cache_state": "Full index hash scan precedes the device load; not a cold-storage load"})
    before = time.perf_counter()
    metadata = ex.Metadata.from_csv(metadata_path)
    metadata_load_s = time.perf_counter() - before
    if len(metadata) != ex.INDEX_ROWS:
        raise RuntimeError("Metadata count differs from the exact corpus")
    for name, data in datasets.items():
        depth = historical["exclusion_depth"](
            [q.photo_id for q in data["queries"]], [q.photographer for q in data["queries"]],
            metadata.photo_ids, metadata.photographers)
        if depth != data["depth"]:
            raise RuntimeError("Historical dataset-wide search depth differs: " + name)
    write_json(folder / "metadata-load.json", {"sha256": ex.METADATA_SHA, "rows": len(metadata),
        "hash_wall_s": metadata_hash_s, "load_wall_s": metadata_load_s, "memory": ex.memory()})
    sanity = sanity_check(index, datasets["im2gps3k"], references["im2gps3k"])
    write_json(folder / "sanity.json", sanity)
    write_json(folder / "study-manifest.json", {"seed": ex.SEED, "timing_sample_count_per_dataset": ex.SAMPLE_COUNT,
        "condition_plan": ex.condition_plan(), "batch_sizes": list(ex.BATCH_SIZES),
        "repeats_by_batch_size": ex.REPEATS, "warmup_batches_per_condition": ex.WARMUPS,
        "reference_batch_size": ex.REFERENCE_BATCH, "atol": ex.ATOL, "rtol": ex.RTOL,
        "search": "torch.mm FP32 (TF32 disabled) over equal-shape device chunks; per-chunk top-(k+64) merged; "
                  "exact ties keep the smallest rows and list them by descending row, as FAISS 1.13 IndexFlatIP",
        "design_source": "Unchanged job 7164446 measurement module; only index.search is replaced"})
    measured = ex.run_measurements(index, metadata, datasets, historical, folder)
    reconciliation = {name: compare_cpu(ex, folder / name, references[name]) for name in datasets}
    write_json(folder / "cpu-exact-reconciliation.json", reconciliation)
    timing = {}
    for name in datasets:
        timing[name] = {
            "gpu": grouped(folder / name / "batches.jsonl", "sample_offset", ("batch_wall_s", "search_s")),
            "cpu_exact_7164446": grouped(exact_dir / name / "batches.jsonl", "sample_offset", ("batch_wall_s", "search_s"))}
    write_json(folder / "timing-summary.json", {"datasets": timing,
        "units": "seconds per query: summed batch wall or search phase divided by measured queries",
        "downstream": "batch_wall_s minus search_s: exclusion, metadata, signals, scoring, routing and instrumentation"})
    peak = gpu_memory()
    del index, chunks, metadata
    gc.collect()
    torch.cuda.empty_cache()
    return {"wall_s": time.perf_counter() - started, "sanity": sanity, "gpu_memory_peak": peak,
            "frozen_task4_reconciliation": measured["reconciliation"],
            "frozen_coverage_applicable": measured["frozen_coverage_applicable"],
            "repeated_shape_consistent": measured["repeated_shape_consistent"],
            "cpu_exact_reconciliation": {name: {k: v for k, v in result.items() if k != "mismatches"}
                                         for name, result in reconciliation.items()},
            "timing": timing}


# -------------------------------------------------------------------------- embedding

class TimingImages(torch.utils.data.Dataset):
    """Identical decode/processor steps to the job 7162800 measurement, run in loader workers."""

    def __init__(self, paths, processor):
        self.paths, self.processor = [str(path) for path in paths], processor

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        with Image.open(self.paths[index]) as image:
            image.load()
            rgb = image if image.mode == "RGB" else image.convert("RGB")
            try:
                return self.processor(images=rgb, return_tensors="pt")["pixel_values"].reshape(3, 224, 224)
            finally:
                if rgb is not image:
                    rgb.close()


def worker_init(_):
    torch.set_num_threads(1)


def make_loader(dataset, size, device):
    workers = EMBED_WORKERS
    return torch.utils.data.DataLoader(dataset, batch_size=size, shuffle=False, drop_last=False,
        num_workers=workers, pin_memory=device.type == "cuda",
        prefetch_factor=EMBED_PREFETCH if workers else None, persistent_workers=False,
        timeout=LOADER_TIMEOUT_S if workers else 0, worker_init_fn=worker_init if workers else None)


def pipelined_pass(model, embed_batch, dataset, size, device):
    """One pass in fixed order. Worker startup is timed separately; pipeline fill is included."""
    created = time.perf_counter()
    iterator = iter(make_loader(dataset, size, device))
    ready = time.perf_counter()
    sync(device)
    batches, outputs, offset = [], [], 0
    start = time.perf_counter()
    while True:
        before = time.perf_counter()
        try:
            cpu = next(iterator)
        except StopIteration:
            break
        received = time.perf_counter()
        gpu = cpu.to(device, non_blocking=True)
        sync(device)
        transferred = time.perf_counter()
        with torch.no_grad():
            output = embed_batch(model, gpu)
        sync(device)
        embedded = time.perf_counter()
        vectors = output.cpu().numpy().astype(np.float32, copy=False)
        finished = time.perf_counter()
        batches.append({"sample_offset": offset, "count": int(len(vectors)),
                        "wait_for_loader_s": received - before, "host_to_device_s": transferred - received,
                        "model_s": embedded - transferred, "device_to_host_s": finished - embedded,
                        "batch_wall_s": finished - before})
        outputs.append(vectors)
        offset += len(vectors)
    pass_wall = time.perf_counter() - start
    del iterator
    return np.concatenate(outputs), batches, {"worker_startup_s": ready - created, "pass_wall_s": pass_wall}


def embed_condition_plan():
    """Same rotation/reversal design as job 7162800's embedding sweep."""
    sizes = (1, 2, 4, 8, 16, 32, 64)
    repeats = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
    plan = []
    for repeat in range(max(repeats.values())):
        active = [size for size in sizes if repeat < repeats[size]]
        if repeat % 2:
            active.reverse()
        shift = repeat % len(active)
        active = active[shift:] + active[:shift]
        for size in active:
            names = list(DATASETS)
            if (repeat + sizes.index(size)) % 2:
                names.reverse()
            for name in names:
                plan.append({"condition": len(plan), "dataset": name, "repeat": repeat, "batch_size": size})
    return plan


def check_vectors(actual, expected, ex):
    return {"max_abs_difference": float(np.max(np.abs(actual - expected))),
            "finite": bool(np.isfinite(actual).all()),
            "consistent": bool(np.isfinite(actual).all() and np.allclose(actual, expected, atol=ex.ATOL, rtol=ex.RTOL))}


def embedding_preflight(root, out, ex):
    embed = root / ex.EMBED_REL
    provenance = read_json(embed / "provenance.json")
    g3_sources = {str(path.relative_to(root / "g3-code")): sha256_file(path)
                  for path in sorted((root / "g3-code").rglob("*.py"))}
    if g3_sources != provenance["g3_python_sources"]:
        raise RuntimeError("G3 Python source tree differs from job 7162800")
    expected = dict(line.split(maxsplit=1)[::-1]
                    for line in (out / "expected-checksums.sha256").read_text().splitlines() if line.strip())
    checkpoint = sha256_file(root / "data/g3/g3.pth")
    if checkpoint != expected["g3/g3.pth"] or checkpoint != provenance["checkpoint_sha256"]:
        raise RuntimeError("G3 checkpoint differs from the pinned checksum")
    if sha256_file(out / "g3_search_snapshot.py") != provenance["files"]["embedding_source"]["sha256"]:
        raise RuntimeError("Embedding source differs from job 7162800")
    completion = read_json(root / "results/task5/assets-7158886/completion.json")
    clip_ref = root / "hf/hub/models--openai--clip-vit-large-patch14/refs/main"
    if clip_ref.read_text().strip() != completion["clip_revision"]:
        raise RuntimeError("CLIP cache reference differs from the staged revision")
    samples = {}
    for name in DATASETS:
        selection_path = embed / name / "selection.json"
        if sha256_file(selection_path) != ex.CONFIG[name]["selection_sha256"]:
            raise RuntimeError("Embedding selection receipt differs: " + name)
        selection = read_json(selection_path)
        rows = selection["timing_rows"]
        paths = []
        for row in rows:
            record = selection["images"][row]
            path = root / "data/task4-images-7147482" / name / record["filename"]
            if record["manifest_row"] != row or sha256_file(path) != record["sha256"]:
                raise RuntimeError("Timing image identity differs: " + name)
            paths.append(path)
        array = embed / name / ("E_g3_" + name + ".npy")
        if sha256_file(array) != ex.CONFIG[name]["array_sha256"]:
            raise RuntimeError("Saved embedding array differs: " + name)
        vectors = np.load(array, mmap_mode="r", allow_pickle=False)
        samples[name] = {"rows": rows, "paths": paths, "reference": np.asarray(vectors[rows], dtype=np.float32)}
    return samples


def embedding_phase(root, out, ex, exact_dir, device):
    folder = out / "embedding"
    folder.mkdir()
    started = time.perf_counter()
    samples = embedding_preflight(root, out, ex)
    spec = importlib.util.spec_from_file_location("gpu_exact_g3", out / "g3_search_snapshot.py")
    g3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g3)
    torch.cuda.reset_peak_memory_stats()
    before = time.perf_counter()
    model = g3.load_model(str(root / "g3-code"), str(root / "data/g3/g3.pth"), "cuda")
    sync(device)
    if any(parameter.dtype != torch.float32 for parameter in model.parameters()):
        raise RuntimeError("Expected FP32 model parameters")
    write_json(folder / "model-load.json", {"wall_s": time.perf_counter() - before, "gpu_memory": gpu_memory()})
    datasets = {name: TimingImages(samples[name]["paths"], model.vision_processor) for name in DATASETS}
    plan = embed_condition_plan()
    write_json(folder / "study-manifest.json", {"condition_plan": plan, "loader_workers": EMBED_WORKERS,
        "prefetch_factor": EMBED_PREFETCH, "pin_memory": True, "main_torch_threads": torch.get_num_threads(),
        "warmup": "One untimed pipelined pass over the first two batches per condition, new workers each pass",
        "measured": "One pipelined pass over all 512 sample images per condition; worker startup timed separately",
        "dtype": "float32", "matmul_tf32": False, "cudnn_tf32": True, "cudnn_benchmark": False})
    reports = []
    for condition in plan:
        name, size = condition["dataset"], condition["batch_size"]
        sample = samples[name]
        warm = torch.utils.data.Subset(datasets[name], list(range(2 * size)))
        vectors, _, warm_meta = pipelined_pass(model, g3.embed_batch, warm, size, device)
        warm_check = check_vectors(vectors, sample["reference"][:2 * size], ex)
        append_json(folder / "warmups.jsonl", {**condition, **warm_meta, **warm_check})
        if not warm_check["consistent"]:
            raise RuntimeError("Warmup embeddings differ from the saved FP32 arrays")
        torch.cuda.reset_peak_memory_stats()
        vectors, batches, meta = pipelined_pass(model, g3.embed_batch, datasets[name], size, device)
        for batch in batches:
            first = batch["sample_offset"]
            check = check_vectors(vectors[first:first + batch["count"]],
                                  sample["reference"][first:first + batch["count"]], ex)
            append_json(folder / "batches.jsonl", {**condition, **batch, **check})
            if not check["consistent"]:
                raise RuntimeError("Measured embeddings differ from the saved FP32 arrays")
        report = {**condition, **meta, "images": int(len(vectors)),
                  "amortized_batch_wall_s_per_image": sum(b["batch_wall_s"] for b in batches) / len(vectors),
                  "gpu_memory": gpu_memory()}
        append_json(folder / "conditions.jsonl", report)
        reports.append(report)
        print("EMBED CONDITION", condition["condition"], name, size,
              "%.4f s/image" % report["amortized_batch_wall_s_per_image"], flush=True)
    fields = ("batch_wall_s", "wait_for_loader_s", "host_to_device_s", "model_s", "device_to_host_s")
    timing = {}
    for name in DATASETS:
        records = [r for r in json_lines(folder / "batches.jsonl") if r["dataset"] == name]
        path = folder / ("batches-" + name + ".jsonl")
        for record in records:
            append_json(path, record)
        timing[name] = {"pipelined": grouped(path, "sample_offset", fields),
                        "pipelined_excluding_first_batch": grouped(path, "sample_offset", fields, skip_first=True),
                        "sequential_7162800": grouped(root / ex.EMBED_REL / name / "batches.jsonl", "offset",
                                                      ("batch_wall_s", "prepare_s", "model_s"))}
    write_json(folder / "timing-summary.json", {"datasets": timing,
        "units": "seconds per image: summed batch wall or phase divided by measured images",
        "pipelined_scope": "Includes waiting for loader output and pipeline fill; excludes worker startup"})
    del model
    gc.collect()
    torch.cuda.empty_cache()
    return {"wall_s": time.perf_counter() - started, "conditions": len(reports), "timing": timing}


# ------------------------------------------------------------------------------ summary

def write_cost_inputs(out, phases):
    search = phases.get("search", {}).get("timing", {})
    embedding = phases.get("embedding", {}).get("timing", {})
    columns = ["dataset", "batch_size", "scope",
               "cpu_exact_retrieval_s_per_query", "cpu_exact_search_s_per_query",
               "gpu_retrieval_s_per_query", "gpu_search_s_per_query", "gpu_downstream_s_per_query",
               "embedding_sequential_s_per_query", "embedding_pipelined_s_per_query",
               "embedding_pipelined_steady_s_per_query", "embedding_loader_wait_s_per_query",
               "embedding_model_s_per_query"]

    def value(tree, *keys):
        for key in keys:
            if not isinstance(tree, dict) or key not in tree or tree[key] is None:
                return ""
            tree = tree[key]
        return tree

    with (out / "cost-inputs.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for name in DATASETS:
            for size in (1, 2, 4, 8, 16, 32, 64):
                for scope, _ in SCOPES:
                    gpu_wall = value(search, name, "gpu", size, scope, "batch_wall_s")
                    gpu_search = value(search, name, "gpu", size, scope, "search_s")
                    writer.writerow([name, size, scope,
                        value(search, name, "cpu_exact_7164446", size, scope, "batch_wall_s"),
                        value(search, name, "cpu_exact_7164446", size, scope, "search_s"),
                        gpu_wall, gpu_search,
                        gpu_wall - gpu_search if gpu_wall != "" and gpu_search != "" else "",
                        value(embedding, name, "sequential_7162800", size, scope, "batch_wall_s"),
                        value(embedding, name, "pipelined", size, scope, "batch_wall_s"),
                        value(embedding, name, "pipelined_excluding_first_batch", size, scope, "batch_wall_s"),
                        value(embedding, name, "pipelined", size, scope, "wait_for_loader_s"),
                        value(embedding, name, "pipelined", size, scope, "model_s")])


def main(root, out):
    started = time.perf_counter()
    if sys.version_info[:2] != (3, 9) or Path(sys.prefix).resolve() != (root / "env").resolve():
        raise RuntimeError("Use the verified G3 Python 3.9 environment")
    packages = {name: version(name) for name in PACKAGES}
    if packages != PACKAGES:
        raise RuntimeError("Packages differ from the verified Task 5 environment: " + json.dumps(packages))
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1 or "A40" not in torch.cuda.get_device_name(0):
        raise RuntimeError("Expected exactly one visible A40")
    ex, exact_dir = load_exact_module(root, out)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = True
    torch.backends.cudnn.benchmark = False
    torch.set_float32_matmul_precision("highest")
    torch.set_num_threads(1)
    torch.manual_seed(ex.SEED)
    device = torch.device("cuda")
    torch.zeros(1, device=device).add_(1)
    sync(device)
    cpu_model = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                      if line.startswith("model name")), "unknown")
    runtime = {"python": sys.version.split()[0], "packages": packages, "torch_cuda_build": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0), "gpu_total_bytes": torch.cuda.get_device_properties(0).total_memory,
        "gpu_identity_scope": "CUDA-visible device ordinal 0; no host GPU ordinal or UUID claim",
        "cpu_model": cpu_model, "available_cpu_count": len(os.sched_getaffinity(0)),
        "allocated_cpu_cores": int(os.environ.get("SLURM_CPUS_PER_TASK", "0")),
        "allocated_host_memory_mib": int(os.environ.get("SLURM_MEM_PER_NODE", "0")),
        "matmul_tf32": False, "cudnn_tf32": True, "float32_matmul_precision": "highest",
        "main_torch_threads": torch.get_num_threads(), "embedding_loader_workers": EMBED_WORKERS,
        "exact_module_sha256": EXACT_MODULE_SHA, "measurement_source_sha256": sha256_file(__file__),
        "source_hashes": {str(p.relative_to(out / "code")): sha256_file(p) for p in sorted((out / "code").rglob("*.py"))}}
    write_json(out / "runtime.json", runtime)
    phases = {}
    for name, function in (("search", search_phase), ("embedding", embedding_phase)):
        try:
            phases[name] = {"status": "passed", **function(root, out, ex, exact_dir, device)}
            print("PHASE PASSED", name, flush=True)
        except Exception as error:
            phases[name] = {"status": "failed", "error_class": type(error).__name__, "message": str(error)}
            print("PHASE FAILED", name, type(error).__name__, error, flush=True)
        gc.collect()
        torch.cuda.empty_cache()
    write_cost_inputs(out, phases)
    write_json(out / "summary.json", {"phases": phases, "runtime": runtime,
        "main_wall_s": time.perf_counter() - started, "utc": datetime.now(timezone.utc).isoformat(),
        "limits": [
            "Addendum to Task 5; frozen Task 2-5 results are unchanged and remain the reported evaluation",
            "Exact search on GPU: neighbours can differ from CPU FAISS only through floating-point summation order and ties",
            "Routes and coordinates are compared with CPU job 7164446; geolocation accuracy is not re-evaluated here",
            "Search timing includes query upload, top-k and result download; GPU index residency is not charged by the elastic cost model",
            "Embedding pipelining changes only scheduling; FP32 weights, preprocessing and vectors are unchanged",
            "Pipelined embedding times include loader waits and pipeline fill but exclude worker startup",
            "Separate stages, not a single end-to-end serving run; VLM stage times still come from job 7163423",
            "Allocated GPU time is not active GPU time; no PACE price or dollar saving is asserted"]})
    if any(phase["status"] != "passed" for phase in phases.values()):
        raise SystemExit("One or more phases failed; see summary.json")
    print("TASK5 GPU EXACT ADDENDUM COMPLETE", flush=True)


# ----------------------------------------------------------------------------- standalone

# Index-only smoke test (added 2026-11-20) for an account without the Task 4/5 job outputs.
# It reuses the loader, GpuExactIP and summary helpers above, with rows of the index as
# queries. Values copy the repository copy of job 7164446's module (task5_exact_full.py) and
# scripts/pace/checksums.sha256. The two depths are that job's dataset-wide search depths.
STANDALONE = {
    "index_sha256": "e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861",
    "rows": 4122119, "dimension": 2304, "index_bytes": 37989448749, "norm_squared": 3.0,
    "seed": 20261118, "sample_count": 512, "batch_sizes": (1, 2, 4, 8, 16, 32, 64),
    "repeats": {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}, "warmups": 2,
    "reference_batch": 64, "depths": {"im2gps3k": 20, "yfcc4k": 220},
    "faiss_queries": 128, "atol": 5e-5}


def standalone_plan(config):
    """Job 7164446's rotation/reversal plan, with its two datasets replaced by their search depths."""
    base = [(name, size) for size in config["batch_sizes"] for name in config["depths"]]
    plan = []
    for repeat in range(max(config["repeats"].values())):
        rotated = base[repeat % len(base):] + base[:repeat % len(base)]
        if repeat % 2:
            rotated.reverse()
        for name, size in rotated:
            if repeat < config["repeats"][size]:
                plan.append({"condition_id": len(plan), "cpu_counterpart": name,
                             "depth": config["depths"][name], "batch_size": size, "repeat": repeat})
    return plan


def read_index_rows(path, positions, rows, dimension):
    payload = np.memmap(path, dtype="<f4", mode="r", offset=HEADER.size, shape=(rows, dimension))
    selected = np.array(payload[np.asarray(positions)], dtype=np.float32)
    del payload
    return selected


def search_all(index, queries, depth, batch):
    """Works for GpuExactIP and a FAISS index alike."""
    scores, rows = [], []
    for first in range(0, len(queries), batch):
        s, r = index.search(queries[first:first + batch], depth)
        scores.append(s)
        rows.append(r)
    return np.concatenate(scores), np.concatenate(rows)


def self_retrieval(positions, scores, rows, atol):
    """Each query is an index row, so it should be its own best match unless an exact duplicate ties."""
    counts = {"self_top1": 0, "self_tied_with_top1": 0, "self_within_depth": 0}
    for i, row in enumerate(positions):
        hits = np.flatnonzero(rows[i] == row)
        if hits.size:
            counts["self_within_depth"] += 1
            counts["self_top1"] += int(hits[0] == 0)
            counts["self_tied_with_top1"] += int(abs(float(scores[i, hits[0]]) - float(scores[i, 0])) <= atol)
    return {"queries": len(positions), "depth": int(rows.shape[1]), **counts}


def compare_rows(gpu_scores, gpu_rows, cpu_scores, cpu_rows, positions, atol):
    mismatches = []
    for i in range(len(gpu_rows)):
        if not np.array_equal(gpu_rows[i], cpu_rows[i]):
            mismatches.append({"sample_position": i, "query_row": int(positions[i]),
                "same_set": set(gpu_rows[i].tolist()) == set(cpu_rows[i].tolist()),
                "first_differing_rank": int(np.flatnonzero(gpu_rows[i] != cpu_rows[i])[0]),
                "faiss_adjacent_near_ties": int(np.sum(np.abs(np.diff(cpu_scores[i])) <= atol))})
    return {"queries": len(gpu_rows), "depth": int(gpu_rows.shape[1]),
            "ordered_mismatch_queries": len(mismatches),
            "set_mismatch_queries": sum(not m["same_set"] for m in mismatches),
            "top1_mismatch_queries": int(np.sum(gpu_rows[:, 0] != cpu_rows[:, 0])),
            "score_max_abs_difference": float(np.max(np.abs(gpu_scores - cpu_scores))),
            "equivalent": not mismatches, "mismatches": mismatches}


def standalone_gpu_phase(index_path, out, device, config, positions, queries):
    started = time.perf_counter()
    cuda = device.type == "cuda"
    if cuda:
        torch.cuda.reset_peak_memory_stats()
    before = time.perf_counter()
    chunks, valid_rows = load_to_device(index_path, config["rows"], config["dimension"], device)
    load_s = time.perf_counter() - before
    finite, worst = validate_device_index(chunks, valid_rows, config["norm_squared"])
    if not finite:
        raise RuntimeError("Non-finite values in the device index")
    index = GpuExactIP(chunks, valid_rows, config["dimension"])
    write_json(out / "index-load.json", {"device_load_wall_s": load_s, "dtype": "float32",
        "chunk_rows": GPU_CHUNK_ROWS, "chunks": len(chunks), "valid_rows": valid_rows,
        "padded_rows": len(chunks) * GPU_CHUNK_ROWS - sum(valid_rows), "tie_margin": TIE_MARGIN,
        "norm_squared_expected": config["norm_squared"], "norm_squared_max_abs_deviation": worst,
        "gpu_memory_after_load": gpu_memory() if cuda else None,
        "load_cache_state": "Full index hash scan precedes the device load; not a cold-storage load"})
    # Batch-64 reference pass first, as job 7164446 did; it also warms up cuBLAS.
    references = {}
    for name, depth in config["depths"].items():
        before = time.perf_counter()
        scores, rows = search_all(index, queries, depth, config["reference_batch"])
        references[name] = {"scores": scores, "rows": rows, "wall_s": time.perf_counter() - before}
    with (out / "gpu-reference.npz").open("xb") as stream:
        np.savez(stream, index_rows=np.asarray(positions), **{name + "_" + key: references[name][key]
                 for name in references for key in ("scores", "rows")})
    retrieval = {name: self_retrieval(positions, ref["scores"], ref["rows"], config["atol"])
                 for name, ref in references.items()}
    write_json(out / "self-retrieval.json", retrieval)
    differing = {name: 0 for name in config["depths"]}
    for condition in standalone_plan(config):
        name, depth, size = condition["cpu_counterpart"], condition["depth"], condition["batch_size"]
        for warm in range(config["warmups"]):
            index.search(queries[warm * size:(warm + 1) * size], depth)
        total = 0.0
        for first in range(0, len(queries), size):
            batch = queries[first:first + size]
            before = time.perf_counter()
            _, rows = index.search(batch, depth)
            search_s = time.perf_counter() - before
            changed = int(np.sum(np.any(rows != references[name]["rows"][first:first + len(batch)], axis=1)))
            differing[name] += changed
            total += search_s
            append_json(out / ("batches-" + name + ".jsonl"), {**condition, "sample_offset": first,
                "count": int(len(batch)), "search_s": search_s, "rows_differ_from_batch64_reference": changed})
        print("SEARCH CONDITION", condition["condition_id"], "depth", depth, "batch", size,
              "%.6f s/query" % (total / len(queries)), flush=True)
    timing = {name: grouped(out / ("batches-" + name + ".jsonl"), "sample_offset", ("search_s",))
              for name in config["depths"]}
    write_json(out / "timing-summary.json", {"depths": config["depths"], "gpu_search": timing,
        "units": "seconds per query: summed search time divided by measured queries",
        "scope": "GpuExactIP.search only: query upload, matrix products, top-k merge, tie order and "
                 "result download; no exclusion, metadata, signals or routing"})
    with (out / "search-timing.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["cpu_counterpart", "depth", "batch_size", "scope", "queries", "gpu_search_s_per_query"])
        for name, depth in config["depths"].items():
            for size, scopes in timing[name].items():
                for scope, _ in SCOPES:
                    cell = scopes[scope]
                    writer.writerow([name, depth, size, scope] + ([cell["queries"], cell["search_s"]] if cell else ["", ""]))
    peak = gpu_memory() if cuda else None
    del index, chunks
    gc.collect()
    if cuda:
        torch.cuda.empty_cache()
    return {"wall_s": time.perf_counter() - started, "device_load_wall_s": load_s,
            "norm_squared_max_abs_deviation": worst, "gpu_memory_peak": peak,
            "self_retrieval": retrieval, "rows_differ_from_batch64_reference": differing,
            "timing": timing}, references


# FAISS runs in a child process that never imports torch, as in job 7164446: torch and the
# FAISS wheel each bundle an OpenMP runtime, and the two must not share a process.
FAISS_CHILD = '''"""FAISS IndexFlatIP reference for the standalone check (no torch in this process)."""
import json
import sys
import time

import faiss
import numpy as np

index_path, request_path, output_path = sys.argv[1:4]
with open(request_path) as stream:
    request = json.load(stream)
faiss.omp_set_num_threads(request["threads"])
before = time.perf_counter()
index = faiss.read_index(index_path)
read_s = time.perf_counter() - before
if (not isinstance(index, faiss.IndexFlatIP) or index.ntotal != request["rows"]
        or index.d != request["dimension"] or index.metric_type != faiss.METRIC_INNER_PRODUCT):
    raise SystemExit("FAISS did not read the expected IndexFlatIP")
queries = np.ascontiguousarray(np.load(request["queries"], allow_pickle=False), dtype=np.float32)
arrays, timing = {}, {}
for name, depth in request["depths"].items():
    scores, rows = [], []
    before = time.perf_counter()
    for first in range(0, len(queries), request["batch"]):
        s, r = index.search(queries[first:first + request["batch"]], depth)
        scores.append(s)
        rows.append(r)
    timing[name] = time.perf_counter() - before
    arrays[name + "_scores"], arrays[name + "_rows"] = np.concatenate(scores), np.concatenate(rows)
with open(output_path, "xb") as stream:
    np.savez(stream, **arrays)
print(json.dumps({"faiss_version": faiss.__version__, "faiss_threads": faiss.omp_get_max_threads(),
                  "read_index_wall_s": read_s, "search_wall_s": timing}))
'''


def standalone_faiss_phase(index_path, out, config, positions, queries, references, threads):
    started = time.perf_counter()
    folder = out / "faiss"
    folder.mkdir()
    count = config["faiss_queries"]
    with (folder / "queries.npy").open("xb") as stream:
        np.save(stream, queries[:count])
    with (folder / "faiss_reference.py").open("x") as stream:
        stream.write(FAISS_CHILD)
    write_json(folder / "request.json", {"queries": str(folder / "queries.npy"), "threads": threads,
        "rows": config["rows"], "dimension": config["dimension"], "depths": config["depths"],
        "batch": config["reference_batch"]})
    completed = subprocess.run([sys.executable, "-I", "-B", str(folder / "faiss_reference.py"), str(index_path),
                                str(folder / "request.json"), str(folder / "reference.npz")],
                               stdout=subprocess.PIPE, text=True, check=True)
    receipt = json.loads(completed.stdout.strip().splitlines()[-1])
    with np.load(folder / "reference.npz", allow_pickle=False) as arrays:
        cpu = {key: arrays[key] for key in arrays.files}
    results = {}
    for name in config["depths"]:
        reference = references[name]
        results[name] = {**compare_rows(reference["scores"][:count], reference["rows"][:count],
                                        cpu[name + "_scores"], cpu[name + "_rows"], positions[:count],
                                        config["atol"]),
                         "faiss_search_wall_s": receipt["search_wall_s"][name]}
    write_json(out / "faiss-comparison.json", {**receipt, "results": results,
        "note": "Batch 64 on both sides. Ordered IDs are strict; near-tie reorderings are reported, not waived. "
                "FAISS wall time uses this job's CPU allocation and is not comparable with job 7164446."})
    return {"wall_s": time.perf_counter() - started, "faiss_version": receipt["faiss_version"],
            "faiss_threads": receipt["faiss_threads"], "read_index_wall_s": receipt["read_index_wall_s"],
            "results": {name: {k: v for k, v in result.items() if k != "mismatches"}
                        for name, result in results.items()}}


def standalone_check(index_path, out, device, config, threads):
    header = read_header(index_path, config["rows"], config["dimension"], config["index_bytes"])
    before = time.perf_counter()
    actual = sha256_file(index_path)
    index = {"header": header, "sha256": actual, "hash_wall_s": time.perf_counter() - before,
             "matches_task5_index": actual == config["index_sha256"]}
    print("INDEX SHA256", "matches the Task 5 index" if index["matches_task5_index"]
          else "DIFFERS from the Task 5 index; results describe this file only", flush=True)
    positions = np.random.default_rng(config["seed"]).choice(config["rows"], config["sample_count"], replace=False)
    queries = read_index_rows(index_path, positions, config["rows"], config["dimension"])
    write_json(out / "study-manifest.json", {**config, "condition_plan": standalone_plan(config),
        "queries": "Rows of the index itself, chosen by numpy default_rng(seed).choice(rows, sample_count, "
                   "replace=False); listed in gpu-reference.npz as index_rows",
        "search": "torch.mm FP32 (TF32 disabled) over equal-shape device chunks; per-chunk top-(k+64) merged; "
                  "exact ties keep the smallest rows and list them by descending row, as FAISS 1.13 IndexFlatIP",
        "design_source": "Job 7164446's batch sizes, repeats, warmups, rotation and depths; no Task 4/5 inputs"})
    phases = {}
    try:
        result, references = standalone_gpu_phase(index_path, out, device, config, positions, queries)
        phases["gpu_search"] = {"status": "passed", **result}
        print("PHASE PASSED gpu_search", flush=True)
    except Exception as error:
        phases["gpu_search"] = {"status": "failed", "error_class": type(error).__name__, "message": str(error)}
        print("PHASE FAILED gpu_search", type(error).__name__, error, flush=True)
    if phases["gpu_search"]["status"] != "passed":
        phases["faiss_comparison"] = {"status": "skipped", "reason": "GPU search phase failed"}
    else:
        try:
            result = standalone_faiss_phase(index_path, out, config, positions, queries, references, threads)
            phases["faiss_comparison"] = {"status": "passed", **result}
            print("PHASE PASSED faiss_comparison", flush=True)
        except Exception as error:
            phases["faiss_comparison"] = {"status": "failed", "error_class": type(error).__name__,
                                          "message": str(error)}
            print("PHASE FAILED faiss_comparison", type(error).__name__, error, flush=True)
    return index, phases


def standalone_main(root, out):
    """Same environment checks and numerics as main(), with no Task 4/5 inputs."""
    started = time.perf_counter()
    if sys.version_info[:2] != (3, 9) or Path(sys.prefix).resolve() != (root / "env").resolve():
        raise RuntimeError("Use the verified G3 Python 3.9 environment")
    packages = {name: version(name) for name in PACKAGES}
    if packages != PACKAGES:
        raise RuntimeError("Packages differ from the verified Task 5 environment: " + json.dumps(packages))
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1 or "A40" not in torch.cuda.get_device_name(0):
        raise RuntimeError("Expected exactly one visible A40")
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    torch.set_num_threads(1)
    device = torch.device("cuda")
    torch.zeros(1, device=device).add_(1)
    sync(device)
    threads = int(os.environ.get("SLURM_CPUS_PER_TASK", "0")) or len(os.sched_getaffinity(0))
    cpu_model = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                      if line.startswith("model name")), "unknown")
    runtime = {"mode": "standalone", "python": sys.version.split()[0], "packages": packages,
        "torch_cuda_build": torch.version.cuda, "gpu": torch.cuda.get_device_name(0),
        "gpu_total_bytes": torch.cuda.get_device_properties(0).total_memory,
        "gpu_identity_scope": "CUDA-visible device ordinal 0; no host GPU ordinal or UUID claim",
        "cpu_model": cpu_model, "available_cpu_count": len(os.sched_getaffinity(0)),
        "allocated_cpu_cores": int(os.environ.get("SLURM_CPUS_PER_TASK", "0")),
        "allocated_host_memory_mib": int(os.environ.get("SLURM_MEM_PER_NODE", "0")),
        "matmul_tf32": False, "float32_matmul_precision": "highest", "faiss_threads": threads,
        "measurement_source_sha256": sha256_file(__file__)}
    write_json(out / "runtime.json", runtime)
    index, phases = standalone_check(root / "data/g3/g3.index", out, device, STANDALONE, threads)
    write_json(out / "summary.json", {"mode": "standalone",
        "label": "Index-only smoke test; not the Task 5 GPU exact addendum result",
        "index": index, "phases": phases, "runtime": runtime,
        "main_wall_s": time.perf_counter() - started, "utc": datetime.now(timezone.utc).isoformat(),
        "limits": [
            "Not the addendum result and not a replacement for it; frozen Task 2-5 results are unchanged",
            "Queries are 512 rows of the index itself, not Im2GPS3k or YFCC4k photos, so each query's own row is in the index",
            "Assumes search time depends on index size, depth and batch size rather than query content; not tested here",
            "No photographer exclusion, metadata lookup, signals or routing: downstream time and route equivalence need the full job",
            "FAISS comparison covers the first 128 sample queries per depth at batch 64",
            "No embedding phase and no VLM",
            "Allocated GPU time is not active GPU time; no PACE price or dollar saving is asserted"]})
    if any(phase["status"] != "passed" for phase in phases.values()):
        raise SystemExit("One or more standalone phases failed or were skipped; see summary.json")
    print("TASK5 GPU STANDALONE CHECK COMPLETE", flush=True)


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4) or sys.argv[3:] not in ([], ["standalone"]):
        raise SystemExit("usage: task5_gpu_exact.py ROOT OUT [standalone]")
    root, out = (Path(value).resolve() for value in sys.argv[1:3])
    try:
        (standalone_main if sys.argv[3:] else main)(root, out)
    except Exception as error:
        if out.is_dir() and not (out / "failure.json").exists():
            write_json(out / "failure.json", {"status": "failed", "type": type(error).__name__,
                "message": str(error), "utc": datetime.now(timezone.utc).isoformat(),
                "instruction": "Keep all outputs; inspect before retrying"})
        raise
GPU_PY
"$GEO_T5_ROOT/env/bin/python" -B "$GEO_T5_OUT/task5_gpu_exact.py" "$GEO_T5_ROOT" "$GEO_T5_OUT"
date -Is > "$GEO_T5_OUT/completed.txt"
echo "TASK5 GPU EXACT ADDENDUM COMPLETE"
