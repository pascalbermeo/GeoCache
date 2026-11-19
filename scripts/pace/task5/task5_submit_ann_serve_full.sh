#!/usr/bin/env bash
# Submit one saved-index serving sweep on the exact measurement's CPU node.
# Usage: bash task5_submit_ann_serve_full.sh hnsw|ivfpq ACCOUNT EMAIL
# Account and email stay in local invocation/Slurm; they are not written here.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Run this launcher with bash; do not source it."
    return 1
fi
set -euo pipefail
umask 077
if [[ $# != 3 ]]; then
    echo "Usage: bash task5_submit_ann_serve_full.sh hnsw|ivfpq ACCOUNT EMAIL"
    exit 1
fi
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
"$GEO_T5_ROOT/env/bin/python" -I -B - "$GEO_T5_ROOT" "$@" <<'SUBMIT_PY'
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

EXACT_JOB = "7164446"


def exact_node(runner=subprocess.run):
    command = ["sacct", "-X", "-n", "-P", "-j", EXACT_JOB,
               "--format=JobIDRaw,State,ExitCode,NNodes,NodeList"]
    result = runner(command, check=True, capture_output=True, text=True, timeout=30)
    rows = [line.strip().split("|") for line in result.stdout.splitlines() if line.strip()]
    if len(rows) != 1 or len(rows[0]) != 5:
        raise ValueError("Expected exactly one Slurm allocation row for the exact job")
    job, state, exit_code, count, node = [value.strip() for value in rows[0]]
    if (job != EXACT_JOB or state != "COMPLETED" or exit_code != "0:0" or count != "1" or
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", node) or
            node.lower() in {"none", "unknown", "null", "n/a"}):
        raise ValueError("Exact job is not completed on one concrete recorded node")
    return node


def dependency_job(results, kind, wrapper_sha):
    other = "ivfpq" if kind == "hnsw" else "hnsw"
    path = results / ("ann-serve-submit-" + other + ".json")
    if not path.exists() and not path.is_symlink():
        return None
    if path.is_symlink() or not path.is_file():
        raise ValueError("The other index's submission receipt needs review before submission")
    try:
        receipt = json.loads(path.read_text())
    except (ValueError, OSError):
        raise ValueError("The other index's submission receipt needs review before submission") from None
    if (not isinstance(receipt, dict) or receipt.get("status") != "submitted" or
            receipt.get("index_kind") != other or receipt.get("exact_reference_job") != EXACT_JOB or
            receipt.get("wrapper_sha256") != wrapper_sha or
            not isinstance(receipt.get("job_id"), str) or
            not re.fullmatch(r"[1-9][0-9]*", receipt["job_id"])):
        raise ValueError("The other index's submission is unconfirmed or differs; review it before submission")
    return receipt["job_id"]


def submit(root, kind, account, email, runner=subprocess.run):
    if kind not in {"hnsw", "ivfpq"}:
        raise ValueError("Index kind must be hnsw or ivfpq")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", account):
        raise ValueError("Invalid private Slurm account")
    if not re.fullmatch(r"[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+", email) or email.startswith("-"):
        raise ValueError("Invalid private notification email")
    root = root.resolve(strict=True)
    wrapper = root / "task5_ann_serve_full.sbatch"
    if wrapper.is_symlink() or not wrapper.is_file():
        raise ValueError("Save task5_ann_serve_full.sbatch in the experiment root first")
    results = root / "results/task5"
    if not results.is_dir():
        raise ValueError("Expected existing Task 5 evidence directory")
    receipt = results / ("ann-serve-submit-" + kind + ".json")
    if receipt.exists() or receipt.is_symlink() or list(results.glob("ann-serve-full-" + kind + "-*")):
        raise ValueError("A submission receipt or output already exists; review it before any resubmission")
    wrapper_sha = hashlib.sha256(wrapper.read_bytes()).hexdigest()
    dependency = dependency_job(results, kind, wrapper_sha)
    node = exact_node(runner)
    memory = "96G" if kind == "hnsw" else "64G"
    record = {"status": "submitting", "index_kind": kind, "exact_reference_job": EXACT_JOB,
              "wrapper_sha256": wrapper_sha, "dependency_afterany_job_id": dependency,
              "requested_cpus": 16, "requested_memory": memory, "requested_walltime": "08:00:00",
              "placement": "same recorded node as exact reference; not exclusive"}
    # Atomic claim also prevents a second launcher from duplicating a pending job.
    with receipt.open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    # Ambient SBATCH_* settings must not add a GPU or replace the scientific request.
    environment = {key: value for key, value in os.environ.items() if not key.startswith("SBATCH_")}
    environment["GEO_TASK5_ROOT"] = str(root)
    try:
        # Recheck after claiming our receipt. Even simultaneous launchers cannot
        # both miss each other's claim and start overlapping measurement jobs.
        dependency = dependency_job(results, kind, wrapper_sha)
        record["dependency_afterany_job_id"] = dependency
        with receipt.open("w") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
        command = ["sbatch", "--parsable", "--account=" + account, "--mail-user=" + email,
                   "--mail-type=BEGIN,END,FAIL", "--partition=coc-cpu", "--qos=coc-ice",
                   "--nodelist=" + node, "--nodes=1", "--ntasks=1", "--cpus-per-task=16",
                   "--mem=" + memory, "--time=08:00:00", "--no-requeue", "--chdir=" + str(root),
                   "--export=ALL"]
        if dependency:
            command.append("--dependency=afterany:" + dependency)
        command.extend([str(wrapper), kind])
        result = runner(command, check=True, capture_output=True, text=True, timeout=30, env=environment)
        match = re.fullmatch(r"([1-9][0-9]*)(?:;[^\s;]+)?\s*", result.stdout)
        if not match:
            raise ValueError("Slurm submission response was not one job identifier")
        record.update(status="submitted", job_id=match.group(1))
    except Exception as error:
        record["status"] = "submission_failed_or_unknown"
        with receipt.open("w") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
        # Failure-only diagnostics stay outside result directories and are never a public receipt.
        diagnostic = root / ("task5-ann-serve-submit-" + kind + "-private-error.log")
        with diagnostic.open("x") as stream:
            stream.write(type(error).__name__ + "\n")
            for label in ("stdout", "stderr"):
                value = getattr(error, label, None)
                if value is None and "result" in locals():
                    value = getattr(result, label, None)
                if isinstance(value, bytes):
                    value = value.decode("utf-8", errors="replace")
                if value:
                    stream.write(label + ":\n" + value + "\n")
        raise RuntimeError("Submission was not confirmed; keep the receipt and private error log, and review Slurm before retrying") from None
    with receipt.open("w") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    print("Submitted " + kind + " serving job " + record["job_id"] + " on the exact job's recorded CPU node."
          + (" Starts after serving job " + dependency + " ends." if dependency else ""))


if __name__ == "__main__":
    try:
        submit(Path(sys.argv[1]), *sys.argv[2:])
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        # Raw Slurm output and the private command line are deliberately not echoed.
        if isinstance(error, (ValueError, RuntimeError)):
            print(str(error), file=sys.stderr)
        else:
            print("Could not validate/submit the job; review local Slurm access and evidence paths.", file=sys.stderr)
        sys.exit(1)
SUBMIT_PY
