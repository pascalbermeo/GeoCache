#!/usr/bin/env bash
# Preserve existing ANN-scaling/VLM-pilot evidence; no Slurm submission or inference.
# Run on the login node: bash ~/scratch/geocache/task5_collect_latest.sh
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
import pwd
import stat
import subprocess
import sys
import tarfile
from datetime import datetime, timezone

# The user-facing scratch path may itself be a site-managed symlink. Resolve it
# once, then reject symlinks anywhere below that physical root in collected paths.
root = Path(sys.argv[1]).resolve(strict=True)
if not root.is_dir():
    raise SystemExit("STOP: project root is not a directory")
archive = root / "task5-latest-7159893-7160156.tar.gz"
checksum = Path(str(archive) + ".sha256")
for path in (archive, checksum):
    if path.exists() or path.is_symlink():
        raise SystemExit("STOP: already exists; keep it and inspect before retrying: " + str(path))

ann = Path("results/task5/ann-scale-7159893")
vlm = Path("results/task5/vlm-pilot-7160156")
jobs = {"ann-scale": "7159893", "vlm-pilot": "7160156"}
directories = [ann, vlm]
required = [ann / name for name in (
    "completed.txt", "started.txt", "submitted.sbatch", "ann_scale.py", "ann_snapshot.py",
    "expected-checksums.sha256", "checkout-head.txt", "inputs.json", "selection.json",
    "queries.npy", "phases.jsonl", "cpu.txt", "filesystem.txt")]
required += [vlm / name for name in (
    "completed.txt", "started.txt", "submitted.sbatch", "vlm_client.py", "monitor.py",
    "expected-checksums.sha256", "checkout-head.txt", "model-setup-manifest.json",
    "selection.json", "client-preflight.json", "client-runtime.json", "server-runtime.json",
    "server-settings.json", "server-launch.json", "startup.json", "server-health.json",
    "requests.jsonl", "groups.jsonl", "conditions.jsonl", "summary.json",
    "memory-samples.jsonl", "memory-summary.json", "server.log", "cpu.txt", "gpu.txt")]
sizes = (1, 2, 4, 8, 16, 32, 64)
for kind, search_values in (("hnsw", (32, 128)), ("ivfpq", (1, 8, 64, 256))):
    directory = ann / kind
    directories += [directory, directory / "build", directory / "serve"]
    required += [directory / "index.json", directory / "roundtrip-reference.npz"]
    for phase in ("build", "serve"):
        required += [directory / phase / name for name in (
            "summary.json", "phases.jsonl", "conditions.jsonl", "batches.jsonl")]
    for size in sizes:
        for repeat in range(3):
            required.append(directory / "build" / ("exact-b%d-r%d.npz" % (size, repeat)))
            for value in search_values:
                required.append(directory / "serve" / ("%s-%d-b%d-r%d.npz" % (kind, value, size, repeat)))
for directory in ("code/geocache", "code/geocache/vlm"):
    directories.append(vlm / directory)
for name in ("geocache/__init__.py", "geocache/contracts.py", "geocache/vlm/__init__.py", "geocache/vlm/client.py"):
    required.append(vlm / "code" / name)
required += [Path("task5-" + kind + "-" + job + ".out") for kind, job in jobs.items()]

suffixes = {".json", ".jsonl", ".npy", ".npz", ".txt", ".sha256", ".sbatch", ".py", ".log", ".out"}
per_file_limit = 16 * 1024 * 1024
total_limit = 100 * 1024 * 1024
payloads, excluded, optional_missing = {}, [], []
total_bytes = 0


def checked_path(relative, directory=False):
    path = root
    for component in relative.parts:
        if component in {".", ".."} or not component or relative.is_absolute():
            raise RuntimeError("Invalid relative evidence path: " + str(relative))
        path = path / component
        if path.is_symlink():
            raise RuntimeError("Symlink in evidence path: " + str(path))
    if directory and not path.is_dir():
        raise RuntimeError("Missing regular result directory: " + str(path))
    return path


def add_bytes(name, data):
    global total_bytes
    if name in payloads or len(data) > per_file_limit:
        raise RuntimeError("Duplicate or oversized evidence file: " + name)
    if total_bytes + len(data) > total_limit:
        raise RuntimeError("Evidence exceeds 100 MiB limit; inspect before collecting")
    payloads[name] = data
    total_bytes += len(data)


def add_file(path, name):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > per_file_limit:
        raise RuntimeError("Not a small regular evidence file: " + str(path))
    # O_NOFOLLOW is available on PACE Linux; it closes the final symlink race.
    with os.fdopen(os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        opened = os.fstat(stream.fileno())
        data = stream.read(per_file_limit + 1)
        after = os.fstat(stream.fileno())
    signature = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns)
    if (signature(before) != signature(opened) or signature(opened) != signature(after)
            or signature(after) != signature(path.lstat()) or len(data) != before.st_size):
        raise RuntimeError("Evidence changed while reading: " + str(path))
    add_bytes(name, data)


# Check the complete published output layout before creating any archive.
# These are existence/transport checks, not a scientific pass/fail audit.
for relative in required:
    path = checked_path(relative)
    if not path.is_file():
        raise RuntimeError("Missing required evidence file: " + str(path))
