#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-vlm-full
#SBATCH --partition=coc-gpu
#SBATCH --qos=coc-ice
#SBATCH --gres=gpu:a40:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=task5-vlm-full-%j.out
#SBATCH --mail-type=BEGIN,END,FAIL

# Standalone Task 5 timing job; no query embeddings or new installation required.
# Supply private allocation/account and mail recipient through sbatch command-line
# options. The six-hour cap is a budget, not a runtime forecast.
# Raw server/Slurm logs remain private pending an explicit publication review.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with sbatch and your private allocation/email options."
    exit 1
fi
set -euo pipefail
umask 077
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
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/vlm-full-${SLURM_JOB_ID}"
GEO_T5_VLM="$GEO_T5_ROOT/task4-vlm"
GEO_T5_CLIENT="$GEO_T5_ROOT/task4-client/env/bin/python"
GEO_T5_SERVER_PY="$GEO_T5_VLM/env/bin/python"
GEO_T5_MODEL="Qwen/Qwen3-VL-8B-Instruct"
test -x "$GEO_T5_CLIENT"
test -x "$GEO_T5_SERVER_PY"
test -x "$GEO_T5_VLM/env/bin/vllm"
test -f "$GEO_T5_VLM/setup-manifest.json"
test -n "${CUDA_VISIBLE_DEVICES:-}"
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
mkdir -p "$GEO_T5_OUT/code/geocache/vlm" "$GEO_T5_OUT/tmp"
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
for file in geocache/__init__.py geocache/contracts.py geocache/vlm/__init__.py geocache/vlm/client.py; do
    git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:$file" > "$GEO_T5_OUT/code/$file"
done
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:scripts/pace/checksums.sha256" > "$GEO_T5_OUT/expected-checksums.sha256"
export PYTHONPATH="$GEO_T5_OUT/code" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME VLLM_USE_V1
export HF_HOME="$GEO_T5_VLM/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export VLLM_CACHE_ROOT="$GEO_T5_OUT/vllm-cache" VLLM_NO_USAGE_STATS=1
export TMPDIR="$GEO_T5_OUT/tmp" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
GEO_T5_ORIGIN_NS=$("$GEO_T5_CLIENT" -B -c 'import time; print(time.monotonic_ns())')
cat > "$GEO_T5_OUT/PRIVATE-LOGS.txt" <<'NOTICE'
Raw server.log and Slurm output can contain private account, host, path and device
identifiers. Keep those on PACE/private storage. Do not publish them wholesale.
Review small scientific JSON/JSONL records before publishing; archive collection
and accounting/redaction are separate steps after this measurement job.
NOTICE

