"""Audit private full exact-search evidence without loading an index or model.

Exports only scientific aggregates. Raw query identities, comparison inputs,
logs, quota, account/system identifiers and timestamps stay in the private bundle.
"""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

import numpy as np

JOB = "7164446"
PREFIX = "results/task5/exact-full-" + JOB + "/"
SOURCE_COMMIT = "e491aaf5a466e613f0843c33d5b276bd1029dbb8"
INDEX_SHA = "e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861"
METADATA_SHA = "9c53a91992f7d2d25dd079d36e0317d310b51cb475b52e77ad842c30090ea3cb"
SUMMARY_SHA = "3222a3256ab6f2a78b21c1c576a1166e29c2e3ee1dc4bd052cf38e15628754cb"
SOURCE_HASHES = {
    "submitted.sbatch": "016f6a8054718c180e7e20edd65a1909e70fa20b12bc6ef6c116b4aa453a9981",
    "task5_exact_full.py": "7037345db07b036466ca4e70246f489406d39fe6afe4eb50dfebfe91a76b7ee4",
    "g3_search_snapshot.py": "595caada21d5b7b4e6d0cea7b59f8ab232713b1d80a84880a918720f5d7124d2",
}
CODE = {
    "geocache/__init__.py": "4bb2a2ca6b431c70b5062a41a816125b4c090727358a28f8038c3ee42ceead97",
    "geocache/contracts.py": "db36f9e3be00e0943565dda5aef33bb386ddfdda0eae07728d835afa45115660",
    "geocache/index/__init__.py": "abeb85005701864af6c7c3aaa3a651f6d4cf78b1fb1c18664fcc460014c35b51",
    "geocache/index/results.py": "8ee82d2d80fd7c68aa8a81d7fb4add3cc09a4271a2169d8a8c8a1261231646c9",
    "geocache/router/__init__.py": "ad10a93c6821f3ea59c129025a8f6e98ca418e889535cb53c72f0aa3c5123222",
    "geocache/router/calibration.py": "6744b84e43d84188475843ec968b390238b67f4c8b9284d745257f8e517d7f5e",
    "geocache/router/scoring.py": "90c17856d53ae580ae0e08ebe3332b28b13cc7e48466bf981f80997fc59f1f08",
    "geocache/router/signals.py": "c17add2a7e4906d0472b7c70b8836ddbbf9f247efbb41b429c63be0e4c9ed716",
}
COUNTS = {"im2gps3k": (2997, 20), "yfcc4k": (4536, 220)}
# Previously audited embedding-job identities; this bundle excludes the arrays.
EMBEDDINGS = {
    "im2gps3k": {
        "array_sha256": "aaeb413a12a5f802bd966409203b1232d7fdc53bf5fbd8a85dce68cef0128c64",
        "selection_sha256": "6320e944ad8bb0201edfbc1b49c1c6608815b8342bf844fa19c84ae7f3a1ba3d",
        "query_sha256": "0f243d1e23cbb4ab8f0a83fa045ebae642dac2458fb94a1540db6f5f5588031d",
    },
    "yfcc4k": {
        "array_sha256": "6bf74c5a2a32f995c2012531d53f39d9d328a55cfcb83ad086f3b8fa05b3632e",
        "selection_sha256": "5ad259557a27e88adcfb3fab7670e9b1f7c19ae43357932680c733636d1118b1",
        "query_sha256": "7de78c5d013d99eefa2a970707942166d08f96b4f9da403b8c3c5cab33228d32",
    },
}
SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
PHASES = ("search_s", "exclusion_s", "metadata_s", "signals_s", "score_s", "route_s")
ATOL, RTOL = 5e-5, 1e-4


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(a, b, message):
    require(math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-8), message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def safe_file(root, name):
    relative = Path(name)
    require(relative.parts and not relative.is_absolute() and ".." not in relative.parts, "Unsafe evidence path")
    path = Path(root)
    for part in relative.parts:
        path /= part
        require(not path.is_symlink(), "Evidence symlink")
    require(path.is_file() and path.stat().st_size <= 128 * 1024**2, "Missing/oversized evidence")
    return path


def js(path):
    return json.loads(Path(path).read_text())


def rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def memory(value):
    keys = ("rss_bytes", "process_lifetime_peak_rss_bytes")
    require(all(type(value[k]) is int and value[k] > 0 for k in keys), "Invalid memory counter")
    require(math.isfinite(value["process_cpu_s"]) and value["process_cpu_s"] >= 0, "Invalid CPU counter")
    # RSS/getrusage/Slurm are different counters; no cross-counter peak inequality.
    return {k: value[k] for k in keys}


def expected_members():
    names = {PREFIX + n for n in ("submitted.sbatch", "task5_exact_full.py", "g3_search_snapshot.py",
        "inputs.json", "runtime.json", "index-load.json", "metadata-load.json", "study-manifest.json",
        "conditions.jsonl", "summary.json", "completion.json", "completed.txt")}
    names.update(PREFIX + "code/" + n for n in CODE)
    names.update("collection/" + n for n in ("task5_collect_exact_full.sh", "sacct.txt", "quota.txt", "PRIVATE-EVIDENCE.txt"))
    names.add("task5-exact-full-" + JOB + ".out")
    for dataset, (count, _) in COUNTS.items():
        prefix = PREFIX + dataset + "/"
        names.update(prefix + n for n in ("reference-batches.jsonl", "full-reference.npz", "full-filter-variants.npz",
            "fresh-records.jsonl", "reconciliation.json", "reference.json", "warmups.jsonl", "batches.jsonl",
            "sample-reconciliation-mismatches.jsonl"))
        names.update(prefix + ("reference-batch-%05d.npz" % i) for i in range(0, count, 64))
        names.update(prefix + ("sample-reference-b%d.npz" % size) for size in SIZES)
        names.update("comparison/" + dataset + "/" + n for n in ("features.json", "policy.json", "records.jsonl",
            "binding.json", "scores.npy", "rows.npy", "query_csv.csv"))
    return names


def plan():
    result = []
    base = [(dataset, size) for size in SIZES for dataset in COUNTS]
    for repeat in range(8):
        ordered = base[repeat % len(base):] + base[:repeat % len(base)]
        if repeat % 2:
            ordered.reverse()
        for dataset, size in ordered:
            if repeat < REPEATS[size]:
                result.append(dict(condition_id=len(result), dataset=dataset, batch_size=size, repeat=repeat))
    return result


def selection(dataset, names):
    return sorted(range(len(names)), key=lambda i: (
        hashlib.sha256(("20261118\n" + dataset + "\n" + names[i]).encode()).hexdigest(), names[i]))[:512]


def array_pack(path, count, depth, positions=None):
    with zipfile.ZipFile(path) as z:
        require(sum(v.file_size for v in z.infolist()) <= 128 * 1024**2, "Oversized decompressed arrays")
    with np.load(path, allow_pickle=False) as z:
        expected = {"deep_scores", "deep_rows", "scores", "rows"} | ({"manifest_rows"} if positions is not None else set())
        require(set(z.files) == expected, "Unexpected reference array fields")
        result = {k: z[k] for k in z.files}
    for prefix, width in (("deep_", depth), ("", 20)):
        s, ids = result[prefix + "scores"], result[prefix + "rows"]
        require(s.shape == ids.shape == (count, width) and s.dtype == np.float32 and ids.dtype == np.int64,
                "Invalid reference shape/dtype")
        require(np.isfinite(s).all() and np.all((ids >= 0) & (ids < 4122119)), "Invalid reference values")
        require(np.all(s[:, 1:] <= s[:, :-1] + 1e-6), "Reference scores are not descending")
        require(all(len(set(row)) == width for row in ids), "Duplicate neighbor IDs")
    if positions is not None:
        require(result["manifest_rows"].dtype == np.int64 and np.array_equal(result["manifest_rows"], positions),
                "Reference manifest row order differs")
    return result


def batch_check(value):
    require(type(value["count"]) is int and value["count"] > 0, "Invalid batch size")
    for key in PHASES + ("batch_wall_s", "process_cpu_s", "other_instrumented_group_s"):
        require(math.isfinite(value[key]) and value[key] >= 0, "Invalid batch timer")
    close(sum(value[k] for k in PHASES) + value["other_instrumented_group_s"], value["batch_wall_s"], "Phase/wall timer mismatch")
    close(value["batch_wall_s"] / value["count"], value["amortized_batch_wall_s_per_query"], "Batch amortization mismatch")