for relative in directories:
    directory = checked_path(relative, directory=True)
    for item in sorted(directory.iterdir()):
        name = item.relative_to(root).as_posix()
        st = item.lstat()
        if stat.S_ISREG(st.st_mode) and item.suffix in suffixes:
            add_file(item, name)
        elif item.is_symlink() and item.suffix in suffixes:
            raise RuntimeError("Symlink in evidence path: " + str(item))
        else:
            excluded.append({"path": name, "bytes": st.st_size,
                             "reason": "directory or non-evidence payload; not read by this direct-directory scan"})
for kind, job in jobs.items():
    relative = Path("task5-" + kind + "-" + job + ".out")
    add_file(checked_path(relative), relative.as_posix())

# Small historical receipts help link provenance. They are supplemental: absent
# ones are listed, never replaced with guesses or obtained by loading assets.
optional = (
    "task4-vlm/setup-manifest.json",
    "results/task4/client-setup-7150641/client-runtime.json",
    "results/task5/g3-setup-7158725/runtime.json",
    "results/task5/g3-setup-7158725/pip-freeze.txt",
    "results/task5/g3-setup-7158725/g3-source.sha256",
    "results/task5/assets-7158886/completion.json",
    "results/task5/assets-7158886/verified-files.jsonl",
    "results/task5/embed-pilot-7159137/summary.json",
    "results/task5/embed-pilot-7159137/selection.json",
    "results/task5/embed-pilot-7159137/provenance.json",
    "results/task5/embed-pilot-7159137/runtime.json",
    "data/task4-images-7147482/verified.json",
)
for name in optional:
    path = checked_path(Path(name))
    if path.exists():
        add_file(path, name)
    else:
        optional_missing.append(name)
add_file(Path(sys.argv[2]).absolute(), "collection/task5_collect_latest.sh")
if any(relative.as_posix() not in payloads for relative in required):
    raise RuntimeError("Required evidence omitted from bounded collection")

# No fetch, checkout, writes to git, environment activation, model/index reads or
# scheduler submission. Unavailable diagnostics remain explicit audit limitations.
commands = {
    "sacct": ["sacct", "-j", ",".join(jobs.values()), "--units=K",
              "--format=JobIDRaw,JobName,State,ExitCode,Start,End,ElapsedRaw,AllocCPUS,ReqMem,MaxRSS,AllocTRES,TotalCPU", "-P"],
    "quota": ["pace-quota"],
    "active-jobs": ["squeue", "--user", pwd.getpwuid(os.getuid()).pw_name, "--long"],
    "checkout-head": ["git", "-C", str(root / "code"), "rev-parse", "HEAD"],
    "checkout-status": ["git", "-C", str(root / "code"), "status", "--short", "--branch", "--untracked-files=no"],
}
diagnostics = {}
for label, command in commands.items():
    print("Collecting " + label + "...", flush=True)
    record = {"command": command, "timeout_s": 30, "started_utc": datetime.now(timezone.utc).isoformat()}
    try:
        result = subprocess.run(command, capture_output=True, timeout=30,
                                env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
        record.update(returncode=result.returncode, status="ok" if result.returncode == 0 else "failed")
        output = result.stdout + b"\nSTDERR:\n" + result.stderr
    except subprocess.TimeoutExpired as error:
        record.update(status="timeout", error=str(error))
        output = (error.stdout or b"") + b"\nSTDERR:\n" + (error.stderr or b"")
    except OSError as error:
        record.update(status="unavailable", error=str(error))
        output = str(error).encode() + b"\n"
    record["finished_utc"] = datetime.now(timezone.utc).isoformat()
    diagnostics[label] = record
    add_bytes("collection/" + label + ".txt", output)
    if record["status"] != "ok":
        print("WARNING: " + label + " " + record["status"] + "; retained as an audit limitation", flush=True)

manifest = {"collected_utc": datetime.now(timezone.utc).isoformat(), "root": str(root),
            "jobs": jobs, "diagnostics": diagnostics, "optional_missing": optional_missing,
            "excluded": excluded, "required_files": [p.as_posix() for p in required],
            "limits": {"per_file_bytes": per_file_limit, "total_payload_bytes": total_limit},
            "scope": "Small evidence transport only; no benchmark or scientific audit. Large indexes/models/images/caches remain on PACE. Checkout status lists tracked changes only.",
            "files": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                      for name, data in payloads.items()}}
add_bytes("collection/manifest.json", (json.dumps(manifest, indent=2) + "\n").encode())
with archive.open("xb") as output:
    with tarfile.open(fileobj=output, mode="w:gz") as tar:
        for name, data in payloads.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o644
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
print("TASK5 LATEST EVIDENCE ARCHIVE COMPLETE")
print("Archive: " + str(archive))
print("Bytes: " + str(archive.stat().st_size))
print("SHA256: " + digest)
print("Diagnostics: " + ", ".join(label + "=" + item["status"] for label, item in diagnostics.items()))
print("Upload the archive and its .sha256 file. Existing results were not modified.")
PY
