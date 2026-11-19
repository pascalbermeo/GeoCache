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
