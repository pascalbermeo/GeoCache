#!/usr/bin/env bash
#SBATCH -J gc-q3-stage
#SBATCH -c 6
#SBATCH --mem=16G
#SBATCH -t 01:30:00
set -euo pipefail

cd "${SLURM_SUBMIT_DIR:?}"
export BASE_PY="${GEO_BASE_PY:-python3}"
export HF_HOME="$PWD/hf"
export HF_HUB_DISABLE_XET=1
export HF_HUB_DOWNLOAD_TIMEOUT=120
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PYTHONUNBUFFERED=1
mkdir -p tmp
export TMPDIR="$PWD/tmp"

case "${1:?use assets or env}" in
  assets)
    "$BASE_PY" stage_data.py
    env/bin/python - <<'PY'
from huggingface_hub import snapshot_download

snapshot_download(
    repo_id="Qwen/Qwen3-VL-8B-Instruct",
    revision="0c351dd01ed87e9c1b53cbc748cba10e6187ff3b",
    local_dir="model",
    allow_patterns=["*.json", "*.txt", "*.safetensors"],
    max_workers=4,
    token=False,
)
PY
    ;;
  env)
    "$BASE_PY" -m venv env
    env/bin/python -m pip install --no-cache-dir --retries 5 --timeout 60 'vllm==0.11.2' 'transformers==4.57.3'
    env/bin/python -m pip check
    env/bin/python -m pip freeze > env-versions.txt
    ;;
  *) exit 2 ;;
esac
printf 'STAGE_%s_OK\n' "$1"
