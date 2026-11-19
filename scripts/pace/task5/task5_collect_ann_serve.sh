#!/usr/bin/env bash
# Collect completed ANN serving evidence privately; never load or rebuild indexes.
# Run: bash task5_collect_ann_serve.sh HNSW_JOBID IVFPQ_JOBID
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Run this script with bash; do not source it."
    return 1
fi
set -euo pipefail
umask 077
if [[ $# != 2 || ! "$1" =~ ^[1-9][0-9]*$ || ! "$2" =~ ^[1-9][0-9]*$ || "$1" == "$2" ]]; then
    echo "Usage: bash task5_collect_ann_serve.sh HNSW_JOBID IVFPQ_JOBID"
    exit 1
fi
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
python3 -I -B - "$GEO_T5_ROOT" "$1" "$2" "$0" <<'PYTHON'
"""Bounded private evidence transport; numerical audit remains separate."""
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
jobs = dict(zip(("hnsw", "ivfpq"), sys.argv[2:4]))
if (not root.is_dir() or len(set(jobs.values())) != 2 or any(
        not value.isascii() or not value.isdigit() or int(value) <= 0 for value in jobs.values())):
    raise SystemExit("Invalid project root or distinct job IDs")
stem = "task5-ann-serve-" + "-".join(jobs.values())
archive = root / (stem + ".tar.gz")
sidecar = Path(str(archive) + ".sha256")
for path in (archive, sidecar):
    if path.exists() or path.is_symlink():
        raise SystemExit("STOP: archive or checksum already exists; preserve it before retrying")

PER_FILE, TOTAL = 128 * 1024 * 1024, 512 * 1024 * 1024
payloads, required, record_counts, flags, submissions = {}, [], {}, {}, {}
total_bytes = 0
EXACT_JOB = "7164446"
EXACT_SUMMARY_SHA = "3222a3256ab6f2a78b21c1c576a1166e29c2e3ee1dc4bd052cf38e15628754cb"
INDEX_SHA = "e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861"
METADATA_SHA = "9c53a91992f7d2d25dd079d36e0317d310b51cb475b52e77ad842c30090ea3cb"
SOURCE_COMMIT = "e491aaf5a466e613f0843c33d5b276bd1029dbb8"
SOURCE_HASHES = {
    "submitted.sbatch": "d04195add4c0c7c283b3aa777aedc67522207d2c7a0cf29437805c6dc0878e9c",
    "task5_ann_serve_full.py": "09eca5d97cd89a0e31cffd86b0a29eef601f4796b56ea8abcdc48766a97a2953",
    "task5_exact_full.py": "7037345db07b036466ca4e70246f489406d39fe6afe4eb50dfebfe91a76b7ee4",
    "g3_search_snapshot.py": "595caada21d5b7b4e6d0cea7b59f8ab232713b1d80a84880a918720f5d7124d2",
    "code/geocache/__init__.py": "4bb2a2ca6b431c70b5062a41a816125b4c090727358a28f8038c3ee42ceead97",
    "code/geocache/contracts.py": "db36f9e3be00e0943565dda5aef33bb386ddfdda0eae07728d835afa45115660",
    "code/geocache/index/__init__.py": "abeb85005701864af6c7c3aaa3a651f6d4cf78b1fb1c18664fcc460014c35b51",
    "code/geocache/index/results.py": "8ee82d2d80fd7c68aa8a81d7fb4add3cc09a4271a2169d8a8c8a1261231646c9",
    "code/geocache/router/__init__.py": "ad10a93c6821f3ea59c129025a8f6e98ca418e889535cb53c72f0aa3c5123222",
    "code/geocache/router/calibration.py": "6744b84e43d84188475843ec968b390238b67f4c8b9284d745257f8e517d7f5e",
    "code/geocache/router/scoring.py": "90c17856d53ae580ae0e08ebe3332b28b13cc7e48466bf981f80997fc59f1f08",
    "code/geocache/router/signals.py": "c17add2a7e4906d0472b7c70b8836ddbbf9f247efbb41b429c63be0e4c9ed716"}
NAMES = tuple(SOURCE_HASHES) + ("inputs.json", "runtime.json", "run-start.json",
    "index-load.json", "metadata-load.json", "saved-index.json", "exact-reference-identities.json",
    "study-manifest.json", "conditions.jsonl", "summary.json", "completion.json", "completed.txt")
SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
VALUES = {"hnsw": (32, 64, 128, 256, 512), "ivfpq": (1, 4, 16, 64, 256)}
BUILDS = {
    "hnsw": {"job": "7164448", "bytes": 39111161782,
             "sha256": "074473b49de83ffcbe17e8d2bf8567e4929a5735fc3d0d8a0b92da54fd1777aa"},
    "ivfpq": {"job": "7164449", "bytes": 468841356,
              "sha256": "c4becd449381b201f1904a8a09204225d24f5355ace5e506948b464882b22b26"}}
DATASETS = {"im2gps3k": (2997, 20), "yfcc4k": (4536, 220)}
INPUT_HASHES = {
    "im2gps3k": ("aaeb413a12a5f802bd966409203b1232d7fdc53bf5fbd8a85dce68cef0128c64",
                  "0f243d1e23cbb4ab8f0a83fa045ebae642dac2458fb94a1540db6f5f5588031d"),
    "yfcc4k": ("6bf74c5a2a32f995c2012531d53f39d9d328a55cfcb83ad086f3b8fa05b3632e",
               "7de78c5d013d99eefa2a970707942166d08f96b4f9da403b8c3c5cab33228d32")}
REFERENCE_HASHES = {
    "im2gps3k": {"full": "b7ff511c25a1cd5f2ffb6f27b8b5a59212530911a8c58ec9ff2d6d98e4c4dd00",
        "small": "d83ffcf3d6fd74b56f6b65a782c34318755ba158880a8857ee65b5231f1bf57c",
        "32": "237b3b9ef3d58297734317c3cd939958b7282b1b65e8c662ca77f80a1dbc8e6e",
        "64": "e8bfa8aef9552eba611f39b78b72f9efa94f8d12ca3324d7fa116b35c70f13c3"},
    "yfcc4k": {"full": "40424ac93c1c8c9433ee03acd51b50305ddb0229662eac8b17ca1260cbe28d11",
        "small": "72584b4463dfc0914f110ea5f9af87291b956276fec554299ad875eae84e7d3c",
        "32": "37bf688b39c59b9dc296df6173ce04d2a08ea23de413687087a90f10b883e9dd",
        "64": "01b5b5aee000b8f2ca9a98d44f4d5c550c3ada4682ef2792da27aaa545a5642f"}}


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
    if not stat.S_ISREG(before.st_mode) or before.st_size > PER_FILE or before.st_size == 0:
        raise RuntimeError("Not a nonempty bounded regular evidence file: " + name)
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


def json_rows(folder, name):
    for line in payloads[(folder / name).as_posix()].splitlines():
        if not line.strip():
            raise RuntimeError("Empty JSONL evidence row: " + name)
        row = json.loads(line)
        if not isinstance(row, dict):
            raise RuntimeError("Non-object JSONL evidence row: " + name)
        yield row


def require_hash(folder, name, expected):
    if (not isinstance(expected, str) or len(expected) != 64
            or hashlib.sha256(payloads[(folder / name).as_posix()]).hexdigest() != expected):
        raise RuntimeError("Small evidence checksum differs: " + (folder / name).as_posix())


def condition_plan():
    plan = []
    base = [(dataset, size) for size in SIZES for dataset in DATASETS]
    for repeat in range(max(REPEATS.values())):
        rotated = base[repeat % len(base):] + base[:repeat % len(base)]
        if repeat % 2:
            rotated.reverse()
        for dataset, size in rotated:
            if repeat < REPEATS[size]:
                plan.append({"condition_id": len(plan), "dataset": dataset,
                             "batch_size": size, "repeat": repeat})
    return plan


plan = condition_plan()
expected_references = {}
for dataset, hashes in REFERENCE_HASHES.items():
    expected_references[dataset + "/full-reference.npz"] = hashes["full"]
    for size in SIZES:
        expected_references[dataset + "/sample-reference-b%d.npz" % size] = hashes["small" if size <= 16 else str(size)]

# Fixed paths only. Do not walk project data, load arrays, or open any index.
for kind, job in jobs.items():
    folder = Path("results/task5/ann-serve-full-" + kind + "-" + job)
    log = Path("task5-ann-serve-full-" + job + ".out")
    receipt_path = Path("results/task5/ann-serve-submit-" + kind + ".json")
    selected = [folder / name for name in NAMES] + [log, receipt_path]
    for value in VALUES[kind]:
        for dataset in DATASETS:
            sub = folder / ("search-%d" % value) / dataset
            selected += [sub / name for name in ("full-batches.jsonl", "full-records.jsonl",
                "full-results.npz", "full-summary.json", "batches.jsonl", "warmups.jsonl")]
            selected += [sub / ("sample-results-b%d.npz" % size) for size in SIZES]
    required.extend(selected)
    for relative in selected:
        add_file(checked_path(relative), relative.as_posix())
    if checked_path(folder / "failure.json").exists():
        raise RuntimeError("Failure receipt exists; preserve outputs and inspect")
    marker = ("TASK5 FULL ANN SERVING COMPLETE " + kind).encode()
    if (marker not in payloads[log.as_posix()].splitlines()
            or payloads[(folder / "completed.txt").as_posix()].strip() != marker):
        raise RuntimeError("ANN serving completion marker missing: " + kind)
    for name, sha in SOURCE_HASHES.items():
        require_hash(folder, name, sha)
    inputs, runtime, started, study, summary, completion, index, load, references = [decoded(folder, name) for name in
        ("inputs.json", "runtime.json", "run-start.json", "study-manifest.json", "summary.json",
         "completion.json", "saved-index.json", "index-load.json", "exact-reference-identities.json")]
    if (summary.get("measurement_complete") is not True or completion.get("measurement_complete") is not True
            or any(record.get("kind") != kind for record in (started, study, summary, completion, load))
            or summary.get("conditions_completed") != 270 or summary.get("conditions_planned") != 270
            or completion.get("conditions_completed") != 270 or completion.get("no_accuracy_claim") is not True):
        raise RuntimeError("ANN serving completion/condition count differs: " + kind)
    require_hash(folder, "summary.json", completion.get("summary_sha256"))
    if (runtime.get("helper_sha256") != SOURCE_HASHES["task5_ann_serve_full.py"]
            or runtime.get("exact_helper_sha256") != SOURCE_HASHES["task5_exact_full.py"]
            or runtime.get("submitted_script_sha256") != SOURCE_HASHES["submitted.sbatch"]
            or runtime.get("source_hashes") != {name[5:]: sha for name, sha in SOURCE_HASHES.items() if name.startswith("code/")}
            or inputs.get("measurement_source_sha256") != SOURCE_HASHES["task5_exact_full.py"]
            or inputs.get("source_commit") != SOURCE_COMMIT
            or inputs.get("full_index_sha256") != INDEX_SHA or inputs.get("metadata_sha256") != METADATA_SHA
            or runtime.get("gpu_used") is not False or runtime.get("exact_source_loaded") is not False
            or runtime.get("exact_cpu_model_matched") is not True
            or runtime.get("faiss_threads") != 16 or runtime.get("blas_threads") != 1
            or runtime.get("cpu_model") != "AMD EPYC 7513 32-Core Processor"):
        raise RuntimeError("ANN source/runtime identity differs: " + kind)
    config = index.get("config", {})
    build = BUILDS[kind]
    if (started.get("status") != "in_progress" or started.get("build_job") != build["job"]
            or started.get("exact_job") != EXACT_JOB or index.get("sha256") != build["sha256"]
            or completion.get("index_sha256") != build["sha256"] or load.get("sha256") != build["sha256"]
            or index.get("filename") != "index.faiss" or index.get("serialized_bytes") != build["bytes"]
            or load.get("serialized_bytes") != build["bytes"] or load.get("exact_source_loaded") is not False
            or config.get("kind") != kind or config.get("source_rows") != 4122119
            or config.get("dimension") != 2304 or index.get("source_sha256") != INDEX_SHA):
        raise RuntimeError("Saved index identity receipts differ: " + kind)
    if (any(record.get("search_values") != list(VALUES[kind]) for record in (started, study, summary))
            or study.get("batch_sizes") != list(SIZES) or study.get("condition_plan_per_search_value") != plan
            or study.get("full_reference_batch_size") != 64 or study.get("timing_sample_count_per_dataset") != 512
            or study.get("warmup_batches_per_condition") != 2
            or study.get("repeats_by_batch_size") != {str(k): v for k, v in REPEATS.items()}
            or study.get("exact_frozen_reconciliation") is not False or study.get("accuracy_claim") is not False
            or references.get("exact_job") != EXACT_JOB or references.get("summary_sha256") != EXACT_SUMMARY_SHA
            or references.get("frozen_coverage_applicable") is not False
            or references.get("reference_files_sha256") != expected_references):
        raise RuntimeError("ANN study or exact-reference identity differs: " + kind)
    conditions = list(json_rows(folder, "conditions.jsonl"))
    expected_conditions = [{"search_value": value, **item} for value in VALUES[kind] for item in plan]
    if (conditions != summary.get("conditions") or len(conditions) != 270
            or any(any(row.get(key) != expected[key] for key in expected)
                   for row, expected in zip(conditions, expected_conditions))
            or any(type(row.get("same_shape_repeat_consistent")) is not bool for row in conditions)
            or type(summary.get("same_shape_repeats_consistent")) is not bool
            or summary["same_shape_repeats_consistent"] != all(row["same_shape_repeat_consistent"] for row in conditions)):
        raise RuntimeError("ANN condition sequence/repeat receipts differ: " + kind)
    if set(inputs.get("datasets", {})) != set(DATASETS):
        raise RuntimeError("ANN input dataset names differ")
    full_reports, counts = [], {}
    for value in VALUES[kind]:
        for dataset, (count, depth) in DATASETS.items():
            identity = inputs["datasets"][dataset]
            names, sample = identity.get("query_ids", []), identity.get("timing_rows", [])
            if (identity.get("rows") != count or identity.get("dimension") != 2304
                    or len(names) != count or len(set(names)) != count
                    or len(sample) != 512 or len(set(sample)) != 512
                    or any(type(i) is not int or not 0 <= i < count for i in sample)
                    or identity.get("array_sha256") != INPUT_HASHES[dataset][0]
                    or identity.get("query_sha256") != INPUT_HASHES[dataset][1]):
                raise RuntimeError("ANN query/sample identity differs: " + dataset)
            sub = folder / ("search-%d" % value) / dataset
            report = decoded(sub, "full-summary.json")
            if (report.get("search_value") != value or report.get("dataset") != dataset
                    or report.get("batch_size") != 64 or report.get("queries") != count):
                raise RuntimeError("ANN full-reference summary identity differs")
            require_hash(sub, "full-results.npz", report.get("result_sha256"))
            full_reports.append(report)
            fresh = list(json_rows(sub, "full-records.jsonl"))
            full_batches = list(json_rows(sub, "full-batches.jsonl"))
            if ([r.get("manifest_row") for r in fresh] != list(range(count))
                    or [r.get("query_id") for r in fresh] != names
                    or [r.get("offset") for r in full_batches] != list(range(0, count, 64))
                    or [r.get("count") for r in full_batches] != [min(64, count-o) for o in range(0, count, 64)]
                    or any(r.get("depth") != depth for r in full_batches)):
                raise RuntimeError("ANN full-query coverage/order differs")
            selected_plan = [r for r in plan if r["dataset"] == dataset]
            batches = list(json_rows(sub, "batches.jsonl"))
            warmups = list(json_rows(sub, "warmups.jsonl"))
            expected_batches = [(r, first) for r in selected_plan for first in range(0, 512, r["batch_size"])]
            expected_warmups = [(r, warm) for r in selected_plan for warm in range(2)]
            if (len(batches) != len(expected_batches) or len(warmups) != len(expected_warmups)
                    or any(any(row.get(key) != item[key] for key in item) or row.get("sample_offset") != first
                           or row.get("count") != item["batch_size"] or row.get("depth") != depth
                           or row.get("manifest_rows") != sample[first:first + item["batch_size"]]
                           for row, (item, first) in zip(batches, expected_batches))
                    or any(any(row.get(key) != item[key] for key in item) or row.get("warmup") != warm
                           or row.get("count") != item["batch_size"] or row.get("depth") != depth
                           for row, (item, warm) in zip(warmups, expected_warmups))):
                raise RuntimeError("ANN sample batch/warmup coverage differs")
            counts[str(value) + "/" + dataset] = {"full_queries": count, "full_batches": len(full_batches),
                "timing_batches": len(batches), "timing_query_executions": sum(r["count"] for r in batches),
                "warmup_batches": len(warmups), "conditions": len(selected_plan)}
    if full_reports != summary.get("full_population"):
        raise RuntimeError("ANN full-population summary records differ")
    receipt = json.loads(payloads[receipt_path.as_posix()])
    if (receipt.get("status") != "submitted" or receipt.get("index_kind") != kind or receipt.get("job_id") != job
            or receipt.get("exact_reference_job") != EXACT_JOB
            or receipt.get("wrapper_sha256") != SOURCE_HASHES["submitted.sbatch"]
            or receipt.get("requested_cpus") != 16 or receipt.get("requested_walltime") != "08:00:00"
            or receipt.get("requested_memory") != ("96G" if kind == "hnsw" else "64G")):
        raise RuntimeError("ANN private submission receipt differs")
    submissions[kind] = receipt
    record_counts[kind], flags[kind] = counts, {"measurement_complete": True,
        "same_shape_repeats_consistent": summary["same_shape_repeats_consistent"],
        "no_accuracy_claim": True}

dependencies = tuple(submissions[kind].get("dependency_afterany_job_id") for kind in jobs)
if dependencies not in ((None, jobs["hnsw"]), (jobs["ivfpq"], None)):
    raise RuntimeError("ANN submission dependency receipts do not establish sequential sweeps")
add_file(Path(sys.argv[4]).resolve(strict=True), "collection/task5_collect_ann_serve.sh")

# Scoped scheduler evidence and refreshed personal quota remain private.
commands = {
    "sacct": ["sacct", "-j", ",".join(jobs.values()), "--units=K", "-P",
              "--format=JobIDRaw,State,ExitCode,ElapsedRaw,AllocCPUS,ReqMem,MaxRSS,AllocTRES,TotalCPU,CPUTimeRAW,Submit,Start,End"],
    "quota": ["pace-quota"],
}
diagnostics, accounting_check, accounting_stdout = {}, "unavailable", None
for label, command in commands.items():
    record = {"timeout_s": 15}
    try:
        result = subprocess.run(command, capture_output=True, timeout=15)
        record.update(status="ok" if result.returncode == 0 else "failed", returncode=result.returncode)
        data = result.stdout + b"\nSTDERR:\n" + result.stderr
        if label == "sacct" and result.returncode == 0:
            accounting_stdout = result.stdout
    except subprocess.TimeoutExpired as error:
        record.update(status="timeout", error_class=type(error).__name__)
        data = (error.stdout or b"") + b"\nSTDERR:\n" + (error.stderr or b"")
    except OSError as error:
        record.update(status="unavailable", error_class=type(error).__name__)
        data = (type(error).__name__ + "\n").encode()
    diagnostics[label] = record
    add_bytes("collection/" + label + ".txt", data)
if accounting_stdout is not None:
    try:
        rows = list(csv.DictReader(io.StringIO(accounting_stdout.decode()), delimiter="|"))
        by_id = {row.get("JobIDRaw"): row for row in rows}
        if len(by_id) != len(rows) or any(job not in by_id or job + ".batch" not in by_id for job in jobs.values()):
            raise ValueError("Completed job and batch accounting rows are missing or duplicated")
        if any(not any(key == job or key.startswith(job + ".") for job in jobs.values()) for key in by_id if key):
            raise ValueError("Unexpected job in scoped accounting")
        if any(row.get("State") != "COMPLETED" or row.get("ExitCode") != "0:0" for row in rows):
            raise ValueError("ANN job/step accounting is not COMPLETED 0:0")
        accounting_check = "completed_zero_exit_jobs_and_steps"
    except (ValueError, UnicodeError) as error:
        failed = root / (stem + "-collection-failed-private.txt")
        with failed.open("xb") as stream:
            stream.write((str(error) + "\n").encode())
            for label in commands:
                stream.write((label + "\n").encode() + payloads["collection/" + label + ".txt"] + b"\n")
        raise RuntimeError("Accounting did not confirm completed jobs; preserve the private collection-failed file and original results") from None

add_bytes("collection/PRIVATE-EVIDENCE.txt", (
    "Private ANN serving evidence. Raw logs, submission receipts and quota can contain personal/system details.\n"
    "Do not commit the archive or raw contents; publish only reviewed scientific exports.\n"
    "Saved indexes, full E arrays, metadata corpus, models, images, environments and caches are excluded.\n"
    "Earlier exact/build/embedding archives provide prerequisite evidence; retained hashes bind their reuse.\n"
    "False repeat consistency and incomplete/norm-incompatible diagnostics remain results to audit.\n"
    "This checks transport/completion receipts, not recall arithmetic, array validity or calibrated accuracy.\n"
    "Unavailable accounting/quota commands remain explicitly flagged for later review.\n"
).encode())
manifest = {"jobs": jobs, "required_files": [p.as_posix() for p in required],
    "diagnostics": diagnostics, "accounting_check": accounting_check, "record_counts": record_counts,
    "completion_flags": flags, "exact_reference_job": EXACT_JOB,
    "limits": {"per_file_bytes": PER_FILE, "total_payload_bytes": TOTAL},
    "scope": "Private bounded ANN serving evidence; no index load, benchmark, inference or numerical audit",
    "excluded_by_design": ["indexes", "E arrays", "metadata corpus", "models", "images", "environments", "caches", "unlisted files"],
    "files": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} for name, data in payloads.items()}}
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
print("TASK5 FULL ANN SERVING EVIDENCE ARCHIVE COMPLETE")
print("Archive: " + archive.name)
print("Bytes: " + str(archive.stat().st_size))
print("SHA256: " + value.hexdigest())
print("Diagnostics: " + ", ".join(name + "=" + data["status"] for name, data in diagnostics.items()))
print("Upload the archive and its .sha256 file privately. Original results were not modified.")
PYTHON
