"""Audit private full ANN serving evidence against preserved exact references.

Only scientific aggregates are exported. No archived Python, FAISS index,
model, corpus metadata or inference is executed or loaded.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime
import io
import json
import math
from pathlib import Path
import re
import zipfile

import numpy as np

from analysis import task5_audit_exact_full as exact

JOBS = {"hnsw": "7171465", "ivfpq": "7171481"}
VALUES = {"hnsw": (32, 64, 128, 256, 512), "ivfpq": (1, 4, 16, 64, 256)}
INDEXES = {
    "hnsw": {"build_job": "7164448", "bytes": 39111161782,
             "sha256": "074473b49de83ffcbe17e8d2bf8567e4929a5735fc3d0d8a0b92da54fd1777aa"},
    "ivfpq": {"build_job": "7164449", "bytes": 468841356,
              "sha256": "c4becd449381b201f1904a8a09204225d24f5355ace5e506948b464882b22b26"}}
SOURCES = {
    "submitted.sbatch": "d04195add4c0c7c283b3aa777aedc67522207d2c7a0cf29437805c6dc0878e9c",
    "task5_ann_serve_full.py": "09eca5d97cd89a0e31cffd86b0a29eef601f4796b56ea8abcdc48766a97a2953",
    "task5_exact_full.py": exact.SOURCE_HASHES["task5_exact_full.py"],
    "g3_search_snapshot.py": exact.SOURCE_HASHES["g3_search_snapshot.py"],
    **{"code/" + name: sha for name, sha in exact.CODE.items()}}
TOP = ("inputs.json", "runtime.json", "run-start.json", "index-load.json", "metadata-load.json",
       "saved-index.json", "exact-reference-identities.json", "study-manifest.json", "conditions.jsonl",
       "summary.json", "completion.json", "completed.txt")
DIAGNOSTICS = ("missing_deep_slots", "incomplete_filtered_queries", "norm_incompatible_queries")
COLLECTOR_SHA = "2bfcbb3ed2420c1c7059f50e52bae324ab468ae7608e2375708ea8e5907a142a"
require, close, digest, safe_file, js, rows = exact.require, exact.close, exact.digest, exact.safe_file, exact.js, exact.rows


def prefix(kind):
    return "results/task5/ann-serve-full-" + kind + "-" + JOBS[kind] + "/"


def expected_members():
    names = {"collection/" + n for n in ("task5_collect_ann_serve.sh", "sacct.txt", "quota.txt", "PRIVATE-EVIDENCE.txt")}
    for kind, job in JOBS.items():
        p = prefix(kind)
        names.update(p + n for n in (*SOURCES, *TOP))
        names.update(("task5-ann-serve-full-" + job + ".out", "results/task5/ann-serve-submit-" + kind + ".json"))
        for value in VALUES[kind]:
            for dataset in exact.COUNTS:
                d = p + "search-%d/" % value + dataset + "/"
                names.update(d + n for n in ("full-results.npz", "full-records.jsonl", "full-batches.jsonl",
                    "full-summary.json", "batches.jsonl", "warmups.jsonl"))
                names.update(d + "sample-results-b%d.npz" % size for size in exact.SIZES)
    return names


def transport(root):
    manifest = js(safe_file(root, "collection/manifest.json"))
    require(manifest["jobs"] == JOBS and set(manifest["files"]) == expected_members(), "Collection membership differs")
    require(manifest["diagnostics"]["sacct"]["status"] == "ok", "Accounting collection unavailable")
    for name, receipt in manifest["files"].items():
        path = safe_file(root, name)
        require(path.stat().st_size == receipt["bytes"] and digest(path) == receipt["sha256"], "Payload checksum differs")
    require(digest(root / "collection/task5_collect_ann_serve.sh") == COLLECTOR_SHA, "Collector source differs")
    return manifest


def array_pack(path, count, depth, positions=None):
    with zipfile.ZipFile(path) as z:
        require(sum(x.file_size for x in z.infolist()) <= 128 * 1024**2, "Oversized decompressed arrays")
    with np.load(path, allow_pickle=False) as z:
        required = {"deep_rows", "deep_scores", "rows", "scores"} | ({"manifest_rows"} if positions is not None else set())
        require(set(z.files) == required, "ANN array fields differ")
        a = {name: z[name] for name in z.files}
    for tag, width in (("deep_", depth), ("", 20)):
        ids, scores = a[tag + "rows"], a[tag + "scores"]
        require(ids.shape == scores.shape == (count, width) and ids.dtype == np.int64
                and scores.dtype == np.float32, "ANN array shape/dtype differs")
        valid = ids >= 0
        require(np.all((ids >= -1) & (ids < 4122119)) and np.isfinite(scores[valid]).all(), "ANN neighbor values invalid")
        for row, score, mask in zip(ids, scores, valid):
            present = row[mask]
            require(len(set(present.tolist())) == len(present), "Duplicate ANN neighbors")
            require(np.all(score[mask][1:] <= score[mask][:-1] + 1e-6), "ANN score order differs")
            require(np.all(mask[:int(mask.sum())]), "ANN missing slots are not trailing")
    for raw_ids, raw_scores, kept_ids, kept_scores in zip(a["deep_rows"], a["deep_scores"], a["rows"], a["scores"]):
        lookup = {int(v): (i, float(s)) for i, (v, s) in enumerate(zip(raw_ids, raw_scores)) if v >= 0}
        selected = [(int(v), float(s)) for v, s in zip(kept_ids, kept_scores) if v >= 0]
        require(all(v in lookup and s == lookup[v][1] for v, s in selected), "Filtered ANN row/score not in raw result")
        offsets = [lookup[v][0] for v, _ in selected]
        require(offsets == sorted(offsets), "Filtered ANN order differs from raw result")
    if positions is not None:
        require(a["manifest_rows"].dtype == np.int64 and np.array_equal(a["manifest_rows"], positions), "ANN sample order differs")
    return a


def row_recall(actual, reference):
    require(actual.shape == reference.shape and actual.ndim == 2 and np.all(reference >= 0), "Recall shapes/reference invalid")
    hit = np.asarray([len(set(a[a >= 0].tolist()) & set(b.tolist())) for a, b in zip(actual, reference)], dtype=np.int64)
    return {"hits": hit, "top1": actual[:, 0] == reference[:, 0], "width": reference.shape[1]}


def recall_slice(metrics, first=0, stop=None):
    hit = metrics["hits"][first:stop]
    n, denominator = len(hit), len(hit) * metrics["width"]
    require(denominator > 0, "Empty recall workload")
    return {"hits": int(hit.sum()), "denominator": denominator, "recall": float(hit.sum() / denominator),
            "top1_matches": int(metrics["top1"][first:stop].sum()), "queries": n}


def recall_check(record, expected=None, count=None, depth=None):
    for name, width in (("raw_deep", depth), ("filtered_top20", 20)):
        value = record[name]
        require(all(type(value[k]) is int for k in ("hits", "denominator", "top1_matches", "queries")), "Recall integer counters invalid")
        require(value["queries"] == count and value["denominator"] == count * width
                and 0 <= value["hits"] <= value["denominator"] and 0 <= value["top1_matches"] <= count, "Recall bounds/denominator differs")
        close(value["recall"], value["hits"] / value["denominator"], "Recall ratio differs")
        if expected is not None:
            require(value == expected[name], "Independent array recall differs")


def batch_check(row):
    exact.batch_check(row)
    require(row["depth"] in (20, 220), "Unexpected search depth")
    for key in DIAGNOSTICS:
        maximum = row["count"] * row["depth"] if key == "missing_deep_slots" else row["count"]
        require(type(row[key]) is int and 0 <= row[key] <= maximum, "Invalid ANN diagnostic count")
    require(type(row["sentinel_safe_exclusion_fallback"]) is bool
            and row["sentinel_safe_exclusion_fallback"] == (row["missing_deep_slots"] > 0), "Sentinel-safe path receipt differs")


def aggregate(values):
    result = exact.aggregate(values)
    result["other_instrumented_group_s"] = sum(r["other_instrumented_group_s"] for r in values)
    result["diagnostics"] = {key: sum(r[key] for r in values) for key in DIAGNOSTICS}
    result["diagnostics"]["fallback_batches"] = sum(r["sentinel_safe_exclusion_fallback"] for r in values)
    if "recall" in values[0]:
        result["recall"] = {}
        for name in ("raw_deep", "filtered_top20"):
            value = {key: sum(r["recall"][name][key] for r in values)
                     for key in ("hits", "denominator", "top1_matches", "queries")}
            value["recall"] = value["hits"] / value["denominator"]
            result["recall"][name] = value
    return result


def aggregate_check(record, computed):
    for key, value in computed.items():
        if key == "other_instrumented_group_s":
            continue  # producer stores phase totals and whole wall, not residual sum
        if key == "diagnostics":
            require(all(record[k] == n for k, n in value.items()), "Aggregate ANN diagnostics differ")
        elif isinstance(value, dict):
            if key == "recall":
                require(record[key] == value, "Aggregate recall differs")
            else:
                for k, n in value.items():
                    close(record[key][k], n, "Aggregate phase differs")
        else:
            close(record[key], value, "Aggregate timing differs: " + key)


def memory(value):
    return {**exact.memory(value), "process_cpu_s": value["process_cpu_s"]}


def duration(value):
    day, clock = value.split("-", 1) if "-" in value else ("0", value)
    parts = clock.split(":")
    require(len(parts) in (2, 3), "Invalid scheduler CPU duration")
    if len(parts) == 2:
        parts.insert(0, "0")
    return exact.cpu_seconds(day + "-" + ":".join(parts))


def accounting(root):
    text = (root / "collection/sacct.txt").read_text().split("\nSTDERR:", 1)[0]
    data = list(csv.DictReader(io.StringIO(text), delimiter="|"))
    by_id = {r["JobIDRaw"]: r for r in data}
    expected = {job + suffix for job in JOBS.values() for suffix in ("", ".batch", ".extern")}
    require(len(by_id) == len(data) and set(by_id) == expected, "Scheduler row identities differ")
    require(all(r["State"] == "COMPLETED" and r["ExitCode"] == "0:0" for r in data), "Scheduler failure")
    result = {}
    for kind, job in JOBS.items():
        top, batch = by_id[job], by_id[job + ".batch"]
        seconds, ram = int(top["ElapsedRaw"]), 96 if kind == "hnsw" else 64
        require(seconds == int(batch["ElapsedRaw"]) and int(top["AllocCPUS"]) == 16
                and int(top["CPUTimeRAW"]) == 16 * seconds and top["ReqMem"] == str(ram * 1024**2) + "K",
                "Scheduler allocation differs")
        require(batch["MaxRSS"].endswith("K"), "Unknown MaxRSS unit")
        result[kind] = {"status": "COMPLETED", "exit_code": "0:0", "elapsed_s": seconds,
            "allocated_cpu_cores": 16, "allocated_cpu_core_s": 16 * seconds,
            "reported_total_cpu_s": duration(top["TotalCPU"]), "requested_memory_bytes": ram * 1024**3,
            "batch_maxrss_bytes": int(batch["MaxRSS"][:-1]) * 1024, "allocated_gpu_s": 0}
    require(datetime.fromisoformat(by_id[JOBS["ivfpq"]]["Start"]) >=
            datetime.fromisoformat(by_id[JOBS["hnsw"]]["End"]), "ANN jobs overlapped")
    return result


def full_record_check(records, arrays, names, frozen):
    require(len(records) == len(names), "Full ANN record count differs")
    counts = Counter()
    for i, (r, old) in enumerate(zip(records, frozen)):
        ids, scores = arrays["rows"][i], arrays["scores"][i]
        kept = ids >= 0
        complete = int(kept.sum()) == 20
        invalid = "incomplete_candidates" if not complete else (
            "ann_score_outside_g3_norm" if np.any(np.abs(scores[kept]) > 3 + 1e-4) else None)
        require(r["manifest_row"] == i and r["query_id"] == names[i] and r["threshold"] == old["threshold"], "ANN full record identity/cutoff differs")
        require(r["filtering"]["complete"] == complete and r["filtering"]["surviving"] == int(kept.sum())
                and r["diagnostic_signal_invalid_reason"] == invalid, "ANN filtering/signal diagnostics differ")
        require(r["deep_missing"] == int((arrays["deep_rows"][i] < 0).sum()), "ANN missing count differs")
        require(0 <= r["deep_own_exclusions"] <= r["deep_photographer_exclusions"] <= arrays["deep_rows"].shape[1], "Exclusion counts invalid")
        if invalid is None:
            require(set(r["signals"]) == {"top1_similarity", "distance_margin", "agreement", "gev_cdf"}
                    and r["score"] == r["signals"]["agreement"] and r["signals"]["gev_cdf"] is None, "ANN signal/score receipt differs")
            close(r["signals"]["top1_similarity"], float(scores[0]), "ANN top1 signal differs")
            close(r["signals"]["distance_margin"], exact.distance_margin(scores), "ANN margin differs")
        else:
            require(r["signals"] is None and r["score"] is None, "Incompatible ANN score was not skipped")
        route = "retrieval" if r["score"] is not None and r["threshold"] is not None and r["score"] >= r["threshold"] else "vlm"
        require(r["route"] == route, "ANN diagnostic route arithmetic differs")
        if kept.any():
            require(len(r["retrieval"]) == 2 and -90 <= r["retrieval"][0] <= 90
                    and -180 <= r["retrieval"][1] <= 180, "ANN coordinate bounds differ")
        counts["route_" + route] += 1
        counts["route_changes_vs_fresh_exact"] += route != old["route"]
        counts["retrieval_coordinate_changes_vs_fresh_exact"] += r["retrieval"] != old["retrieval"]
        counts["incomplete_filtered_queries"] += not complete
        counts["norm_incompatible_queries"] += invalid == "ann_score_outside_g3_norm"
        counts["missing_deep_slots"] += r["deep_missing"]
    return dict(sorted(counts.items()))


def audit(root, exact_root):
    root, exact_root = Path(root), Path(exact_root)
    manifest = transport(root)
    exact_report = exact.audit(exact_root)
    require(exact_report["measurement_complete"] and exact_report["frozen_coverage_applicable"] is False, "Exact prerequisite scope differs")
    exact_dir = exact_root / exact.PREFIX
    exact_inputs = js(exact_dir / "inputs.json")
    scheduler = accounting(root)
    result = {"status": "passed_with_diagnostic_ann_routing_only", "source_commit": exact.SOURCE_COMMIT,
        "source_rows": 4122119, "dimension": 2304, "verified_payload_hashes": len(manifest["files"]),
        "exact_reference_job": exact.JOB, "exact_summary_sha256": exact.SUMMARY_SHA,
        "frozen_coverage_applicable": False, "sequential_jobs_verified": True, "jobs": {}, "limits": [
            "Neighbor recall is not geolocation accuracy or calibrated ANN routing",
            "Repeated queries are not independent images; full population has one batch64 pass per setting",
            "Saved first-per-shape arrays independently support recall; later repeats preserve checks and aggregate receipts, not every array",
            "Corpus metadata and large indexes/E are excluded; source/hash receipts do not recompute their absent payloads",
            "Agreement and coordinates use pinned executed-source receipts; full corpus metadata is unavailable for independent re-execution",
            "Amortized batch durations differ from serial latency and concurrent VLM throughput",
            "Current RSS, process lifetime peak and scheduler batch MaxRSS have different scopes",
            "Storage hash scans precede load; these are warmed-file loads",
            "CPU execution and CPU-core allocation remain distinct; no monetary rate or active GPU time is inferred"]}
    placements = []
    for kind, job in JOBS.items():
        folder = root / prefix(kind)
        for name, sha in SOURCES.items():
            require(digest(safe_file(root, prefix(kind) + name)) == sha, "Executed ANN source differs")
        runtime, inputs, summary, complete, study, index, load, metadata, ref_ids = [js(folder / n) for n in (
            "runtime.json", "inputs.json", "summary.json", "completion.json", "study-manifest.json",
            "saved-index.json", "index-load.json", "metadata-load.json", "exact-reference-identities.json")]
        require(inputs == exact_inputs, "ANN/exact input identities differ")
        require(runtime["source_hashes"] == exact.CODE and runtime["helper_sha256"] == SOURCES["task5_ann_serve_full.py"]
                and runtime["submitted_script_sha256"] == SOURCES["submitted.sbatch"]
                and runtime["exact_helper_sha256"] == SOURCES["task5_exact_full.py"], "ANN source receipt differs")
        expected_runtime = {"python": "3.9.23", "faiss": "1.13.0", "numpy": "1.26.4", "pandas": "2.3.3",
            "cpu_model": "AMD EPYC 7513 32-Core Processor", "faiss_threads": 16, "blas_threads": 1,
            "allocated_cpu_cores": 16, "allocated_host_memory_mib": (96 if kind == "hnsw" else 64) * 1024,
            "gpu_used": False, "exact_source_loaded": False, "exact_cpu_model_matched": True,
            "search_parameter": "efSearch" if kind == "hnsw" else "nprobe"}
        require(all(runtime.get(k) == v for k, v in expected_runtime.items()), "ANN runtime differs")
        require(summary["measurement_complete"] is True and complete["measurement_complete"] is True
                and complete["no_accuracy_claim"] is True and summary["kind"] == complete["kind"] == kind
                and summary["conditions_completed"] == summary["conditions_planned"] == complete["conditions_completed"] == 270
                and complete["summary_sha256"] == digest(folder / "summary.json"), "ANN completion differs")
        marker = "TASK5 FULL ANN SERVING COMPLETE " + kind
        log = (root / ("task5-ann-serve-full-" + job + ".out")).read_text()
        require((folder / "completed.txt").read_text().strip() == marker and marker in log.splitlines(), "ANN completion marker differs")
        nodes = re.findall(r"^Nodes:\s*(\S+)\s*$", log, re.MULTILINE)
        require(nodes, "Recorded ANN placement missing")
        placements.append(nodes[-1])
        known_index = INDEXES[kind]
        require(index["sha256"] == load["sha256"] == complete["index_sha256"] == known_index["sha256"]
                and index["serialized_bytes"] == load["serialized_bytes"] == known_index["bytes"]
                and index["source_sha256"] == exact.INDEX_SHA and load["exact_source_loaded"] is False,
                "ANN saved-index identity differs")
        config = index["config"]
        require(config["kind"] == kind and config["source_rows"] == 4122119 and config["dimension"] == 2304
                and config["seed"] == 20261118 and config["hnsw_m"] == 32 and config["ef_construction"] == 100
                and config["nlist"] == 4096 and config["pq_m"] == 96 and config["nbits"] == 8
                and config["train_size"] == 262144, "Saved construction configuration differs")
        require(study["condition_plan_per_search_value"] == exact.plan() and study["batch_sizes"] == list(exact.SIZES)
                and study["search_values"] == summary["search_values"] == list(VALUES[kind])
                and study["full_reference_batch_size"] == 64 and study["timing_sample_count_per_dataset"] == 512
                and study["warmup_batches_per_condition"] == 2 and study["accuracy_claim"] is False,
                "ANN study plan differs")
        require(ref_ids["exact_job"] == exact.JOB and ref_ids["summary_sha256"] == exact.SUMMARY_SHA
                and ref_ids["frozen_coverage_applicable"] is False, "Exact reference scope differs")
        for name, sha in ref_ids["reference_files_sha256"].items():
            require(digest(safe_file(exact_root, exact.PREFIX + name)) == sha, "Exact reference hash differs")
        condition_rows = rows(folder / "conditions.jsonl")
        require(condition_rows == summary["conditions"] and len(condition_rows) == 270, "ANN condition receipts differ")
        by_condition = {(r["search_value"], r["condition_id"]): r for r in condition_rows}
        require(len(by_condition) == 270 and list(by_condition) == [(v, p["condition_id"]) for v in VALUES[kind] for p in exact.plan()], "ANN condition sequence differs")
        output = {"job_id": job, "build_job": known_index["build_job"], "runtime": expected_runtime,
            "index_sha256": known_index["sha256"], "accounting": scheduler[kind],
            "full_population": [], "pooled_timing": [], "matched256_timing": [], "conditions": []}
        totals = Counter()
        for value in VALUES[kind]:
            for dataset, (count, depth) in exact.COUNTS.items():
                sub = folder / ("search-%d" % value) / dataset
                names, selected = inputs["datasets"][dataset]["query_ids"], inputs["datasets"][dataset]["timing_rows"]
                require(selected == exact.selection(dataset, names), "Timing sample identity differs")
                full = array_pack(sub / "full-results.npz", count, depth)
                reference = exact.array_pack(exact_dir / dataset / "full-reference.npz", count, depth)
                metrics = {n: row_recall(full[k], reference[k]) for n, k in (("raw_deep", "deep_rows"), ("filtered_top20", "rows"))}
                fresh = rows(sub / "full-records.jsonl")
                diagnostics = full_record_check(fresh, full, names, rows(exact_dir / dataset / "fresh-records.jsonl"))
                groups = rows(sub / "full-batches.jsonl")
                require([r["offset"] for r in groups] == list(range(0, count, 64)), "Full batch offsets differ")
                for row in groups:
                    start, n = row["offset"], row["count"]
                    require(n == min(64, count - start) and row["depth"] == depth and row["full_batch"] == (n == 64), "Full batch size/depth differs")
                    batch_check(row)
                    recall_check(row["recall"], {key: recall_slice(metric, start, start + n) for key, metric in metrics.items()}, n, depth)
                    require(row["missing_deep_slots"] == int((full["deep_rows"][start:start+n] < 0).sum()), "Full missing count differs")
                    require(row["incomplete_filtered_queries"] == sum(not x["filtering"]["complete"] for x in fresh[start:start+n])
                            and row["norm_incompatible_queries"] == sum(x["diagnostic_signal_invalid_reason"] == "ann_score_outside_g3_norm" for x in fresh[start:start+n]), "Full diagnostic aggregate differs")
                computed = aggregate(groups)
                report = js(sub / "full-summary.json")
                require(report["result_sha256"] == digest(sub / "full-results.npz") and report["dataset"] == dataset
                        and report["search_value"] == value and report["batch_size"] == 64, "Full summary identity differs")
                aggregate_check(report, computed)
                memory(report["memory"])
                output["full_population"].append({"search_value": value, "dataset": dataset, **computed,
                    "route_diagnostics": diagnostics, "memory": memory(report["memory"]), "arrays_sha256": report["result_sha256"]})
                totals["full_batch_wall_s"] += computed["sum_batch_wall_s"]
                totals["full_query_executions"] += count
                totals["full_batches"] += len(groups)
                for key in DIAGNOSTICS:
                    totals["full_" + key] += computed["diagnostics"][key]
                batches, warmups = rows(sub / "batches.jsonl"), rows(sub / "warmups.jsonl")
                for row in (*batches, *warmups):
                    batch_check(row)
                totals["measured_batches"] += len(batches)
                totals["warmup_batches"] += len(warmups)
                totals["measured_query_executions"] += sum(r["count"] for r in batches)
                totals["measured_batch_wall_s"] += sum(r["batch_wall_s"] for r in batches)
                totals["warmup_batch_wall_s"] += sum(r["batch_wall_s"] for r in warmups)
                for key in DIAGNOSTICS:
                    totals["measured_" + key] += sum(r[key] for r in batches)
                    totals["warmup_" + key] += sum(r[key] for r in warmups)
                shape_metrics, shape_arrays = {}, {}
                for size in exact.SIZES:
                    a = array_pack(sub / ("sample-results-b%d.npz" % size), 512, depth, np.asarray(selected))
                    b = exact.array_pack(exact_dir / dataset / ("sample-reference-b%d.npz" % size), 512, depth, np.asarray(selected))
                    shape_arrays[size] = a
                    shape_metrics[size] = {n: row_recall(a[k], b[k]) for n, k in (("raw_deep", "deep_rows"), ("filtered_top20", "rows"))}
                for plan in [p for p in exact.plan() if p["dataset"] == dataset]:
                    size, cid = plan["batch_size"], plan["condition_id"]
                    record = by_condition[(value, cid)]
                    require(all(record[k] == v for k, v in plan.items()) and type(record["same_shape_repeat_consistent"]) is bool, "Condition identity/flag differs")
                    group = [r for r in batches if r["condition_id"] == cid]
                    warm = [r for r in warmups if r["condition_id"] == cid]
                    require([r["sample_offset"] for r in group] == list(range(0, 512, size))
                            and [r["warmup"] for r in warm] == [0, 1], "Condition workload count/order differs")
                    for row in group + warm:
                        require(all(row[k] == v for k, v in plan.items()) and row["count"] == size and row["depth"] == depth, "Condition batch identity differs")
                    for row in group:
                        start = row["sample_offset"]
                        require(row["manifest_rows"] == selected[start:start+size] and row["full_batch"] is True, "Sample membership differs")
                        expected = {key: recall_slice(metric, start, start+size) for key, metric in shape_metrics[size].items()}
                        comparable = plan["repeat"] == 0 or record["same_shape_repeat_consistent"]
                        recall_check(row["recall"], expected if comparable else None, size, depth)
                        if comparable:
                            require(row["missing_deep_slots"] == int((shape_arrays[size]["deep_rows"][start:start+size] < 0).sum()), "Sample missing count differs")
                    computed = aggregate(group)
                    aggregate_check(record, computed)
                    output["conditions"].append({"search_value": value, **plan, **computed,
                        "same_shape_repeat_consistent": record["same_shape_repeat_consistent"], "memory": memory(record["memory"])})
                for size in exact.SIZES:
                    common = {"search_value": value, "dataset": dataset, "batch_size": size, "repeats": exact.REPEATS[size]}
                    group = [r for r in batches if r["batch_size"] == size]
                    output["pooled_timing"].append({**common, **aggregate(group)})
                    output["matched256_timing"].append({**common, **aggregate([r for r in group if r["sample_offset"] < 256])})
        require(totals["measured_batches"] == 31040 and totals["measured_query_executions"] == 138240
                and totals["warmup_batches"] == 540 and totals["full_query_executions"] == 37665, "Complete study counts differ")
        require(summary["same_shape_repeats_consistent"] == all(r["same_shape_repeat_consistent"] for r in output["conditions"]), "Repeated consistency summary differs")
        require(summary["full_population"] == [js(folder / ("search-%d" % value) / dataset / "full-summary.json")
                for value in VALUES[kind] for dataset in exact.COUNTS], "Full summaries differ")
        for phase in ("hash", "load"):
            require(all(math.isfinite(load[phase][k]) and load[phase][k] >= 0 for k in ("wall_s", "process_cpu_s")), "Invalid index load timer")
        require(metadata["sha256"] == exact.METADATA_SHA and metadata["rows"] == 4122119, "Metadata receipt differs")
        require(all(math.isfinite(metadata[k]) and metadata[k] >= 0 for k in ("hash_wall_s", "load_wall_s")), "Invalid metadata timer")
        output["index_load"] = {"sha256": load["sha256"], "serialized_bytes": load["serialized_bytes"],
            **{phase: {k: load[phase][k] for k in ("wall_s", "process_cpu_s")} for phase in ("hash", "load")},
            "memory_before": memory(load["memory_before"]), "memory_after_load_before_inputs": memory(load["memory_after_load_before_inputs"])}
        output["metadata_load"] = {"hash_wall_s": metadata["hash_wall_s"], "load_wall_s": metadata["load_wall_s"],
            "memory_before_metadata_including_inputs_and_references": memory(metadata["memory_before_metadata_including_inputs_and_references"]),
            "memory": memory(metadata["memory"])}
        output["memory_end"] = memory(summary["memory_end"])
        output["timing_totals"] = dict(totals)
        output["main_wall_s"] = complete["main_wall_s"]
        instrumented = sum(totals[k] for k in ("full_batch_wall_s", "warmup_batch_wall_s", "measured_batch_wall_s"))
        require(instrumented + sum(load[p]["wall_s"] for p in ("hash", "load"))
                + metadata["hash_wall_s"] + metadata["load_wall_s"] <= complete["main_wall_s"] <= scheduler[kind]["elapsed_s"], "ANN wall boundaries exceed allocation")
        output["same_shape_repeats_consistent"] = summary["same_shape_repeats_consistent"]
        output["timing_totals"]["main_wall_minus_instrumented_batch_walls_s"] = complete["main_wall_s"] - instrumented
        result["jobs"][kind] = output
    require(placements[0] == placements[1], "ANN placements differ")
    exact_log = (exact_root / ("task5-exact-full-" + exact.JOB + ".out")).read_text()
    require(placements[0] == re.findall(r"^Nodes:\s*(\S+)\s*$", exact_log, re.MULTILINE)[-1], "ANN/exact placement differs")
    result["same_recorded_node_as_exact_verified"] = True
    receipts = {k: js(root / ("results/task5/ann-serve-submit-" + k + ".json")) for k in JOBS}
    require(all(receipts[k]["status"] == "submitted" and receipts[k]["job_id"] == j for k, j in JOBS.items())
            and receipts["hnsw"]["dependency_afterany_job_id"] is None
            and receipts["ivfpq"]["dependency_afterany_job_id"] == JOBS["hnsw"], "Submission dependency differs")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--exact-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "Output already exists; preserve it")
    result = audit(args.bundle, args.exact_root)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("TASK5 FULL ANN SERVING EVIDENCE AUDIT PASSED; ANN ROUTING REMAINS DIAGNOSTIC")


if __name__ == "__main__":
    main()
