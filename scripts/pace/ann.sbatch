#!/bin/bash
#SBATCH -J geocache-ann
#SBATCH -N1 -n1 -c16
#SBATCH --mem=128G
#SBATCH -t8:00:00
#SBATCH -o %x-%j.out
# ANN sweep: builds an HNSW or IVF-PQ index from g3.index and compares it with exact search on the
# same vectors, using the test-photo embeddings saved by search.sbatch as the queries.
#
#   sbatch ann.sbatch <hnsw|ivfpq> <smoke|full> [im2gps3k|yfcc4k]
#
# smoke: the first 200,000 index vectors (a prefix, not a sample) and 200 queries, to check the job
#        runs. Submit with less: sbatch --mem=48G -t1:00:00 ann.sbatch hnsw smoke
#        Smoke still loads the whole 38 GB g3.index before taking the prefix, and builds about
#        4 GB more, so 32 GB is too little (estimated peak about 42 GB, not yet measured).
# full:  all 4,122,119 vectors and every test photo.
#
# CPU only: the code uses faiss-cpu, so no GPU is requested. Memory for full: the exact index is
# about 38 GB (2,304 float32 dimensions per vector) and stays loaded as the baseline. HNSW stores
# another full copy plus its graph, about 40 GB, so 128 GB leaves room. IVF-PQ needs much less;
# 64 GB is enough (sbatch --mem=64G ...). Build times on the full index have not been measured,
# so the 8-hour limit is a guess.
#
# Settings can be changed without editing this file, for example
#   SEARCH_VALUES="32 64 128" HNSW_M=16 sbatch ann.sbatch hnsw full
source "$HOME/scratch/geocache/code/scripts/pace/common.sh"
set -eo pipefail

KIND="${1:?usage: sbatch ann.sbatch <hnsw|ivfpq> <smoke|full> [test]}"
MODE="${2:?usage: sbatch ann.sbatch <hnsw|ivfpq> <smoke|full> [test]}"
TEST="${3:-im2gps3k}"
THREADS="${SLURM_CPUS_PER_TASK:-16}"
# The benchmark sets faiss's own thread count; these keep the BLAS libraries that exact search
# uses from starting more threads than the job was given.
export OMP_NUM_THREADS="$THREADS" OPENBLAS_NUM_THREADS="$THREADS" MKL_NUM_THREADS="$THREADS"

INDEX="$DATA/g3/g3.index"
QUERIES="$OUT/E_g3_${TEST}.npy"  # written by search.sbatch
for f in "$INDEX" "$QUERIES"; do
  [ -f "$f" ] || { echo "STOP: $f not found. Run download.sbatch and search.sbatch $TEST first."; exit 1; }
done

case "$MODE" in
  smoke) SIZE=(--limit 200000 --query-limit 200 --repeats 1) ;;
  full)  SIZE=(--repeats 3) ;;
  *) echo "STOP: mode must be smoke or full"; exit 1 ;;
esac

case "$KIND" in
  hnsw)
    # efSearch: higher is more accurate and slower. efConstruction sets build quality.
    SETTINGS=(--hnsw-m "${HNSW_M:-32}" --ef-construction "${EF_CONSTRUCTION:-100}")
    DEFAULT_VALUES="16 32 64 128 256 512" ;;
  ivfpq)
    # nprobe: how many of the nlist clusters each search reads. pq-m must divide 2,304;
    # 96 gives 96 bytes per vector. The full run uses about 64 training vectors per cluster.
    if [ "$MODE" = smoke ]; then
      SETTINGS=(--nlist "${NLIST:-256}" --pq-m "${PQ_M:-96}" --train-size "${TRAIN_SIZE:-50000}")
      DEFAULT_VALUES="1 4 16 64"
    else
      SETTINGS=(--nlist "${NLIST:-4096}" --pq-m "${PQ_M:-96}" --train-size "${TRAIN_SIZE:-262144}")
      DEFAULT_VALUES="1 2 4 8 16 32 64 128 256"
    fi ;;
  *) echo "STOP: kind must be hnsw or ivfpq"; exit 1 ;;
esac
read -r -a VALUES <<< "${SEARCH_VALUES:-$DEFAULT_VALUES}"

# One name per job, so no run overwrites another (the script also refuses existing outputs).
mkdir -p "$OUT/ann"
NAME="$OUT/ann/ann_${KIND}_${MODE}_${TEST}_${SLURM_JOB_ID:-local}"
echo "kind=$KIND mode=$MODE test=$TEST threads=$THREADS node=$(hostname)"
lscpu | grep -E '^(Model name|CPU\(s\))' || true
df -h "$OUT" | tail -1  # a full HNSW index is about 40 GB on disk

# Run as a module from the code folder so that `analysis` and `geocache` import.
cd "$CODE"
python -m analysis.ann_benchmark \
  --index "$INDEX" \
  --queries "$QUERIES" \
  --kind "$KIND" \
  --threads "$THREADS" \
  --k 20 \
  --single-queries 20 \
  "${SIZE[@]}" "${SETTINGS[@]}" \
  --search-values "${VALUES[@]}" \
  --out-index "$NAME.faiss" \
  --out "$NAME.json"
echo "report: $NAME.json"
echo "ANN DONE"
