#!/bin/bash
#SBATCH --job-name=geocache-task4-full
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --output=results/task4/logs/full-%j.out

# Supply the private account and notification address through sbatch options.
# See README.md; recipient/account values are not stored in this script.

# Submit from ~/scratch/geocache after the integration pilot passes.
# Pass exactly one full workload name; see README.md for scheduler preflight.
# Four hours is a request, not a runtime guarantee. Partial results are retained.
# Saved retrieval + frozen router + live VLM; no fresh-search timing claim.
# Keep vLLM IPC sockets under a short /tmp path: Linux limits socket paths to 107 bytes.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit this file with sbatch; do not source it."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch --account=ACCOUNT code/scripts/pace/task4/full.sbatch WORKLOAD"
    exit 1
fi
set -euo pipefail

if (( $# != 1 )); then
    echo "Pass one workload: im2gps3k, yfcc4k_unfiltered, yfcc4k_own_removed, or yfcc4k_photographer_removed"
    exit 2
fi
GEO_TASK4_WORKLOAD="$1"
case "$GEO_TASK4_WORKLOAD" in
    im2gps3k|yfcc4k_unfiltered|yfcc4k_own_removed|yfcc4k_photographer_removed) ;;
    *) echo "Unknown full workload: $GEO_TASK4_WORKLOAD"; exit 2 ;;
esac

GEO_TASK4_ROOT="$HOME/scratch/geocache"
GEO_TASK4_REPO="$GEO_TASK4_ROOT/code"
GEO_TASK4_VLM="$GEO_TASK4_ROOT/task4-vlm"
GEO_TASK4_PY="$GEO_TASK4_VLM/env/bin/python"
GEO_TASK4_CLIENT_PY="$GEO_TASK4_ROOT/task4-client/env/bin/python"
# Frozen inputs. The defaults are Pascal's audited Task 4 folders. A scratch that
# rebuilt and verified its own folders names them by exporting these variables
# before sbatch, instead of editing this tracked file. See README.md.
GEO_TASK4_PREPARE_DIR="${GEO_TASK4_PREPARE_DIR:-$GEO_TASK4_ROOT/results/task4/prepare-7146768}"
GEO_TASK4_CALIBRATE_DIR="${GEO_TASK4_CALIBRATE_DIR:-$GEO_TASK4_ROOT/results/task4/calibrate-7147078}"
GEO_TASK4_IMAGES_DIR="${GEO_TASK4_IMAGES_DIR:-$GEO_TASK4_ROOT/data/task4-images-7147482}"
GEO_TASK4_OUT="$GEO_TASK4_ROOT/results/task4/full-${GEO_TASK4_WORKLOAD}-${SLURM_JOB_ID}"
GEO_TASK4_MODEL="Qwen/Qwen3-VL-8B-Instruct"