cat > "$GEO_T5_OUT/vlm_client.py" <<'CLIENT_PY'
"""Matched full-study VLM timing on fixed image samples and frozen Task 4 routes.

HTTP concurrency caps are not GPU batch sizes. This measures service costs, not
new accuracy. Only the unchanged Task 2 image/prompt payload reaches the model.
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
SEED = 20261118
SAMPLE_COUNT = 256
REPEATS = 4
CONCURRENCIES = (1, 2, 4, 8, 16, 32, 64)
WARMUP_GROUPS = 2
IMAGES_RELATIVE = "data/task4-images-7147482"
SOURCES = {
    "im2gps3k": {
        "workload": "im2gps3k", "count": 2997, "escalated_count": 2423,
        "records": "results/task4/full-im2gps3k-7152616/results/evaluation/records.jsonl",
        "records_sha256": "8e960f2cdcef5b28dbfb72d807e98d6e1b4f855fb82267b88670dd3948c4fc92",
        "manifest": "data/g3/im2gps3k_places365.csv",
        "manifest_sha256": "0f243d1e23cbb4ab8f0a83fa045ebae642dac2458fb94a1540db6f5f5588031d",
        "archive_sha256": "c3c069a7632983998efcfed52f77687bf6375984fcfb02ec0c5d21fc78ff1892",
    },
    "yfcc4k": {
        "workload": "yfcc4k_photographer_removed", "count": 4536, "escalated_count": 4145,
        "records": "results/task4/full-yfcc4k_photographer_removed-7152619/results/evaluation/records.jsonl",
        "records_sha256": "8053570dd2b734bd3539f867037a239a35c03b1ee72275bc80dba46842fa2cb0",
        "manifest": "data/g3/yfcc4k_places365.csv",
        "manifest_sha256": "7de78c5d013d99eefa2a970707942166d08f96b4f9da403b8c3c5cab33228d32",
        "archive_sha256": "2c9da12d81a75ccf269cfaeb01a4217adb089d7b4fd84c8dc22b983ba7e2c415",
    },
}
OUTPUTS = ("requests.jsonl", "groups.jsonl", "conditions.jsonl", "summary.json")


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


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


def relative_time(origin_ns):
    return (time.monotonic_ns() - origin_ns) / 1e9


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


def selected_rows(dataset, names, count):
    if count < 1 or count > len(names):
        raise ValueError("Invalid representative sample size")
    def key(row):
        text = str(SEED) + "\n" + dataset + "\n" + names[row]
        return hashlib.sha256(text.encode("utf-8")).hexdigest(), names[row]
    return sorted(range(len(names)), key=key)[:count]


def image_path(root, dataset, item):
    name = item["filename"]
    if dataset not in SOURCES or not isinstance(name, str) or not name or Path(name).name != name:
        raise ValueError("Invalid dataset/image identity")
    return root / IMAGES_RELATIVE / dataset / name


def image_states(root, selection, verify_hashes=False):
    states = {}
    for dataset, data in selection["datasets"].items():
        for item in data["images"]:
            path = image_path(root, dataset, item)
            info = path.stat()
            if info.st_size != item["bytes"] or (verify_hashes and digest(path) != item["sha256"]):
                raise RuntimeError("Selected image changed: " + dataset + ":" + item["filename"])
            # Used only to detect changes during execution; not persisted.
            states[(dataset, item["filename"])] = (info.st_size, info.st_mtime_ns)
    return states


def load_frozen_dataset(root, dataset, source, receipt, sample_count):
    for kind in ("records", "manifest"):
        if digest(root / source[kind]) != source[kind + "_sha256"]:
            raise RuntimeError("Frozen " + kind + " identity changed: " + dataset)
    with (root / source["manifest"]).open(newline="") as stream:
        names = [row["IMG_ID"] for row in csv.DictReader(stream)]
    if len(names) != source["count"] or len(set(names)) != len(names):
        raise ValueError("Original query manifest count/uniqueness differs")
    if (receipt[dataset] != len(names)
            or receipt["manifests_sha256"][dataset] != source["manifest_sha256"]
            or receipt["archives_sha256"][dataset] != source["archive_sha256"]):
        raise RuntimeError("Staged image receipt differs from frozen dataset")
    records = []
    with (root / source["records"]).open() as stream:
        for line in stream:
            records.append(json.loads(line))
    if len(records) != len(names) or [r["query_id"] for r in records] != names:
        raise ValueError("Frozen evaluation query order differs from the full manifest")
    for record in records:
        score, threshold = record["score"], record["threshold"]
        for value in (score, threshold):
            if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
                raise ValueError("Frozen score/cutoff must be finite or null")
        route = "retrieval" if score is not None and threshold is not None and score >= threshold else "vlm"
        if record["dataset"] != dataset or record["route"] != route:
            raise ValueError("Frozen route differs from dataset/cutoff")
    if sum(r["route"] == "vlm" for r in records) != source["escalated_count"]:
        raise ValueError("Frozen full-dataset route count differs")
    rows = selected_rows(dataset, names, sample_count)
    images = []
    for row in rows:
        item = {"manifest_row": row, "filename": names[row], "frozen_route": records[row]["route"]}
        path = image_path(root, dataset, item)
        item.update({"bytes": path.stat().st_size, "sha256": digest(path)})
        images.append(item)
    escalated = sum(item["frozen_route"] == "vlm" for item in images)
    if not escalated:
        raise ValueError("Fixed sample has no escalated requests; review design without resampling")
    return {"task4_workload": source["workload"], "population_count": len(names),
            "population_escalated_count": source["escalated_count"],
            "sample_count": len(images), "sample_escalated_count": escalated,
            "sample_retrieval_coverage": (len(images) - escalated) / len(images),
            "source": dict(source), "images": images}


def condition_plan(selection):
    lanes = [(dataset, workload) for dataset in selection["datasets"]
             for workload in ("baseline", "escalated")]
    base = [(dataset, workload, size) for size in CONCURRENCIES for dataset, workload in lanes]
    plan = []
    for repeat in range(REPEATS):
        offset = repeat * len(CONCURRENCIES) % len(base)
        order = base[offset:] + base[:offset]
        if repeat % 2:
            order.reverse()
        for dataset, workload, size in order:
            data = selection["datasets"][dataset]
            n = data["sample_count"] if workload == "baseline" else data["sample_escalated_count"]
            plan.append({"condition_id": len(plan), "repeat": repeat, "dataset": dataset,
                         "workload": workload, "client_group_size": size,
                         "measured_requests_planned": n,
                         "measured_groups_planned": math.ceil(n / size),
                         "warmup_requests_planned": WARMUP_GROUPS * min(n, size),
                         "warmup_groups_planned": WARMUP_GROUPS})
    return plan


def preflight(root, out, sources=None, sample_count=None):
    sources = SOURCES if sources is None else sources
    sample_count = SAMPLE_COUNT if sample_count is None else sample_count
    for name in ("selection.json", "client-preflight.json") + OUTPUTS:
        if (out / name).exists() or (out / name).is_symlink():
            raise FileExistsError("Existing full VLM output")
    receipt_path = root / IMAGES_RELATIVE / "verified.json"
    receipt = json.loads(receipt_path.read_text())
    started = time.perf_counter()
    selection = {"seed": SEED, "selection_uses_truth_or_route": False,
                 "selection_rule": "lowest SHA256(seed + newline + dataset + newline + filename), filename tie-break",
                 "conditional_rule": "exact nested subset with frozen Task 4 route=vlm; no resampling",
                 "datasets": {dataset: load_frozen_dataset(root, dataset, source, receipt, sample_count)
                              for dataset, source in sources.items()}}
    plan = condition_plan(selection)
    write_json(out / "selection.json", selection)
    record = {"status": "passed", "selection_sha256": digest(out / "selection.json"),
              "image_receipt_sha256": digest(receipt_path),
              "measurement_source_sha256": digest(__file__),
              "request_settings": TimedVisionClient("http://127.0.0.1:1/v1").request_settings(),
              "concurrency_caps": list(CONCURRENCIES), "repeats": REPEATS,
              "warmup_groups_per_condition": WARMUP_GROUPS, "condition_plan": plan,
              "measured_requests_planned": sum(p["measured_requests_planned"] for p in plan),
              "warmup_requests_planned": sum(p["warmup_requests_planned"] for p in plan),
              "measured_groups_planned": sum(p["measured_groups_planned"] for p in plan),
              "timing_boundaries": {
                  "group_wall_s": "Before worker submission through completion of all group futures; excludes health checks and record writes",
                  "worker_wall_s": "After release gate through client construction, prediction and result conversion",
                  "client_wall_s": "Pinned client predict: image preparation, HTTP request/queue/generation and response parsing",
                  "payload_prepare_s": "Pinned image preprocessing and multimodal request payload construction",
                  "client_remainder_s": "Client wall minus payload preparation; includes HTTP, server queue/generation and parsing, not pure GPU time",
                  "relative_times": "Seconds from the wrapper's shared monotonic origin; absolute origin is not persisted",
              },
              "preflight_wall_s": time.perf_counter() - started,
              "memory": memory()}
    write_json(out / "client-preflight.json", record)
    print("VLM FULL CLIENT PREFLIGHT PASSED", flush=True)
    return record


def healthcheck(base_url):
    with urlopen(base_url.rstrip("/") + "/models", timeout=5) as response:
        body = json.loads(response.read())
    return isinstance(body, dict) and any(isinstance(item, dict) and item.get("id") == MODEL
                                         for item in body.get("data", []))


def ordered_images(selection, dataset, workload, repeat):
    images = selection["datasets"][dataset]["images"]
    offset = repeat * len(images) // REPEATS
    ordered = images[offset:] + images[:offset]
    if repeat % 2:
        ordered.reverse()
    return ordered if workload == "baseline" else [i for i in ordered if i["frozen_route"] == "vlm"]


def one_request(root, dataset, item, base_url, gate, submitted_perf, origin_ns, factory):
    gate.wait()
    started = time.perf_counter()
    start_s = relative_time(origin_ns)
    client = None
    try:
        client = factory(base_url)
        result = client.predict(Query(str(item["manifest_row"]), "timing-only",
                                      str(image_path(root, dataset, item)))).as_dict()
    except Exception as error:
        result = {"gps": None, "model": MODEL, "elapsed_s": time.perf_counter() - started,
                  "attempts": 0, "prompt_tokens": None, "completion_tokens": None,
                  "error": type(error).__name__, "finish_reason": None}
    elapsed = time.perf_counter() - started
    end_s = relative_time(origin_ns)
    # The pinned client's errors are classes/status codes, never raw bodies/URLs.
    saved_result = {key: result.get(key) for key in
                    ("gps", "model", "elapsed_s", "attempts", "prompt_tokens", "completion_tokens",
                     "error", "finish_reason")}
    valid = result.get("gps") is not None and result.get("error") is None and result.get("finish_reason") == "stop"
    payload_s = 0.0 if client is None else client.payload_s
    return {"manifest_row": item["manifest_row"], "filename": item["filename"],
            "frozen_route": item["frozen_route"], "worker_start_s": start_s, "worker_end_s": end_s,
            "client_dispatch_wait_s": started - submitted_perf, "worker_wall_s": elapsed,
            "client_wall_s": result["elapsed_s"], "payload_prepare_s": payload_s,
            "client_remainder_s": max(0.0, result["elapsed_s"] - payload_s),
            "valid_response": valid, "clean_timing": valid and result["attempts"] == 1,
            "result": saved_result}


def run_group(root, images, base_url, pool, factory, condition, phase, offset, group_id, origin_ns):
    gate = Event()
    start_s = relative_time(origin_ns)
    started = time.perf_counter()
    futures = [pool.submit(one_request, root, condition["dataset"], item, base_url,
                           gate, started, origin_ns, factory) for item in images]
    gate.set()
    rows = [future.result() for future in futures]
    elapsed = time.perf_counter() - started
    end_s = relative_time(origin_ns)
    common = {key: condition[key] for key in
              ("condition_id", "dataset", "workload", "repeat", "client_group_size")}
    common.update({"phase": phase, "query_offset": offset, "group_id": group_id})
    rows = [{**common, **row} for row in rows]
    group = {**common, "request_count": len(rows), "full_group": len(rows) == condition["client_group_size"],
             "group_start_s": start_s, "group_end_s": end_s, "group_wall_s": elapsed,
             "amortized_group_wall_s_per_request": elapsed / len(rows),
             "requests_per_s_all_outcomes": len(rows) / elapsed,
             "invalid_responses": sum(not row["valid_response"] for row in rows),
             "requests_with_retries": sum(row["result"]["attempts"] > 1 for row in rows)}
    return rows, group


def percentile(values, fraction):
    if not values:
        return None
    values = sorted(values)
    position = (len(values) - 1) * fraction
    lower, upper = math.floor(position), math.ceil(position)
    return values[lower] + (values[upper] - values[lower]) * (position - lower)


def summarize(rows, groups):
    n = len(rows)
    total = sum(group["group_wall_s"] for group in groups)
    valid = sum(row["valid_response"] for row in rows)
    known = all(row["result"]["prompt_tokens"] is not None and
                row["result"]["completion_tokens"] is not None for row in rows) if rows else None
    return {"measured_requests": n, "timed_groups": len(groups),
            "full_groups": sum(group["full_group"] for group in groups),
            "partial_groups": sum(not group["full_group"] for group in groups),
            "sum_group_wall_s": total,
            "request_client_wall_p50_s": percentile([r["client_wall_s"] for r in rows], 0.5),
            "request_client_wall_p95_s": percentile([r["client_wall_s"] for r in rows], 0.95),
            "group_wall_p50_s": percentile([g["group_wall_s"] for g in groups], 0.5),
            "group_wall_p95_s": percentile([g["group_wall_s"] for g in groups], 0.95),
            "full_group_wall_p50_s": percentile([g["group_wall_s"] for g in groups if g["full_group"]], 0.5),
            "full_group_wall_p95_s": percentile([g["group_wall_s"] for g in groups if g["full_group"]], 0.95),
            "amortized_group_wall_s_per_request": total / n if n else None,
            "requests_per_s_all_outcomes": n / total if total else None,
            "valid_requests_per_s": valid / total if total else None,
            "sum_payload_prepare_s": sum(row["payload_prepare_s"] for row in rows),
            "valid_responses": valid, "invalid_responses": n - valid,
            "requests_with_retries": sum(row["result"]["attempts"] > 1 for row in rows),
            "total_attempts": sum(row["result"]["attempts"] for row in rows),
            "all_token_counts_known": known,
            "total_prompt_tokens": sum(row["result"]["prompt_tokens"] for row in rows) if known else None,
            "total_completion_tokens": sum(row["result"]["completion_tokens"] for row in rows) if known else None}


def paired_summary(selection, conditions, complete):
    pairs = []
    for dataset, data in selection["datasets"].items():
        for size in CONCURRENCIES:
            selected = {c["workload"]: c for c in conditions
                        if c["dataset"] == dataset and c["client_group_size"] == size}
            baseline, escalated = selected["baseline"], selected["escalated"]
            n = data["sample_count"] * REPEATS
            matched = (complete and baseline["measured_requests"] == n
                       and escalated["measured_requests"] == data["sample_escalated_count"] * REPEATS)
            pairs.append({"dataset": dataset, "client_group_size": size,
                          "matched_workloads_complete": matched,
                          "original_query_executions_planned": n,
                          "sample_retrieval_coverage": data["sample_retrieval_coverage"],
                          "baseline_group_wall_s": baseline["sum_group_wall_s"],
                          "escalated_group_wall_s": escalated["sum_group_wall_s"],
                          "baseline_group_wall_s_per_original_query": baseline["sum_group_wall_s"] / n if matched else None,
                          "escalated_group_wall_s_per_original_query": escalated["sum_group_wall_s"] / n if matched else None,
                          "equal_vlm_cost_assumed": False})
    return pairs


def run(root, out, base_url, origin_ns=None, factory=TimedVisionClient, check_health=healthcheck):
    for name in OUTPUTS:
        if (out / name).exists() or (out / name).is_symlink():
            raise FileExistsError("Existing full VLM timing output")
    receipt = json.loads((out / "client-preflight.json").read_text())
    selection = json.loads((out / "selection.json").read_text())
    if (receipt.get("status") != "passed" or digest(out / "selection.json") != receipt["selection_sha256"]
            or digest(__file__) != receipt["measurement_source_sha256"]
            or condition_plan(selection) != receipt["condition_plan"]):
        raise RuntimeError("Preflight/selection/source/condition plan changed")
    if factory(base_url).request_settings() != receipt["request_settings"]:
        raise RuntimeError("Request settings changed after preflight")
    if digest(root / IMAGES_RELATIVE / "verified.json") != receipt["image_receipt_sha256"]:
        raise RuntimeError("Image receipt changed after preflight")
    for data in selection["datasets"].values():
        for kind in ("records", "manifest"):
            if digest(root / data["source"][kind]) != data["source"][kind + "_sha256"]:
                raise RuntimeError("Frozen input changed after preflight")
    before = image_states(root, selection, verify_hashes=True)
    origin_ns = time.monotonic_ns() if origin_ns is None else origin_ns
    if type(origin_ns) is not int or not 0 < origin_ns <= time.monotonic_ns():
        raise ValueError("Clock origin must be a prior monotonic timestamp")
    requests, groups, finished, error = [], [], [], None
    started, run_start_s = time.perf_counter(), relative_time(origin_ns)
    group_id = 0
    try:
        with (out / "requests.jsonl").open("x") as request_stream, (out / "groups.jsonl").open("x") as group_stream, (out / "conditions.jsonl").open("x") as condition_stream:
            for condition in receipt["condition_plan"]:
                if image_states(root, selection) != before:
                    raise RuntimeError("Image size/mtime changed during timing")
                images = ordered_images(selection, condition["dataset"], condition["workload"], condition["repeat"])
                size = condition["client_group_size"]
                condition_start_s = relative_time(origin_ns)
                warm_start = condition["condition_id"] * 17 % len(images)
                tasks = []
                for warm in range(WARMUP_GROUPS):
                    offset = (warm_start + warm * size) % len(images)
                    block = [images[(offset + j) % len(images)] for j in range(min(size, len(images)))]
                    tasks.append(("warmup", offset, block))
                tasks += [("measured", first, images[first:first + size]) for first in range(0, len(images), size)]
                condition_rows, condition_groups = [], []
                with ThreadPoolExecutor(max_workers=size) as pool:
                    for phase, offset, block in tasks:
                        if not check_health(base_url):
                            raise RuntimeError("VLM server failed health check between groups")
                        rows, group = run_group(root, block, base_url, pool, factory, condition,
                                                phase, offset, group_id, origin_ns)
                        group_id += 1
                        for row in rows:
                            append_json(request_stream, row)
                        append_json(group_stream, group)
                        requests.extend(rows)
                        groups.append(group)
                        if phase == "measured":
                            condition_rows.extend(rows)
                            condition_groups.append(group)
                result = {**condition, **summarize(condition_rows, condition_groups),
                          "condition_start_s": condition_start_s,
                          "condition_end_s": relative_time(origin_ns), "memory": memory()}
                append_json(condition_stream, result)
                finished.append(result)
                print("VLM FULL CONDITION", json.dumps(result, allow_nan=False), flush=True)
            if image_states(root, selection, verify_hashes=True) != before:
                raise RuntimeError("Image changed during completed timing sweep")
    except Exception as exc:
        error = type(exc).__name__
        print("VLM FULL CLIENT STOPPED:", error, flush=True)
    measured = [row for row in requests if row["phase"] == "measured"]
    warmup = [row for row in requests if row["phase"] == "warmup"]
    complete = (error is None and len(finished) == len(receipt["condition_plan"])
                and len(measured) == receipt["measured_requests_planned"]
                and len(warmup) == receipt["warmup_requests_planned"])
    clean = complete and all(row["clean_timing"] for row in requests)
    conditions = []
    for dataset in selection["datasets"]:
        for workload in ("baseline", "escalated"):
            for size in CONCURRENCIES:
                def selected(row):
                    return row["dataset"] == dataset and row["workload"] == workload and row["client_group_size"] == size
                rows = [row for row in measured if selected(row)]
                batch_groups = [group for group in groups if group["phase"] == "measured" and selected(group)]
                conditions.append({"dataset": dataset, "workload": workload, "client_group_size": size,
                                   **summarize(rows, batch_groups)})
    summary = {"status": "passed" if clean else "failed", "measurement_complete": complete,
               "error": error, "run_start_s": run_start_s, "run_end_s": relative_time(origin_ns),
               "run_wall_s_including_health_checks_validation_and_record_writes": time.perf_counter() - started,
               "finished_conditions": len(finished), "conditions_planned": len(receipt["condition_plan"]),
               "measured_requests": len(measured), "measured_requests_planned": receipt["measured_requests_planned"],
               "warmup_requests": len(warmup), "warmup_requests_planned": receipt["warmup_requests_planned"],
               "all_recorded_responses_valid": all(row["valid_response"] for row in requests) if requests else None,
               "requests_with_retries_including_warmup": sum(row["result"]["attempts"] > 1 for row in requests),
               "invalid_responses_including_warmup": sum(not row["valid_response"] for row in requests),
               "conditions": conditions, "paired_workloads": paired_summary(selection, conditions, complete),
               "request_settings": receipt["request_settings"], "selection_sha256": receipt["selection_sha256"],
               "timing_boundaries": receipt["timing_boundaries"],
               "memory": memory(),
               "limitations": [
                   "Representative fixed image samples with repeated executions; not independent new images or new accuracy evaluation",
                   "Only primary Im2GPS3k and YFCC photographer-removed routing policies are measured",
                   "Escalated workload is the exact nested frozen route subset; measured separately without equal-VLM-cost assumption",
                   "HTTP concurrency caps are not GPU batch sizes; server max-num-seqs remains 12",
                   "Request wall includes preparation, HTTP, server queue/generation and parsing; remainder is not pure GPU time",
                   "Group amortization/throughput are not per-request latency; overlapping payload durations are not additive group wall",
                   "Full and partial groups are reported separately; small tail samples have descriptive quantiles only",
                   "Warmups, checks and writes consume allocation time but are outside measured group timers",
                   "Prefix and multimodal processor caches are disabled; other warm runtime state remains",
                   "Paired group-wall values exclude retrieval/startup and are not full-system savings, prices or h*"]}
    write_json(out / "summary.json", summary)
    if not clean:
        raise RuntimeError("Full VLM timing failed; preserve partial records and inspect summary.json")
    print("TASK5 FULL VLM CLIENT COMPLETE", flush=True)
    return summary


def main():
    if len(sys.argv) not in (4, 5, 6):
        raise SystemExit("usage: client.py ROOT OUT preflight | client.py ROOT OUT run BASE_URL [CLOCK_ORIGIN_NS]")
    root, out = map(Path, sys.argv[1:3])
    mode = sys.argv[3]
    if mode == "preflight" and len(sys.argv) == 4:
        preflight(root, out)
    elif mode == "run" and len(sys.argv) in (5, 6):
        run(root, out, sys.argv[4], int(sys.argv[5]) if len(sys.argv) == 6 else None)
    else:
        raise ValueError("Unknown full VLM client mode")


if __name__ == "__main__":
    main()
CLIENT_PY

cat > "$GEO_T5_OUT/monitor.py" <<'MONITOR_PY'
"""Private-identifier-free VLM telemetry on a shared relative monotonic clock.

