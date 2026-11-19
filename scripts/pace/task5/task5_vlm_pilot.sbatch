#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-vlm
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=01:00:00
#SBATCH --output=task5-vlm-pilot-%j.out
#SBATCH --mail-type=BEGIN,END,FAIL

# Supply the private account and notification address through sbatch options.
# See README.md; recipient/account values are not stored in this script.

# Last planned timing pilot. Reuses Task 4 environments/model, installs nothing.
# Client groups 1/8/64 are concurrent HTTP requests, not GPU batch sizes.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with: sbatch --account=ACCOUNT task5_vlm_pilot.sbatch"
    exit 1
fi
set -euo pipefail
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_BASE=e491aaf5a466e613f0843c33d5b276bd1029dbb8
# BEGIN TASK5 SOURCE RESOLUTION
# Preserve the historical content reference; a verified HEAD can supply identical
# blobs after branch deletion or a squash merge. Never read mutable working files.
GEO_T5_SOURCE_REFERENCE="$GEO_T5_BASE"
GEO_T5_SOURCE_BLOBS=(
    '27500b39c5a99f18ba11b75ab02cd64ca7e86e71 geocache/__init__.py'
    'a629cd54a373f5141ba208cd8928b2723dc47980 geocache/contracts.py'
    '483e0a8fb72896b133a0f760fcec957c458cb7b3 geocache/vlm/__init__.py'
    '6e67ee14525cab8aaf08b4c5fae9e6d55be78c1b geocache/vlm/client.py'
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
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/vlm-pilot-${SLURM_JOB_ID}"
GEO_T5_VLM="$GEO_T5_ROOT/task4-vlm"
GEO_T5_CLIENT="$GEO_T5_ROOT/task4-client/env/bin/python"
GEO_T5_SERVER_PY="$GEO_T5_VLM/env/bin/python"
GEO_T5_MODEL="Qwen/Qwen3-VL-8B-Instruct"
test -x "$GEO_T5_CLIENT"
test -x "$GEO_T5_SERVER_PY"
test -x "$GEO_T5_VLM/env/bin/vllm"
test -f "$GEO_T5_VLM/setup-manifest.json"
test -f "$GEO_T5_ROOT/results/task5/embed-pilot-7159137/completed.txt"
test -f "$GEO_T5_ROOT/results/task5/ann-scale-7159893/completed.txt"
test -n "${CUDA_VISIBLE_DEVICES:-}"
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
mkdir -p "$GEO_T5_OUT/code/geocache/vlm" "$GEO_T5_OUT/tmp"
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
for file in geocache/__init__.py geocache/contracts.py geocache/vlm/__init__.py geocache/vlm/client.py; do
    git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:$file" > "$GEO_T5_OUT/code/$file"
done
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:scripts/pace/checksums.sha256" > "$GEO_T5_OUT/expected-checksums.sha256"
git -C "$GEO_T5_ROOT/code" rev-parse HEAD > "$GEO_T5_OUT/checkout-head.txt"
cp "$GEO_T5_VLM/setup-manifest.json" "$GEO_T5_OUT/model-setup-manifest.json"
date -Is > "$GEO_T5_OUT/started.txt"
echo "Outputs: $GEO_T5_OUT"
export PYTHONPATH="$GEO_T5_OUT/code" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME VLLM_USE_V1
export HF_HOME="$GEO_T5_VLM/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export VLLM_CACHE_ROOT="$GEO_T5_OUT/vllm-cache" VLLM_NO_USAGE_STATS=1
export TMPDIR="$GEO_T5_OUT/tmp" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
lscpu > "$GEO_T5_OUT/cpu.txt"

cat > "$GEO_T5_OUT/vlm_client.py" <<'CLIENT_PY'
"""Small VLM timing pilot using the unchanged, pinned Task 2 request profile.

HTTP request groups are not GPU batch sizes. All failed outcomes remain recorded.
No ground truth, retrieval coordinates or filenames are sent to the model.
"""
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import math
from pathlib import Path
import resource
import sys
from threading import Event
import time
from urllib.request import urlopen

from geocache.contracts import Query
from geocache.vlm.client import VisionClient

MODEL = "Qwen/Qwen3-VL-8B-Instruct"
QUERY_N = 64
SELECTION_SHA256 = "5e4bee0b1affffe86b804b62167acdb942a9004ecea71de8d1c3d34d153a9a72"
ORDERS = ((1, 8, 64), (64, 8, 1))
OUTPUTS = ("requests.jsonl", "groups.jsonl", "conditions.jsonl", "summary.json")


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def append_json(stream, value):
    stream.write(json.dumps(value, allow_nan=False) + "\n")
    stream.flush()


def memory():
    lines = Path("/proc/self/status").read_text().splitlines()
    rss = next(int(line.split()[1]) * 1024 for line in lines if line.startswith("VmRSS:"))
    return {"rss_bytes": rss,
            "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


class TimedVisionClient(VisionClient):
    def __init__(self, base_url, transport=None):
        super().__init__(base_url, MODEL, timeout=120, profile="task2", transport=transport)
        self.payload_s = 0.0

    def _payload(self, image_path):
        started = time.perf_counter()
        try:
            return super()._payload(image_path)
        finally:
            self.payload_s = time.perf_counter() - started


def image_path(root, item):
    name = item["filename"]
    if not isinstance(name, str) or not name or Path(name).name != name:
        raise ValueError("Invalid filename in selection")
    return root / "data/task4-images-7147482/im2gps3k" / name


def check_images(root, selection):
    if (selection.get("dataset") != "im2gps3k"
            or len(selection["images"]) != QUERY_N
            or [v["manifest_row"] for v in selection["images"]] != list(range(QUERY_N))
            or len({v["filename"] for v in selection["images"]}) != QUERY_N):
        raise ValueError("Expected the same 64 distinct image identities")
    for item in selection["images"]:
        path = image_path(root, item)
        if path.stat().st_size != item["bytes"] or digest(path) != item["sha256"]:
            raise RuntimeError("Selected image differs from audited embedding receipt")


def preflight(root, out):
    selection_path = root / "results/task5/embed-pilot-7159137/selection.json"
    if digest(selection_path) != SELECTION_SHA256:
        raise RuntimeError("Embedding pilot selection differs from the audited archive")
    selection = json.loads(selection_path.read_text())
    expected = dict(line.split(maxsplit=1)[::-1]
                    for line in (out / "expected-checksums.sha256").read_text().splitlines())
    manifest = root / "data/g3/im2gps3k_places365.csv"
    if digest(manifest) != expected["g3/im2gps3k_places365.csv"] or selection["manifest_sha256"] != digest(manifest):
        raise RuntimeError("Original query manifest identity changed")
    with manifest.open(newline="") as stream:
        names = [row["IMG_ID"] for row in csv.DictReader(stream)]
    if (len(names) != 2997 or len(set(names)) != 2997
            or names[:QUERY_N] != [v["filename"] for v in selection["images"]]):
        raise RuntimeError("Selected images differ from original manifest order")
    check_images(root, selection)
    write_json(out / "selection.json", selection)
    settings = TimedVisionClient("http://127.0.0.1:1/v1").request_settings()
    record = {"status": "passed", "selection_sha256": digest(out / "selection.json"),
              "source_selection_sha256": digest(selection_path), "manifest_sha256": digest(manifest),
              "request_settings": settings, "sample_count": QUERY_N, "orders": ORDERS,
              "measured_requests_planned": QUERY_N * sum(len(order) for order in ORDERS),
              "warmup_requests_planned": sum(set(value for order in ORDERS for value in order)),
              "memory": memory(), "checked_unix_ns": time.time_ns()}
    write_json(out / "client-preflight.json", record)
    print("VLM CLIENT PREFLIGHT PASSED", flush=True)


def healthcheck(base_url):
    with urlopen(base_url.rstrip("/") + "/models", timeout=5) as response:
        body = json.loads(response.read())
    return isinstance(body, dict) and any(isinstance(v, dict) and v.get("id") == MODEL
                                          for v in body.get("data", []))


def one_request(root, item, base_url, gate, submitted_perf, factory):
    gate.wait()
    started = time.perf_counter()
    started_unix = time.time_ns()
    client = None
    try:
        client = factory(base_url)
        result = client.predict(Query(str(item["manifest_row"]), "timing-only", str(image_path(root, item))))
        value = result.as_dict()
    except Exception as error:
        value = {"gps": None, "model": MODEL, "elapsed_s": time.perf_counter() - started,
                 "attempts": 0, "prompt_tokens": None, "completion_tokens": None,
                 "error": type(error).__name__, "provenance": "live", "finish_reason": None}
    ended = time.perf_counter()
    ended_unix = time.time_ns()
    payload_s = 0.0 if client is None else client.payload_s
    valid = value["gps"] is not None and value["error"] is None and value["finish_reason"] == "stop"
    return {"manifest_row": item["manifest_row"], "filename": item["filename"],
            "worker_start_unix_ns": started_unix, "worker_end_unix_ns": ended_unix,
            "client_dispatch_wait_s": started - submitted_perf,
            "worker_wall_s": ended - started, "client_wall_s": value["elapsed_s"],
            "payload_prepare_s": payload_s,
            "client_remainder_s": max(0.0, value["elapsed_s"] - payload_s),
            "valid_response": valid, "clean_timing": valid and value["attempts"] == 1,
            "result": value}


def run_group(root, images, base_url, pool, factory, phase, repeat, concurrency, offset, group_id):
    gate = Event()
    start_unix = time.time_ns()
    started = time.perf_counter()
    futures = [pool.submit(one_request, root, item, base_url, gate, started, factory) for item in images]
    gate.set()
    rows = [future.result() for future in futures]
    elapsed = time.perf_counter() - started
    end_unix = time.time_ns()
    common = {"phase": phase, "repeat": repeat, "client_group_size": concurrency,
              "query_offset": offset, "group_id": group_id}
    rows = [{**common, **row} for row in rows]
    group = {**common, "request_count": len(rows), "group_start_unix_ns": start_unix,
             "group_end_unix_ns": end_unix, "group_wall_s": elapsed,
             "amortized_group_wall_s_per_request": elapsed / len(rows),
             "requests_per_s_all_outcomes": len(rows) / elapsed,
             "invalid_responses": sum(not r["valid_response"] for r in rows),
             "requests_with_retries": sum(r["result"]["attempts"] > 1 for r in rows)}
    return rows, group


def percentile(values, fraction):
    if not values:
        return None
    values = sorted(values)
    position = (len(values) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    return values[lower] + (values[upper] - values[lower]) * (position - lower)


def summarize(rows, groups, concurrency):
    n = len(rows)
    total = sum(group["group_wall_s"] for group in groups)
    wall = [row["client_wall_s"] for row in rows]
    group_wall = [group["group_wall_s"] for group in groups]
    valid = sum(row["valid_response"] for row in rows)
    tokens_known = (all(row["result"]["prompt_tokens"] is not None and
                        row["result"]["completion_tokens"] is not None for row in rows) if rows else None)
    return {"client_group_size": concurrency, "measured_requests": n,
            "timed_groups": len(groups), "sum_group_wall_s": total,
            "request_client_wall_p50_s": percentile(wall, 0.5),
            "request_client_wall_p95_s": percentile(wall, 0.95),
            "group_wall_p50_s": percentile(group_wall, 0.5),
            "group_wall_p95_s": percentile(group_wall, 0.95),
            "amortized_group_wall_s_per_request": total / n if n else None,
            "requests_per_s_all_outcomes": n / total if total else None,
            "valid_requests_per_s": valid / total if total else None,
            "sum_payload_prepare_s": sum(row["payload_prepare_s"] for row in rows),
            "valid_responses": valid, "invalid_responses": n - valid,
            "requests_with_retries": sum(row["result"]["attempts"] > 1 for row in rows),
            "total_attempts": sum(row["result"]["attempts"] for row in rows),
            "all_token_counts_known": tokens_known,
            "total_prompt_tokens": sum(row["result"]["prompt_tokens"] for row in rows) if tokens_known else None,
            "total_completion_tokens": sum(row["result"]["completion_tokens"] for row in rows) if tokens_known else None,
            "memory": memory()}


def run(root, out, base_url, factory=TimedVisionClient, check_health=healthcheck):
    preflight_record = json.loads((out / "client-preflight.json").read_text())
    if preflight_record.get("status") != "passed" or digest(out / "selection.json") != preflight_record["selection_sha256"]:
        raise RuntimeError("Preflight/selection receipt changed")
    if factory(base_url).request_settings() != preflight_record["request_settings"]:
        raise RuntimeError("Request settings changed since preflight")
    selection = json.loads((out / "selection.json").read_text())
    check_images(root, selection)  # Outside all timed request groups.
    for name in OUTPUTS:
        path = out / name
        if path.exists() or path.is_symlink():
            raise FileExistsError("Existing timing output: " + str(path))
    requests, groups, warmed, error = [], [], set(), None
    start_unix = time.time_ns()
    started = time.perf_counter()
    group_id = 0
    try:
        with (out / "requests.jsonl").open("x") as request_stream, (out / "groups.jsonl").open("x") as group_stream, (out / "conditions.jsonl").open("x") as condition_stream:
            for repeat, order in enumerate(ORDERS):
                for concurrency in order:
                    with ThreadPoolExecutor(max_workers=concurrency) as pool:
                        tasks = [] if concurrency in warmed else [("warmup", 0, selection["images"][:concurrency])]
                        tasks += [("measured", first, selection["images"][first:first + concurrency])
                                  for first in range(0, QUERY_N, concurrency)]
                        for phase, offset, images in tasks:
                            if not check_health(base_url):
                                raise RuntimeError("VLM server failed health check between groups")
                            rows, group = run_group(root, images, base_url, pool, factory,
                                                    phase, repeat, concurrency, offset, group_id)
                            group_id += 1
                            for row in rows:
                                append_json(request_stream, row)
                            append_json(group_stream, group)
                            requests.extend(rows)
                            groups.append(group)
                        warmed.add(concurrency)
                    selected_rows = [r for r in requests if r["phase"] == "measured" and r["repeat"] == repeat and r["client_group_size"] == concurrency]
                    selected_groups = [g for g in groups if g["phase"] == "measured" and g["repeat"] == repeat and g["client_group_size"] == concurrency]
                    condition = {"repeat": repeat, **summarize(selected_rows, selected_groups, concurrency)}
                    append_json(condition_stream, condition)
                    print("VLM CONDITION", json.dumps(condition, allow_nan=False), flush=True)
    except Exception as exc:
        error = type(exc).__name__
        print("VLM CLIENT STOPPED:", error, flush=True)
    measured = [r for r in requests if r["phase"] == "measured"]
    warmup = [r for r in requests if r["phase"] == "warmup"]
    expected_count = preflight_record["measured_requests_planned"]
    expected_warmup = preflight_record["warmup_requests_planned"]
    complete = error is None and len(measured) == expected_count and len(warmup) == expected_warmup
    clean = complete and all(r["clean_timing"] for r in requests)
    conditions = [summarize([r for r in measured if r["client_group_size"] == size],
                           [g for g in groups if g["phase"] == "measured" and g["client_group_size"] == size], size)
                  for size in sorted(set(v for order in ORDERS for v in order))]
    summary = {"status": "passed" if clean else "failed", "measurement_complete": complete,
               "error": error, "run_start_unix_ns": start_unix, "run_end_unix_ns": time.time_ns(),
               "run_wall_s_including_health_checks_and_record_writes": time.perf_counter() - started,
               "measured_requests": len(measured), "measured_requests_planned": expected_count,
               "warmup_requests": len(warmup), "warmup_requests_planned": expected_warmup,
               "all_recorded_responses_valid": all(r["valid_response"] for r in requests) if requests else None,
               "requests_with_retries_including_warmup": sum(r["result"]["attempts"] > 1 for r in requests),
               "invalid_responses_including_warmup": sum(not r["valid_response"] for r in requests),
               "conditions": conditions, "request_settings": preflight_record["request_settings"],
               "selection_sha256": preflight_record["selection_sha256"],
               "memory": memory(),
               "limitations": ["64 unique Im2GPS3k images; two measured passes; not a full workload or accuracy evaluation",
                   "Client groups 1/8/64 cap concurrent image requests, not GPU batch sizes; server max-num-seqs is 12",
                   "Request client wall time includes image payload preparation, HTTP, server queue, generation and response parsing",
                   "Client remainder excludes measured payload preparation but is not pure GPU time",
                   "Group amortization and throughput are not per-request response latency",
                   "Concurrent per-request payload times overlap and cannot be added to group wall time",
                   "Warmup calls and health checks are excluded from measured group timing but consume allocation time",
                   "Group64 has two measured group observations; tail percentiles are descriptive",
                   "Prefix and multimodal processor caches are disabled by the batch wrapper; other warm runtime state remains",
                   "No allocated/active GPU equivalence, dollar cost, savings or h* is established"]}
    write_json(out / "summary.json", summary)
    if not clean:
        raise RuntimeError("VLM timing pilot failed; preserve partial records and inspect summary.json")
    print("TASK5 VLM CLIENT PILOT COMPLETE", flush=True)


def main():
    if len(sys.argv) not in (4, 5):
        raise SystemExit("usage: client.py ROOT OUT preflight | client.py ROOT OUT run BASE_URL")
    root, out = map(Path, sys.argv[1:3])
    mode = sys.argv[3]
    if mode == "preflight" and len(sys.argv) == 4:
        preflight(root, out)
    elif mode == "run" and len(sys.argv) == 5:
        run(root, out, sys.argv[4])
    else:
        raise ValueError("Unknown client mode")


if __name__ == "__main__":
    main()
CLIENT_PY

cat > "$GEO_T5_OUT/monitor.py" <<'MONITOR_PY'
"""Sample the allocated GPU and the launched server's process tree only."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import time


def server_processes(root_pid, proc_root=Path("/proc")):
    pending, seen, records = [root_pid], set(), []
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        folder = proc_root / str(pid)
        try:
            lines = (folder / "status").read_text().splitlines()
            rss = next(int(line.split()[1]) * 1024 for line in lines if line.startswith("VmRSS:"))
            records.append({"pid": pid, "rss_bytes": rss})
            for task in (folder / "task").iterdir():
                try:
                    pending.extend(int(value) for value in (task / "children").read_text().split())
                except (OSError, ValueError):
                    pass  # A process/thread may have exited between samples.
        except (OSError, ValueError, StopIteration):
            pass
    return records


def gpu_sample(selector, runner=subprocess.run):
    result = runner(["nvidia-smi", "-i", selector,
        "--query-gpu=index,uuid,memory.used,memory.total,utilization.gpu,utilization.memory",
        "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5)
    if result.returncode:
        raise RuntimeError("nvidia-smi returned " + str(result.returncode))
    rows = list(csv.reader(result.stdout.strip().splitlines()))
    if len(rows) != 1 or len(rows[0]) != 6:
        raise ValueError("Expected exactly one allocated GPU telemetry row")
    index, uuid, used, total, gpu_util, memory_util = [v.strip() for v in rows[0]]
    if uuid != selector:
        raise ValueError("GPU UUID differs from the allocated CUDA device")
    optional = lambda value: float(value) if value not in {"[N/A]", "N/A", "[Not Supported]"} else None
    return {"index": index, "uuid": uuid, "memory_used_mib": float(used),
            "memory_total_mib": float(total), "utilization_gpu_percent": optional(gpu_util),
            "utilization_memory_percent": optional(memory_util)}


def monitor(out, root_pid, selector, interval=1.0):
    samples, gpu_samples, server_samples, errors = 0, 0, 0, 0
    peak_gpu, peak_server = 0.0, 0
    with (out / "memory-samples.jsonl").open("x") as stream:
        while not (out / "monitor.stop").exists():
            started = time.monotonic()
            record = {"unix_ns": time.time_ns(), "monotonic_ns": time.monotonic_ns()}
            processes = server_processes(root_pid)
            record["server_processes"] = processes
            record["server_tree_rss_sum_bytes"] = sum(p["rss_bytes"] for p in processes)
            if processes:
                server_samples += 1
                peak_server = max(peak_server, record["server_tree_rss_sum_bytes"])
            try:
                record["gpu"] = gpu_sample(selector)
                gpu_samples += 1
                peak_gpu = max(peak_gpu, record["gpu"]["memory_used_mib"])
            except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
                record["gpu_error"] = str(error)
                errors += 1
            record["sample_wall_s"] = time.monotonic() - started
            stream.write(json.dumps(record, allow_nan=False) + "\n")
            stream.flush()
            samples += 1
            time.sleep(max(0.0, interval - record["sample_wall_s"]))
    result = {"samples": samples, "gpu_samples": gpu_samples, "server_samples": server_samples,
              "errors": errors, "requested_interval_s": interval,
              "max_sampled_gpu_device_memory_used_mib": peak_gpu,
              "max_sampled_server_tree_rss_sum_bytes": peak_server,
              "scope": "startup and serving samples; match unix_ns to client group intervals for phase analysis",
              "limits": ["Sampled maxima can miss short peaks; interval may exceed request during telemetry calls",
                         "Device memory is not Torch allocated/reserved memory or active GPU time",
                         "Server tree RSS sums include shared pages more than once; not unique physical memory",
                         "Server processes only; client/sampler RSS is separate from this sum"]}
    with (out / "memory-summary.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    monitor(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
MONITOR_PY

# Check the actual existing client runtime before reserving model memory.
"$GEO_T5_CLIENT" -B - "$GEO_T5_ROOT" "$GEO_T5_OUT" <<'PY'
from importlib.metadata import version
import hashlib
import json
from pathlib import Path
import sys
from geocache.vlm.client import VisionClient

root, out = map(Path, sys.argv[1:])
if Path(sys.prefix).resolve() != (root / "task4-client/env").resolve() or sys.version_info[:2] != (3, 9):
    raise RuntimeError("Use the verified Task 4 Python 3.9 client environment")
expected = {"numpy": "1.26.4", "pandas": "2.2.3", "Pillow": "11.3.0"}
for name, value in expected.items():
    if version(name) != value:
        raise RuntimeError("Client package changed: " + name)
hashes = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
          for p in list((out / "code").rglob("*.py")) + [out / "submitted.sbatch", out / "vlm_client.py", out / "monitor.py"]}
record = {"python": sys.version.split()[0], "packages": expected,
          "source_commit": "e491aaf5a466e613f0843c33d5b276bd1029dbb8", "source_sha256": hashes,
          "request_settings": VisionClient("http://localhost:1/v1", "Qwen/Qwen3-VL-8B-Instruct", profile="task2").request_settings()}
with (out / "client-runtime.json").open("x") as stream:
    json.dump(record, stream, indent=2)
PY
"$GEO_T5_CLIENT" -B "$GEO_T5_OUT/vlm_client.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" preflight

# This process exits after validation, before the vLLM server starts.
"$GEO_T5_SERVER_PY" -B - "$GEO_T5_VLM" "$GEO_T5_OUT" <<'PY'
from importlib.metadata import version
import hashlib
import json
from pathlib import Path
import sys
import time
import torch
import uuid

root, out = map(Path, sys.argv[1:])
started = time.perf_counter()
setup = json.loads((root / "setup-manifest.json").read_text())
if setup["model"] != "Qwen/Qwen3-VL-8B-Instruct" or setup["revision"] != "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b":
    raise RuntimeError("Unexpected staged model identity")
if Path(sys.prefix).resolve() != (root / "env").resolve() or sys.version_info[:2] != (3, 11):
    raise RuntimeError("Use the separate verified VLM Python 3.11 environment")
if version("vllm") != "0.11.2":
    raise RuntimeError("Expected vLLM 0.11.2")
for name, expected in setup["packages"].items():
    if version(name) != expected:
        raise RuntimeError("Server package changed: " + name)
for name, expected in setup["files"].items():
    path = root / "model" / name
    if path.stat().st_size != expected["bytes"]:
        raise RuntimeError("Model file size changed: " + name)
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected["sha256"]:
        raise RuntimeError("Model checksum changed: " + name)
if not torch.cuda.is_available() or torch.cuda.device_count() != 1 or "A40" not in torch.cuda.get_device_name(0):
    raise RuntimeError("Expected one visible A40")
gpu_uuid = "GPU-" + str(uuid.UUID(bytes=bytes(torch.cuda.get_device_properties(0).uuid.bytes)))
record = {"python": sys.version.split()[0], "torch": torch.__version__, "torch_cuda": torch.version.cuda,
          "packages": setup["packages"], "gpu": torch.cuda.get_device_name(0), "gpu_uuid": gpu_uuid,
          "model_files_verified": True, "validation_wall_s": time.perf_counter() - started,
          "validation_note": "includes file hash scan and CUDA check; excludes initial imports; not serving time"}
with (out / "server-runtime.json").open("x") as stream:
    json.dump(record, stream, indent=2)
print("VLM MODEL AND ENVIRONMENT VERIFIED")
PY
# CUDA ordinals may be remapped by Slurm; address nvidia-smi by the actual CUDA UUID.
GEO_T5_GPU_UUID=$("$GEO_T5_CLIENT" -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["gpu_uuid"])' "$GEO_T5_OUT/server-runtime.json")
nvidia-smi -i "$GEO_T5_GPU_UUID" --query-gpu=index,uuid,name,memory.total,driver_version --format=csv > "$GEO_T5_OUT/gpu.txt"
cat "$GEO_T5_OUT/gpu.txt"

GEO_T5_SERVER_PID=""
GEO_T5_MONITOR_PID=""
GEO_T5_IPC_DIR=""
cleanup() {
    status=$?
    trap - EXIT
    if [[ -n "$GEO_T5_SERVER_PID" ]]; then
        kill "$GEO_T5_SERVER_PID" 2>/dev/null || true
        # Bound shutdown; Slurm also owns the worker processes in this allocation.
        for _ in {1..15}; do
            kill -0 "$GEO_T5_SERVER_PID" 2>/dev/null || break
            sleep 1
        done
        kill -KILL "$GEO_T5_SERVER_PID" 2>/dev/null || true
        wait "$GEO_T5_SERVER_PID" 2>/dev/null || true
    fi
    if [[ -n "$GEO_T5_MONITOR_PID" ]]; then
        touch "$GEO_T5_OUT/monitor.stop"
        wait "$GEO_T5_MONITOR_PID" 2>/dev/null || true
    fi
    if (( status != 0 )) && [[ -f "$GEO_T5_OUT/server.log" ]]; then
        echo "Server log (last 60 lines):"
        tail -n 60 "$GEO_T5_OUT/server.log"
    fi
    if [[ -n "$GEO_T5_IPC_DIR" ]]; then
        rm -rf -- "$GEO_T5_IPC_DIR"
    fi
    exit "$status"
}
trap cleanup EXIT
GEO_T5_IPC_DIR=$(mktemp -d "/tmp/gc-t5-${SLURM_JOB_ID}-XXXXXX")
export VLLM_RPC_BASE_PATH="$GEO_T5_IPC_DIR"
port=$("$GEO_T5_CLIENT" -B -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
base="http://127.0.0.1:$port/v1"
GEO_T5_SERVER_ARGS=(serve "$GEO_T5_VLM/model"
    --served-model-name "$GEO_T5_MODEL" --host 127.0.0.1 --port "$port"
    --dtype bfloat16 --max-model-len 4096 --max-num-seqs 12
    --max-num-batched-tokens 8192 --gpu-memory-utilization 0.86
    --limit-mm-per-prompt '{"image":1,"video":0}' --generation-config vllm --enforce-eager
    --no-enable-prefix-caching --mm-processor-cache-gb 0)
# Explicit cache controls prevent those two caches from favoring repeated photos.
# Other model/runtime/filesystem state is warm; this is not a claim of cold inference.
"$GEO_T5_CLIENT" -B - "$GEO_T5_OUT" "${GEO_T5_SERVER_ARGS[@]}" <<'PY'
import json
from pathlib import Path
import sys
import time
out = Path(sys.argv[1])
with (out / "server-settings.json").open("x") as stream:
    json.dump({"arguments": sys.argv[2:], "max_num_seqs": 12,
               "prefix_cache": False, "mm_processor_cache_gb": 0,
               "boundary": "Task 4 model/request settings; explicit timing-study cache controls"}, stream, indent=2)
with (out / "server-launch.json").open("x") as stream:
    json.dump({"unix_ns": time.time_ns(), "monotonic_ns": time.monotonic_ns()}, stream)
PY
"$GEO_T5_VLM/env/bin/vllm" "${GEO_T5_SERVER_ARGS[@]}" > "$GEO_T5_OUT/server.log" 2>&1 &
GEO_T5_SERVER_PID=$!
"$GEO_T5_CLIENT" -B "$GEO_T5_OUT/monitor.py" "$GEO_T5_OUT" "$GEO_T5_SERVER_PID" "$GEO_T5_GPU_UUID" &
GEO_T5_MONITOR_PID=$!
started=$SECONDS
ready=0
while (( SECONDS - started < 1200 )); do
    kill -0 "$GEO_T5_SERVER_PID" 2>/dev/null || break
    if curl -fsS --max-time 2 "$base/models" 2>/dev/null | grep -qF "$GEO_T5_MODEL"; then
        ready=1
        break
    fi
    sleep 2
done
if (( ! ready )); then
    echo "VLM server did not become ready."
    exit 1
fi
"$GEO_T5_CLIENT" -B - "$GEO_T5_OUT" <<'PY'
import json
from pathlib import Path
import sys
import time
out = Path(sys.argv[1])
begin = json.loads((out / "server-launch.json").read_text())
with (out / "startup.json").open("x") as stream:
    json.dump({"server_ready_wall_s": (time.monotonic_ns() - begin["monotonic_ns"]) / 1e9,
               "ready_unix_ns": time.time_ns(), "poll_interval_s": 2,
               "boundary": "server launch to successful models response, includes polling delay"}, stream, indent=2)
PY
echo "VLM SERVER READY; running timing pilot"
"$GEO_T5_CLIENT" -B "$GEO_T5_OUT/vlm_client.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" run "$base"
kill -0 "$GEO_T5_SERVER_PID"
curl -fsS --max-time 10 "$base/models" | grep -qF "$GEO_T5_MODEL"
touch "$GEO_T5_OUT/monitor.stop"
wait "$GEO_T5_MONITOR_PID"
GEO_T5_MONITOR_PID=""
"$GEO_T5_CLIENT" -B - "$GEO_T5_OUT" <<'PY'
import json
from pathlib import Path
import sys
out = Path(sys.argv[1])
memory = json.loads((out / "memory-summary.json").read_text())
if not memory["samples"] or not memory["gpu_samples"] or not memory["server_samples"] or memory["errors"]:
    raise RuntimeError("Memory sampling incomplete; inspect retained telemetry")
with (out / "server-health.json").open("x") as stream:
    json.dump({"healthy_at_end": True}, stream)
print("MEMORY", json.dumps(memory))
PY
date -Is > "$GEO_T5_OUT/completed.txt"
echo "TASK5 VLM PILOT COMPLETE"
