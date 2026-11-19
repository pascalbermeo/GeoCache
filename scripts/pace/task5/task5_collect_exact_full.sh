#!/usr/bin/env bash
# Collect completed full exact-search evidence privately; never rerun inference.
# Run: bash task5_collect_exact_full.sh JOBID
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Run this script with bash; do not source it."
    return 1
fi
set -euo pipefail
umask 077
if [[ $# != 1 || ! "$1" =~ ^[1-9][0-9]*$ ]]; then
    echo "Usage: bash task5_collect_exact_full.sh JOBID"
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
archive = root / ("task5-exact-full-" + job + ".tar.gz")
sidecar = Path(str(archive) + ".sha256")
for path in (archive, sidecar):
    if path.exists() or path.is_symlink():
        raise SystemExit("STOP: archive or checksum already exists; preserve it and inspect before retrying")

PER_FILE = 128 * 1024 * 1024
TOTAL = 512 * 1024 * 1024
payloads, required = {}, []
total_bytes = 0
CODE_NAMES = (
    "geocache/__init__.py", "geocache/contracts.py", "geocache/index/__init__.py",
    "geocache/index/results.py", "geocache/router/__init__.py",
    "geocache/router/calibration.py", "geocache/router/scoring.py", "geocache/router/signals.py")
NAMES = ("submitted.sbatch", "task5_exact_full.py", "g3_search_snapshot.py",
    "inputs.json", "runtime.json", "index-load.json", "metadata-load.json", "study-manifest.json",
    "conditions.jsonl", "summary.json", "completion.json", "completed.txt")
DATASETS = {"im2gps3k": (2997, 20), "yfcc4k": (4536, 220)}
SIZES = (1, 2, 4, 8, 16, 32, 64)
FROZEN = {
    "im2gps3k": {
        "features": "results/task4/prepare-7146768/im2gps3k-features.json",
        "policy": "results/task4/calibrate-7147078/im2gps3k-crossfit-policy.json",
        "records": "results/task4/full-im2gps3k-7152616/results/evaluation/records.jsonl"},
    "yfcc4k": {
        "features": "results/task4/prepare-7146768/yfcc4k_photographer_removed-features.json",
        "policy": "results/task4/calibrate-7147078/yfcc4k-photographer-transfer-policy.json",
        "records": "results/task4/full-yfcc4k_photographer_removed-7152619/results/evaluation/records.jsonl"}}
folder = Path("results/task5/exact-full-" + job)
log = Path("task5-exact-full-" + job + ".out")
optional_missing, frozen_context = [], {}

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


# Enumerate only this study's files, never recurse through project data.
required = [folder / name for name in NAMES] + [folder / "code" / name for name in CODE_NAMES] + [log]
for dataset, (count, depth) in DATASETS.items():
    required += [folder / dataset / name for name in (
        "reference-batches.jsonl", "full-reference.npz", "full-filter-variants.npz",
        "fresh-records.jsonl", "reconciliation.json", "reference.json", "warmups.jsonl", "batches.jsonl")]
    required += [folder / dataset / ("sample-reference-b%d.npz" % size) for size in SIZES]
    required += [folder / dataset / ("reference-batch-%05d.npz" % offset) for offset in range(0, count, 64)]
for relative in required:
    path = checked_path(relative)
    if not path.is_file():
        raise RuntimeError("Missing required evidence file: " + relative.as_posix())
    add_file(path, relative.as_posix())
if checked_path(folder / "failure.json").exists():
    raise RuntimeError("Failure receipt exists; preserve outputs and inspect")
marker = b"TASK5 FULL EXACT MEASUREMENTS COMPLETE"
if (marker not in payloads[log.as_posix()].splitlines()
        or payloads[(folder / "completed.txt").as_posix()].strip() != marker):
    raise RuntimeError("Exact completion marker missing")
inputs, runtime, study, summary, completion = [decoded(name) for name in (
    "inputs.json", "runtime.json", "study-manifest.json", "summary.json", "completion.json")]
if summary.get("measurement_complete") is not True or completion.get("measurement_complete") is not True:
    raise RuntimeError("Exact measurement completion receipt differs")
# False reconciliation is a result to preserve, not a failed measurement.
for name in ("frozen_coverage_applicable", "repeated_shape_consistent"):
    if type(summary.get(name)) is not bool or completion.get(name) is not summary[name]:
        raise RuntimeError("Exact reconciliation flags disagree across receipts")
require_hash("summary.json", completion.get("summary_sha256"))
require_hash("task5_exact_full.py", inputs.get("measurement_source_sha256"))
require_hash("g3_search_snapshot.py", runtime.get("exclusion_source_sha256"))
if set(runtime.get("source_hashes", {})) != set(CODE_NAMES):
    raise RuntimeError("Exact source-file checksum list differs")
for name in CODE_NAMES:
    require_hash("code/" + name, runtime["source_hashes"][name])
if (inputs.get("source_commit") != runtime.get("source_commit")
        or runtime.get("gpu_used") is not False
        or set(inputs.get("datasets", {})) != set(DATASETS)
        or study.get("batch_sizes") != list(SIZES)
        or study.get("timing_sample_count_per_dataset") != 512
        or study.get("warmup_batches_per_condition") != 2
        or study.get("reference_batch_size") != 64):
    raise RuntimeError("Exact input/runtime/study identity differs")
plan = study.get("condition_plan", [])
conditions = list(json_rows("conditions.jsonl"))
if (len(plan) != 54 or conditions != summary.get("conditions")
        or len(conditions) != len(plan)
        or [row.get("condition_id") for row in conditions] != list(range(54))
        or any(any(row.get(key) != expected.get(key) for key in
                   ("condition_id", "dataset", "batch_size", "repeat"))
               for row, expected in zip(conditions, plan))):
    raise RuntimeError("Exact completed condition sequence differs from plan")
if summary["repeated_shape_consistent"] != (not any(r["repeated_shape_mismatch_batches"] for r in conditions)):
    raise RuntimeError("Exact repeated-shape flag disagrees with conditions")
record_counts = {}
for dataset, (count, depth) in DATASETS.items():
    identity = inputs["datasets"][dataset]
    reference = decoded(dataset + "/reference.json")
    if (identity.get("rows") != count or identity.get("dimension") != 2304
            or len(identity.get("query_ids", [])) != count
            or reference.get("query_ids") != identity["query_ids"]
            or reference.get("depth") != depth or reference.get("reference_generation_batch") != 64
            or set(reference.get("files", {})) != {"full-reference.npz", "full-filter-variants.npz"}):
        raise RuntimeError("Exact reference identity differs: " + dataset)
    for name, receipt in reference["files"].items():
        require_hash(dataset + "/" + name, receipt.get("sha256"))
        if len(payloads[(folder / dataset / name).as_posix()]) != receipt.get("bytes"):
            raise RuntimeError("Exact reference byte count differs: " + dataset)
    fresh = list(json_rows(dataset + "/fresh-records.jsonl"))
    if ([r.get("manifest_row") for r in fresh] != list(range(count))
            or [r.get("query_id") for r in fresh] != identity["query_ids"]):
        raise RuntimeError("Exact fresh-record order/count differs: " + dataset)
    refs = list(json_rows(dataset + "/reference-batches.jsonl"))
    if ([r.get("offset") for r in refs] != list(range(0, count, 64))
            or [r.get("count") for r in refs] != [min(64, count-o) for o in range(0, count, 64)]):
        raise RuntimeError("Exact reference batch coverage differs: " + dataset)
    selected = [r for r in conditions if r["dataset"] == dataset]
    batches = list(json_rows(dataset + "/batches.jsonl"))
    warms = list(json_rows(dataset + "/warmups.jsonl"))
    if (len(batches) != sum(512 // r["batch_size"] for r in selected)
            or sum(r.get("count", 0) for r in batches) != 512 * len(selected)
            or len(warms) != 2 * len(selected)):
        raise RuntimeError("Exact timing batch/warmup counts differ: " + dataset)
    reconciliation = decoded(dataset + "/reconciliation.json")
    if ({k: v for k, v in reconciliation.items() if k != "mismatches"}
            != summary.get("reconciliation", {}).get(dataset)
            or reconciliation.get("queries") != count
            or reconciliation.get("mismatch_queries") != len(reconciliation.get("mismatches", []))
            or reconciliation.get("status") != ("mismatch" if reconciliation["mismatches"] else "matched")):
        raise RuntimeError("Exact full reconciliation receipts disagree: " + dataset)
    optional = folder / dataset / "sample-reconciliation-mismatches.jsonl"
    path = checked_path(optional)
    expected_mismatch = any(r["frozen_mismatch_queries"] for r in selected)
    if path.exists():
        add_file(path, optional.as_posix())
        if not list(json_rows(dataset + "/sample-reconciliation-mismatches.jsonl")):
            raise RuntimeError("Empty sample mismatch evidence: " + dataset)
    elif expected_mismatch:
        raise RuntimeError("Missing sample mismatch evidence: " + dataset)
    else:
        optional_missing.append(optional.as_posix())
    record_counts[dataset] = {"queries": len(fresh), "reference_batches": len(refs),
        "timing_batches": len(batches), "warmup_batches": len(warms), "conditions": len(selected),
        "full_reference_mismatch_queries": reconciliation["mismatch_queries"]}
expected_frozen = (all(r["status"] == "matched" for r in summary["reconciliation"].values())
    and not any(r["frozen_mismatch_queries"] or r["repeated_shape_mismatch_batches"] for r in conditions))
if summary["frozen_coverage_applicable"] != expected_frozen:
    raise RuntimeError("Exact frozen-coverage flag disagrees with recorded reconciliation")

# Include only the small, hash-bound frozen comparison inputs. Never follow the
# feature's metadata/index/checkpoint paths. Large E arrays are already preserved.
def comparison_path(value, suffix):
    path = Path(value)
    if ".." in path.parts:
        raise RuntimeError("Parent traversal in frozen comparison path")
    if path.is_absolute():
        for base in (root, Path(sys.argv[1]).absolute()):
            try:
                path = path.relative_to(base)
                break
            except ValueError:
                pass
        else:
            raise RuntimeError("Frozen comparison path is outside project root")
    if path.suffix != suffix:
        raise RuntimeError("Unexpected frozen comparison file type")
    return checked_path(path)


def add_comparison(path, name, expected):
    if path.lstat().st_size > 32 * 1024 * 1024:
        raise RuntimeError("Oversized frozen comparison input")
    add_file(path, name)
    if hashlib.sha256(payloads[name]).hexdigest() != expected:
        raise RuntimeError("Frozen comparison input checksum differs: " + name)


for dataset, fixed in FROZEN.items():
    identity = inputs["datasets"][dataset]
    context = {}
    for role, relative in fixed.items():
        suffix = ".jsonl" if role == "records" else ".json"
        name = "comparison/" + dataset + "/" + role + suffix
        add_comparison(checked_path(Path(relative)), name, identity[role + "_sha256"])
        context[role] = name
    feature = json.loads(payloads[context["features"]])
    sources = feature["source"]
    binding_name = "comparison/" + dataset + "/binding.json"
    add_comparison(comparison_path(sources["binding"], ".json"), binding_name, identity["binding_sha256"])
    context["binding"] = binding_name
    binding = json.loads(payloads[binding_name])
    if (binding.get("query_ids") != identity["query_ids"]
            or binding["sha256"].get("queries") != identity["query_sha256"]):
        raise RuntimeError("Frozen comparison query identity differs")
    for role, label, suffix in (("scores", "scores", ".npy"), ("rows", "rows", ".npy"),
                                ("query_csv", "queries", ".csv")):
        name = "comparison/" + dataset + "/" + role + suffix
        add_comparison(comparison_path(sources[role], suffix), name, binding["sha256"][label])
        context[role] = name
    frozen_context[dataset] = context
add_file(Path(sys.argv[3]).resolve(strict=True), "collection/task5_collect_exact_full.sh")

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
                raise RuntimeError("Exact job/step accounting is not COMPLETED 0:0; preserve outputs and inspect")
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
    "Private exact-search evidence. Raw logs, frozen records and quota can contain personal/system details.\n"
    "Do not commit the archive or raw contents; publish only reviewed scientific exports.\n"
    "Models, images, indexes, metadata corpus, E arrays, environments and caches are excluded.\n"
    "False reconciliation flags are preserved for diagnosis; no automatic rerun or numerical audit.\n"
    "Unavailable accounting/quota commands remain flagged for later review.\n"
).encode())
manifest = {"job": job, "required_files": [p.as_posix() for p in required],
    "optional_missing": optional_missing, "frozen_comparison": frozen_context,
    "diagnostics": diagnostics, "accounting_check": accounting_check,
    "record_counts": record_counts,
    "completion_flags": {key: summary[key] for key in
        ("measurement_complete", "frozen_coverage_applicable", "repeated_shape_consistent")},
    "limits": {"per_file_bytes": PER_FILE, "total_payload_bytes": TOTAL,
               "per_frozen_comparison_file_bytes": 32 * 1024 * 1024},
    "scope": "Private bounded exact-search evidence; no index load, benchmark, inference or numerical audit",
    "excluded_by_design": ["models", "images", "indexes", "metadata corpus", "E arrays", "environments", "caches", "unlisted files"],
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
print("TASK5 FULL EXACT EVIDENCE ARCHIVE COMPLETE")
print("Archive: " + archive.name)
print("Bytes: " + str(archive.stat().st_size))
print("SHA256: " + value.hexdigest())
print("Diagnostics: " + ", ".join(name + "=" + data["status"] for name, data in diagnostics.items()))
print("Frozen coverage applicable: " + str(summary["frozen_coverage_applicable"]))
print("Repeated shape consistent: " + str(summary["repeated_shape_consistent"]))
print("Upload the archive and its .sha256 file privately. Original results were not modified.")
PYTHON
