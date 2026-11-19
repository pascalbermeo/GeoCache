#!/usr/bin/env bash
# Collect a completed full embedding job for private audit and durable backup.
# No inference, Slurm submission, environment changes or original-output changes.
# Run: bash task5_collect_embed_full.sh JOBID
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Run this script with bash; do not source it."
    return 1
fi
set -euo pipefail
umask 077
if [[ $# != 1 || ! "$1" =~ ^[1-9][0-9]*$ ]]; then
    echo "Usage: bash task5_collect_embed_full.sh JOBID"
    exit 1
fi
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
python3 -I -B - "$GEO_T5_ROOT" "$1" "$0" <<'PY'
"""Bounded evidence transport; numerical measurements are audited separately."""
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
job = sys.argv[2]
if not root.is_dir() or not job.isascii() or not job.isdigit() or int(job) <= 0:
    raise SystemExit("Invalid project root or job ID")
folder = Path("results/task5/embed-full-" + job)
log = Path("task5-embed-full-" + job + ".out")
archive = root / ("task5-embed-full-" + job + ".tar.gz")
sidecar = Path(str(archive) + ".sha256")
for path in (archive, sidecar):
    if path.exists() or path.is_symlink():
        raise SystemExit("STOP: archive or checksum already exists; preserve it and inspect before retrying")

PER_FILE = 64 * 1024 * 1024
TOTAL = 160 * 1024 * 1024
payloads, optional_missing = {}, []
total_bytes = 0
required = [folder / name for name in (
    "submitted.sbatch", "embed_full.py", "g3_search_snapshot.py", "expected-checksums.sha256",
    "checkout-head.txt", "started.txt", "completed.txt", "runtime.json", "provenance.json",
    "study-manifest.json", "preflight.json", "model-load.json", "summary.json")]
datasets = {"im2gps3k": 2997, "yfcc4k": 4536}
for dataset in datasets:
    required += [folder / dataset / name for name in (
        "E_g3_" + dataset + ".npy", "selection.json", "generation-start.json",
        "generation-batches.jsonl", "generation.json", "warmups.jsonl",
        "batches.jsonl", "conditions.jsonl")]
required.append(log)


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


# Exact allowlist: never walk an environment, cache, image or model directory.
for relative in required:
    path = checked_path(relative)
    if not path.is_file():
        raise RuntimeError("Missing required evidence file: " + relative.as_posix())
    add_file(path, relative.as_posix())
summary = json.loads(payloads[(folder / "summary.json").as_posix()])
if summary.get("status") != "passed" or len(summary.get("conditions", [])) != 54:
    raise RuntimeError("Full embedding summary is not a completed 54-condition report")
if b"TASK5 FULL EMBEDDING COMPLETE" not in payloads[log.as_posix()].splitlines():
    raise RuntimeError("Full embedding completion marker is missing from the log")
if not payloads[(folder / "completed.txt").as_posix()].strip():
    raise RuntimeError("Empty completion receipt")
if checked_path(folder / "failure.json").exists():
    raise RuntimeError("Failure receipt exists; preserve outputs and inspect before collecting as complete")
for dataset, count in datasets.items():
    receipt = json.loads(payloads[(folder / dataset / "generation.json").as_posix()])
    array_name = "E_g3_" + dataset + ".npy"
    data = payloads[(folder / dataset / array_name).as_posix()]
    if (receipt.get("status") != "passed" or receipt.get("rows") != count
            or receipt.get("dimension") != 2304 or receipt.get("dtype") != "float32"
            or receipt.get("array") != array_name or receipt.get("array_bytes") != len(data)
            or receipt.get("array_sha256") != hashlib.sha256(data).hexdigest()):
        raise RuntimeError("Generation receipt/array checksum differs: " + dataset)

optional = (
    "results/task5/g3-setup-7158725/runtime.json",
    "results/task5/assets-7158886/completion.json",
    "results/task5/assets-7158886/verified-files.jsonl",
    "results/task5/embed-pilot-7159137/runtime.json",
    "results/task5/embed-pilot-7159137/provenance.json",
    "results/task5/embed-pilot-7159137/summary.json",
    "results/task5/embed-pilot-7159137/selection.json",
    "results/task5/embed-pilot-7159137/E_g3_im2gps3k_pilot.npy",
    "data/task4-images-7147482/verified.json",
    "data/g3/im2gps3k_places365.csv", "data/g3/yfcc4k_places365.csv")
for name in optional:
    path = checked_path(Path(name))
    if path.exists():
        add_file(path, name)
    else:
        optional_missing.append(name)
add_file(Path(sys.argv[3]).resolve(strict=True), "collection/task5_collect_embed_full.sh")

# Accounting and quota remain private audit inputs. Only short statuses are printed.
commands = {
    "sacct": ["sacct", "-j", job, "--units=K", "-P",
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
    "Private audit and backup archive. Raw Slurm logs, quota and historical receipts may\n"
    "contain personal/system details. Do not commit this archive or its raw contents.\n"
    "Publish only reviewed scientific results/settings with personal details removed.\n"
    "Full query E arrays are included for backup; model/image/full-index payloads are excluded.\n"
    "Collector checks transport/completion receipts, not numerical validity or final study results.\n").encode())
manifest = {"job_id": job, "required_files": [p.as_posix() for p in required],
    "optional_missing": optional_missing, "diagnostics": diagnostics,
    "limits": {"per_file_bytes": PER_FILE, "total_payload_bytes": TOTAL},
    "scope": "Private bounded evidence and full-query embedding backup; no inference or numerical audit",
    "excluded_by_design": ["images", "models", "full search indexes", "environments", "caches", "temporary files"],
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
print("TASK5 FULL EMBEDDING EVIDENCE ARCHIVE COMPLETE")
print("Archive: " + archive.name)
print("Bytes: " + str(archive.stat().st_size))
print("SHA256: " + value.hexdigest())
print("Diagnostics: " + ", ".join(name + "=" + data["status"] for name, data in diagnostics.items()))
print("Upload the archive and its .sha256 file privately. Original results were not modified.")
PY
