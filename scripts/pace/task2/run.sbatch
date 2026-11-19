#!/usr/bin/env bash
#SBATCH -J gc-q3-task2
#SBATCH -p ice-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH -c 8
#SBATCH --mem=48G
#SBATCH -t 03:00:00
# Supply private --account and optional --mail-user through sbatch options; see README.md.
set -euo pipefail

cd "${SLURM_SUBMIT_DIR:?}"
export PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="${GEO_REPO:?Set GEO_REPO to the GeoCache checkout before submitting}"
export HF_HOME="$PWD/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export VLLM_CACHE_ROOT="$PWD/vllm-cache"
export VLLM_NO_USAGE_STATS=1
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
unset VLLM_USE_V1
model=Qwen/Qwen3-VL-8B-Instruct
python=env/bin/python
log="logs/server-$SLURM_JOB_ID.log"
mkdir -p results
test -f data/verified.json
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv | tee results/gpu.txt
port=$("$python" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
base="http://127.0.0.1:$port/v1"
start=$SECONDS
env/bin/vllm serve "$PWD/model" --served-model-name "$model" \
    --host 127.0.0.1 --port "$port" --dtype bfloat16 --max-model-len 4096 \
    --max-num-seqs 12 --max-num-batched-tokens 8192 --gpu-memory-utilization 0.86 \
    --limit-mm-per-prompt '{"image":1,"video":0}' --generation-config vllm --enforce-eager \
    > "$log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
ready=0
while (( SECONDS - start < 1200 )); do
    kill -0 "$server" 2>/dev/null || break
    if curl -fsS --max-time 2 "$base/models" 2>/dev/null | grep -qF "$model"; then
        ready=1
        break
    fi
    sleep 4
done
if (( ! ready )); then
    tail -n 65 "$log"
    exit 1
fi
printf '{"slurm_job_id":"%s","server_ready_wall_s":%d}\n' "$SLURM_JOB_ID" "$((SECONDS - start))" > results/startup.json
"$python" benchmark.py smoke --url "$base/chat/completions"
"$python" benchmark.py full --url "$base/chat/completions"
printf 'FULL_BENCHMARK_OK\n'
