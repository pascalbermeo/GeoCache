#!/bin/bash
#SBATCH --job-name=geocache-cascade
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=results/cascade/logs/cascade-%j.out

# Staged end-to-end cascade on one A40 (README.md): stage 1 embeds and searches every
# photo live and routes it; its process exits; stage 2 starts vLLM and sends the routed
# photos, then every photo for the always-VLM baseline; stage 3 scores both.
# Pass DATASET (im2gps3k|yfcc4k) and MODE (throughput|serial). Supply any account and
# notification address on the sbatch command line; none is stored in this file.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit this file with sbatch; do not source it."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch code/scripts/pace/cascade/cascade.sbatch DATASET MODE"
    exit 1
fi
set -euo pipefail

if (( $# != 2 )); then
    echo "Pass DATASET (im2gps3k|yfcc4k) and MODE (throughput|serial)"
    exit 2
fi
GEO_DATASET="$1"
GEO_MODE="$2"
case "$GEO_DATASET" in im2gps3k|yfcc4k) ;; *) echo "Unknown dataset: $GEO_DATASET"; exit 2 ;; esac
case "$GEO_MODE" in throughput|serial) ;; *) echo "Unknown mode: $GEO_MODE"; exit 2 ;; esac
# Optional pilot: GEO_CASCADE_LIMIT=N processes only the first N manifest photos.
GEO_LIMIT_ARGS=()
GEO_SUFFIX=""
if [[ -n "${GEO_CASCADE_LIMIT:-}" ]]; then
    if [[ ! "$GEO_CASCADE_LIMIT" =~ ^[1-9][0-9]*$ ]]; then
        echo "GEO_CASCADE_LIMIT must be a positive integer"
        exit 2
    fi
    GEO_LIMIT_ARGS=(--limit "$GEO_CASCADE_LIMIT")
    GEO_SUFFIX="-pilot${GEO_CASCADE_LIMIT}"
fi