CUDA's physical UUID is used only to select and verify nvidia-smi's device. PIDs
are used only to traverse the launched server tree. Neither is written to results.
"""
import bisect
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import time


LIMITS = [
    "Sampled maxima can miss short peaks; a telemetry call can exceed its interval.",
    "Device memory is not Torch allocated/reserved memory or active GPU time.",
    "Allocated GPU time is not active GPU time.",
    "Server-tree RSS sums may count shared pages repeatedly; not unique physical memory.",
    "Server-tree RSS excludes the client and sampler; client RSS is recorded separately.",
    "Phase assignment requires the complete sample interval inside one group/window.",
    "Groups without contained samples have unobserved phase peaks, not zero memory.",
]
EVENTS = {"preflight_start", "preflight_end", "validation_start", "validation_end",
          "server_launch", "server_ready", "client_start", "client_end", "health_passed"}


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def append_json(stream, value):
    stream.write(json.dumps(value, allow_nan=False) + "\n")
    stream.flush()


def relative_s(origin_ns, clock=time.monotonic_ns):
    value = (clock() - origin_ns) / 1e9
    if value < 0:
        raise ValueError("Clock origin is later than the sample")
    return value


def event(out, origin_ns, name, clock=time.monotonic_ns):
    if name not in EVENTS:
        raise ValueError("Unknown event")
    with (out / "events.jsonl").open("a") as stream:
        append_json(stream, {"event": name, "relative_s": relative_s(origin_ns, clock)})


def server_memory(root_pid, proc_root=Path("/proc")):
    """Count each reachable process once, following all threads' children."""
    pending, seen, rss, count = [root_pid], set(), 0, 0
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        folder = proc_root / str(pid)
        try:
            lines = (folder / "status").read_text().splitlines()
            value = next(int(line.split()[1]) * 1024 for line in lines if line.startswith("VmRSS:"))
            rss += value
            count += 1
            for task in (folder / "task").iterdir():
                try:
                    pending.extend(int(value) for value in (task / "children").read_text().split())
                except (OSError, ValueError):
                    pass  # A process/thread can exit during traversal.
        except (OSError, ValueError, StopIteration):
            pass
    return {"server_tree_rss_sum_bytes": rss, "server_process_count": count}


