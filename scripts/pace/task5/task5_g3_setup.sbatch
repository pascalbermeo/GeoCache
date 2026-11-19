#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-setup
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=task5-g3-setup-%j.out

# Supply the private account and notification address through sbatch options.
# See README.md; recipient/account values are not stored in this script.

# Submit from ~/scratch/geocache. CPU setup only; no full index or model download.
# New canonical G3 env/source paths; refuse any existing or partial installation.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch --account=ACCOUNT task5_g3_setup.sbatch"
    exit 1
fi
set -euo pipefail

GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_REPO="$GEO_T5_ROOT/code"
GEO_T5_ENV="$GEO_T5_ROOT/env"
GEO_T5_G3="$GEO_T5_ROOT/g3-code"
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/g3-setup-${SLURM_JOB_ID}"
GEO_T5_BASE=e491aaf5a466e613f0843c33d5b276bd1029dbb8
# BEGIN TASK5 SOURCE RESOLUTION
# Preserve the historical content reference; a verified HEAD can supply identical
# blobs after branch deletion or a squash merge. Never read mutable working files.
GEO_T5_SOURCE_REFERENCE="$GEO_T5_BASE"
GEO_T5_SOURCE_BLOBS=(
    'dd08e41f7296483828d73322219b88f201c27e0a scripts/pace/requirements.txt'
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
GEO_T5_G3_COMMIT=b4e3acf7c0ac51221f21b7877fefb4826715c9e2
export GIT_OPTIONAL_LOCKS=0 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME PYTHONPATH

# Read requirements from the exact Task 4 checkout object, even if the working tree
# has subsequently moved. No fetch, checkout, reset, or modification of that checkout.
git -C "$GEO_T5_REPO" cat-file -e "$GEO_T5_BASE:scripts/pace/requirements.txt"
for path in "$GEO_T5_ENV" "$GEO_T5_G3" "$GEO_T5_OUT"; do
    if [[ -e "$path" || -L "$path" ]]; then
        echo "STOP: already exists: $path. Inspect the earlier job; do not delete or overwrite."
        exit 1
    fi
done

mkdir -p "$GEO_T5_ROOT/results/task5"
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
trap 'status=$?; echo "SETUP STOPPED: exit=$status line=$LINENO; partial files retained in $GEO_T5_OUT and the new G3 paths"; exit "$status"' ERR
git -C "$GEO_T5_REPO" show "$GEO_T5_BASE:scripts/pace/requirements.txt" > "$GEO_T5_OUT/requirements.txt"
git -C "$GEO_T5_REPO" rev-parse HEAD > "$GEO_T5_OUT/checkout-head.txt"
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
sha256sum "$GEO_T5_OUT/submitted.sbatch" "$GEO_T5_OUT/requirements.txt" > "$GEO_T5_OUT/setup-inputs.sha256"
date -Is > "$GEO_T5_OUT/started.txt"
echo "Requirements source commit: $GEO_T5_BASE"
echo "G3 source commit: $GEO_T5_G3_COMMIT"
echo "Outputs: $GEO_T5_OUT"

# Load the module first; always use absolute environment executables afterwards.
module load anaconda3
command -v conda
conda --version > "$GEO_T5_OUT/conda-version.txt"
export CONDA_PKGS_DIRS="$GEO_T5_ROOT/cache/conda-task5"
export PIP_CACHE_DIR="$GEO_T5_ROOT/cache/pip-task5"
export HF_HOME="$GEO_T5_ROOT/hf"
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}" OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export TMPDIR="$GEO_T5_OUT/tmp"
mkdir "$TMPDIR"
# Reserving this directory also prevents two concurrent setup jobs passing the guard.
mkdir "$GEO_T5_G3"
conda create -y -p "$GEO_T5_ENV" --override-channels -c conda-forge python=3.9.23 pip
GEO_T5_PY="$GEO_T5_ENV/bin/python"
"$GEO_T5_PY" -I -B -m pip install --only-binary=:all: -r "$GEO_T5_OUT/requirements.txt"
"$GEO_T5_PY" -I -B -m pip check
"$GEO_T5_PY" -I -B -m pip freeze > "$GEO_T5_OUT/pip-freeze.txt"
conda list --explicit -p "$GEO_T5_ENV" > "$GEO_T5_OUT/conda-explicit.txt"

curl --fail --location --retry 2 --connect-timeout 30 --max-time 600 \
    "https://github.com/Applied-Machine-Learning-Lab/G3/archive/$GEO_T5_G3_COMMIT.tar.gz" \
    -o "$GEO_T5_OUT/g3-source.tar.gz"
tar -xzf "$GEO_T5_OUT/g3-source.tar.gz" -C "$GEO_T5_G3" --strip-components=1
test -f "$GEO_T5_G3/utils/G3.py"
sha256sum "$GEO_T5_OUT/g3-source.tar.gz" "$GEO_T5_G3/utils/G3.py" > "$GEO_T5_OUT/g3-source.sha256"

# Import the G3 class only: constructing G3 would load CLIP/model files.
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
"$GEO_T5_PY" -I -B - "$GEO_T5_ENV" "$GEO_T5_G3" "$GEO_T5_OUT/runtime.json" <<'PY'
from importlib.metadata import version
import json
from pathlib import Path
import sys
import faiss
import numpy as np
import pandas
import PIL
import pyproj
import torch
import transformers

if Path(sys.prefix).resolve() != Path(sys.argv[1]).resolve():
    raise RuntimeError("Unexpected G3 environment prefix")
if sys.version_info[:2] != (3, 9):
    raise RuntimeError("Expected Python 3.9")
expected = {"numpy": "1.26.4", "faiss-cpu": "1.13.0", "torch": "2.1.1+cu121",
            "transformers": "4.42.0", "pandas": "2.3.3", "Pillow": "11.3.0"}
actual = {name: version(name) for name in expected}
if actual != expected:
    raise RuntimeError("Unexpected package versions: " + repr(actual))
sys.path.insert(0, sys.argv[2])
from utils.G3 import G3

vectors = np.eye(2, dtype=np.float32)
index = faiss.IndexFlatIP(2)
index.add(vectors)
scores, rows = index.search(vectors, 1)
if rows[:, 0].tolist() != [0, 1] or not np.allclose(scores[:, 0], 1):
    raise RuntimeError("Tiny CPU FAISS check failed")
if not torch.equal(torch.from_numpy(vectors).sum(dim=1), torch.ones(2)):
    raise RuntimeError("CPU Torch/NumPy check failed")
record = {"python": sys.version.split()[0], "prefix": sys.prefix, "packages": actual,
          "torch_cuda_build": torch.version.cuda, "g3_class_import": G3.__name__,
          "cpu_faiss_check": "passed", "cpu_torch_numpy_check": "passed",
          "gpu_runtime_verified": False, "models_or_full_index_loaded": False}
with Path(sys.argv[3]).open("x") as stream:
    json.dump(record, stream, indent=2)
    stream.write("\n")
print(json.dumps(record, indent=2))
PY
date -Is > "$GEO_T5_OUT/completed.txt"
echo "TASK5 G3 CPU SETUP COMPLETE"
