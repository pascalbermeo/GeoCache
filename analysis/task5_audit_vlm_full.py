"""Audit the saved full VLM study and export selected scientific aggregates.

No archived source is executed and no HTTP, model, GPU or index is accessed.
Usage: python -m analysis.task5_audit_vlm_full PRIVATE_ROOT --output NEW_JSON
"""
import argparse
import bisect
from collections import defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re

JOB = "7163423"
PREFIX = "results/task5/vlm-full-" + JOB
COMMIT = "e491aaf5a466e613f0843c33d5b276bd1029dbb8"
MODEL = "Qwen/Qwen3-VL-8B-Instruct"
CAPS = (1, 2, 4, 8, 16, 32, 64)
COUNTS = {"im2gps3k": (2997, 2423, 212), "yfcc4k": (4536, 4145, 231)}
SOURCES = {
    "submitted.sbatch": "8819520c8afc731644139a2b4eae96d9b1d559559bde6dfc5475b63436849f35",
    "vlm_client.py": "4350ec091c897df33490df03ab1d4725bc709cd829f5eb760c689cdd0a6d7ee5",
    "monitor.py": "e9f876d2b2673024e890b8ff13a7ccefa6df883d398a871ccb7ccadf4446da21",
    "expected-checksums.sha256": "a98eeebbccc8dae30db364bab6c9f97672cca84b6b7e439627101e8d9013a44b",
    "code/geocache/__init__.py": "4bb2a2ca6b431c70b5062a41a816125b4c090727358a28f8038c3ee42ceead97",
    "code/geocache/contracts.py": "db36f9e3be00e0943565dda5aef33bb386ddfdda0eae07728d835afa45115660",
    "code/geocache/vlm/__init__.py": "e9f673c6d879cdb8124158ab59582340e588455fe4bb516cd39d2773faeeee3e",
    "code/geocache/vlm/client.py": "eb926d51cf9db44413ca32b3c2d77f58adb269655b3e35c6290c135b25ac0096"}
NAMES = tuple(SOURCES) + ("PRIVATE-LOGS.txt", "client-runtime.json", "client-preflight.json",
    "selection.json", "server-runtime.json", "server-settings.json", "requests.jsonl", "groups.jsonl",
    "conditions.jsonl", "summary.json", "events.jsonl", "memory-samples.jsonl",
    "memory-monitor-finished.json", "memory-summary.json", "startup.json", "server-health.json",
    "monitor.stop", "completed.txt", "server.log")
SELECTION_SHA = "bd24feba7ae1487f5bd4416c119a2db19a98d51a984dc8552bfbfdd7e7b44321"
PREFLIGHT_SHA = "3c446028556e230259c02db75d830c3ae4f941fe7b10035c8d7627e529ef6a40"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(value, label, minimum=0):
    require(type(value) in (int, float) and math.isfinite(value) and value >= minimum,
            "Invalid numeric field: " + label)
    return value


def close(actual, expected, label, atol=1e-8):
    finite(actual, label)
    finite(expected, label)
    require(math.isclose(actual, expected, rel_tol=1e-9, abs_tol=atol), "Arithmetic differs: " + label)


def match(actual, expected, label):
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and set(actual) >= set(expected), "Fields differ: " + label)
        for key, value in expected.items():
            match(actual[key], value, label + "/" + key)
    elif isinstance(expected, list):
        require(isinstance(actual, list) and len(actual) == len(expected), "Length differs: " + label)
        for left, right in zip(actual, expected):
            match(left, right, label)
    elif type(expected) is float:
        close(actual, expected, label)
    else:
        require(actual == expected and (type(expected) is not bool or type(actual) is bool),
                "Value differs: " + label)


def safe_file(root, relative):
    p = Path(relative)
    require(not p.is_absolute() and p.parts and ".." not in p.parts, "Unsafe evidence path")
    q = root
    for part in p.parts:
        q = q / part
        require(not q.is_symlink(), "Evidence symlink")
    require(q.is_file() and q.stat().st_size <= 128 * 1024 ** 2, "Missing or oversized evidence file")
    return q


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected_members():
    return {PREFIX + "/" + n for n in NAMES} | {
        "task5-vlm-full-" + JOB + ".out", "collection/task5_collect_vlm_full.sh",
        "collection/sacct.txt", "collection/quota.txt", "collection/PRIVATE-EVIDENCE.txt"}