def aggregate(values):
    n = sum(r["count"] for r in values)
    wall = sum(r["batch_wall_s"] for r in values)
    require(n > 0 and wall > 0, "Empty timing workload")
    return {"batches": len(values), "queries": n, "sum_batch_wall_s": wall,
            "queries_per_s": n / wall, "amortized_batch_wall_s_per_query": wall / n,
            "batch_wall_p50_s": float(np.percentile([r["batch_wall_s"] for r in values], 50)),
            "batch_wall_p95_s": float(np.percentile([r["batch_wall_s"] for r in values], 95)),
            "phase_sums": {k: sum(r[k] for r in values) for k in PHASES},
            "process_cpu_s": sum(r["process_cpu_s"] for r in values)}


def distance_margin(scores):
    d1, d2 = [math.sqrt(max(0.0, 6 - 2 * float(v))) for v in scores[:2]]
    return 1 - min(1.0, d1 / d2 if d2 > 1e-8 else 1.0)


def reconcile(fresh, old, arrays, old_scores, old_rows):
    mismatches = []
    max_difference = 0.0
    for i, record in enumerate(fresh):
        frozen = old[i]
        require(record["query_id"] == frozen["query_id"] and record["manifest_row"] == i, "Fresh/frozen row identity differs")
        require(set(record["signals"]) == {"top1_similarity", "distance_margin", "agreement", "gev_cdf"}, "Fresh signal set differs")
        require(record["threshold"] == frozen["threshold"] and record["score"] == record["signals"]["agreement"],
                "Frozen cutoff or agreement score differs")
        require(record["route"] == ("retrieval" if record["score"] >= record["threshold"] else "vlm"), "Fresh route arithmetic differs")
        close(record["signals"]["top1_similarity"], float(arrays["scores"][i, 0]), "Top1 signal differs")
        close(record["signals"]["distance_margin"], distance_margin(arrays["scores"][i]), "Distance margin differs")
        require(record["signals"]["gev_cdf"] is None, "Unexpected GEV signal")
        difference = float(np.max(np.abs(arrays["scores"][i] - old_scores[i])))
        max_difference = max(max_difference, difference)
        reasons = []
        if not np.array_equal(arrays["rows"][i], old_rows[i]):
            reasons.append("ordered_neighbor_ids")
        if not np.allclose(arrays["scores"][i], old_scores[i], atol=ATOL, rtol=RTOL):
            reasons.append("neighbor_scores")
        for key in ("score", "threshold", "route"):
            if record[key] != frozen[key]:
                reasons.append(key)
        if record["retrieval"] != frozen["predictions"]["retrieval"]:
            reasons.append("retrieval_coordinates")
        for key, value in record["signals"].items():
            expected = frozen["features"][key]
            if (value is None) != (expected is None) or (value is not None and not math.isclose(value, expected, abs_tol=ATOL, rel_tol=RTOL)):
                reasons.append("signal_" + key)
        if reasons:
            mismatches.append({"manifest_row": i, "query_id": record["query_id"], "reasons": reasons,
                "neighbor_score_max_abs_difference": difference, "fresh_score": record["score"],
                "frozen_score": frozen["score"], "fresh_route": record["route"], "frozen_route": frozen["route"],
                "fresh_last_kept_gap": float(arrays["scores"][i, -2] - arrays["scores"][i, -1]),
                "fresh_adjacent_near_ties_within_kept": int(np.sum(np.abs(np.diff(arrays["scores"][i])) <= ATOL))})
    counts = Counter(reason for record in mismatches for reason in record["reasons"])
    transitions = Counter(a["route"] + "_to_" + b["route"] for a, b in zip(old, fresh))
    coordinate_transitions = Counter(a["route"] + "_to_" + b["route"] for a, b in zip(old, fresh)
                                     if a["predictions"]["retrieval"] != b["retrieval"])
    return mismatches, {"queries": len(fresh), "mismatch_queries": len(mismatches),
        "reason_counts": dict(sorted(counts.items())), "max_neighbor_score_abs_difference": max_difference,
        "ordered_neighbor_rows_changed": int(np.any(arrays["rows"] != old_rows, axis=1).sum()),
        "neighbor_sets_changed": sum(set(a) != set(b) for a, b in zip(arrays["rows"], old_rows)),
        "top1_neighbor_changed": int(np.sum(arrays["rows"][:, 0] != old_rows[:, 0])),
        "frozen_retrieval_count": sum(r["route"] == "retrieval" for r in old),
        "fresh_retrieval_count": sum(r["route"] == "retrieval" for r in fresh),
        "route_changes": sum(a["route"] != b["route"] for a, b in zip(old, fresh)),
        "route_transitions": dict(sorted(transitions.items())),
        "retrieval_coordinate_changes_by_route_transition": dict(sorted(coordinate_transitions.items()))}


