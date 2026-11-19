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
