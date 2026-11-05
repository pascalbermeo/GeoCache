#!/bin/bash
#SBATCH -J geocache-download
#SBATCH -N1 -n1 -c4
#SBATCH --mem=8G
#SBATCH -t6:00:00
#SBATCH -o %x-%j.out
# Downloads the index, model, coordinates, CLIP and test photos, about 44 GB, and checks them.
# Safe to run again: Hugging Face keeps finished files, and a photo archive that passes its check
# is not fetched twice.
source "$HOME/scratch/geocache/code/scripts/pace/common.sh"
set -eo pipefail

export HF_HUB_DISABLE_PROGRESS_BARS=1
G3_REVISION=12d886fc2a1e59b3b52821acee193084420409cc
CHECKSUMS="$CODE/scripts/pace/checksums.sha256"

curl -sI --max-time 20 -o /dev/null https://huggingface.co \
  || { echo "STOP: this compute node cannot reach Hugging Face"; exit 1; }
# `hf auth whoami` exits 0 even when logged out, so read what it says.
account=$(hf auth whoami 2>&1 || true)
case "$account" in
  *"Not logged in"*) echo "STOP: not logged in to Hugging Face; see scripts/pace/README.md"; exit 1 ;;
esac
echo "Hugging Face account: $account"

hf download Jia-py/G3-checkpoint g3.index g3.pth I_g3_im2gps3k.npy I_g3_yfcc4k.npy \
  im2gps3k_places365.csv yfcc4k_places365.csv --revision "$G3_REVISION" --local-dir "$DATA/g3"
hf download Jia-py/MP16-Pro metadata/MP16_Pro_filtered.csv --repo-type dataset --local-dir "$DATA/mp16pro"
hf download openai/clip-vit-large-patch14 model.safetensors config.json preprocessor_config.json \
  tokenizer_config.json tokenizer.json vocab.json merges.txt special_tokens_map.json

# MediaFire's direct link changes, so it has to be read from the file's page each time. The page is
# read in full before searching it: grep stops at the first match, and a curl still writing into a
# pipe then fails, which stops the job.
fetch_photos() {
  local page="https://www.mediafire.com/file/$1/file" archive="photos/$2" html url
  if ! (cd "$DATA" && grep -F "$archive" "$CHECKSUMS" | sha256sum -c --status 2>/dev/null); then
    html=$(curl -fsSL "$page")
    url=$(grep -m1 -o 'href="https\?://download[^"]*"' <<<"$html" | cut -d'"' -f2) || true
    [ -n "$url" ] || { echo "STOP: no download link on $page"; exit 1; }
    curl -fsSL -o "$DATA/$archive" "$url"
  fi
}

mkdir -p "$DATA/photos"
fetch_photos 7ht7sn78q27o9we/im2gps3ktest.zip im2gps3ktest.zip
fetch_photos 3og8y3o6c9de3ye/yfcc4k.zip yfcc4k.zip

(cd "$DATA" && sha256sum -c "$CHECKSUMS")

python -I "$CODE/scripts/pace/extract_photos.py" "$DATA/photos/im2gps3ktest.zip" \
  "$DATA/im2gps3k/images" "$DATA/g3/im2gps3k_places365.csv"
python -I "$CODE/scripts/pace/extract_photos.py" "$DATA/photos/yfcc4k.zip" \
  "$DATA/yfcc4k/images" "$DATA/g3/yfcc4k_places365.csv"

du -sh "$DATA"
echo "DOWNLOAD DONE"
