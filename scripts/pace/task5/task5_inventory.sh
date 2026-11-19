#!/usr/bin/env bash
# Read-only Task 5 inventory. Run with bash, not sbatch. Writes only to stdout/stderr.
# Optional first argument overrides ~/scratch/geocache (also useful for local checks).
# Does not load models/indexes, hash large files, install packages or submit jobs.
set -u
GEO_T5_ROOT="${1:-$HOME/scratch/geocache}"
if [ ! -d "$GEO_T5_ROOT" ]; then
    echo "STOP: project root not found: $GEO_T5_ROOT"
    exit 1
fi
GEO_T5_ROOT="$(cd "$GEO_T5_ROOT" && pwd -P)"
export GIT_OPTIONAL_LOCKS=0 PYTHONDONTWRITEBYTECODE=1

section() { printf '\n=== %s ===\n' "$1"; }
check() {
    printf '\n$'; printf ' %q' "$@"; printf '\n'
    if command -v "$1" >/dev/null 2>&1; then
        if command -v timeout >/dev/null 2>&1; then
            timeout 30 "$@" || echo "UNAVAILABLE/FAILED/TIMED OUT: $1 (continue inventory)"
        else
            "$@" || echo "UNAVAILABLE/FAILED: $1 (continue inventory)"
        fi
    else
        echo "UNAVAILABLE: $1"
    fi
}

section "Identity and checkout (no fetch or checkout)"
date -Is
hostname
printf 'Project root: %s\n' "$GEO_T5_ROOT"
check git -C "$GEO_T5_ROOT/code" branch --show-current
check git -C "$GEO_T5_ROOT/code" rev-parse HEAD
check git -C "$GEO_T5_ROOT/code" status --short --untracked-files=no

section "Personal quota and filesystem space (different measurements)"
check pace-quota
check df -h "$GEO_T5_ROOT"
check df -i "$GEO_T5_ROOT"

section "Your current jobs (does not reveal Jay's private jobs)"
check squeue -u "$(id -un)" -o '%.18i %.28j %.10T %.10M %.6D %R'

# Use an existing interpreter for standard-library-only inspection. Do not activate environments.
GEO_T5_PY=""
for candidate in "$GEO_T5_ROOT/task4-env/bin/python" "$GEO_T5_ROOT/env/bin/python" "$GEO_T5_ROOT/task4-client/env/bin/python" "$GEO_T5_ROOT/task4-vlm/env/bin/python"; do
    if [ -x "$candidate" ]; then GEO_T5_PY="$candidate"; break; fi
done
if [ -z "$GEO_T5_PY" ]; then GEO_T5_PY="$(command -v python3 || true)"; fi
if [ -z "$GEO_T5_PY" ]; then
    echo "STOP: no existing Python 3 interpreter found; shell checks above are still useful."
    exit 1
fi

section "Files, array headers and query images (no array payload or image decoding)"
if ! "$GEO_T5_PY" -I -B - "$GEO_T5_ROOT" <<'PY'
import ast
import csv
import os
from pathlib import Path
import sys

root = Path(sys.argv[1])

def describe(path):
    try:
        info = path.stat()
        label = "DIR" if path.is_dir() else "FILE"
        target = " -> " + str(path.resolve()) if path.is_symlink() else ""
        print("{} {} bytes readable={} {}{}".format(label, info.st_size, os.access(path, os.R_OK), path.relative_to(root), target))
        return True
    except OSError as exc:
        print("MISSING/UNREADABLE {}: {}".format(path.relative_to(root), exc))
        return False

def npy_header(path):
    try:
        with path.open("rb") as stream:
            if stream.read(6) != b"\x93NUMPY":
                raise ValueError("not an NPY file")
            version = tuple(stream.read(2))
            if version not in ((1, 0), (2, 0), (3, 0)):
                raise ValueError("unsupported NPY version {}".format(version))
            size = 2 if version == (1, 0) else 4
            raw_length = stream.read(size)
            if len(raw_length) != size:
                raise ValueError("truncated NPY length field")
            length = int.from_bytes(raw_length, "little")
            if not 0 < length <= 65536:
                raise ValueError("unexpected header length")
            raw_header = stream.read(length)
            if len(raw_header) != length:
                raise ValueError("truncated NPY header")
            header = ast.literal_eval(raw_header.decode("utf-8" if version == (3, 0) else "latin1"))
            print("  NPY header only: {}".format(header))
    except (OSError, ValueError, SyntaxError) as exc:
        print("  HEADER ERROR: {}".format(exc))

for name in ("data/g3/g3.index", "data/g3/g3.pth",
             "data/mp16pro/metadata/MP16_Pro_filtered.csv", "g3-code/utils/G3.py",
             "results/task4/prepare-7146768", "results/task4/calibrate-7147078",
             "data/task4-images-7147482"):
    describe(root / name)

