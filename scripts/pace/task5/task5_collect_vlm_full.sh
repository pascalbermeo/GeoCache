#!/usr/bin/env bash
# Collect completed full VLM timing evidence privately; never rerun inference.
# Run: bash task5_collect_vlm_full.sh JOBID
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Run this script with bash; do not source it."
    return 1
fi
set -euo pipefail
umask 077
if [[ $# != 1 || ! "$1" =~ ^[1-9][0-9]*$ ]]; then
    echo "Usage: bash task5_collect_vlm_full.sh JOBID"
    exit 1
fi
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
python3 -I -B - "$GEO_T5_ROOT" "$1" "$0" <<'PYTHON'
"""Bounded private transport/completion checks; numerical audit is separate."""
import csv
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
archive = root / ("task5-vlm-full-" + job + ".tar.gz")
sidecar = Path(str(archive) + ".sha256")
for path in (archive, sidecar):
    if path.exists() or path.is_symlink():
        raise SystemExit("STOP: archive or checksum already exists; preserve it and inspect before retrying")

PER_FILE = 128 * 1024 * 1024
TOTAL = 512 * 1024 * 1024
payloads, required = {}, []
total_bytes = 0
SOURCE_NAMES = (
    "submitted.sbatch", "vlm_client.py", "monitor.py", "expected-checksums.sha256",
    "code/geocache/__init__.py", "code/geocache/contracts.py",
    "code/geocache/vlm/__init__.py", "code/geocache/vlm/client.py")
NAMES = SOURCE_NAMES + (
    "PRIVATE-LOGS.txt", "client-runtime.json", "client-preflight.json", "selection.json",
    "server-runtime.json", "server-settings.json", "requests.jsonl", "groups.jsonl",
    "conditions.jsonl", "summary.json", "events.jsonl", "memory-samples.jsonl",
    "memory-monitor-finished.json", "memory-summary.json", "startup.json", "server-health.json",
    "monitor.stop", "completed.txt", "server.log")
folder = Path("results/task5/vlm-full-" + job)
log = Path("task5-vlm-full-" + job + ".out")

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



def decoded(name):
    return json.loads(payloads[(folder / name).as_posix()])


def json_rows(name):
    for line in payloads[(folder / name).as_posix()].splitlines():
        if not line.strip():
            raise RuntimeError("Empty JSONL evidence row: " + name)
        row = json.loads(line)
        if not isinstance(row, dict):
            raise RuntimeError("Non-object JSONL evidence row: " + name)
        yield row


def require_hash(name, expected):
    if (not isinstance(expected, str) or len(expected) != 64
            or hashlib.sha256(payloads[(folder / name).as_posix()]).hexdigest() != expected):
        raise RuntimeError("Small evidence checksum differs: " + name)


# Fixed allowlist only: do not recurse into model, image, environment or cache paths.
required = [folder / name for name in NAMES] + [log]
for relative in required:
    path = checked_path(relative)
    if not path.is_file():
        raise RuntimeError("Missing required evidence file: " + relative.as_posix())
    add_file(path, relative.as_posix())
marker = b"TASK5 FULL VLM COMPLETE"
if (marker not in payloads[log.as_posix()].splitlines()
        or payloads[(folder / "completed.txt").as_posix()].strip() != marker):
    raise RuntimeError("Full VLM completion marker missing; client-only marker is insufficient")
summary, preflight, memory, finished, health, runtime = [decoded(name) for name in (
    "summary.json", "client-preflight.json", "memory-summary.json",
    "memory-monitor-finished.json", "server-health.json", "client-runtime.json")]
if (any(record.get("status") != "passed" for record in (summary, preflight, memory))
        or summary.get("measurement_complete") is not True or summary.get("error") is not None
        or summary.get("all_recorded_responses_valid") is not True
        or summary.get("requests_with_retries_including_warmup") != 0
        or summary.get("invalid_responses_including_warmup") != 0
        or finished.get("status") != "stopped_cleanly" or health.get("healthy_at_end") is not True):
    raise RuntimeError("VLM completion/response/memory/health receipts differ; preserve and inspect")
if set(runtime.get("source_sha256", {})) != set(SOURCE_NAMES):
    raise RuntimeError("VLM source-file checksum list differs")
for name in SOURCE_NAMES:
    require_hash(name, runtime["source_sha256"][name])
require_hash("vlm_client.py", preflight.get("measurement_source_sha256"))
require_hash("selection.json", preflight.get("selection_sha256"))
if (summary.get("selection_sha256") != preflight.get("selection_sha256")
        or summary.get("request_settings") != preflight.get("request_settings")
        or runtime.get("request_settings") != preflight.get("request_settings")):
    raise RuntimeError("VLM selection/request-settings receipts differ")
plan = preflight.get("condition_plan", [])
if (len(plan) != 112 or summary.get("finished_conditions") != len(plan)
        or summary.get("conditions_planned") != len(plan)
        or preflight.get("concurrency_caps") != [1, 2, 4, 8, 16, 32, 64]
        or preflight.get("repeats") != 4 or preflight.get("warmup_groups_per_condition") != 2):
    raise RuntimeError("VLM full-study completion/plan counts differ")
counts = {"measured": 0, "warmup": 0}
for row in json_rows("requests.jsonl"):
    phase = row.get("phase")
    if (phase not in counts or row.get("clean_timing") is not True
            or row.get("valid_response") is not True or row.get("result", {}).get("attempts") != 1):
        raise RuntimeError("Invalid/retried request or unexpected phase in VLM evidence")
    counts[phase] += 1
for phase, expected in (("measured", 26740), ("warmup", 4064)):
    if (counts[phase] != expected or summary.get(phase + "_requests") != expected
            or summary.get(phase + "_requests_planned") != expected
            or preflight.get(phase + "_requests_planned") != expected
            or sum(row[phase + "_requests_planned"] for row in plan) != expected):
        raise RuntimeError("VLM request record/plan counts differ: " + phase)
condition_ids = [row.get("condition_id") for row in json_rows("conditions.jsonl")]
if condition_ids != [row.get("condition_id") for row in plan] or len(set(condition_ids)) != 112:
    raise RuntimeError("VLM completed condition sequence differs from plan")
group_counts = {"measured": 0, "warmup": 0}
for row in json_rows("groups.jsonl"):
    phase = row.get("phase")
    if phase not in group_counts:
        raise RuntimeError("Unexpected VLM group phase")
    group_counts[phase] += 1
for phase in group_counts:
    if group_counts[phase] != sum(row[phase + "_groups_planned"] for row in plan):
        raise RuntimeError("VLM group record/plan counts differ: " + phase)
sample_count = sum(1 for _ in json_rows("memory-samples.jsonl"))
if sample_count == 0 or memory.get("all_samples", {}).get("samples") != sample_count:
    raise RuntimeError("VLM memory sample count differs")
events = [row.get("event") for row in json_rows("events.jsonl")]
if events != ["preflight_start", "preflight_end", "validation_start", "validation_end",
              "server_launch", "server_ready", "client_start", "client_end", "health_passed"]:
    raise RuntimeError("VLM lifecycle event sequence differs")
for name in ("selection.json", "server-runtime.json", "server-settings.json", "startup.json"):
    if not isinstance(decoded(name), dict):
        raise RuntimeError("Non-object JSON evidence: " + name)
add_file(Path(sys.argv[3]).resolve(strict=True), "collection/task5_collect_vlm_full.sh")

# No separate shutdown timer/receipt was instrumented. Full logs and completed
# accounting provide post-job context; they do not establish exact shutdown time.
commands = {
    "sacct": ["sacct", "-j", job, "--units=K", "-P",
              "--format=JobIDRaw,State,ExitCode,ElapsedRaw,AllocCPUS,ReqMem,MaxRSS,AllocTRES,TotalCPU,CPUTimeRAW,Submit,Start,End"],
    "quota": ["pace-quota"],
}
diagnostics = {}
accounting_check = "unavailable"
for label, command in commands.items():
    record = {"timeout_s": 15}
    try:
        result = subprocess.run(command, capture_output=True, timeout=15)
        record.update(status="ok" if result.returncode == 0 else "failed", returncode=result.returncode)
        data = result.stdout + b"\nSTDERR:\n" + result.stderr
        if label == "sacct" and result.returncode == 0:
            rows = list(csv.DictReader(io.StringIO(result.stdout.decode()), delimiter="|"))
            by_id = {row.get("JobIDRaw"): row for row in rows}
            if job not in by_id or job + ".batch" not in by_id:
                raise RuntimeError("Completed job and batch accounting rows are missing; retry collection later")
            selected = [row for key, row in by_id.items() if key == job or key.startswith(job + ".")]
            if any(row.get("State") != "COMPLETED" or row.get("ExitCode") != "0:0" for row in selected):
                raise RuntimeError("VLM job/step accounting is not COMPLETED 0:0; preserve outputs and inspect")
            accounting_check = "completed_zero_exit_job_and_steps"
    except subprocess.TimeoutExpired as error:
        record.update(status="timeout", error_class=type(error).__name__)
        data = (error.stdout or b"") + b"\nSTDERR:\n" + (error.stderr or b"")
    except OSError as error:
        record.update(status="unavailable", error_class=type(error).__name__)
        data = (type(error).__name__ + "\n").encode()
    diagnostics[label] = record
    add_bytes("collection/" + label + ".txt", data)
add_bytes("collection/PRIVATE-EVIDENCE.txt", (
    "Private evidence archive. Raw server/Slurm logs and quota can contain personal/system details.\n"
    "Do not commit the archive or raw contents; publish only reviewed scientific exports.\n"
    "Models, images, indexes, environments, caches and unlisted files are excluded.\n"
    "Collector checks transport/completion and recorded counts, not numerical timing validity.\n"
    "Final marker precedes EXIT cleanup; no separate shutdown duration was instrumented.\n"
    "Full logs and post-job accounting are retained; command failures need later accounting review.\n"
).encode())
manifest = {"job": job, "required_files": [p.as_posix() for p in required],
    "diagnostics": diagnostics, "accounting_check": accounting_check,
    "record_counts": {"requests": counts, "conditions": len(condition_ids),
                      "groups": group_counts, "memory_samples": sample_count},
    "limits": {"per_file_bytes": PER_FILE, "total_payload_bytes": TOTAL},
    "scope": "Private bounded full VLM evidence; no inference or numerical timing audit",
    "shutdown_evidence": "Full server/Slurm logs and post-job accounting; shutdown time not instrumented",
    "excluded_by_design": ["models", "images", "indexes", "environments", "caches", "unlisted files"],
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
print("TASK5 FULL VLM EVIDENCE ARCHIVE COMPLETE")
print("Archive: " + archive.name)
print("Bytes: " + str(archive.stat().st_size))
print("SHA256: " + value.hexdigest())
print("Diagnostics: " + ", ".join(name + "=" + data["status"] for name, data in diagnostics.items()))
print("Upload the archive and its .sha256 file privately. Original results were not modified.")
PYTHON