def verify_transport(root):
    manifest = json.loads(safe_file(root, "collection/manifest.json").read_text())
    require(manifest.get("job") == JOB and set(manifest["files"]) == expected_members(),
            "Unexpected manifest membership")
    for name, receipt in manifest["files"].items():
        p = safe_file(root, name)
        require(p.stat().st_size == receipt["bytes"] and sha(p) == receipt["sha256"],
                "Payload checksum differs: " + name)
    for name, value in SOURCES.items():
        require(sha(safe_file(root, PREFIX + "/" + name)) == value, "Executed source differs: " + name)
    for name, value in (("selection.json", SELECTION_SHA), ("client-preflight.json", PREFLIGHT_SHA)):
        require(sha(safe_file(root, PREFIX + "/" + name)) == value, "Pinned selection/preflight differs")
    return manifest


def percentile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    location = (len(ordered) - 1) * q
    a, b = math.floor(location), math.ceil(location)
    return ordered[a] + (ordered[b] - ordered[a]) * (location - a)


def aggregate(requests, groups):
    n, wall = len(requests), sum(g["group_wall_s"] for g in groups)
    require(n > 0 and wall > 0, "Empty VLM aggregate")
    full = [g["group_wall_s"] for g in groups if g["full_group"]]
    valid = sum(r["valid_response"] for r in requests)
    return {"measured_requests": n, "timed_groups": len(groups), "full_groups": len(full),
        "partial_groups": len(groups) - len(full), "sum_group_wall_s": wall,
        "request_client_wall_p50_s": percentile([r["client_wall_s"] for r in requests], .5),
        "request_client_wall_p95_s": percentile([r["client_wall_s"] for r in requests], .95),
        "group_wall_p50_s": percentile([g["group_wall_s"] for g in groups], .5),
        "group_wall_p95_s": percentile([g["group_wall_s"] for g in groups], .95),
        "full_group_wall_p50_s": percentile(full, .5), "full_group_wall_p95_s": percentile(full, .95),
        "amortized_group_wall_s_per_request": wall / n, "requests_per_s_all_outcomes": n / wall,
        "valid_requests_per_s": valid / wall, "sum_payload_prepare_s": sum(r["payload_prepare_s"] for r in requests),
        "valid_responses": valid, "invalid_responses": n - valid,
        "requests_with_retries": sum(r["result"]["attempts"] > 1 for r in requests),
        "total_attempts": sum(r["result"]["attempts"] for r in requests), "all_token_counts_known": True,
        "total_prompt_tokens": sum(r["result"]["prompt_tokens"] for r in requests),
        "total_completion_tokens": sum(r["result"]["completion_tokens"] for r in requests)}


def plan():
    base = [(dataset, workload, cap) for cap in CAPS for dataset in COUNTS for workload in ("baseline", "escalated")]
    result = []
    for repeat in range(4):
        offset = repeat * 7 % len(base)
        order = base[offset:] + base[:offset]
        if repeat % 2:
            order.reverse()
        for dataset, workload, cap in order:
            n = 256 if workload == "baseline" else COUNTS[dataset][2]
            result.append({"condition_id": len(result), "repeat": repeat, "dataset": dataset,
                "workload": workload, "client_group_size": cap, "measured_requests_planned": n,
                "measured_groups_planned": math.ceil(n / cap), "warmup_requests_planned": 2 * cap,
                "warmup_groups_planned": 2})
    return result


def peak(rows):
    gpu = [r["gpu"]["memory_used_mib"] for r in rows if "gpu" in r]
    server = [r["server_tree_rss_sum_bytes"] for r in rows if r["server_process_count"]]
    return {"samples": len(rows), "gpu_samples": len(gpu), "server_samples": len(server),
        "errors": len(rows) - len(gpu), "max_sampled_gpu_device_memory_used_mib": max(gpu) if gpu else None,
        "max_sampled_server_tree_rss_sum_bytes": max(server) if server else None}


