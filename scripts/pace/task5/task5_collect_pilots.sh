#!/usr/bin/env bash
# Collect the four completed Task 5 jobs without loading models or indexes.
# Run on the login node: bash ~/scratch/geocache/task5_collect_pilots.sh
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Run this script with bash; do not source it."
    return 1
fi
set -euo pipefail
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
python3 -I -B - "$GEO_T5_ROOT" "$0" <<'PY'
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
from datetime import datetime, timezone

root = Path(sys.argv[1]).resolve(strict=True)
archive = root / "task5-pilots-7159137-7159594.tar.gz"
checksum = Path(str(archive) + ".sha256")
for path in (archive, checksum):
    if path.exists() or path.is_symlink():
        raise SystemExit("STOP: already exists; keep it and inspect before retrying: " + str(path))

jobs = {"g3-setup": "7158725", "assets": "7158886",
        "embed-pilot": "7159137", "ann-pilot": "7159594"}
directories = [Path("results/task5") / (kind + "-" + job) for kind, job in jobs.items()]
directories += [directories[-1] / kind for kind in ("hnsw", "ivfpq")]
required = {
    "g3-setup": ("completed.txt", "runtime.json", "submitted.sbatch"),
    "assets": ("completed.txt", "completion.json", "verified-files.jsonl", "submitted.sbatch"),
    "embed-pilot": ("completed.txt", "summary.json", "selection.json", "provenance.json",
                    "E_g3_im2gps3k_pilot.npy", "submitted.sbatch"),
    "ann-pilot": ("completed.txt", "inputs.json", "selection.json", "queries.npy", "submitted.sbatch"),
}
suffixes = {".json", ".jsonl", ".npy", ".npz", ".txt", ".sha256", ".sbatch", ".py"}
payloads = {}
excluded = []
per_file_limit = 10 * 1024 * 1024
total_limit = 50 * 1024 * 1024


def add_bytes(name, data):
    if name in payloads or len(data) > per_file_limit:
        raise RuntimeError("Duplicate or oversized evidence file: " + name)
    if sum(len(value) for value in payloads.values()) + len(data) > total_limit:
        raise RuntimeError("Evidence exceeds 50 MiB limit; inspect before collecting")
    payloads[name] = data


def add_file(path, name):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > per_file_limit:
        raise RuntimeError("Not a small regular file: " + str(path))
    data = path.read_bytes()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
        raise RuntimeError("Evidence changed while reading: " + str(path))
    add_bytes(name, data)


for kind, job in jobs.items():
    for name in required[kind]:
        path = root / "results/task5" / (kind + "-" + job) / name
        if not path.is_file() or path.is_symlink():
            raise RuntimeError("Missing regular evidence file: " + str(path))
for directory in directories[-2:]:
    for name in ("summary.json", "index.json", "conditions.jsonl", "batches.jsonl", "phases.jsonl"):
        if not (root / directory / name).is_file():
            raise RuntimeError("Missing ANN evidence: " + str(directory / name))

# Bounded, direct-directory scan only: no cache, images, weights or index payloads.
for directory in directories:
    path = root / directory
    if not path.is_dir() or path.is_symlink():
        raise RuntimeError("Expected a regular result directory: " + str(path))
    for item in sorted(path.iterdir()):
        relative = item.relative_to(root).as_posix()
        if item.suffix in suffixes or item.name == "g3-source.tar.gz":
            add_file(item, relative)
        else:
            excluded.append({"path": relative, "bytes": item.lstat().st_size,
                             "reason": "directory or non-evidence payload; not read"})
for kind, job in jobs.items():
    name = "task5-" + kind + "-" + job + ".out"
    add_file(root / name, name)
add_file(Path(sys.argv[2]), "collection/task5_collect_pilots.sh")

# Diagnostics are read-only. Unavailable commands/timeouts are recorded, not hidden.
commands = {
    "sacct": ["sacct", "-j", ",".join(jobs.values()),
              "--format=JobIDRaw,JobName,State,ExitCode,ElapsedRaw,AllocCPUS,ReqMem,MaxRSS,AllocTRES", "-P"],
    "quota": ["pace-quota"],
    "checkout": ["git", "-C", str(root / "code"), "rev-parse", "HEAD"],
}
diagnostics = {}
for label, command in commands.items():
    print("Collecting " + label + "...", flush=True)
    try:
        result = subprocess.run(command, capture_output=True, timeout=30,
                                env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
        diagnostics[label] = {"command": command, "returncode": result.returncode}
        add_bytes("collection/" + label + ".txt", result.stdout + b"\nSTDERR:\n" + result.stderr)
    except (OSError, subprocess.TimeoutExpired) as error:
        diagnostics[label] = {"command": command, "error": str(error)}

manifest = {"collected_utc": datetime.now(timezone.utc).isoformat(), "root": str(root),
            "jobs": jobs, "diagnostics": diagnostics, "excluded": excluded,
            "scope": "Small evidence bundle; excludes ANN indexes, full source index, models and images. Not a scientific audit.",
            "files": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                      for name, data in payloads.items()}}
add_bytes("collection/manifest.json", (json.dumps(manifest, indent=2) + "\n").encode())
with archive.open("xb") as output:
    with tarfile.open(fileobj=output, mode="w:gz") as tar:
        for name, data in payloads.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(data))
with tarfile.open(archive, "r:gz") as tar:
    if tar.getnames() != list(payloads):
        raise RuntimeError("Archive member verification failed; partial archive retained")
    for member in tar:
        if not member.isfile() or tar.extractfile(member).read() != payloads[member.name]:
            raise RuntimeError("Archive content verification failed; partial archive retained")
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
with checksum.open("x") as output:
    output.write(digest + "  " + archive.name + "\n")
print("TASK5 PILOT EVIDENCE ARCHIVE COMPLETE")
print("Archive: " + str(archive))
print("Bytes: " + str(archive.stat().st_size))
print("SHA256: " + digest)
print("Upload the archive and its .sha256 file. Existing results were not modified.")
PY