def cpu_seconds(value):
    days, clock = value.split("-", 1) if "-" in value else ("0", value)
    h, m, s = map(float, clock.split(":"))
    require(int(days) >= 0 and h >= 0 and 0 <= m < 60 and 0 <= s < 60, "Invalid CPU duration")
    return 86400 * int(days) + 3600 * h + 60 * m + s


def accounting(root):
    value = (root / "collection/sacct.txt").read_text().split("\nSTDERR:", 1)[0]
    records = list(csv.DictReader(io.StringIO(value), delimiter="|"))
    require(len(records) == 3 and {r["JobIDRaw"] for r in records} == {JOB, JOB + ".batch", JOB + ".extern"}, "Scheduler row identity differs")
    require(all(r["State"] == "COMPLETED" and r["ExitCode"] == "0:0" for r in records), "Scheduler failure")
    top = next(r for r in records if r["JobIDRaw"] == JOB)
    batch = next(r for r in records if r["JobIDRaw"] == JOB + ".batch")
    elapsed = int(top["ElapsedRaw"])
    require(elapsed == int(batch["ElapsedRaw"]) == 23675 and int(top["AllocCPUS"]) == 16, "Scheduler duration/allocation differs")
    require(int(top["CPUTimeRAW"]) == elapsed * 16 and top["ReqMem"] == "67108864K", "Allocated CPU/memory accounting differs")
    require(batch["MaxRSS"].endswith("K"), "Unexpected MaxRSS unit")
    return {"status": "COMPLETED", "exit_code": "0:0", "elapsed_s": elapsed,
        "allocated_cpu_cores": 16, "allocated_cpu_core_seconds": elapsed * 16,
        "reported_total_cpu_s": cpu_seconds(top["TotalCPU"]), "requested_memory_bytes": 64 * 1024**3,
        "batch_max_rss_bytes": int(batch["MaxRSS"][:-1]) * 1024,
        "scope": "Top-level allocation and TotalCPU counted once; batch MaxRSS has a separate process scope"}


