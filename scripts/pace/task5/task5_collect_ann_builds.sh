#!/usr/bin/env bash
# Collect two completed full ANN builds for private evidence audit.
# Saved indexes stay on PACE: no index load/hash scan, inference or submission.
# Run: bash task5_collect_ann_builds.sh HNSW_JOBID IVFPQ_JOBID
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Run this script with bash; do not source it."
    return 1
fi
set -euo pipefail
umask 077
if [[ $# != 2 || ! "$1" =~ ^[1-9][0-9]*$ || ! "$2" =~ ^[1-9][0-9]*$ || "$1" == "$2" ]]; then
    echo "Usage: bash task5_collect_ann_builds.sh HNSW_JOBID IVFPQ_JOBID"
    exit 1
fi
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
python3 -I -B - "$GEO_T5_ROOT" "$1" "$2" "$0" <<'PY'
"""Bounded evidence transport; build measurements are audited separately."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile

root = Path(sys.argv[1]).resolve(strict=True)
jobs = dict(zip(("hnsw", "ivfpq"), sys.argv[2:4]))
if (not root.is_dir() or len(set(jobs.values())) != 2
        or any(not value.isascii() or not value.isdigit() or int(value) <= 0 for value in jobs.values())):
    raise SystemExit("Invalid project root or distinct job IDs")
archive = root / ("task5-ann-builds-" + "-".join(jobs.values()) + ".tar.gz")
sidecar = Path(str(archive) + ".sha256")
for path in (archive, sidecar):
    if path.exists() or path.is_symlink():
        raise SystemExit("STOP: archive or checksum already exists; preserve it and inspect before retrying")

PER_FILE = 16 * 1024 * 1024
TOTAL = 64 * 1024 * 1024
payloads, required, indexes = {}, [], {}
total_bytes = 0
NAMES = (
    "submitted.sbatch", "ann_build_full.py", "ann_snapshot.py", "expected-checksums.sha256",
    "inputs.json", "build-start.json", "index.json", "roundtrip-queries.npy", "roundtrip-reference.npz",
    "completed.json", "completed.txt", "build/summary.json", "build/phases.jsonl", "build/chunks.jsonl",
    "reload/summary.json", "reload/phases.jsonl")

def checked_path(relative):
    if relative.is_absolute() or not relative.parts or any(p in {".", ".."} for p in relative.parts):
        raise RuntimeError("Invalid relative evidence path")
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise RuntimeError("Symlink in evidence path: " + relative.as_posix())
    return path


def add_bytes(name, data):
    global total_bytes
    if name in payloads or len(data) > PER_FILE or total_bytes + len(data) > TOTAL:
        raise RuntimeError("Duplicate or oversized evidence payload: " + name)
    payloads[name] = data
    total_bytes += len(data)


def add_file(path, name):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > PER_FILE:
        raise RuntimeError("Not a bounded regular evidence file: " + name)
    with os.fdopen(os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        opened = os.fstat(stream.fileno())
        data = stream.read(PER_FILE + 1)
        after = os.fstat(stream.fileno())
    def signature(value):
        return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns
    if (signature(before) != signature(opened) or signature(opened) != signature(after)
            or signature(after) != signature(path.lstat()) or len(data) != before.st_size):
        raise RuntimeError("Evidence changed while reading: " + name)
    add_bytes(name, data)



def decoded(folder, name):
    return json.loads(payloads[(folder / name).as_posix()])


def require_hash(folder, name, expected):
    if (not isinstance(expected, str) or len(expected) != 64
            or hashlib.sha256(payloads[(folder / name).as_posix()]).hexdigest() != expected):
        raise RuntimeError("Small evidence checksum differs: " + (folder / name).as_posix())


# Fixed allowlist: never recursively walk the project or open a large index.
for kind, job in jobs.items():
    folder = Path("results/task5/ann-build-full-" + kind + "-" + job)
    log = Path("task5-ann-build-full-" + job + ".out")
    names = list(NAMES) + (["training-source-rows.npy"] if kind == "ivfpq" else [])
    selected = [folder / name for name in names] + [log]
    required.extend(selected)
    for relative in selected:
        path = checked_path(relative)
        if not path.is_file():
            raise RuntimeError("Missing required evidence file: " + relative.as_posix())
        add_file(path, relative.as_posix())
    if checked_path(folder / "failure.json").exists():
        raise RuntimeError("Failure receipt exists; preserve outputs and inspect before collecting as complete")
    marker = "TASK5 FULL ANN BUILD COMPLETE"
    if (marker + " " + kind).encode() not in payloads[log.as_posix()].splitlines():
        raise RuntimeError("ANN completion marker is missing from the log: " + kind)
    if payloads[(folder / "completed.txt").as_posix()].strip() != marker.encode():
        raise RuntimeError("ANN completion text receipt differs: " + kind)
    inputs, started, storage, build, reload, completed = [decoded(folder, name) for name in
        ("inputs.json", "build-start.json", "index.json", "build/summary.json",
         "reload/summary.json", "completed.json")]
    config = storage["config"]
    if (config.get("kind") != kind or config.get("source_rows") != 4122119
            or config.get("dimension") != 2304 or any(record.get("config") != config for record in
                (inputs, started, build, reload))
            or any(record.get("status") != "passed" for record in (build, reload, completed))
            or started.get("status") != "in_progress" or completed.get("kind") != kind
            or build.get("storage") != storage or reload.get("source_index_loaded") is not False
            or reload.get("serialization_check", {}).get("same_rows") is not True
            or reload.get("serialization_check", {}).get("scores_consistent") is not True):
        raise RuntimeError("ANN completion/configuration/serialization receipts differ: " + kind)
    index_hash = storage.get("sha256")
    if (not isinstance(index_hash, str) or len(index_hash) != 64
            or any(c not in "0123456789abcdef" for c in index_hash)
            or reload.get("index_sha256") != index_hash or completed.get("index_sha256") != index_hash
            or storage.get("source_sha256") != inputs.get("source_sha256")
            or storage.get("source_bytes") != inputs.get("source_bytes")):
        raise RuntimeError("ANN index/source identity receipts differ: " + kind)
    source_names = ("submitted.sbatch", "ann_build_full.py", "ann_snapshot.py", "expected-checksums.sha256")
    if set(inputs.get("source_files_sha256", {})) != set(source_names):
        raise RuntimeError("ANN source-file checksum list differs: " + kind)
    for name in source_names:
        require_hash(folder, name, inputs["source_files_sha256"][name])
    require_hash(folder, "ann_build_full.py", storage.get("helper_sha256"))
    require_hash(folder, "roundtrip-queries.npy", storage.get("roundtrip_queries_sha256"))
    require_hash(folder, "roundtrip-reference.npz", storage.get("roundtrip_reference_sha256"))
    training = storage["training"]
    if kind == "ivfpq":
        if (training.get("trained") is not True or training.get("row_ids_file") != "training-source-rows.npy"
                or training.get("rows") != config.get("train_size")):
            raise RuntimeError("IVF training receipt differs")
        require_hash(folder, "training-source-rows.npy", training.get("row_ids_sha256"))
    elif training.get("trained") is not False:
        raise RuntimeError("HNSW training receipt differs")
    # Stat only: a same-size change cannot be detected here. Later serving jobs
    # must rehash their saved index before loading; this collector never scans it.
    if storage.get("filename") != "index.faiss":
        raise RuntimeError("Unexpected saved index filename")
    index_path = checked_path(folder / "index.faiss")
    index_stat = index_path.lstat()
    if (not stat.S_ISREG(index_stat.st_mode) or type(storage.get("serialized_bytes")) is not int
            or storage["serialized_bytes"] <= 0 or index_stat.st_size != storage["serialized_bytes"]):
        raise RuntimeError("Saved index type or size differs: " + kind)
    indexes[kind] = {"relative_path": (folder / "index.faiss").as_posix(),
        "bytes": index_stat.st_size, "recorded_sha256": index_hash,
        "verification": "Regular-file size checked only; not opened, rehashed, loaded or archived"}

add_file(Path(sys.argv[4]).resolve(strict=True), "collection/task5_collect_ann_builds.sh")

# Accounting and quota remain private audit inputs. Only short statuses are printed.
commands = {
    "sacct": ["sacct", "-j", ",".join(jobs.values()), "--units=K", "-P",
              "--format=JobIDRaw,State,ExitCode,ElapsedRaw,AllocCPUS,ReqMem,MaxRSS,AllocTRES,TotalCPU,CPUTimeRAW,Submit,Start,End"],
    "quota": ["pace-quota"],
}
diagnostics = {}
for label, command in commands.items():
    record = {"timeout_s": 15}
    try:
        result = subprocess.run(command, capture_output=True, timeout=15)
        record.update(status="ok" if result.returncode == 0 else "failed", returncode=result.returncode)
        data = result.stdout + b"\nSTDERR:\n" + result.stderr
    except subprocess.TimeoutExpired as error:
        record.update(status="timeout", error_class=type(error).__name__)
        data = (error.stdout or b"") + b"\nSTDERR:\n" + (error.stderr or b"")
    except OSError as error:
        record.update(status="unavailable", error_class=type(error).__name__)
        data = (type(error).__name__ + "\n").encode()
    diagnostics[label] = record
    add_bytes("collection/" + label + ".txt", data)

add_bytes("collection/PRIVATE-EVIDENCE.txt", (
    "Private evidence archive. Raw Slurm logs and quota may contain personal/system details.\n"
    "Do not commit the archive or raw contents; publish only reviewed scientific exports.\n"
    "Saved ANN/source indexes, models, images, environments and caches are excluded.\n"
    "This preserves build evidence, not the saved indexes themselves. Retain indexes on PACE.\n"
    "Collector checks transport/completion receipts, not numerical validity or study results.\n"
).encode())
manifest = {"jobs": jobs, "required_files": [p.as_posix() for p in required],
    "diagnostics": diagnostics, "retained_indexes": indexes,
    "limits": {"per_file_bytes": PER_FILE, "total_payload_bytes": TOTAL},
    "scope": "Private bounded full ANN build/reload evidence; no benchmark or numerical audit",
    "excluded_by_design": ["saved ANN indexes", "exact source index", "query embeddings", "images",
                           "models", "environments", "caches", "unlisted files"],
    "files": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
              for name, data in payloads.items()}}
add_bytes("collection/manifest.json", (json.dumps(manifest, indent=2) + "\n").encode())
with archive.open("xb") as output:
    with tarfile.open(fileobj=output, mode="w:gz") as tar:
        for name, data in payloads.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o600
            info.uid = info.gid = info.mtime = 0
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(data))
with tarfile.open(archive, "r:gz") as tar:
    if tar.getnames() != list(payloads):
        raise RuntimeError("Archive member verification failed; partial archive retained")
    for member in tar:
        if not member.isfile() or tar.extractfile(member).read() != payloads[member.name]:
            raise RuntimeError("Archive payload verification failed; partial archive retained")
value = hashlib.sha256()
with archive.open("rb") as stream:
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        value.update(chunk)
with sidecar.open("x") as output:
    output.write(value.hexdigest() + "  " + archive.name + "\n")
print("TASK5 FULL ANN BUILD EVIDENCE ARCHIVE COMPLETE")
print("Archive: " + archive.name)
print("Bytes: " + str(archive.stat().st_size))
print("SHA256: " + value.hexdigest())
print("Diagnostics: " + ", ".join(name + "=" + data["status"] for name, data in diagnostics.items()))
print("Upload the archive and its .sha256 file privately. Original results were not modified.")
PY
