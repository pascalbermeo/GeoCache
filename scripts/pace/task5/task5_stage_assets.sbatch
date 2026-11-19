#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-assets
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=06:00:00
#SBATCH --output=task5-assets-%j.out

# Supply the private account and notification address through sbatch options.
# See README.md; recipient/account values are not stored in this script.

# Submit from ~/scratch/geocache. Downloads/checks assets; no model/index load.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch --account=ACCOUNT task5_stage_assets.sbatch"
    exit 1
fi
set -euo pipefail
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_REPO="$GEO_T5_ROOT/code"
GEO_T5_PY="$GEO_T5_ROOT/env/bin/python"
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/assets-${SLURM_JOB_ID}"
GEO_T5_BASE=e491aaf5a466e613f0843c33d5b276bd1029dbb8
# BEGIN TASK5 SOURCE RESOLUTION
# Preserve the historical content reference; a verified HEAD can supply identical
# blobs after branch deletion or a squash merge. Never read mutable working files.
GEO_T5_SOURCE_REFERENCE="$GEO_T5_BASE"
GEO_T5_SOURCE_BLOBS=(
    'bed3d5dc071456ff9b49e1648af1cd6a719e1159 scripts/pace/checksums.sha256'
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

test -x "$GEO_T5_PY"
test -f "$GEO_T5_ROOT/results/task5/g3-setup-7158725/completed.txt"
git -C "$GEO_T5_REPO" cat-file -e "$GEO_T5_BASE:scripts/pace/checksums.sha256"
command -v flock >/dev/null
mkdir -p "$GEO_T5_ROOT/results/task5"
# OS-managed lock releases even if the process exits; retained partial files can resume.
exec 9>"$GEO_T5_ROOT/results/task5/stage-assets.lock"
flock -n 9 || { echo "STOP: another Task 5 staging job holds the lock"; exit 1; }
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
trap 'status=$?; echo "ASSET STAGING STOPPED: exit=$status line=$LINENO; partial downloads and receipts retained"; exit "$status"' ERR
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
git -C "$GEO_T5_REPO" show "$GEO_T5_BASE:scripts/pace/checksums.sha256" > "$GEO_T5_OUT/expected-checksums.sha256"
git -C "$GEO_T5_REPO" rev-parse HEAD > "$GEO_T5_OUT/checkout-head.txt"
sha256sum "$GEO_T5_OUT/submitted.sbatch" "$GEO_T5_OUT/expected-checksums.sha256" > "$GEO_T5_OUT/input-hashes.sha256"
date -Is > "$GEO_T5_OUT/started.txt"
echo "Outputs: $GEO_T5_OUT"
df -h "$GEO_T5_ROOT"
if command -v pace-quota >/dev/null 2>&1; then
    timeout 60 pace-quota > "$GEO_T5_OUT/quota-before.txt" 2>&1 || true
fi

export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME PYTHONPATH HF_HUB_OFFLINE TRANSFORMERS_OFFLINE
unset TRANSFORMERS_CACHE HUGGINGFACE_HUB_CACHE HF_HUB_ENABLE_HF_TRANSFER
export HF_HOME="$GEO_T5_ROOT/hf" HF_HUB_CACHE="$GEO_T5_ROOT/hf/hub"
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_PROGRESS_BARS=1
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_ETAG_TIMEOUT=60 HF_HUB_DOWNLOAD_TIMEOUT=120
# Use the HTTP fallback so one file streams at a time without an Xet chunk cache.
export HF_HUB_DISABLE_XET=1
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
"$GEO_T5_PY" -I -B - "$GEO_T5_ROOT" "$GEO_T5_OUT" <<'PY'
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
import sys
import time

from huggingface_hub import get_hf_file_metadata, hf_hub_download, hf_hub_url

G3_REPO = "Jia-py/G3-checkpoint"
G3_REVISION = "12d886fc2a1e59b3b52821acee193084420409cc"
CLIP_REPO = "openai/clip-vit-large-patch14"
CLIP_REVISION = "32bd64288804d66eefd0ccbe215aa642df71cc41"
CLIP_FILES = ("model.safetensors", "config.json", "preprocessor_config.json",
              "tokenizer_config.json", "tokenizer.json", "vocab.json",
              "merges.txt", "special_tokens_map.json")


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def verify_file(path, size, etag, expected_sha256=None):
    """Stream both hashes; never load tensors, a model or a FAISS index."""
    if not path.is_file() or path.stat().st_size != size:
        raise RuntimeError("Missing/non-file/wrong-size asset: " + str(path))
    sha256 = hashlib.sha256()
    git_sha1 = hashlib.sha1(("blob {}\0".format(size)).encode())
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            sha256.update(block)
            git_sha1.update(block)
    digest = sha256.hexdigest()
    if re.fullmatch(r"[0-9a-f]{64}", etag):
        matches = digest == etag
    elif re.fullmatch(r"[0-9a-f]{40}", etag):
        matches = git_sha1.hexdigest() == etag
    else:
        raise RuntimeError("Unsupported remote file identity: " + etag)
    if not matches or (expected_sha256 is not None and digest != expected_sha256):
        raise RuntimeError("Hash mismatch; file left unchanged for inspection: " + str(path))
    return {"bytes": size, "sha256": digest, "hub_etag": etag}


def check_main_ref(ref):
    if ref.exists() or ref.is_symlink():
        if not ref.is_file() or ref.read_text().strip() != CLIP_REVISION:
            raise RuntimeError("Existing CLIP main ref differs; refusing to replace: " + str(ref))


def main():
    root, out = map(Path, sys.argv[1:3])
    if Path(sys.prefix).resolve() != (root / "env").resolve():
        raise RuntimeError("Use the separate G3 environment")
    if sys.version_info[:2] != (3, 9) or version("huggingface-hub") != "0.36.2":
        raise RuntimeError("Expected the verified G3 Python 3.9 / huggingface-hub 0.36.2")
    expected = {}
    for line in (out / "expected-checksums.sha256").read_text().splitlines():
        digest, filename = line.split(maxsplit=1)
        expected[filename] = digest
    for filename in ("g3/g3.index", "g3/g3.pth"):
        if not re.fullmatch(r"[0-9a-f]{64}", expected.get(filename, "")):
            raise RuntimeError("Missing expected SHA-256 for " + filename)

    cache = root / "hf/hub"
    clip_cache = cache / "models--openai--clip-vit-large-patch14"
    main_ref = clip_cache / "refs/main"
    check_main_ref(main_ref)
    g3_dir = root / "data/g3"
    g3_dir.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    plan = {"g3_repository": G3_REPO, "g3_revision": G3_REVISION,
            "clip_repository": CLIP_REPO, "clip_revision": CLIP_REVISION,
            "setup_job": "7158725", "python": sys.version.split()[0],
            "huggingface_hub": version("huggingface-hub"),
            "assets": ["g3.index", "g3.pth"] + list(CLIP_FILES),
            "metadata_photos_results_modified": False,
            "gpu_runtime_verified": False, "models_or_full_index_loaded": False}
    write_json(out / "plan.json", plan)
    started = time.perf_counter()
    records = []
    assets = [(G3_REPO, G3_REVISION, name, g3_dir, expected["g3/" + name])
              for name in ("g3.index", "g3.pth")]
    assets += [(CLIP_REPO, CLIP_REVISION, name, None, None) for name in CLIP_FILES]
    for repo, revision, name, local_dir, expected_sha in assets:
        path = (local_dir / name if local_dir is not None else
                clip_cache / "snapshots" / revision / name)
        print("Checking {} / {}".format(repo, name), flush=True)
        metadata = get_hf_file_metadata(hf_hub_url(repo, name, revision=revision),
                                        token=False, timeout=60)
        if metadata.commit_hash != revision or metadata.size is None or not metadata.etag:
            raise RuntimeError("Incomplete or mismatched remote metadata: " + name)
        if expected_sha is not None and metadata.etag != expected_sha:
            raise RuntimeError("Remote G3 identity differs from the repository checksum: " + name)
        existed = path.exists() or path.is_symlink()
        begin = time.perf_counter()
        if not existed:
            print("Downloading {} bytes: {}".format(metadata.size, name), flush=True)
            downloaded = Path(hf_hub_download(repo, name, revision=revision, token=False,
                                              cache_dir=str(cache), local_dir=str(local_dir) if local_dir else None,
                                              etag_timeout=60))
            if downloaded.resolve() != path.resolve():
                raise RuntimeError("Unexpected download destination for " + name)
        # A mismatched completed file is never silently replaced, including on reruns.
        result = verify_file(path, metadata.size, metadata.etag, expected_sha)
        record = {"repo": repo, "revision": revision, "filename": name,
                  "path": str(path), "reused_existing": existed,
                  "download_and_verify_s": time.perf_counter() - begin, **result}
        with (out / "verified-files.jsonl").open("a") as stream:
            stream.write(json.dumps(record) + "\n")
        records.append(record)
        print("VERIFIED {} bytes={} sha256={}".format(name, result["bytes"], result["sha256"]), flush=True)

    # G3's upstream constructor uses revision='main'. Bind only an absent ref, then
    # verify all default-revision lookups offline. Do not overwrite another ref.
    check_main_ref(main_ref)
    if not main_ref.exists():
        main_ref.parent.mkdir(parents=True, exist_ok=True)
        with main_ref.open("x") as stream:
            stream.write(CLIP_REVISION)
    for name in CLIP_FILES:
        resolved = Path(hf_hub_download(CLIP_REPO, name, revision="main", token=False,
                                        cache_dir=str(cache), local_files_only=True))
        if resolved.resolve() != (clip_cache / "snapshots" / CLIP_REVISION / name).resolve():
            raise RuntimeError("Offline CLIP resolution does not match pinned snapshot: " + name)
    write_json(out / "completion.json", {**plan,
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "asset_count": len(records), "total_asset_bytes": sum(r["bytes"] for r in records),
        "asset_loop_wall_s": time.perf_counter() - started, "offline_clip_resolution": "passed",
        "all_assets_verified": True})
    print("Verified all 10 assets and offline CLIP cache resolution.", flush=True)


if __name__ == "__main__":
    main()
PY
date -Is > "$GEO_T5_OUT/completed.txt"
echo "TASK5 ASSET STAGING COMPLETE"