print("\nIndex metadata header only (row count and identity not verified):")
metadata = root / "data/mp16pro/metadata/MP16_Pro_filtered.csv"
if metadata.is_file():
    try:
        with metadata.open(encoding="utf-8-sig") as stream:
            print(stream.readline(16384).rstrip())
    except (OSError, UnicodeError) as exc:
        print("  METADATA HEADER ERROR: {}".format(exc))

for dataset, expected in (("im2gps3k", 2997), ("yfcc4k", 4536)):
    manifest = root / "data/g3" / (dataset + "_places365.csv")
    print("\n{} (expected {} query rows; expected E shape ({}, 2304)):".format(dataset, expected, expected))
    names = []
    if describe(manifest):
        try:
            with manifest.open(newline="", encoding="utf-8-sig") as stream:
                reader = csv.DictReader(stream)
                print("  manifest columns: {}".format(reader.fieldnames))
                for i, row in enumerate(reader):
                    if i >= 10000:
                        raise ValueError("query manifest exceeds 10,000-row inspection limit")
                    name = row["IMG_ID"]
                    if not isinstance(name, str) or not name.strip():
                        raise ValueError("missing IMG_ID at row {}".format(i + 1))
                    names.append(name)
            print("  manifest rows: {}; unique filenames: {}".format(len(names), len(set(names))))
        except (OSError, KeyError, ValueError, csv.Error) as exc:
            print("  MANIFEST ERROR: {}".format(exc))
            names = []
    photos = root / "data" / dataset / "images"
    if describe(photos) and photos.is_dir():
        if names:
            missing = [name for name in names if not (photos / name).is_file()]
            print("  matching image filenames: {}/{}; missing examples: {}".format(len(names)-len(missing), len(names), missing[:5]))
        else:
            print("  Image alignment not checked without a readable query manifest.")
    for prefix in ("E", "I", "D"):
        path = root / "results" / (prefix + "_g3_" + dataset + ".npy")
        if describe(path):
            npy_header(path)

print("\nAlternate inputs and ANN/Task 5 outputs, bounded directory scan:")
starts = ("results", "data/handoffs", "data/task4-images-7147482",
          "task3-im2gps3k-di-20261115")
shown = 0
visited = 0
scan_capped = False
for start in starts:
    base = root / start
    if not base.is_dir():
        continue
    for folder, dirs, files in os.walk(base, followlinks=False):
        visited += 1
        if visited > 200 or len(files) + len(dirs) > 10000:
            print("  STOP scan: directory/entry limit reached; some paths not shown.")
            scan_capped = True
            break
        depth = len(Path(folder).relative_to(base).parts)
        dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__", "tmp", "vllm-cache", "images", "env", "cache")) if depth < 4 else []
        if start == "data/task4-images-7147482":
            print("  image layout: {} ({} direct files)".format(Path(folder).relative_to(root), len(files)))
            dirs[:] = dirs[:] if depth < 1 else []
            continue
        for name in sorted(files):
            if (name.startswith(("E_g3_", "I_g3_", "D_g3_", "ann_")) or
                    name == "g3_yfcc4k_DI_2026-11-10.zip" or
                    ("task5" in str(Path(folder).relative_to(root)) and name.endswith((".json", ".csv", ".out")))):
                describe(Path(folder) / name)
                if name.endswith(".npy"):
                    npy_header(Path(folder) / name)
                shown += 1
                if shown >= 100:
                    print("  STOP scan: 100 matching entries; some paths not shown.")
                    break
        if shown >= 100:
            break
    if shown >= 100 or scan_capped:
        break
print("\nPresence/header checks do not verify file hashes, vector values, image decoding or GPU compatibility.")
PY
then
    echo "PARTIAL INVENTORY: Python file inspection failed; remaining shell checks continue."
fi

section "Existing environments: package metadata only, no ML imports"
for relative in env task4-env task4-client/env task4-vlm/env; do
    interpreter="$GEO_T5_ROOT/$relative/bin/python"
    printf '\nEnvironment: %s\n' "$relative"
    if [ ! -x "$interpreter" ]; then echo "MISSING interpreter"; continue; fi
    check "$interpreter" -I -B -c 'import sys, importlib.metadata as m; print("Python:",sys.version.split()[0],"prefix:",sys.prefix); packages={d.metadata["Name"].lower():d.version for d in m.distributions() if d.metadata["Name"]}; print("\n".join(p+"="+packages.get(p,"MISSING") for p in ("numpy","faiss-cpu","torch","transformers","pillow","pandas","vllm")))'
done

section "Model cache directory presence (no downloads or token reads)"
for relative in hf/hub/models--openai--clip-vit-large-patch14 task4-vlm; do
    if [ -d "$GEO_T5_ROOT/$relative" ]; then
        find "$GEO_T5_ROOT/$relative" -maxdepth 3 -type d \( -name env -o -name blobs -o -name cache \) -prune -o -type d -print
    else
        echo "MISSING: $relative"
    fi
done
printf '\nINVENTORY FINISHED (availability may be incomplete; not a benchmark or readiness certificate).\n'
