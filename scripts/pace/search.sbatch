#!/bin/bash
#SBATCH -J geocache-search
#SBATCH -N1 -n1 -c16
#SBATCH --gres=gpu:1
#SBATCH -C cuda12
#SBATCH --mem-per-gpu=64G
#SBATCH -t4:00:00
#SBATCH -o %x-%j.out
# Runs G3's model and search on one test set: sbatch search.sbatch im2gps3k   (or yfcc4k)
# It asks for CUDA 12 because that is what G3 was tested on, and because the PyTorch it pins may not
# run on PACE's newest GPUs. 64 GB of memory leaves room for the 38 GB index.
source "$HOME/scratch/geocache/code/scripts/pace/common.sh"
set -eo pipefail

TEST="${1:-im2gps3k}"
export HF_HUB_OFFLINE=1  # everything was fetched by download.sbatch

nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
python -I "$CODE/geocache/index/g3_search.py" \
  --test "$TEST" \
  --g3-code "$G3_CODE" \
  --checkpoint "$DATA/g3/g3.pth" \
  --index "$DATA/g3/g3.index" \
  --test-csv "$DATA/g3/${TEST}_places365.csv" \
  --metadata "$DATA/mp16pro/metadata/MP16_Pro_filtered.csv" \
  --photos "$DATA/$TEST/images" \
  --released "$DATA/g3/I_g3_${TEST}.npy" \
  --out "$OUT"
echo "SEARCH DONE"
