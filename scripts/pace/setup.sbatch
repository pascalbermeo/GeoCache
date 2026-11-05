#!/bin/bash
#SBATCH -J geocache-setup
#SBATCH -N1 -n1 -c4
#SBATCH --mem=8G
#SBATCH -t1:00:00
#SBATCH -o %x-%j.out
# Installs Python 3.9, the pinned packages and G3's code into scratch. Safe to run again.
# Load anaconda first: common.sh puts the new environment first on PATH, and loading anaconda after
# it would make `python` below mean anaconda's own, which has none of these packages.
module load anaconda3
source "$HOME/scratch/geocache/code/scripts/pace/common.sh"
set -eo pipefail

G3_COMMIT=b4e3acf7c0ac51221f21b7877fefb4826715c9e2

conda create -y -p "$ENV_DIR" --override-channels -c conda-forge python=3.9
"$ENV_DIR/bin/python" -m pip install -r "$CODE/scripts/pace/requirements.txt"

rm -rf "$G3_CODE"
mkdir -p "$G3_CODE"
curl -fsSL "https://github.com/Applied-Machine-Learning-Lab/G3/archive/$G3_COMMIT.tar.gz" \
  | tar -xz -C "$G3_CODE" --strip-components=1

python -I -c "import faiss, pandas, pyproj, torch, transformers; print('torch', torch.__version__, 'transformers', transformers.__version__, 'faiss', faiss.__version__)"
hf version
echo "SETUP DONE"