def memory_audit(samples, groups, events, recorded):
    require(len(samples) == 12478, "Telemetry count differs")
    intervals = sorted(groups, key=lambda g: g["group_start_s"])
    starts = [g["group_start_s"] for g in intervals]
    buckets, cell_groups, sampled_groups = defaultdict(list), defaultdict(list), set()
    unaligned = 0
    for g in intervals:
        cell_groups[(g["condition_id"], g["phase"])].append(g)
    for sample in samples:
        a, b = sample["sample_start_s"], sample["sample_end_s"]
        require(0 <= a <= b, "Invalid telemetry interval")
        close(sample["sample_wall_s"], b - a, "sample duration")
        require(type(sample["server_process_count"]) is int and sample["server_process_count"] > 0,
                "Missing server telemetry")
        finite(sample["server_tree_rss_sum_bytes"], "server RSS")
        require("gpu" in sample and "gpu_error_class" not in sample, "Failed GPU telemetry")
        gpu = sample["gpu"]
        require(0 <= gpu["memory_used_mib"] <= gpu["memory_total_mib"] and gpu["memory_total_mib"] > 0,
                "Invalid GPU memory")
        for key in ("utilization_gpu_percent", "utilization_memory_percent"):
            require(gpu[key] is None or 0 <= gpu[key] <= 100, "Invalid utilization")
        i = bisect.bisect_right(starts, a) - 1
        if i >= 0 and b <= intervals[i]["group_end_s"]:
            g = intervals[i]
            buckets[(g["condition_id"], g["phase"])].append(sample)
            sampled_groups.add(g["group_id"])
        else:
            unaligned += 1
    cells = []
    for key, members in cell_groups.items():
        g = members[0]
        cells.append({k: g[k] for k in ("condition_id", "phase", "dataset", "workload", "repeat", "client_group_size")})
        cells[-1].update(peak(buckets[key]), groups=len(members),
            groups_with_contained_samples=sum(g["group_id"] in sampled_groups for g in members))
    result = {"status": "passed", "all_samples": peak(samples),
        "server_startup": peak([s for s in samples if events["server_launch"] <= s["sample_start_s"]
                                and s["sample_end_s"] <= events["server_ready"]]),
        "client_window": peak([s for s in samples if events["client_start"] <= s["sample_start_s"]
                               and s["sample_end_s"] <= events["client_end"]]),
        "group_phase_sample_counts": {p: sum(c["samples"] for c in cells if c["phase"] == p)
                                      for p in ("warmup", "measured")},
        "samples_unaligned_to_groups": unaligned, "cells": cells, "requested_interval_s": 1.0}
    match(recorded, result, "memory summary")
    return result


def cpu_seconds(text):
    days, clock = text.split("-", 1) if "-" in text else ("0", text)
    h, m, s = map(float, clock.split(":"))
    require(0 <= m < 60 and 0 <= s < 60 and min(float(days), h) >= 0, "Invalid CPU time")
    return float(days) * 86400 + h * 3600 + m * 60 + s


def accounting(root):
    text = safe_file(root, "collection/sacct.txt").read_text().split("\nSTDERR:", 1)[0]
    rows = list(csv.DictReader(io.StringIO(text), delimiter="|"))
    require({r["JobIDRaw"] for r in rows} == {JOB, JOB + ".batch", JOB + ".extern"}, "Accounting rows differ")
    require(len(rows) == 3 and all(r["State"] == "COMPLETED" and r["ExitCode"] == "0:0" for r in rows),
            "VLM accounting is not complete")
    main = next(r for r in rows if r["JobIDRaw"] == JOB)
    batch = next(r for r in rows if r["JobIDRaw"] == JOB + ".batch")
    elapsed, cores = int(main["ElapsedRaw"]), int(main["AllocCPUS"])
    resources = dict(item.split("=", 1) for item in main["AllocTRES"].split(","))
    require(elapsed == 12666 and cores == 8 and resources.get("gres/gpu") == "1", "Allocation differs")
    require(re.fullmatch(r"[0-9]+K", batch["MaxRSS"]) is not None, "Unexpected MaxRSS unit")
    close(float(main["CPUTimeRAW"]), elapsed * cores, "CPU allocation")
    return {"state": "COMPLETED", "exit_code": "0:0", "elapsed_s": elapsed,
        "allocated_cpus": cores, "allocated_gpus": 1, "allocated_host_memory_gib": 48,
        "allocated_cpu_core_seconds": elapsed * cores, "allocated_gpu_seconds": elapsed,
        "measured_cpu_execution_s": cpu_seconds(main["TotalCPU"]),
        "batch_max_rss_bytes": int(batch["MaxRSS"][:-1]) * 1024}


