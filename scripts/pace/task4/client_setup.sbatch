#!/bin/bash
#SBATCH --job-name=geocache-task4-client
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --output=results/task4/logs/client-setup-%j.out

# Supply the private account and notification address through sbatch options.
# See README.md; recipient/account values are not stored in this script.

# Submit from ~/scratch/geocache; never source a batch script.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit this file with sbatch; do not source it."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch --account=ACCOUNT code/scripts/pace/task4/client_setup.sbatch"
    exit 1
fi
set -euo pipefail

GEO_TASK4_ROOT="$HOME/scratch/geocache"
GEO_TASK4_REPO="$GEO_TASK4_ROOT/code"
GEO_TASK4_BASE_PY="$GEO_TASK4_ROOT/task4-env/bin/python"
GEO_TASK4_CLIENT="$GEO_TASK4_ROOT/task4-client"
GEO_TASK4_OUT="$GEO_TASK4_ROOT/results/task4/client-setup-${SLURM_JOB_ID}"
# Frozen inputs. The defaults are Pascal's audited Task 4 folders. A scratch that
# rebuilt and verified its own folders names them by exporting these variables
# before sbatch, instead of editing this tracked file. See README.md.
GEO_TASK4_PREPARE_DIR="${GEO_TASK4_PREPARE_DIR:-$GEO_TASK4_ROOT/results/task4/prepare-7146768}"
GEO_TASK4_CALIBRATE_DIR="${GEO_TASK4_CALIBRATE_DIR:-$GEO_TASK4_ROOT/results/task4/calibrate-7147078}"
GEO_TASK4_IMAGES_DIR="${GEO_TASK4_IMAGES_DIR:-$GEO_TASK4_ROOT/data/task4-images-7147482}"
export PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
unset PYTHONHOME

: "${GEO_TASK4_EXPECTED_COMMIT:?Export the checked-out commit before sbatch; see scripts/pace/task4/README.md}"
test "$(git -C "$GEO_TASK4_REPO" rev-parse HEAD)" = "$GEO_TASK4_EXPECTED_COMMIT"
git -C "$GEO_TASK4_REPO" diff --exit-code HEAD -- geocache analysis scripts/pace/task4 tests
echo "Repository commit: $GEO_TASK4_EXPECTED_COMMIT"
# Paths are printed relative to the root so logs do not carry the home path.
for GEO_TASK4_INPUT in "$GEO_TASK4_PREPARE_DIR" "$GEO_TASK4_CALIBRATE_DIR" "$GEO_TASK4_IMAGES_DIR"; do
    if [[ "$GEO_TASK4_INPUT" != /* || ! -d "$GEO_TASK4_INPUT" ]]; then
        echo "Task 4 input is not an existing absolute directory: ${GEO_TASK4_INPUT#"$GEO_TASK4_ROOT"/}"
        exit 1
    fi
done
echo "Inputs: ${GEO_TASK4_PREPARE_DIR#"$GEO_TASK4_ROOT"/} ${GEO_TASK4_CALIBRATE_DIR#"$GEO_TASK4_ROOT"/} ${GEO_TASK4_IMAGES_DIR#"$GEO_TASK4_ROOT"/}"
mkdir "$GEO_TASK4_OUT"
echo "Outputs: $GEO_TASK4_OUT"

# Inherit only the existing CPU environment, then add Pillow in a separate venv.
# Neither the calibrated CPU environment nor the VLM server environment is edited.
"$GEO_TASK4_BASE_PY" -I - <<'PY'
import sys
import numpy
import pandas
if sys.prefix != sys.base_prefix:
    raise RuntimeError("task4-env must be the existing Conda environment, not a nested venv")
if sys.version_info[:2] != (3, 9) or numpy.__version__ != "1.26.4" or pandas.__version__ != "2.2.3":
    raise RuntimeError("Expected the verified Python 3.9 / NumPy 1.26.4 / pandas 2.2.3 CPU environment")
PY
mkdir -p "$GEO_TASK4_CLIENT"
if [[ ! -e "$GEO_TASK4_CLIENT/env" ]]; then
    "$GEO_TASK4_BASE_PY" -I -m venv --system-site-packages "$GEO_TASK4_CLIENT/env"
fi
GEO_TASK4_PY="$GEO_TASK4_CLIENT/env/bin/python"
"$GEO_TASK4_PY" -I - "$GEO_TASK4_ROOT/task4-env" "$GEO_TASK4_CLIENT/env" <<'PY'
from pathlib import Path
import sys
if Path(sys.base_prefix).resolve() != Path(sys.argv[1]).resolve() or Path(sys.prefix).resolve() != Path(sys.argv[2]).resolve():
    raise RuntimeError("Existing client environment has an unexpected base or prefix")
PY
export PIP_CACHE_DIR="$GEO_TASK4_ROOT/cache/pip-task4-client"
"$GEO_TASK4_PY" -I -m pip install --only-binary=:all: --no-deps \
    -r "$GEO_TASK4_REPO/scripts/pace/task4/requirements-client.txt"
export PYTHONPATH="$GEO_TASK4_REPO"
cd "$GEO_TASK4_REPO"
"$GEO_TASK4_PY" -B - "$GEO_TASK4_OUT/client-runtime.json" <<'PY'
from importlib.metadata import version
import json
from pathlib import Path
import sys
from geocache.vlm.client import VisionClient

expected = {"numpy": "1.26.4", "pandas": "2.2.3", "Pillow": "11.3.0"}
if sys.version_info[:2] != (3, 9):
    raise RuntimeError("The Task 4 client must run under Python 3.9")
for name, value in expected.items():
    if version(name) != value:
        raise RuntimeError("Unexpected client package: " + name)
record = {"python": sys.version.split()[0], "packages": expected,
          "base_prefix": sys.base_prefix,
          "request_settings": VisionClient("http://localhost:1/v1", "Qwen/Qwen3-VL-8B-Instruct", profile="task2").request_settings()}
with Path(sys.argv[1]).open("x") as stream:
    json.dump(record, stream, indent=2)
    stream.write("\n")
print("Client runtime:", json.dumps(record))
PY

"$GEO_TASK4_PY" -B -m unittest discover -s tests -p test_vlm_task2.py -v
"$GEO_TASK4_PY" -B -m unittest discover -s tests -p test_task4_pilot.py -v
"$GEO_TASK4_PY" -B -m scripts.pace.task4.pilot \
    --prepare-dir "$GEO_TASK4_PREPARE_DIR" \
    --calibrate-dir "$GEO_TASK4_CALIBRATE_DIR" \
    --photos-root "$GEO_TASK4_IMAGES_DIR" \
    --vlm-url "http://localhost:1/v1" --vlm-model "Qwen/Qwen3-VL-8B-Instruct" \
    --out-dir "$GEO_TASK4_OUT/preflight" --validate-only --require-task4-settings
echo "TASK4 CLIENT READY"