GEO_ROOT="$HOME/scratch/geocache"
GEO_REPO="$GEO_ROOT/code"
GEO_ENV_PY="$GEO_ROOT/env/bin/python"
GEO_VLM="$GEO_ROOT/task4-vlm"
GEO_VLM_PY="$GEO_VLM/env/bin/python"
GEO_CLIENT_PY="$GEO_ROOT/task4-client/env/bin/python"
GEO_MODEL="Qwen/Qwen3-VL-8B-Instruct"
: "${GEO_CASCADE_EXPECTED_COMMIT:?Export the checked-out commit before sbatch; see README.md}"
: "${GEO_CASCADE_IMAGES_DIR:?Export the staged Task 4 image folder; see README.md}"
: "${GEO_CASCADE_REFERENCE_DIR:?Export the Task 4 prepare folder; see README.md}"
for folder in "$GEO_CASCADE_IMAGES_DIR" "$GEO_CASCADE_REFERENCE_DIR"; do
    if [[ "$folder" != /* || ! -d "$folder" ]]; then
        echo "Input folders must be existing absolute paths."
        exit 2
    fi
done
test "$(git -C "$GEO_REPO" rev-parse HEAD)" = "$GEO_CASCADE_EXPECTED_COMMIT"
git -C "$GEO_REPO" diff --exit-code HEAD -- geocache scripts/pace/cascade scripts/pace/task5 tests
test -x "$GEO_ENV_PY"
test -x "$GEO_CLIENT_PY"
test -x "$GEO_VLM/env/bin/vllm"
test -f "$GEO_VLM/setup-manifest.json"
test -f "$GEO_CASCADE_IMAGES_DIR/verified.json"

GEO_OUT="$GEO_ROOT/results/cascade/${GEO_DATASET}-${GEO_MODE}${GEO_SUFFIX}-${SLURM_JOB_ID}"
mkdir "$GEO_OUT"
mkdir "$GEO_OUT/tmp"
cd "$GEO_OUT"
export PYTHONPATH="$GEO_REPO"
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$GEO_OUT/tmp"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
unset PYTHONHOME VLLM_USE_V1

stage() {
    printf '{"stage":"%s","event":"%s","unix_s":%s}\n' "$1" "$2" "$(date +%s.%N)" >> "$GEO_OUT/stages.jsonl"
}

echo "Repository commit: $(git -C "$GEO_REPO" rev-parse HEAD)"
echo "Dataset: $GEO_DATASET  Mode: $GEO_MODE"
echo "Inputs: images $(basename "$GEO_CASCADE_IMAGES_DIR"), reference $(basename "$GEO_CASCADE_REFERENCE_DIR")"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv | tee "$GEO_OUT/gpu.txt"
grep -q "A40" "$GEO_OUT/gpu.txt"

stage tests start
(
    cd "$GEO_REPO"
    "$GEO_ENV_PY" -B -m unittest discover -s tests -p 'test_cascade.py'
    "$GEO_CLIENT_PY" -B -m unittest discover -s tests -p 'test_cascade.py'
)
stage tests end
echo "CASCADE TESTS PASSED"

# Stage 1: live retrieval for every photo. The process exits, releasing the GPU.
stage retrieval start
HF_HOME="$GEO_ROOT/hf" HF_HUB_CACHE="$GEO_ROOT/hf/hub" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false CUBLAS_WORKSPACE_CONFIG=:4096:8 \
    "$GEO_ENV_PY" -B -m scripts.pace.cascade.retrieve --root "$GEO_ROOT" \
    --dataset "$GEO_DATASET" --mode "$GEO_MODE" --images "$GEO_CASCADE_IMAGES_DIR" \
    --reference-dir "$GEO_CASCADE_REFERENCE_DIR" --out "$GEO_OUT/retrieval" \
    ${GEO_LIMIT_ARGS[@]+"${GEO_LIMIT_ARGS[@]}"}
stage retrieval end

stage vlm_validation start
"$GEO_VLM_PY" -B - "$GEO_VLM" <<'PY'
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sys
import torch

root = Path(sys.argv[1])
setup = json.loads((root / "setup-manifest.json").read_text())
if setup["model"] != "Qwen/Qwen3-VL-8B-Instruct" or setup["revision"] != "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b":
    raise ValueError("Unexpected staged model identity")
if sys.version_info[:2] != (3, 11):
    raise RuntimeError("Use the separate Python 3.11 VLM environment")
for name, expected in setup["packages"].items():
    if version(name) != expected:
        raise RuntimeError("Package changed since setup: " + name)
for name, expected in setup["files"].items():
    path = root / "model" / name
    if path.stat().st_size != expected["bytes"]:
        raise ValueError("Model file size changed: " + name)
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected["sha256"]:
            raise ValueError("Model file checksum changed: " + name)
if not torch.cuda.is_available() or torch.cuda.device_count() != 1 or "A40" not in torch.cuda.get_device_name(0):
    raise RuntimeError("Expected one visible A40")
free, total = torch.cuda.mem_get_info()
record = {"python": sys.version.split()[0], "torch": torch.__version__, "gpu": torch.cuda.get_device_name(0),
          "packages": setup["packages"], "device_free_bytes_before_server": free, "device_total_bytes": total}
Path("vlm-runtime.json").write_text(json.dumps(record, indent=2) + "\n")
print("Model files match setup record; GPU free before server:", round(free / 2**30, 2), "GiB")
PY
stage vlm_validation end

GEO_SERVER_LOG="$GEO_OUT/server.log"
GEO_SERVER_PID=""
GEO_IPC_DIR=""
cleanup() {
    status=$?
    trap - EXIT
    if [[ -n "$GEO_SERVER_PID" ]]; then
        kill "$GEO_SERVER_PID" 2>/dev/null || true
        wait "$GEO_SERVER_PID" 2>/dev/null || true
    fi
    if (( status != 0 )) && [[ -f "$GEO_SERVER_LOG" ]]; then
        echo "Server log (last 80 lines):"
        tail -n 80 "$GEO_SERVER_LOG"
    fi
    if [[ -n "$GEO_IPC_DIR" ]]; then
        rm -rf -- "$GEO_IPC_DIR"
    fi
    exit "$status"
}
trap cleanup EXIT

# Linux limits socket paths to 107 bytes, so vLLM IPC stays under a short /tmp path.
GEO_IPC_DIR=$(mktemp -d "/tmp/gc-cas-${SLURM_JOB_ID}-XXXXXX")
export VLLM_RPC_BASE_PATH="$GEO_IPC_DIR"
port=$("$GEO_CLIENT_PY" -B -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
base="http://127.0.0.1:$port/v1"
# Task 5 VLM timing settings: Task 4 model/request settings, prefix and image caches off,
# because the baseline repeats the photos that the cascade pass already sent.
stage vlm_server_startup start
HF_HOME="$GEO_VLM/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
VLLM_CACHE_ROOT="$GEO_OUT/vllm-cache" VLLM_NO_USAGE_STATS=1 \
    "$GEO_VLM/env/bin/vllm" serve "$GEO_VLM/model" \
    --served-model-name "$GEO_MODEL" --host 127.0.0.1 --port "$port" \
    --dtype bfloat16 --max-model-len 4096 --max-num-seqs 12 \
    --max-num-batched-tokens 8192 --gpu-memory-utilization 0.86 \
    --limit-mm-per-prompt '{"image":1,"video":0}' --generation-config vllm --enforce-eager \
    --no-enable-prefix-caching --mm-processor-cache-gb 0 > "$GEO_SERVER_LOG" 2>&1 &
GEO_SERVER_PID=$!
started=$SECONDS
ready=0
while (( SECONDS - started < 1200 )); do
    kill -0 "$GEO_SERVER_PID" 2>/dev/null || break
    if curl -fsS --max-time 2 "$base/models" 2>/dev/null | grep -qF "$GEO_MODEL"; then
        ready=1
        break
    fi
    sleep 2
done
if (( ! ready )); then
    echo "VLM server did not become ready."
    exit 1
fi
stage vlm_server_startup end
echo "VLM SERVER READY after $((SECONDS - started)) s"

stage vlm_passes start
"$GEO_CLIENT_PY" -B -m scripts.pace.cascade.vlm_passes --images "$GEO_CASCADE_IMAGES_DIR" \
    --dataset "$GEO_DATASET" --mode "$GEO_MODE" --retrieval-dir "$GEO_OUT/retrieval" \
    --vlm-url "$base" --out "$GEO_OUT/vlm"
stage vlm_passes end
curl -fsS --max-time 10 "$base/models" | grep -qF "$GEO_MODEL"
kill "$GEO_SERVER_PID"
wait "$GEO_SERVER_PID" 2>/dev/null || true
GEO_SERVER_PID=""

stage evaluate start
"$GEO_CLIENT_PY" -B -m scripts.pace.cascade.evaluate --dataset "$GEO_DATASET" \
    --images "$GEO_CASCADE_IMAGES_DIR" --retrieval-dir "$GEO_OUT/retrieval" \
    --vlm-dir "$GEO_OUT/vlm" --stages "$GEO_OUT/stages.jsonl" --out "$GEO_OUT/report"
stage evaluate end
echo "CASCADE RUN COMPLETE: $GEO_DATASET $GEO_MODE"