def audit(root):
    root = Path(root).resolve(strict=True)
    manifest = verify_transport(root)
    job = root / PREFIX
    def read(name):
        return json.loads((job / name).read_text())
    def lines(name):
        return [json.loads(line) for line in (job / name).read_text().splitlines()]
    selection, pre, summary, runtime, server, settings = [read(n) for n in
        ("selection.json", "client-preflight.json", "summary.json", "client-runtime.json",
         "server-runtime.json", "server-settings.json")]
    require((job / "completed.txt").read_text().strip() == "TASK5 FULL VLM COMPLETE", "Completion marker differs")
    require(b"TASK5 FULL VLM COMPLETE" in (root / ("task5-vlm-full-" + JOB + ".out")).read_bytes().splitlines(),
            "Log completion marker missing")
    require(runtime["source_commit"] == COMMIT and runtime["source_sha256"] == SOURCES, "Runtime source identity differs")
    match(runtime, {"python": "3.9.23", "packages": {"numpy": "1.26.4", "pandas": "2.2.3", "Pillow": "11.3.0"}}, "client runtime")
    match(server, {"python": "3.11.18", "model": MODEL, "model_revision": "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b",
        "gpu_model": "NVIDIA A40", "model_files_verified": True,
        "packages": {"vllm": "0.11.2", "transformers": "4.57.3", "torch": "2.9.0"}}, "server runtime")
    match(settings, {"model": MODEL, "max_num_seqs": 12, "prefix_cache": False,
        "mm_processor_cache_gb": 0, "dtype": "bfloat16", "max_model_len": 4096,
        "max_num_batched_tokens": 8192, "gpu_memory_utilization": .86, "enforce_eager": True,
        "generation_config": "vllm", "limit_mm_per_prompt": {"image":1,"video":0},
        "omp_num_threads":4,"openblas_num_threads":1,"mkl_num_threads":1}, "server settings")
    match(summary, {"status": "passed", "measurement_complete": True, "error": None,
        "finished_conditions": 112, "conditions_planned": 112, "measured_requests": 26740,
        "warmup_requests": 4064, "all_recorded_responses_valid": True,
        "requests_with_retries_including_warmup": 0, "invalid_responses_including_warmup": 0}, "summary completion")
    require(pre["condition_plan"] == plan() and pre["status"] == "passed", "Condition plan differs")
    require(pre["selection_sha256"] == summary["selection_sha256"] == SELECTION_SHA
        and pre["measurement_source_sha256"] == SOURCES["vlm_client.py"], "Selection/source receipt differs")
    require(pre["request_settings"] == summary["request_settings"] == runtime["request_settings"], "Request settings differ")
    match(pre["request_settings"], {"profile": "task2", "model": MODEL, "temperature": 0,
        "max_tokens": 96, "seed": 20261114, "max_attempts": 2,
        "image_preprocessing": {"exif_transpose": True, "mode": "RGB", "resize_long_side": 1024,
                                "format": "JPEG", "quality": 90, "copy_metadata": False}}, "request settings")
    require(selection["seed"] == 20261118 and selection["selection_uses_truth_or_route"] is False
            and list(selection["datasets"]) == list(COUNTS), "Selection settings differ")
    datasets = {}
    for name, (population, full_escalated, escalated) in COUNTS.items():
        data, images = selection["datasets"][name], selection["datasets"][name]["images"]
        require(len(images) == 256 and len({i["filename"] for i in images}) == 256
            and len({i["manifest_row"] for i in images}) == 256, "Selection duplicates/count differs")
        require(all(type(i["manifest_row"]) is int and 0 <= i["manifest_row"] < population
            and i["frozen_route"] in {"vlm", "retrieval"} and i["bytes"] > 0
            and re.fullmatch(r"[0-9a-f]{64}", i["sha256"]) for i in images), "Invalid selection entry")
        require(sum(i["frozen_route"] == "vlm" for i in images) == escalated, "Nested route count differs")
        key = lambda i: (hashlib.sha256(("20261118\n" + name + "\n" + i["filename"]).encode()).hexdigest(), i["filename"])
        require(images == sorted(images, key=key), "Selected image order differs")
        datasets[name] = {"population_count": population, "population_escalated_count": full_escalated,
            "sample_count": 256, "sample_escalated_count": escalated, "sample_retrieval_coverage": (256-escalated)/256}
        match(data, datasets[name], "dataset selection")
    requests, groups, conditions = [lines(n) for n in ("requests.jsonl", "groups.jsonl", "conditions.jsonl")]
    require(len(requests) == 30804 and len(groups) == 7824 and len(conditions) == 112, "Record counts differ")
    require([g["group_id"] for g in groups] == list(range(7824)), "Group IDs differ")
    by_group, by_condition, groups_condition = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in requests:
        result = row["result"]
        require(row["valid_response"] is True and row["clean_timing"] is True and result["attempts"] == 1
            and result["error"] is None and result["finish_reason"] == "stop" and result["model"] == MODEL,
            "Invalid response/retry/model")
        gps = result["gps"]
        require(len(gps) == 2 and all(type(x) in (int,float) and math.isfinite(x) for x in gps)
            and abs(gps[0]) <= 90 and abs(gps[1]) <= 180, "Invalid coordinates")
        require(type(result["prompt_tokens"]) is int and result["prompt_tokens"] > 0
            and type(result["completion_tokens"]) is int and 0 < result["completion_tokens"] <= 96, "Invalid token counts")
        for field in ("worker_start_s", "worker_end_s", "client_dispatch_wait_s", "worker_wall_s",
                      "client_wall_s", "payload_prepare_s", "client_remainder_s"):
            finite(row[field], field)
        close(row["worker_wall_s"], row["worker_end_s"] - row["worker_start_s"], "worker interval", 1e-4)
        close(row["client_wall_s"], result["elapsed_s"], "client duration")
        close(row["client_remainder_s"], max(0, row["client_wall_s"] - row["payload_prepare_s"]), "client remainder")
        require(row["payload_prepare_s"] <= row["client_wall_s"] + 1e-5
            and row["client_wall_s"] <= row["worker_wall_s"] + 1e-4, "Nested request timers differ")
        by_group[row["group_id"]].append(row)
        if row["phase"] == "measured":
            by_condition[row["condition_id"]].append(row)
    events_rows = lines("events.jsonl")
    expected_events = ["preflight_start","preflight_end","validation_start","validation_end",
                       "server_launch","server_ready","client_start","client_end","health_passed"]
    require([e["event"] for e in events_rows] == expected_events, "Lifecycle events differ")
    events = {e["event"]: finite(e["relative_s"], "event time") for e in events_rows}
    require(list(events.values()) == sorted(events.values()), "Lifecycle events out of order")
    cursor, exported_conditions = 0, []
    for expected, saved in zip(plan(), conditions):
        match(saved, expected, "condition identity")
        images = selection["datasets"][expected["dataset"]]["images"]
        shift = expected["repeat"] * 64
        ordered = images[shift:] + images[:shift]
        if expected["repeat"] % 2:
            ordered.reverse()
        if expected["workload"] == "escalated":
            ordered = [i for i in ordered if i["frozen_route"] == "vlm"]
        cap, n = expected["client_group_size"], len(ordered)
        warm_start = expected["condition_id"] * 17 % n
        tasks = [("warmup", (warm_start + w * cap) % n,
                  [ordered[((warm_start + w * cap) % n + j) % n] for j in range(cap)]) for w in range(2)]
        tasks += [("measured", first, ordered[first:first+cap]) for first in range(0,n,cap)]
        selected_groups = []
        for phase, offset, items in tasks:
            g = groups[cursor]
            members = by_group[cursor]
            common = {k: expected[k] for k in ("condition_id","dataset","workload","repeat","client_group_size")}
            common.update(phase=phase, query_offset=offset, group_id=cursor)
            match(g, common, "group identity")
            require(len(members) == len(items) == g["request_count"], "Group membership count differs")
            for row,item in zip(members,items):
                match(row, common, "request group identity")
                match(row, {k:item[k] for k in ("manifest_row","filename","frozen_route")}, "request image identity")
                require(g["group_start_s"] <= row["worker_start_s"] <= row["worker_end_s"] <= g["group_end_s"],
                        "Worker outside group")
            require(events["client_start"] <= saved["condition_start_s"] <= g["group_start_s"]
                <= g["group_end_s"] <= saved["condition_end_s"] <= events["client_end"], "Group interval differs")
            if cursor:
                require(groups[cursor-1]["group_end_s"] <= g["group_start_s"], "Groups overlap")
            wall = finite(g["group_wall_s"], "group wall")
            close(wall, g["group_end_s"] - g["group_start_s"], "group interval", 1e-4)
            match(g, {"full_group":len(items)==cap,"invalid_responses":0,"requests_with_retries":0}, "group outcomes")
            close(g["amortized_group_wall_s_per_request"], wall/len(items), "group amortization")
            close(g["requests_per_s_all_outcomes"], len(items)/wall, "group throughput")
            if phase == "measured":
                selected_groups.append(g)
            cursor += 1
        actual = aggregate(by_condition[expected["condition_id"]], selected_groups)
        match(saved, actual, "condition aggregate")
        exported_conditions.append({**expected, **actual})
        groups_condition[expected["condition_id"]] = selected_groups
    require(cursor == len(groups) and set(by_group) == set(range(cursor)), "Unused/missing groups")
    measured = [r for r in requests if r["phase"] == "measured"]
    warmup = [r for r in requests if r["phase"] == "warmup"]
    require(len(measured) == 26740 and len(warmup) == 4064, "Phase request counts differ")
    pooled = []
    for dataset in COUNTS:
        for workload in ("baseline","escalated"):
            for cap in CAPS:
                identity = {"dataset":dataset,"workload":workload,"client_group_size":cap}
                selected = lambda r: all(r[k] == v for k,v in identity.items()) and r["phase"] == "measured"
                pooled.append({**identity, **aggregate([r for r in requests if selected(r)], [g for g in groups if selected(g)])})
    match(summary["conditions"], pooled, "pooled summaries")
    pairs=[]
    for dataset in COUNTS:
        for cap in CAPS:
            lanes={r["workload"]:r for r in pooled if r["dataset"]==dataset and r["client_group_size"]==cap}
            base,esc=lanes["baseline"]["sum_group_wall_s"],lanes["escalated"]["sum_group_wall_s"]
            pairs.append({"dataset":dataset,"client_group_size":cap,"matched_workloads_complete":True,
                "original_query_executions_planned":1024,"sample_retrieval_coverage":datasets[dataset]["sample_retrieval_coverage"],
                "baseline_group_wall_s":base,"escalated_group_wall_s":esc,
                "baseline_group_wall_s_per_original_query":base/1024,
                "escalated_group_wall_s_per_original_query":esc/1024,"equal_vlm_cost_assumed":False})
    match(summary["paired_workloads"], pairs, "paired summaries")
    startup = {key: events[b]-events[a] for key,a,b in (
        ("client_preflight_wall_s","preflight_start","preflight_end"),
        ("model_environment_validation_wall_s","validation_start","validation_end"),
        ("server_ready_wall_s","server_launch","server_ready"),
        ("client_window_wall_s","client_start","client_end"))}
    match(read("startup.json"), startup, "startup windows")
    startup.update(ready_poll_interval_s=2, preflight_start_to_client_start_s=events["client_start"]-events["preflight_start"],
                   shared_origin_to_client_start_s=events["client_start"],
                   startup_scope="Recorded lifecycle windows; shared origin excludes earlier wrapper/Slurm setup")
    require(events["client_start"] <= summary["run_start_s"] <= summary["run_end_s"] <= events["client_end"], "Client run window differs")
    close(summary["run_wall_s_including_health_checks_validation_and_record_writes"],
          summary["run_end_s"]-summary["run_start_s"], "Client main duration", 1e-3)
    health = read("server-health.json")
    match(health, {"healthy_at_end":True}, "Server health")
    require(events["health_passed"] <= finite(health["relative_s"], "health receipt time"),
            "Server health receipt precedes health event")
    finished=read("memory-monitor-finished.json")
    match(finished,{"status":"stopped_cleanly","requested_interval_s":1.0},"Monitor stop")
    require(finished["relative_s"] >= events["health_passed"], "Monitor stopped before final health check")
    require(health["relative_s"] >= finished["relative_s"], "Completion receipt precedes monitor shutdown")
    memory = memory_audit(lines("memory-samples.jsonl"),groups,events,read("memory-summary.json"))
    return {"status":"passed", "job_id":JOB,"source_commit":COMMIT,"verified_payload_hashes":len(manifest["files"]),
        "source_files_sha256":SOURCES,"selection_sha256":SELECTION_SHA,"datasets":datasets,
        "counts":{"measured_requests":len(measured),"warmup_requests":len(warmup),"conditions":112,
                  "measured_groups":sum(g["phase"]=="measured" for g in groups),"warmup_groups":224,
                  "valid_responses_including_warmup":len(requests),"failures":0,"retries":0},
        "conditions":exported_conditions,"pooled":pooled,"paired_workloads":pairs,
        "measured_totals":aggregate(measured,[g for g in groups if g["phase"]=="measured"]),
        "warmup_totals":aggregate(warmup,[g for g in groups if g["phase"]=="warmup"]),
        "startup":startup,"memory":memory,"allocation":accounting(root),
        "runtime":{"client_python":runtime["python"],
                   "client_packages":{k:runtime["packages"][k] for k in ("numpy","pandas","Pillow")},
                   "server_python":server["python"],
                   "server_packages":{k:server["packages"][k] for k in ("vllm","transformers","torch","huggingface-hub")},
                   "torch_cuda":server["torch_cuda"],
                   "gpu_model":server["gpu_model"],"gpu_total_memory_bytes":server["gpu_total_memory_bytes"],
                   "model":server["model"],"model_revision":server["model_revision"]},
        "settings":{**{k:settings[k] for k in ("dtype","max_model_len","max_num_seqs","max_num_batched_tokens",
            "gpu_memory_utilization","generation_config","enforce_eager","prefix_cache",
            "mm_processor_cache_gb","omp_num_threads","openblas_num_threads","mkl_num_threads")},
            "limit_mm_per_prompt":{k:settings["limit_mm_per_prompt"][k] for k in ("image","video")}},
        "request_settings":{**{k:pre["request_settings"][k] for k in ("profile","model","temperature","max_tokens",
            "seed","timeout_s","max_attempts","required_finish_reason")},
            "image_preprocessing":{k:pre["request_settings"]["image_preprocessing"][k] for k in
                ("exif_transpose","mode","resize_long_side","resample","format","quality","copy_metadata")}},
        "limits":["No archived code, inference, GPU or index was executed by this audit",
            "Excluded image/model/full-population manifests are represented by pinned execution receipts, not locally rehashed payloads",
            "Selection and response identifiers remain private; matched E/exact sample alignment is checked in the final report",
            "Repeated fixed samples are not independent new images or a new accuracy evaluation",
            "Baseline and escalated subsets are separately measured; no equal-VLM-cost assumption",
            "HTTP concurrency caps are not GPU batch sizes; max-num-seqs remains12",
            "Request latency, group amortization and throughput are separate; payload sums overlap under concurrency",
            "Device memory is sampled and may miss peaks; server-tree RSS sums can count shared pages repeatedly",
            "Allocated GPU time is not active GPU time; CPU-core and GPU allocation remain separate",
            "Client preparation, HTTP, queueing, generation and parsing are included; remainder is not pure GPU time",
            "Startup windows overlap with allocation elapsed; no separate server shutdown time is measured",
            "Timing-study caches differ from original Task4 settings; no new frozen accuracy or ANN routing claim"]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_root",type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError("Output exists; preserve the previous audit")
    result=audit(args.private_root)
    with args.output.open("x") as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write("\n")
    print("TASK5 FULL VLM AUDIT PASSED")


if __name__ == "__main__":
    main()