: "${GEO_TASK4_EXPECTED_COMMIT:?Export the checked-out commit before sbatch; see scripts/pace/task4/README.md}"
test "$(git -C "$GEO_TASK4_REPO" rev-parse HEAD)" = "$GEO_TASK4_EXPECTED_COMMIT"
git -C "$GEO_TASK4_REPO" diff --exit-code HEAD -- geocache analysis scripts/pace/task4 tests
test -x "$GEO_TASK4_CLIENT_PY"
# Paths are printed relative to the root so logs do not carry the home path.
for GEO_TASK4_INPUT in "$GEO_TASK4_PREPARE_DIR" "$GEO_TASK4_CALIBRATE_DIR" "$GEO_TASK4_IMAGES_DIR"; do
    if [[ "$GEO_TASK4_INPUT" != /* || ! -d "$GEO_TASK4_INPUT" ]]; then
        echo "Task 4 input is not an existing absolute directory: ${GEO_TASK4_INPUT#"$GEO_TASK4_ROOT"/}"
        exit 1
    fi
done
test -f "$GEO_TASK4_IMAGES_DIR/verified.json"
test -f "$GEO_TASK4_VLM/setup-manifest.json"
test -x "$GEO_TASK4_VLM/env/bin/vllm"
mkdir "$GEO_TASK4_OUT"
mkdir "$GEO_TASK4_OUT/results" "$GEO_TASK4_OUT/tmp"
cd "$GEO_TASK4_OUT"

export PYTHONPATH="$GEO_TASK4_REPO"
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
export HF_HOME="$GEO_TASK4_VLM/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export VLLM_CACHE_ROOT="$GEO_TASK4_OUT/vllm-cache" VLLM_NO_USAGE_STATS=1
export TMPDIR="$GEO_TASK4_OUT/tmp"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
unset PYTHONHOME VLLM_USE_V1

echo "Repository commit: $(git -C "$GEO_TASK4_REPO" rev-parse HEAD)"
git -C "$GEO_TASK4_REPO" status --short
sha256sum "$GEO_TASK4_REPO/geocache/vlm/client.py" "$GEO_TASK4_REPO/scripts/pace/task4/pilot.py" "$GEO_TASK4_REPO/scripts/pace/task4/full.py" "$0"
echo "Workload: $GEO_TASK4_WORKLOAD"
echo "Inputs: ${GEO_TASK4_PREPARE_DIR#"$GEO_TASK4_ROOT"/} ${GEO_TASK4_CALIBRATE_DIR#"$GEO_TASK4_ROOT"/} ${GEO_TASK4_IMAGES_DIR#"$GEO_TASK4_ROOT"/}"
echo "Outputs: $GEO_TASK4_OUT"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv \
    | tee "$GEO_TASK4_OUT/results/gpu.txt"

"$GEO_TASK4_CLIENT_PY" -B - <<'PY'
from importlib.metadata import version
import json
from pathlib import Path
import sys
from geocache.vlm.client import VisionClient

expected = {"numpy": "1.26.4", "pandas": "2.2.3", "Pillow": "11.3.0"}
if sys.version_info[:2] != (3, 9):
    raise RuntimeError("Run client_setup.sbatch before the full evaluation")
for name, value in expected.items():
    if version(name) != value:
        raise RuntimeError("Client package changed: " + name)
record = {"python": sys.version.split()[0], "packages": expected,
          "request_settings": VisionClient("http://localhost:1/v1", "Qwen/Qwen3-VL-8B-Instruct", profile="task2").request_settings()}
with Path("results/client-runtime.json").open("x") as stream:
    json.dump(record, stream, indent=2)
    stream.write("\n")
print("Client runtime:", json.dumps(record))
PY

# Exercise the new wrapper in the real Python 3.9 client before model startup.
(
    cd "$GEO_TASK4_REPO"
    "$GEO_TASK4_CLIENT_PY" -B -m unittest discover -s tests -p test_task4_full.py -v
)
echo "TASK4 FULL WRAPPER TESTS PASSED"

"$GEO_TASK4_PY" -B - "$GEO_TASK4_VLM" <<'PY'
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
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected["sha256"]:
        raise ValueError("Model file checksum changed: " + name)
if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
    raise RuntimeError("Expected one visible CUDA GPU in the Slurm allocation")
runtime = {"python": sys.version.split()[0], "torch": torch.__version__,
           "torch_cuda": torch.version.cuda, "gpu": torch.cuda.get_device_name(0),
           "visible_gpu_count": torch.cuda.device_count(), "packages": setup["packages"]}
Path("results/runtime.json").write_text(json.dumps(runtime, indent=2) + "\n")
print("Model files match setup record")
print("CUDA runtime:", json.dumps(runtime))
PY

GEO_TASK4_SERVER_LOG="$GEO_TASK4_OUT/server.log"
GEO_TASK4_SERVER_PID=""
GEO_TASK4_IPC_DIR=""
cleanup() {
    status=$?
    trap - EXIT
    if [[ -n "$GEO_TASK4_SERVER_PID" ]]; then
        kill "$GEO_TASK4_SERVER_PID" 2>/dev/null || true
        wait "$GEO_TASK4_SERVER_PID" 2>/dev/null || true
    fi
    if (( status != 0 )) && [[ -f "$GEO_TASK4_SERVER_LOG" ]]; then
        echo "Server log (last 80 lines):"
        tail -n 80 "$GEO_TASK4_SERVER_LOG"
    fi
    if [[ -n "$GEO_TASK4_IPC_DIR" ]]; then
        rm -rf -- "$GEO_TASK4_IPC_DIR"
    fi
    exit "$status"
}
trap cleanup EXIT

# vLLM otherwise puts UUID-named sockets in TMPDIR, whose results path is too long.
GEO_TASK4_IPC_DIR=$(mktemp -d "/tmp/gc-vlm-${SLURM_JOB_ID}-XXXXXX")
export VLLM_RPC_BASE_PATH="$GEO_TASK4_IPC_DIR"
echo "VLM IPC directory: $VLLM_RPC_BASE_PATH"

port=$("$GEO_TASK4_PY" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
base="http://127.0.0.1:$port/v1"
started=$SECONDS
"$GEO_TASK4_VLM/env/bin/vllm" serve "$GEO_TASK4_VLM/model" \
    --served-model-name "$GEO_TASK4_MODEL" --host 127.0.0.1 --port "$port" \
    --dtype bfloat16 --max-model-len 4096 --max-num-seqs 12 \
    --max-num-batched-tokens 8192 --gpu-memory-utilization 0.86 \
    --limit-mm-per-prompt '{"image":1,"video":0}' \
    --generation-config vllm --enforce-eager > "$GEO_TASK4_SERVER_LOG" 2>&1 &
GEO_TASK4_SERVER_PID=$!
ready=0
while (( SECONDS - started < 1200 )); do
    kill -0 "$GEO_TASK4_SERVER_PID" 2>/dev/null || break
    if curl -fsS --max-time 2 "$base/models" 2>/dev/null | grep -qF "$GEO_TASK4_MODEL"; then
        ready=1
        break
    fi
    sleep 4
done
if (( ! ready )); then
    echo "VLM server did not become ready."
    exit 1
fi
printf '{"slurm_job_id":"%s","server_ready_wall_s":%d}\n' \
    "$SLURM_JOB_ID" "$((SECONDS - started))" > results/startup.json
echo "VLM SERVER READY; running complete saved-array/live-VLM evaluation"

"$GEO_TASK4_CLIENT_PY" -B -m scripts.pace.task4.full \
    --workload "$GEO_TASK4_WORKLOAD" \
    --prepare-dir "$GEO_TASK4_PREPARE_DIR" \
    --calibrate-dir "$GEO_TASK4_CALIBRATE_DIR" \
    --photos-root "$GEO_TASK4_IMAGES_DIR" \
    --vlm-url "$base" --vlm-model "$GEO_TASK4_MODEL" \
    --out-dir "$GEO_TASK4_OUT/results/evaluation"

# A dead server must not turn all remaining requests into a successful batch.
# Individual failed responses remain in the evaluation and count as wrong.
if ! kill -0 "$GEO_TASK4_SERVER_PID" 2>/dev/null || \
   ! curl -fsS --max-time 10 "$base/models" | grep -qF "$GEO_TASK4_MODEL"; then
    echo "VLM server health check failed after evaluation; retain results for diagnosis."
    exit 1
fi
printf '{"healthy_at_end":true}\n' > "$GEO_TASK4_OUT/results/server-health.json"
echo "TASK4 FULL BATCH COMPLETED: $GEO_TASK4_WORKLOAD"

