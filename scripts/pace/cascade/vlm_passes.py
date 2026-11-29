"""Stage 2 of the end-to-end cascade: VLM requests for routed photos, plus always-VLM.

Reads stage 1's routes and sends the unchanged Task 2 request profile (image and fixed
prompt only) to the running vLLM server. The cascade pass covers only the photos the
router escalated; the baseline pass covers every photo. Both use the same server,
concurrency and grouping, so their walls compare directly.

Throughput mode: client groups of 64 (server max-num-seqs stays 12), passes in ABBA
order (cascade, baseline, baseline, cascade); second repeats run in reverse order.
Serial mode: one request at a time, cascade then baseline.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from threading import Event
import time
from urllib.request import urlopen

from geocache.contracts import Query, write_json
from geocache.vlm.client import VisionClient

MODEL = "Qwen/Qwen3-VL-8B-Instruct"
WARMUP_SEED = "cascade-warmup-2026-11-29"
MODES = {
    "throughput": {"concurrency": 64, "warmup_requests": 128,
                   "plan": (("cascade", 0), ("baseline", 0), ("baseline", 1), ("cascade", 1))},
    "serial": {"concurrency": 1, "warmup_requests": 8,
               "plan": (("cascade", 0), ("baseline", 0))},
}
HEALTH_EVERY_REQUESTS = 64


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def healthcheck(base_url):
    with urlopen(base_url.rstrip("/") + "/models", timeout=5) as response:
        body = json.loads(response.read())
    return isinstance(body, dict) and any(isinstance(item, dict) and item.get("id") == MODEL
                                         for item in body.get("data", []))


def client_factory(base_url):
    return VisionClient(base_url, MODEL, timeout=120, profile="task2")


def load_routes(retrieval_dir, images, dataset):
    """Stage 1 records and escalation list, cross-checked; returns all items in manifest order."""
    retrieval_dir = Path(retrieval_dir)
    records = [json.loads(line) for line in (retrieval_dir / "records.jsonl").read_text().splitlines()]
    escalations = json.loads((retrieval_dir / "escalations.json").read_text())
    summary = json.loads((retrieval_dir / "summary.json").read_text())
    require(summary["status"] == "passed" and summary["dataset"] == dataset == escalations["dataset"],
            "Stage 1 did not pass for this dataset")
    require([r["manifest_row"] for r in records] == list(range(len(records))), "Stage 1 record order differs")
    vlm = [r["query_id"] for r in records if r["route"] == "vlm"]
    require(vlm == escalations["query_ids"] and escalations["count"] == len(vlm),
            "Escalation list differs from stage 1 routes")
    items = []
    for r in records:
        path = Path(images) / dataset / r["query_id"]
        require(Path(r["query_id"]).name == r["query_id"] and path.is_file(), "Missing staged photo")
        items.append({"manifest_row": r["manifest_row"], "query_id": r["query_id"],
                      "photographer": r["photographer"], "route": r["route"], "image_path": str(path)})
    return items, escalations["router_id"]


def pass_items(items, workload, repeat):
    chosen = items if workload == "baseline" else [i for i in items if i["route"] == "vlm"]
    return list(reversed(chosen)) if repeat % 2 else list(chosen)


def warmup_items(items, count):
    key = lambda item: hashlib.sha256((WARMUP_SEED + "\n" + item["query_id"]).encode()).hexdigest()
    return sorted(items, key=key)[:min(count, len(items))]


def one_request(item, base_url, factory, gate, origin):
    gate.wait()
    started = time.perf_counter()
    try:
        result = factory(base_url).predict(
            Query(item["query_id"], item["photographer"], item["image_path"])).as_dict()
    except Exception as error:  # an exception class only; never server bodies or URLs
        result = {"gps": None, "elapsed_s": time.perf_counter() - started, "attempts": 0,
                  "prompt_tokens": None, "completion_tokens": None,
                  "error": type(error).__name__, "finish_reason": None}
    ended = time.perf_counter()
    saved = {key: result.get(key) for key in ("gps", "elapsed_s", "attempts", "prompt_tokens",
                                             "completion_tokens", "error", "finish_reason")}
    saved["gps"] = None if saved["gps"] is None else list(saved["gps"])
    valid = saved["gps"] is not None and saved["error"] is None and saved["finish_reason"] == "stop"
    return {"manifest_row": item["manifest_row"], "query_id": item["query_id"], "route": item["route"],
            "start_s": started - origin, "end_s": ended - origin, "worker_wall_s": ended - started,
            "valid_response": valid, "result": saved}


def run_pass(name, workload, repeat, items, concurrency, base_url, factory, health, origin, streams):
    """Groups of `concurrency` requests; each group completes before the next starts."""
    rows, group_walls = [], []
    pass_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        for number, first in enumerate(range(0, len(items), concurrency)):
            if (first % HEALTH_EVERY_REQUESTS) < concurrency:
                require(health(base_url), "VLM server failed a health check")
            block = items[first:first + concurrency]
            gate, started = Event(), time.perf_counter()
            futures = [pool.submit(one_request, item, base_url, factory, gate, origin) for item in block]
            gate.set()
            group_rows = [future.result() for future in futures]
            wall = time.perf_counter() - started
            group_walls.append(wall)
            for row in group_rows:
                streams["requests"].write(json.dumps({"pass": name, "workload": workload, "repeat": repeat,
                                                      "group": number, **row}, allow_nan=False) + "\n")
            streams["groups"].write(json.dumps({"pass": name, "group": number, "requests": len(block),
                                                "group_wall_s": wall}, allow_nan=False) + "\n")
            rows.extend(group_rows)
    pass_wall = time.perf_counter() - pass_start
    tokens = lambda key: sum(r["result"][key] or 0 for r in rows)
    summary = {"pass": name, "workload": workload, "repeat": repeat,
               "order": "reverse" if repeat % 2 else "forward", "concurrency": concurrency,
               "requests": len(rows), "valid": sum(r["valid_response"] for r in rows),
               "invalid": sum(not r["valid_response"] for r in rows),
               "requests_with_retries": sum((r["result"]["attempts"] or 0) > 1 for r in rows),
               "group_wall_sum_s": sum(group_walls), "pass_wall_s": pass_wall,
               "prompt_tokens": tokens("prompt_tokens"), "completion_tokens": tokens("completion_tokens"),
               "start_s": pass_start - origin, "end_s": pass_start + pass_wall - origin}
    streams["passes"].write(json.dumps(summary, allow_nan=False) + "\n")
    for stream in streams.values():
        stream.flush()
    return summary


def run(items, router_id, mode, base_url, out, factory=client_factory, health=healthcheck, modes=MODES):
    out = Path(out)
    out.mkdir()
    settings = modes[mode]
    concurrency = settings["concurrency"]
    write_json(out / "plan.json", {"mode": mode, **{k: v for k, v in settings.items() if k != "plan"},
                                   "plan": [list(p) for p in settings["plan"]], "router_id": router_id,
                                   "photos": len(items), "escalated": sum(i["route"] == "vlm" for i in items),
                                   "model": MODEL, "warmup_seed": WARMUP_SEED,
                                   "request_settings": client_factory("http://localhost:1/v1").request_settings(),
                                   "grouping": "Each client group completes before the next is submitted"})
    origin, passes, error = time.perf_counter(), [], None
    names = ("requests", "groups", "passes")
    streams = {name: (out / (name + ".jsonl")).open("x") for name in names}
    try:
        warm = warmup_items(items, settings["warmup_requests"])
        run_pass("warmup", "warmup", 0, warm, concurrency, base_url, factory, health, origin, streams)
        for workload, repeat in settings["plan"]:
            name = "%s-%d" % (workload, repeat)
            result = run_pass(name, workload, repeat, pass_items(items, workload, repeat),
                              concurrency, base_url, factory, health, origin, streams)
            passes.append(result)
            print("CASCADE VLM PASS", json.dumps(result, allow_nan=False), flush=True)
    except Exception as exc:
        error = type(exc).__name__
        print("CASCADE VLM STOPPED:", error, flush=True)
    finally:
        for stream in streams.values():
            stream.close()
    complete = error is None and len(passes) == len(settings["plan"])
    summary = {"status": "passed" if complete else "incomplete", "error": error, "mode": mode,
               "passes": passes, "all_valid": complete and all(p["invalid"] == 0 for p in passes),
               "client_wall_s": time.perf_counter() - origin,
               "scope": "Live VLM answers; HTTP concurrency is not GPU batch size (max-num-seqs 12)."}
    write_json(out / "summary.json", summary)
    require(complete, "VLM passes incomplete: " + str(error))
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", required=True)
    parser.add_argument("--dataset", choices=("im2gps3k", "yfcc4k"), required=True)
    parser.add_argument("--mode", choices=tuple(MODES), required=True)
    parser.add_argument("--retrieval-dir", required=True)
    parser.add_argument("--vlm-url", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    items, router_id = load_routes(args.retrieval_dir, args.images, args.dataset)
    summary = run(items, router_id, args.mode, args.vlm_url, args.out)
    print("CASCADE VLM COMPLETE:", args.dataset, args.mode,
          "all responses valid" if summary["all_valid"] else "SOME RESPONSES INVALID", flush=True)


if __name__ == "__main__":
    main()