def gpu_sample(selector, runner=subprocess.run):
    result = runner(["nvidia-smi", "-i", selector,
        "--query-gpu=uuid,memory.used,memory.total,utilization.gpu,utilization.memory",
        "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5)
    if result.returncode:
        raise RuntimeError("nvidia-smi failed")
    rows = list(csv.reader(result.stdout.strip().splitlines()))
    if len(rows) != 1 or len(rows[0]) != 5:
        raise ValueError("Expected exactly one allocated GPU telemetry row")
    device_uuid, used, total, gpu_util, memory_util = [v.strip() for v in rows[0]]
    if device_uuid != selector:
        raise ValueError("GPU UUID differs from the allocated CUDA device")
    def optional(value):
        if value in {"[N/A]", "N/A", "[Not Supported]"}:
            return None
        number = float(value)
        if not math.isfinite(number) or not 0 <= number <= 100:
            raise ValueError("Invalid GPU utilization")
        return number
    used, total = float(used), float(total)
    if not math.isfinite(used) or not math.isfinite(total) or not 0 <= used <= total or total <= 0:
        raise ValueError("Invalid GPU memory measurement")
    return {"memory_used_mib": used, "memory_total_mib": total,
            "utilization_gpu_percent": optional(gpu_util),
            "utilization_memory_percent": optional(memory_util)}


def sample(root_pid, selector, origin_ns, proc_root=Path("/proc"),
           runner=subprocess.run, clock=time.monotonic_ns):
    started = relative_s(origin_ns, clock)
    record = {"sample_start_s": started, **server_memory(root_pid, proc_root)}
    try:
        record["gpu"] = gpu_sample(selector, runner)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        # Exception text can contain command-line UUIDs/paths; retain only its class.
        record["gpu_error_class"] = type(error).__name__
    record["sample_end_s"] = relative_s(origin_ns, clock)
    record["sample_wall_s"] = record["sample_end_s"] - started
    return record


def monitor(out, root_pid, selector, origin_ns, interval=1.0):
    if interval <= 0:
        raise ValueError("Interval must be positive")
    with (out / "memory-samples.jsonl").open("x") as stream:
        while not (out / "monitor.stop").exists():
            record = sample(root_pid, selector, origin_ns)
            append_json(stream, record)
            time.sleep(max(0.0, interval - record["sample_wall_s"]))
    write_json(out / "memory-monitor-finished.json", {"status": "stopped_cleanly",
               "requested_interval_s": interval, "relative_s": relative_s(origin_ns)})


def read_jsonl(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def empty_peak():
    return {"samples": 0, "gpu_samples": 0, "server_samples": 0, "errors": 0,
            "max_sampled_gpu_device_memory_used_mib": None,
            "max_sampled_server_tree_rss_sum_bytes": None}


def add_peak(peak, record):
    peak["samples"] += 1
    if "gpu" in record:
        peak["gpu_samples"] += 1
        value = record["gpu"]["memory_used_mib"]
        before = peak["max_sampled_gpu_device_memory_used_mib"]
        peak["max_sampled_gpu_device_memory_used_mib"] = value if before is None else max(value, before)
    else:
        peak["errors"] += 1
    if record["server_process_count"]:
        peak["server_samples"] += 1
        value = record["server_tree_rss_sum_bytes"]
        before = peak["max_sampled_server_tree_rss_sum_bytes"]
        peak["max_sampled_server_tree_rss_sum_bytes"] = value if before is None else max(value, before)


def summarize_records(samples, groups, events):
    """Join complete telemetry intervals to disjoint client groups conservatively."""
    event_times = {}
    for row in events:
        if row["event"] in event_times:
            raise ValueError("Duplicate lifecycle event")
        event_times[row["event"]] = row["relative_s"]
    for start, end in (("preflight_start", "preflight_end"), ("validation_start", "validation_end"),
                       ("server_launch", "server_ready"), ("client_start", "client_end")):
        if not 0 <= event_times[start] <= event_times[end]:
            raise ValueError("Invalid lifecycle event interval")
    groups = sorted(groups, key=lambda row: row["group_start_s"])
    starts, cells, group_cells = [], {}, []
    for index, group in enumerate(groups):
        start, end = group["group_start_s"], group["group_end_s"]
        if not event_times["client_start"] <= start <= end <= event_times["client_end"]:
            raise ValueError("Client group outside the recorded client window")
        if index and start < groups[index - 1]["group_end_s"]:
            raise ValueError("Client group intervals overlap")
        if group["phase"] not in {"warmup", "measured"}:
            raise ValueError("Invalid group phase")
        key = tuple(group[name] for name in ("condition_id", "phase"))
        if key not in cells:
            cells[key] = {name: group[name] for name in
                          ("condition_id", "phase", "dataset", "workload", "repeat", "client_group_size")}
            cells[key].update(empty_peak())
            cells[key].update({"groups": 0, "groups_with_contained_samples": 0})
        cells[key]["groups"] += 1
        group_cells.append(key)
        starts.append(start)
    totals, startup, client_window = empty_peak(), empty_peak(), empty_peak()
    unaligned, sampled_groups = 0, set()
    for record in samples:
        start, end = record["sample_start_s"], record["sample_end_s"]
        if not 0 <= start <= end:
            raise ValueError("Invalid telemetry sample interval")
        add_peak(totals, record)
        if event_times["server_launch"] <= start and end <= event_times["server_ready"]:
            add_peak(startup, record)
        if event_times["client_start"] <= start and end <= event_times["client_end"]:
            add_peak(client_window, record)
        index = bisect.bisect_right(starts, start) - 1
        if index >= 0 and end <= groups[index]["group_end_s"]:
            add_peak(cells[group_cells[index]], record)
            sampled_groups.add(index)
        else:
            unaligned += 1
    for index in sampled_groups:
        cells[group_cells[index]]["groups_with_contained_samples"] += 1
    phase_counts = {phase: sum(cell["samples"] for cell in cells.values() if cell["phase"] == phase)
                    for phase in ("warmup", "measured")}
    return {"status": "passed" if (totals["gpu_samples"] and totals["server_samples"]
                and not totals["errors"] and phase_counts["measured"]) else "incomplete",
            "all_samples": totals, "server_startup": startup, "client_window": client_window,
            "group_phase_sample_counts": phase_counts,
            "samples_unaligned_to_groups": unaligned,
            "unaligned_note": "Includes startup, between-group gaps and boundary-spanning samples; no phase attribution.",
            "cells": list(cells.values()), "limits": LIMITS}


def summarize(out):
    finished = json.loads((out / "memory-monitor-finished.json").read_text())
    if finished["status"] != "stopped_cleanly":
        raise ValueError("Monitor did not finish cleanly")
    events = read_jsonl(out / "events.jsonl")
    summary = summarize_records(read_jsonl(out / "memory-samples.jsonl"),
                                read_jsonl(out / "groups.jsonl"), events)
    summary["requested_interval_s"] = finished["requested_interval_s"]
    write_json(out / "memory-summary.json", summary)
    times = {row["event"]: row["relative_s"] for row in events}
    write_json(out / "startup.json", {
        "client_preflight_wall_s": times["preflight_end"] - times["preflight_start"],
        "model_environment_validation_wall_s": times["validation_end"] - times["validation_start"],
        "server_ready_wall_s": times["server_ready"] - times["server_launch"],
        "client_window_wall_s": times["client_end"] - times["client_start"],
        "ready_poll_interval_s": 2,
        "boundaries": {"model_environment_validation": "validator process including imports, file hashes and CUDA checks",
                       "server_ready": "launch event to successful model-list response; includes polling delay",
                       "client_window": "client process including warmups, checks, summaries and writes"}})
    if summary["status"] != "passed":
        raise RuntimeError("Memory sampling incomplete; retained telemetry requires review")
    return summary


if __name__ == "__main__":
    action, out = sys.argv[1], Path(sys.argv[2])
    if action == "event":
        event(out, int(sys.argv[3]), sys.argv[4])
    elif action == "monitor":
        monitor(out, int(sys.argv[3]), sys.argv[4], int(sys.argv[5]))
    elif action == "summarize":
        summarize(out)
    else:
        raise SystemExit("Expected event, monitor or summarize")
MONITOR_PY

# The clock origin and physical GPU selector are private process arguments only.
record_event() {
    "$GEO_T5_CLIENT" -B "$GEO_T5_OUT/monitor.py" event "$GEO_T5_OUT" "$GEO_T5_ORIGIN_NS" "$1"
}
GEO_T5_SERVER_PID=""
GEO_T5_MONITOR_PID=""
GEO_T5_IPC_DIR=""
stop_monitor() {
    if [[ -n "$GEO_T5_MONITOR_PID" ]]; then
        touch "$GEO_T5_OUT/monitor.stop"
        for _ in {1..10}; do
            kill -0 "$GEO_T5_MONITOR_PID" 2>/dev/null || break
            sleep 1
        done
        if kill -0 "$GEO_T5_MONITOR_PID" 2>/dev/null; then
            kill -KILL "$GEO_T5_MONITOR_PID" 2>/dev/null || true
            wait "$GEO_T5_MONITOR_PID" 2>/dev/null || true
            GEO_T5_MONITOR_PID=""
            return 1
        fi
        wait "$GEO_T5_MONITOR_PID"
        GEO_T5_MONITOR_PID=""
    fi
}
cleanup() {
    status=$?
    trap - EXIT
    if [[ -n "$GEO_T5_SERVER_PID" ]]; then
        kill "$GEO_T5_SERVER_PID" 2>/dev/null || true
        for _ in {1..15}; do
            kill -0 "$GEO_T5_SERVER_PID" 2>/dev/null || break
            sleep 1
        done
        kill -KILL "$GEO_T5_SERVER_PID" 2>/dev/null || true
        wait "$GEO_T5_SERVER_PID" 2>/dev/null || true
    fi
    stop_monitor || true
    if (( status != 0 )); then
        echo "Task 5 VLM measurement incomplete. Preserve partial outputs; inspect private logs locally."
    fi
    if [[ -n "$GEO_T5_IPC_DIR" ]]; then
        rm -rf -- "$GEO_T5_IPC_DIR"
    fi
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

record_event preflight_start
"$GEO_T5_CLIENT" -B - "$GEO_T5_ROOT" "$GEO_T5_OUT" <<'CLIENT_RUNTIME_PY'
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
hashes = {str(path.relative_to(out)): hashlib.sha256(path.read_bytes()).hexdigest()
          for path in sorted((out / "code").rglob("*.py")) +
          [out / "submitted.sbatch", out / "vlm_client.py", out / "monitor.py", out / "expected-checksums.sha256"]}
if hashes["code/geocache/vlm/client.py"] != "eb926d51cf9db44413ca32b3c2d77f58adb269655b3e35c6290c135b25ac0096":
    raise RuntimeError("Pinned Task 4 VLM client checksum differs")
expected_files = dict(line.split(maxsplit=1)[::-1]
                      for line in (out / "expected-checksums.sha256").read_text().splitlines())
for name in ("g3/im2gps3k_places365.csv", "g3/yfcc4k_places365.csv"):
    if hashlib.sha256((root / "data" / name).read_bytes()).hexdigest() != expected_files[name]:
        raise RuntimeError("Pinned query manifest checksum differs")
record = {"python": sys.version.split()[0], "packages": expected,
          "source_commit": "e491aaf5a466e613f0843c33d5b276bd1029dbb8", "source_sha256": hashes,
          "request_settings": VisionClient("http://localhost:1/v1", "Qwen/Qwen3-VL-8B-Instruct", profile="task2").request_settings(),
          "requested_allocation": {"gpu_model": "A40", "gpus": 1, "cpus": 8, "host_memory_gib": 48,
                                   "wall_cap_s": 21600, "note": "Requested budget; collect actual Slurm accounting separately"}}
with (out / "client-runtime.json").open("x") as stream:
    json.dump(record, stream, indent=2, allow_nan=False)
CLIENT_RUNTIME_PY
# Frozen Task 4 records/images are checked BEFORE model validation/startup.
"$GEO_T5_CLIENT" -B "$GEO_T5_OUT/vlm_client.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" preflight
record_event preflight_end
record_event validation_start
# Validator stdout contains ONLY the CUDA UUID; capture it privately, never log it.
GEO_T5_GPU_UUID=$("$GEO_T5_SERVER_PY" -B - "$GEO_T5_VLM" "$GEO_T5_OUT" <<'SERVER_RUNTIME_PY'
from importlib.metadata import version
import hashlib
import json
from pathlib import Path
import resource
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
if version("vllm") != "0.11.2" or version("torch").split("+")[0] != "2.9.0":
    raise RuntimeError("Expected vLLM 0.11.2 and Torch 2.9.0")
for name, expected in setup["packages"].items():
    if version(name) != expected:
        raise RuntimeError("Server package changed: " + name)
for name, expected in setup["files"].items():
    path = root / "model" / name
    if path.stat().st_size != expected["bytes"]:
        raise RuntimeError("Staged model file size changed")
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected["sha256"]:
        raise RuntimeError("Staged model checksum changed")
if not torch.cuda.is_available() or torch.cuda.device_count() != 1 or "A40" not in torch.cuda.get_device_name(0):
    raise RuntimeError("Expected one visible A40")
properties = torch.cuda.get_device_properties(0)
gpu_uuid = "GPU-" + str(uuid.UUID(bytes=bytes(properties.uuid.bytes)))
record = {"python": sys.version.split()[0], "torch": torch.__version__, "torch_cuda": torch.version.cuda,
          "packages": setup["packages"], "gpu_model": torch.cuda.get_device_name(0),
          "gpu_total_memory_bytes": properties.total_memory,
          "model": setup["model"], "model_revision": setup["revision"],
          "model_files_sha256": {name: value["sha256"] for name, value in setup["files"].items()},
          "model_files_verified": True, "validation_after_imports_wall_s": time.perf_counter() - started,
          "validation_process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
          "validation_note": "After-import timer includes model hash scan and CUDA check; full process in events/startup"}
with (out / "server-runtime.json").open("x") as stream:
    json.dump(record, stream, indent=2, allow_nan=False)
print(gpu_uuid)
SERVER_RUNTIME_PY
)
[[ "$GEO_T5_GPU_UUID" == GPU-* ]]
record_event validation_end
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
# Same proven pilot flags. Other model/runtime/filesystem state remains warm.
"$GEO_T5_CLIENT" -B - "$GEO_T5_OUT" <<'SETTINGS_PY'
import json
from pathlib import Path
import sys
out = Path(sys.argv[1])
settings = {"model": "Qwen/Qwen3-VL-8B-Instruct", "dtype": "bfloat16", "max_model_len": 4096,
            "max_num_seqs": 12, "max_num_batched_tokens": 8192, "gpu_memory_utilization": 0.86,
            "limit_mm_per_prompt": {"image": 1, "video": 0}, "generation_config": "vllm",
            "enforce_eager": True, "prefix_cache": False, "mm_processor_cache_gb": 0,
            "omp_num_threads": 4, "openblas_num_threads": 1, "mkl_num_threads": 1,
            "boundary": "Task 4 model/request settings with pilot timing-study cache controls",
            "note": "HTTP client concurrency is distinct from GPU batching; other runtime state is warm"}
with (out / "server-settings.json").open("x") as stream:
    json.dump(settings, stream, indent=2, allow_nan=False)
SETTINGS_PY
record_event server_launch
"$GEO_T5_VLM/env/bin/vllm" "${GEO_T5_SERVER_ARGS[@]}" > "$GEO_T5_OUT/server.log" 2>&1 &
GEO_T5_SERVER_PID=$!
"$GEO_T5_CLIENT" -B "$GEO_T5_OUT/monitor.py" monitor "$GEO_T5_OUT" "$GEO_T5_SERVER_PID" "$GEO_T5_GPU_UUID" "$GEO_T5_ORIGIN_NS" &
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
record_event server_ready
echo "VLM SERVER READY; running full Task 5 timing study"
record_event client_start
"$GEO_T5_CLIENT" -B "$GEO_T5_OUT/vlm_client.py" "$GEO_T5_ROOT" "$GEO_T5_OUT" run "$base" "$GEO_T5_ORIGIN_NS"
record_event client_end
kill -0 "$GEO_T5_SERVER_PID"
curl -fsS --max-time 10 "$base/models" | grep -qF "$GEO_T5_MODEL"
record_event health_passed
stop_monitor
"$GEO_T5_CLIENT" -B "$GEO_T5_OUT/monitor.py" summarize "$GEO_T5_OUT"
"$GEO_T5_CLIENT" -B - "$GEO_T5_OUT" "$GEO_T5_ORIGIN_NS" <<'COMPLETE_PY'
import json
from pathlib import Path
import sys
import time
out = Path(sys.argv[1])
summary = json.loads((out / "summary.json").read_text())
memory = json.loads((out / "memory-summary.json").read_text())
if summary.get("status") != "passed" or memory.get("status") != "passed":
    raise RuntimeError("Client/telemetry results are not clean; preserve partial output")
with (out / "server-health.json").open("x") as stream:
    json.dump({"healthy_at_end": True, "relative_s": (time.monotonic_ns() - int(sys.argv[2])) / 1e9}, stream)
with (out / "completed.txt").open("x") as stream:
    stream.write("TASK5 FULL VLM COMPLETE\n")
print("TASK5 FULL VLM COMPLETE")
COMPLETE_PY