def audit(root):
    root = Path(root)
    manifest = js(safe_file(root, "collection/manifest.json"))
    require(manifest["job"] == JOB and set(manifest["files"]) == expected_members(), "Collection membership differs")
    require(manifest["diagnostics"]["sacct"]["status"] == "ok", "Accounting collection failed")
    for name, expected in manifest["files"].items():
        path = safe_file(root, name)
        require(path.stat().st_size == expected["bytes"] and digest(path) == expected["sha256"], "Payload hash differs")
    folder = root / PREFIX
    require(digest(root / "collection/task5_collect_exact_full.sh") == "40222ffef03bc9cbeafd305b4d5959c59bebeb07aa4ca82855d1436087260ecf", "Collector source differs")
    for name, expected in SOURCE_HASHES.items():
        require(digest(safe_file(root, PREFIX + name)) == expected, "Executed source differs")
    require((folder / "completed.txt").read_text().strip() == "TASK5 FULL EXACT MEASUREMENTS COMPLETE", "Completion marker differs")
    inputs, runtime, study, summary, completion = [js(folder / name) for name in
        ("inputs.json", "runtime.json", "study-manifest.json", "summary.json", "completion.json")]
    require(inputs["source_commit"] == runtime["source_commit"] == SOURCE_COMMIT
            and inputs["full_index_sha256"] == INDEX_SHA and inputs["metadata_sha256"] == METADATA_SHA
            and str(inputs["embedding_job"]) == "7162800"
            and inputs["measurement_source_sha256"] == SOURCE_HASHES["task5_exact_full.py"], "Input source identity differs")
    require(runtime["source_hashes"] == CODE, "Snapshot source list/checksums differ")
    for name, expected in runtime["source_hashes"].items():
        require(digest(safe_file(root, PREFIX + "code/" + name)) == expected, "Snapshot checksum differs")
    require(runtime["python"] == "3.9.23" and runtime["faiss"] == "1.13.0" and runtime["numpy"] == "1.26.4"
            and runtime["pandas"] == "2.3.3" and runtime["faiss_threads"] == runtime["allocated_cpu_cores"] == 16
            and runtime["blas_threads"] == 1 and runtime["gpu_used"] is False
            and runtime["cpu_model"] == "AMD EPYC 7513 32-Core Processor"
            and runtime["architecture"] == "x86_64" and runtime["allocated_host_memory_mib"] == 65536, "Runtime settings differ")
    require(digest(folder / "summary.json") == completion["summary_sha256"] == SUMMARY_SHA, "Completion summary hash differs")
    require(summary["measurement_complete"] is True and completion["measurement_complete"] is True, "Measurement incomplete")
    for key in ("frozen_coverage_applicable", "repeated_shape_consistent"):
        require(type(summary[key]) is bool and completion[key] is summary[key] and manifest["completion_flags"][key] is summary[key], "Completion flags differ")
    expected_plan = plan()
    require(study["condition_plan"] == expected_plan and study["batch_sizes"] == list(SIZES)
            and study["repeats_by_batch_size"] == {str(k): v for k, v in REPEATS.items()}
            and study["seed"] == 20261118 and study["timing_sample_count_per_dataset"] == 512
            and study["warmup_batches_per_condition"] == 2 and study["reference_batch_size"] == 64
            and study["atol"] == ATOL and study["rtol"] == RTOL, "Study plan differs")
    conditions = rows(folder / "conditions.jsonl")
    require(conditions == summary["conditions"] and len(conditions) == 54, "Condition receipts differ")
    result = {"status": "passed_with_frozen_output_differences", "job_id": JOB, "source_commit": SOURCE_COMMIT,
        "verified_payload_hashes": 189, "source_files_sha256": SOURCE_HASHES,
        "summary_sha256": SUMMARY_SHA, "source_index_sha256": INDEX_SHA, "source_rows": 4122119, "dimension": 2304,
        "measurement_complete": True, "frozen_coverage_applicable": summary["frozen_coverage_applicable"],
        "repeated_shape_consistent": summary["repeated_shape_consistent"],
        "runtime": {k: runtime[k] for k in ("python", "faiss", "numpy", "pandas", "cpu_model", "architecture", "faiss_threads", "blas_threads", "allocated_cpu_cores", "allocated_host_memory_mib", "gpu_used")},
        "datasets": {}, "pooled_timing": [], "scheduler": accounting(root), "main_wall_s": completion["main_wall_s"],
        "limits": [
            "Source index, metadata corpus and query embeddings are excluded; this audit does not rerun exact search or recompute geospatial agreement from metadata",
            "Fresh-to-frozen reconciliation is independently rebuilt from saved arrays/records; causes of changed Im2 neighbor scores are not established",
            "Same-batch-size repeats are supported by executed code and receipts; repeated raw arrays beyond the first shape run were not saved",
            "The unchanged seeded sample routes do not authorize reuse of full-population frozen coverage or new calibrated accuracy claims",
            "Hash scans warm filesystem cache; loads are not cold-storage measurements",
            "Serial latency, batch amortization, process CPU seconds and allocated CPU-core seconds have distinct meanings",
            "Python RSS/lifetime peaks and Slurm batch MaxRSS have distinct scopes; no cause is assigned to their difference",
            "This audit establishes no full-system cost saving or break-even coverage"]}
    total_reference_wall = total_warmup_wall = total_measured_wall = 0.0
    all_conditions = []
    for dataset, (count, depth) in COUNTS.items():
        base = folder / dataset
        identity = inputs["datasets"][dataset]
        require(all(identity[k] == v for k, v in EMBEDDINGS[dataset].items()), "Audited embedding receipt identity differs")
        names = identity["query_ids"]
        selected = selection(dataset, names)
        require(len(names) == count and len(set(names)) == count and identity["rows"] == count
                and identity["dimension"] == 2304 and identity["timing_rows"] == selected, "Query/selection identity differs")
        reference = js(base / "reference.json")
        require(reference["query_ids"] == names and reference["depth"] == depth and reference["reference_generation_batch"] == 64, "Reference identity differs")
        require(set(reference["files"]) == {"full-reference.npz", "full-filter-variants.npz"}, "Reference file set differs")
        for name, receipt in reference["files"].items():
            require(name in {"full-reference.npz", "full-filter-variants.npz"}
                    and digest(base / name) == receipt["sha256"] and (base / name).stat().st_size == receipt["bytes"], "Reference hash differs")
        full = array_pack(base / "full-reference.npz", count, depth)
        reference_batches = rows(base / "reference-batches.jsonl")
        require(len(reference_batches) == math.ceil(count / 64), "Reference batch count differs")
        for row, offset in zip(reference_batches, range(0, count, 64)):
            stop = min(count, offset + 64)
            require(row["offset"] == offset and row["count"] == stop - offset and row["depth"] == depth, "Reference coverage differs")
            batch_check(row)
            chunk = array_pack(base / ("reference-batch-%05d.npz" % offset), stop - offset, depth, np.arange(offset, stop))
            for key in full:
                require(np.array_equal(chunk[key], full[key][offset:stop]), "Chunk/full reference arrays differ")
        with zipfile.ZipFile(base / "full-filter-variants.npz") as z:
            require(sum(v.file_size for v in z.infolist()) <= 128 * 1024**2, "Oversized decompressed filter arrays")
        with np.load(base / "full-filter-variants.npz", allow_pickle=False) as z:
            require(set(z.files) == {v + "_" + k for v in ("unfiltered", "own", "photographer") for k in ("scores", "rows")}, "Filter variant fields differ")
            for v in ("unfiltered", "own", "photographer"):
                ids, scores = z[v + "_rows"], z[v + "_scores"]
                require(ids.shape == scores.shape == (count, 20) and ids.dtype == np.int64 and scores.dtype == np.float32, "Filter variant shape differs")
                if v == "unfiltered":
                    require(np.array_equal(ids, full["deep_rows"][:, :20]) and np.array_equal(scores, full["deep_scores"][:, :20]), "Unfiltered reference differs")
                if v == "photographer":
                    require(np.array_equal(ids, full["rows"]) and np.array_equal(scores, full["scores"]), "Primary filter reference differs")
                for i in range(count):
                    mapping = {int(k): j for j, k in enumerate(full["deep_rows"][i])}
                    require(all(int(k) in mapping for k in ids[i]), "Filtered ID not in deep reference")
                    offsets = [mapping[int(k)] for k in ids[i]]
                    require(offsets == sorted(set(offsets)) and np.array_equal(scores[i], full["deep_scores"][i, offsets]), "Filtered order/score differs")
        fresh = rows(base / "fresh-records.jsonl")
        comparison = root / "comparison" / dataset
        for role in ("features", "policy", "records", "binding"):
            suffix = ".jsonl" if role == "records" else ".json"
            require(digest(comparison / (role + suffix)) == identity[role + "_sha256"], "Frozen input hash differs")
        binding = js(comparison / "binding.json")
        require(binding["query_ids"] == names and binding["sha256"]["queries"] == identity["query_sha256"], "Frozen binding identity differs")
        for name, label in (("scores.npy", "scores"), ("rows.npy", "rows"), ("query_csv.csv", "queries")):
            require(digest(comparison / name) == binding["sha256"][label], "Frozen array/query hash differs")
        old = rows(comparison / "records.jsonl")
        old_scores, old_rows = [np.load(comparison / name, allow_pickle=False) for name in ("scores.npy", "rows.npy")]
        require(len(fresh) == len(old) == count and old_scores.shape == old_rows.shape == (count, 20), "Frozen/fresh count differs")
        require(old_scores.dtype == np.float32 and old_rows.dtype == np.int64 and np.isfinite(old_scores).all()
                and np.all((old_rows >= 0) & (old_rows < 4122119)), "Frozen array types/values differ")
        require([r["query_id"] for r in old] == names, "Frozen manifest identities differ")
        mismatches, diagnosis = reconcile(fresh, old, full, old_scores, old_rows)
        recorded = js(base / "reconciliation.json")
        require(recorded["mismatches"] == mismatches and recorded["mismatch_queries"] == len(mismatches)
                and recorded["queries"] == count and recorded["status"] == ("mismatch" if mismatches else "matched"), "Reconciliation recomputation differs")
        close(recorded["max_neighbor_score_abs_difference"], diagnosis["max_neighbor_score_abs_difference"], "Reconciliation score maximum differs")
        require({k: v for k, v in recorded.items() if k != "mismatches"} == summary["reconciliation"][dataset], "Reconciliation summary differs")
        by_condition = {r["condition_id"]: r for r in conditions if r["dataset"] == dataset}
        batches, warmups = rows(base / "batches.jsonl"), rows(base / "warmups.jsonl")
        all_conditions += list(by_condition.values())
        require(len(batches) == 3104 and len(warmups) == 54, "Timing workload count differs")
        for row in batches + warmups:
            batch_check(row)
            require(row["condition_id"] in by_condition and row["depth"] == depth, "Timing condition/depth differs")
            for key in ("dataset", "batch_size", "repeat"):
                require(row[key] == by_condition[row["condition_id"]][key], "Timing condition identity differs")
        for cid, condition in by_condition.items():
            expected = expected_plan[cid]
            require(all(condition[k] == v for k, v in expected.items()), "Condition plan order differs")
            selected_batches = [r for r in batches if r["condition_id"] == cid]
            size = condition["batch_size"]
            require([r["sample_offset"] for r in selected_batches] == list(range(0, 512, size)), "Sample batch coverage differs")
            for row in selected_batches:
                start = row["sample_offset"]
                require(row["manifest_rows"] == selected[start:start + size] and row["count"] == size and row["full_batch"] is True,
                        "Measured sample row order differs")
            ws = [r for r in warmups if r["condition_id"] == cid]
            require([r["warmup"] for r in ws] == [0, 1] and all(r["count"] == size for r in ws), "Warmup count/order differs")
            computed = aggregate(selected_batches)
            for k, value in computed.items():
                if k == "phase_sums":
                    for phase, total in value.items():
                        close(condition[k][phase], total, "Condition phase sum differs")
                else:
                    close(condition[k], value, "Condition aggregate differs: " + k)
            memory(condition["memory"])
        samples = {}
        for size in SIZES:
            sample = array_pack(base / ("sample-reference-b%d.npz" % size), 512, depth, np.asarray(selected))
            samples[size] = sample
            result["pooled_timing"].append({"dataset": dataset, "batch_size": size,
                "repeats": REPEATS[size], **aggregate([r for r in batches if r["batch_size"] == size])})
        sample_mismatches = rows(base / "sample-reconciliation-mismatches.jsonl")
        sample_route_changes = Counter()
        for cid, condition in by_condition.items():
            entries = [r for r in sample_mismatches if r["condition_id"] == cid]
            mismatch_total = 0
            positions_seen = set()
            for entry in entries:
                start, size = entry["sample_offset"], condition["batch_size"]
                require(start in range(0, 512, size) and entry["queries"] == size
                        and entry["mismatch_queries"] == len(entry["mismatches"]), "Sample mismatch group differs")
                for key in ("dataset", "batch_size", "repeat"):
                    require(entry[key] == condition[key], "Sample mismatch condition differs")
                for mismatch in entry["mismatches"]:
                    pos = mismatch["manifest_row"]
                    require(pos in selected[start:start + size] and pos not in positions_seen
                            and mismatch["query_id"] == names[pos], "Sample mismatch row identity differs")
                    positions_seen.add(pos)
                    q = selected.index(pos)
                    sample = samples[size]
                    ordered = not np.array_equal(sample["rows"][q], old_rows[pos])
                    scores_bad = not np.allclose(sample["scores"][q], old_scores[pos], atol=ATOL, rtol=RTOL)
                    require(("ordered_neighbor_ids" in mismatch["reasons"]) == ordered
                            and ("neighbor_scores" in mismatch["reasons"]) == scores_bad, "Sample neighbor mismatch classification differs")
                    close(mismatch["neighbor_score_max_abs_difference"], float(np.max(np.abs(sample["scores"][q] - old_scores[pos]))), "Sample score difference differs")
                    require(mismatch["frozen_score"] == old[pos]["score"] and mismatch["frozen_route"] == old[pos]["route"], "Sample frozen record differs")
                    require(mismatch["fresh_route"] == ("retrieval" if mismatch["fresh_score"] >= old[pos]["threshold"] else "vlm"), "Sample route arithmetic differs")
                    changed = mismatch["fresh_route"] != mismatch["frozen_route"]
                    require(("route" in mismatch["reasons"]) == changed, "Sample route mismatch classification differs")
                    sample_route_changes[cid] += changed
                mismatch_total += len(entry["mismatches"])
            require(mismatch_total == condition["frozen_mismatch_queries"], "Sample mismatch count differs")
        sample_summary = {}
        for n in (256, 512):
            positions = selected[:n]
            sample_summary[str(n)] = {"queries": n,
                "full_reference_route_changes": sum(fresh[i]["route"] != old[i]["route"] for i in positions),
                "fresh_retrieval_count": sum(fresh[i]["route"] == "retrieval" for i in positions),
                "frozen_retrieval_count": sum(old[i]["route"] == "retrieval" for i in positions)}
        diagnosis["seeded_samples"] = sample_summary
        diagnosis["sample_recorded_route_changes_all_conditions"] = sum(sample_route_changes.values())
        diagnosis["cross_shape_vs_full_reference_ordered_row_changes"] = {
            str(size): int(np.any(sample["rows"] != full["rows"][selected], axis=1).sum()) for size, sample in samples.items()}
        dataset_result = {"queries": count, "search_depth": depth, "reference_batches": len(reference_batches),
            "embedding_input_receipt_sha256": EMBEDDINGS[dataset],
            "measured_batches": len(batches), "measured_query_executions": sum(r["count"] for r in batches),
            "warmup_batches": len(warmups), "warmup_query_executions": sum(r["count"] for r in warmups),
            "conditions": len(by_condition), "reference_timing": aggregate(reference_batches),
            "warmup_timing": aggregate(warmups), "reconciliation": diagnosis,
            "reference_sha256": {name: value["sha256"] for name, value in reference["files"].items()},
            "sample_reference_sha256": {str(size): digest(base / ("sample-reference-b%d.npz" % size)) for size in SIZES}}
        result["datasets"][dataset] = dataset_result
        total_reference_wall += dataset_result["reference_timing"]["sum_batch_wall_s"]
        total_warmup_wall += dataset_result["warmup_timing"]["sum_batch_wall_s"]
        total_measured_wall += sum(r["batch_wall_s"] for r in batches)
    repeated = not any(c["repeated_shape_mismatch_batches"] for c in all_conditions)
    frozen = not any(r["mismatch_queries"] for r in summary["reconciliation"].values()) and not any(
        c["frozen_mismatch_queries"] or c["repeated_shape_mismatch_batches"] for c in all_conditions)
    require(repeated == summary["repeated_shape_consistent"] and frozen == summary["frozen_coverage_applicable"], "Derived completion flags differ")
    load, metadata = js(folder / "index-load.json"), js(folder / "metadata-load.json")
    require(load["sha256"] == INDEX_SHA and load["serialized_bytes"] == 37989448749
            and metadata["sha256"] == METADATA_SHA and metadata["rows"] == 4122119
            and metadata["dataset_depths"] == {d: v[1] for d, v in COUNTS.items()}, "Load/source identity differs")
    result["load"] = {"source_hash_wall_s": load["index_hash_wall_s"], "load_wall_s": load["load_wall_s"],
        "memory_before_load": memory(load["memory_before_load"]),
        "memory_after_load_before_metadata": memory(load["memory_after_load_before_metadata"]),
        "metadata_hash_wall_s": metadata["hash_wall_s"], "metadata_load_wall_s": metadata["load_wall_s"],
        "memory_after_metadata": memory(metadata["memory"]), "memory_end": memory(summary["memory_end"])}
    for k, v in result["load"].items():
        if k.endswith("wall_s"):
            require(math.isfinite(v) and v >= 0, "Invalid load timer")
    measured = total_reference_wall + total_warmup_wall + total_measured_wall
    require(measured + sum(v for k, v in result["load"].items() if k.endswith("wall_s")) <= completion["main_wall_s"]
            <= result["scheduler"]["elapsed_s"], "Measurement wall boundaries exceed allocation")
    result["timing_totals"] = {"reference_batch_wall_s": total_reference_wall,
        "warmup_batch_wall_s": total_warmup_wall, "measured_batch_wall_s": total_measured_wall,
        "main_wall_minus_instrumented_batch_walls_s": completion["main_wall_s"] - measured,
        "scope": "Reference, warmup and measured batch walls are disjoint; startup/hashing/writes lie outside these timers"}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.bundle)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("TASK5 FULL EXACT EVIDENCE AUDIT PASSED; FROZEN OUTPUT DIFFERENCES RETAINED")


if __name__ == "__main__":
    main()
