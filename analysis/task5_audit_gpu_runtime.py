"""Audit saved GPU-run provenance/accounting/memory without executing measurement code.

Supply private input directories explicitly. The JSON output contains aggregate
scientific settings and checks only; no job identifiers, private paths or contacts.
"""
import argparse
import ast
import csv
import hashlib
import io
import json
import math
import statistics
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def cpu_seconds(value):
    days = 0
    if "-" in value:
        day, value = value.split("-", 1)
        days = int(day)
    fields = [float(part) for part in value.split(":")]
    assert 1 <= len(fields) <= 3
    return days * 86400 + sum(value * 60**i for i, value in enumerate(reversed(fields)))


def audit_embedding_numerical_receipts(run, conditions):
    """Validate receipts and their executed predicate, without claiming vector replay."""
    source = ast.parse((run / "task5_gpu_exact.py").read_text())
    predicate = next(node for node in source.body
                     if isinstance(node, ast.FunctionDef) and node.name == "check_vectors")
    expected_predicate = ast.parse('''def check_vectors(actual, expected, ex):
    same_shape = actual.shape == expected.shape
    finite = bool(np.isfinite(actual).all())
    return {"max_abs_difference": float(np.max(np.abs(actual - expected))) if same_shape else None,
            "shape_matches": same_shape, "finite": finite,
            "consistent": bool(same_shape and actual.dtype == np.float32 and finite
                               and np.allclose(actual, expected, atol=ex.ATOL, rtol=ex.RTOL))}
''').body[0]
    assert ast.dump(predicate, include_attributes=False) == ast.dump(expected_predicate, include_attributes=False)
    helper = ast.parse((run / "task5_exact_full_module.py").read_text())
    tolerance = next(node for node in helper.body
                     if isinstance(node, ast.Assign)
                     and isinstance(node.targets[0], ast.Tuple)
                     and [item.id for item in node.targets[0].elts] == ["ATOL", "RTOL"])
    atol, rtol = ast.literal_eval(tolerance.value)
    assert (atol, rtol) == (5e-5, 1e-4)
    batches = lines(run / "embedding/batches.jsonl")
    warmups = lines(run / "embedding/warmups.jsonl")
    plan = read_json(run / "embedding/study-manifest.json")["condition_plan"]
    assert len(plan) == len(warmups) == len(conditions) == 54
    assert len(batches) == 6208
    assert len({row["condition"] for row in conditions}) == len(conditions)
    assert len({row["condition"] for row in warmups}) == len(warmups)
    repeats = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
    expected = {(dataset, size, repeat) for dataset in ("im2gps3k", "yfcc4k")
                for size, count in repeats.items() for repeat in range(count)}
    assert {(row["dataset"], row["batch_size"], row["repeat"]) for row in conditions} == expected
    for planned, condition, warmup in zip(plan, conditions, warmups):
        assert all(condition[key] == warmup[key] == value for key, value in planned.items())
        assert condition["images"] == 512
        subset = [row for row in batches if row["condition"] == planned["condition"]]
        size = planned["batch_size"]
        assert len(subset) == 512 // size
        assert [row["sample_offset"] for row in subset] == list(range(0, 512, size))
        assert all(row["count"] == size for row in subset)
        assert all(all(row[key] == value for key, value in planned.items()) for row in subset)
    assert sum(row["count"] for row in batches) == 54 * 512
    for row in warmups + batches:
        assert all(row[key] is True for key in ("shape_matches", "finite", "consistent"))
        assert math.isfinite(row["max_abs_difference"]) and 0 <= row["max_abs_difference"] <= atol
    per_dataset = {}
    for dataset in ("im2gps3k", "yfcc4k"):
        subset = [row for row in batches if row["dataset"] == dataset]
        assert lines(run / "embedding" / ("batches-" + dataset + ".jsonl")) == subset
        warm_subset = [row for row in warmups if row["dataset"] == dataset]
        per_dataset[dataset] = {"measured_batches": len(subset), "warmup_checks": len(warm_subset),
            "measured_max_abs_difference": max(row["max_abs_difference"] for row in subset),
            "warmup_max_abs_difference": max(row["max_abs_difference"] for row in warm_subset)}
    return {"conditions": len(conditions), "warmup_checks": len(warmups),
        "measured_batch_checks": len(batches), "measured_image_evaluations": sum(row["count"] for row in batches),
        "all_shape_matches_finite_consistent": True, "actual_dtype_required_by_runtime_predicate": "float32",
        "comparison": "numpy.allclose(actual, expected, atol=5e-5, rtol=1e-4), with expected as reference",
        "atol": atol, "rtol": rtol,
        "measured_max_abs_difference": max(row["max_abs_difference"] for row in batches),
        "warmup_max_abs_difference": max(row["max_abs_difference"] for row in warmups),
        "executed_comparison_predicate_ast_verified": True, "per_dataset": per_dataset,
        "scope": "Independent audit of complete per-batch numerical receipts and exact executed predicate. New output vectors are not archived; the vector comparisons ran in the GPU job and were not independently recomputed here."}


def audit(run, delivery, runner, accounting):
    runtime = read_json(run / "runtime.json")
    summary = read_json(run / "summary.json")
    assert summary["measurement_complete"] is True
    assert summary["runtime"] == runtime
    assert set(summary["phases"]) == {"search", "embedding"}
    assert all(value["status"] == "passed" for value in summary["phases"].values())
    assert runtime["python"] == "3.9.23"
    assert runtime["packages"] == {
        "numpy": "1.26.4", "faiss-cpu": "1.13.0", "torch": "2.1.1+cu121",
        "transformers": "4.42.0", "pandas": "2.3.3", "Pillow": "11.3.0"}
    assert runtime["gpu"] == "NVIDIA A40" and runtime["torch_cuda_build"] == "12.1"
    assert runtime["matmul_tf32"] is False and runtime["cudnn_tf32"] is True
    assert runtime["float32_matmul_precision"] == "highest"
    assert runtime["main_torch_threads"] == 1 and runtime["embedding_loader_workers"] == 3
    assert runtime["allocated_cpu_cores"] == runtime["available_cpu_count"] == 4
    assert runtime["allocated_host_memory_mib"] == 65536

    package_manifest = read_json(run / "package/package-manifest.json")
    assert (run / "package/package-manifest.json").read_bytes() == (delivery / "package-manifest.json").read_bytes()
    archived_files = 0
    unarchived_delivery_files = []
    for name, receipt in package_manifest["files"].items():
        local = delivery / name
        assert local.stat().st_size == receipt["bytes"] and digest(local) == receipt["sha256"]
        archived = run / "submitted.sbatch" if name == "task5_gpu_exact.sbatch" else run / "package" / name
        if archived.is_file():
            assert archived.read_bytes() == local.read_bytes()
            archived_files += 1
        else:
            unarchived_delivery_files.append(name)
    assert unarchived_delivery_files == ["local-validation.json"]
    assert (run / "package/delivery-runner.sh").read_bytes() == runner.read_bytes()
    wrapper = (run / "submitted.sbatch").read_text()
    embedded = wrapper.split("<<'GPU_PY'\n", 1)[1].split("\nGPU_PY\n", 1)[0] + "\n"
    assert embedded == (run / "task5_gpu_exact.py").read_text()
    assert digest(run / "task5_gpu_exact.py") == runtime["measurement_source_sha256"]
    assert digest(run / "task5_exact_full_module.py") == runtime["exact_module_sha256"]
    assert runtime["exact_module_sha256"] == "7037345db07b036466ca4e70246f489406d39fe6afe4eb50dfebfe91a76b7ee4"
    assert digest(run / "package/package-manifest.json") == runtime["delivery_manifest_sha256"]
    for relative, expected in runtime["source_hashes"].items():
        assert digest(run / "code" / relative) == expected
    source = read_json(run / "source-materialization.json")
    assert source["source_content_equivalent"] is True
    assert source["materialization_commit"] == source["content_reference_commit"]
    assert (run / "checkout-head.txt").read_text().strip() == source["materialization_commit"]
    for relative, expected in source["expected_git_blob_sha1"].items():
        path = (run / "g3_search_snapshot.py" if relative == "geocache/index/g3_search.py"
                else run / "expected-checksums.sha256" if relative == "scripts/pace/checksums.sha256"
                else run / "code" / relative)
        content = path.read_bytes()
        assert hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest() == expected

    self_test = read_json(run / "gpu-self-test.json")
    cases = self_test["checks"]
    expected_cases = {(kind, size, depth) for kind in ("all_equal", "mixed_integer_ties", "negative_padding")
                      for size in (1, 2, 64) for depth in (20, 220)}
    assert self_test["status"] == "passed" and len(cases) == 18
    assert {(row["case"], row["batch_size"], row["depth"]) for row in cases} == expected_cases
    assert all(row["passed"] and row["cpu_faiss_same_scores"] for row in cases)
    assert all(row["case"] == "mixed_integer_ties" and row["depth"] == 220
               for row in cases if not row["cpu_faiss_same_tie_order"])
    sanity = read_json(run / "gpu-search/sanity.json")
    assert sanity["queries"] == sanity["top1_row_agreement"] == 64
    assert math.isfinite(sanity["top1_score_max_abs_difference"])

    records = list(csv.DictReader(io.StringIO(accounting.read_text()), delimiter="|"))
    top = [r for r in records if "." not in r["JobIDRaw"]]
    batch = [r for r in records if r["JobIDRaw"].endswith(".batch")]
    assert len(top) == len(batch) == 1
    top, batch = top[0], batch[0]
    assert all(r["State"] == "COMPLETED" and r["ExitCode"] == "0:0" for r in records)
    elapsed = int(top["ElapsedRaw"])
    cpus = int(top["AllocCPUS"])
    assert cpus == 4 and int(batch["ElapsedRaw"]) == elapsed
    assert "gres/gpu:a40=1" in top["AllocTRES"] and "mem=64G" in top["AllocTRES"]
    assert batch["MaxRSS"].endswith("K")
    batch_rss_bytes = int(batch["MaxRSS"][:-1]) * 1024

    memory = lines(run / "sampled-memory.jsonl")
    memory_summary = read_json(run / "sampled-memory-summary.json")
    assert summary["memory_sampling"] == memory_summary
    assert memory_summary["successful_samples"] == len(memory) == 1541
    assert memory_summary["failed_samples"] == 0 and memory_summary["sampler_stopped"] is True
    assert not (run / "sampled-memory-errors.jsonl").exists()
    keys = ("device_used_bytes", "torch_allocated_bytes", "torch_reserved_bytes", "parent_process_rss_bytes")
    for key in keys:
        assert memory_summary["sampled_max_bytes"][key] == max(row[key] for row in memory)
    assert all(row["device_used_bytes"] == row["device_total_bytes"] - row["device_free_bytes"] for row in memory)
    assert all(row["device_total_bytes"] == runtime["gpu_total_bytes"] for row in memory)
    assert all(isinstance(row[key], int) and row[key] >= 0 for row in memory for key in keys)
    elapsed_samples = [row["elapsed_s"] for row in memory]
    assert all(math.isfinite(x) for x in elapsed_samples)
    gaps = [b-a for a,b in zip(elapsed_samples, elapsed_samples[1:])]
    assert min(gaps) > 0
    assert set(row["phase"] for row in memory) == {"search", "embedding"}
    first_embedding = next(i for i,row in enumerate(memory) if row["phase"] == "embedding")
    assert all(row["phase"] == "search" for row in memory[:first_embedding])
    assert all(row["phase"] == "embedding" for row in memory[first_embedding:])
    per_phase = {}
    for phase in ("search", "embedding"):
        subset = [row for row in memory if row["phase"] == phase]
        per_phase[phase] = {
            "samples": len(subset), "first_sample_s": subset[0]["elapsed_s"],
            "last_sample_s": subset[-1]["elapsed_s"],
            "sampled_max_bytes": {key: max(row[key] for row in subset) for key in keys},
            "sampled_lifetime_main_process_peak_rss_bytes": max(row["process_lifetime_peak_rss_bytes"] for row in subset)}
    conditions = lines(run / "embedding/conditions.jsonl")
    assert len(conditions) == summary["phases"]["embedding"]["conditions"] == 54
    embedding_numerical = audit_embedding_numerical_receipts(run, conditions)
    for key in ("torch_peak_allocated_bytes", "torch_peak_reserved_bytes"):
        per_phase["embedding"][key + "_max_over_conditions"] = max(row["gpu_memory"][key] for row in conditions)
    per_phase["search"]["end_of_phase_cuda_counters"] = summary["phases"]["search"]["gpu_memory_peak"]

    index_load = read_json(run / "gpu-search/index-load.json")
    assert index_load["header"]["dimension"] == 2304 and index_load["header"]["ntotal"] == 4122119
    assert index_load["dtype"] == "float32" and sum(index_load["valid_rows"]) == 4122119
    assert index_load["chunks"] == 8 and index_load["chunk_rows"] == 524288
    assert index_load["padded_rows"] == 8 * 524288 - 4122119
    assert index_load["payload_bytes"] == 4122119 * 2304 * 4
    assert index_load["workspace_headroom_bytes"] == 4 * 2**30
    assert index_load["gpu_memory_after_load"]["device_free_bytes"] > index_load["workspace_headroom_bytes"]
    metadata = read_json(run / "gpu-search/metadata-load.json")
    model = read_json(run / "embedding/model-load.json")
    expected_assets = dict(line.split(maxsplit=1)[::-1]
                           for line in (run / "expected-checksums.sha256").read_text().splitlines()
                           if line.strip())
    assert index_load["sha256"] == expected_assets["g3/g3.index"]
    assert metadata["sha256"] == expected_assets["mp16pro/metadata/MP16_Pro_filtered.csv"]
    cache = read_json(run / "embedding/cache-validation.json")
    assert cache["all_sha256_match"] is True and cache["files_checked"] == 8
    return {
        "audit_status": "passed_scoped_runtime_provenance_and_memory_checks",
        "measurement_complete": True,
        "scheduler": {"state": top["State"], "exit_code": top["ExitCode"],
            "elapsed_s": elapsed, "allocated_cpu_cores": cpus, "allocated_gpu_count": 1,
            "allocated_host_memory_gib": 64, "allocated_gpu_hours": elapsed/3600,
            "allocated_cpu_core_hours": elapsed*cpus/3600,
            "scheduler_reported_total_cpu_s": cpu_seconds(top["TotalCPU"]),
            "batch_max_rss_bytes_assuming_kib_suffix": batch_rss_bytes},
        "runtime": {key: runtime[key] for key in ("python", "packages", "torch_cuda_build", "gpu", "gpu_total_bytes",
            "cpu_model", "available_cpu_count", "matmul_tf32", "cudnn_tf32", "float32_matmul_precision",
            "main_torch_threads", "embedding_loader_workers")},
        "provenance": {"delivered_package_files_checked": len(package_manifest["files"]),
            "archived_package_files_matching_delivery": archived_files,
            "not_archived_but_available_and_hash_verified_in_delivery": unarchived_delivery_files,
            "source_git_objects_checked": len(source["expected_git_blob_sha1"]),
            "runtime_source_files_checked": len(runtime["source_hashes"]),
            "executed_program_matches_submitted_embedded_program": True,
            "delivery_runner_bytes": runner.stat().st_size, "delivery_runner_sha256": digest(runner),
            "executed_wrapper_sha256": digest(run / "submitted.sbatch"),
            "executed_program_sha256": runtime["measurement_source_sha256"],
            "unchanged_exact_helper_sha256": runtime["exact_module_sha256"],
            "package_manifest_sha256": runtime["delivery_manifest_sha256"]},
        "gpu_correctness_checks": {"synthetic_cases": len(cases), "synthetic_all_passed": True,
            "synthetic_faiss_tie_order_differences": sum(not row["cpu_faiss_same_tie_order"] for row in cases),
            "synthetic_faiss_score_differences": 0, "real_query_sanity": sanity},
        "embedding_numerical_receipts": embedding_numerical,
        "wall_boundaries_s": {"allocation": elapsed, "main": summary["main_wall_s"],
            "search_phase": summary["phases"]["search"]["wall_s"],
            "embedding_phase": summary["phases"]["embedding"]["wall_s"],
            "index_hash": index_load["index_hash_wall_s"], "index_load": index_load["device_load_wall_s"],
            "metadata_hash": metadata["hash_wall_s"], "metadata_load": metadata["load_wall_s"],
            "embedding_model_load": model["wall_s"], "clip_cache_hash": cache["wall_s"]},
        "memory": {"successful_samples": len(memory), "failed_samples": 0,
            "declared_interval_s": memory_summary["interval_s"], "actual_gap_median_s": statistics.median(gaps),
            "actual_gap_mean_s": statistics.mean(gaps), "actual_gap_max_s": max(gaps),
            "gaps_above_2s": sum(gap > 2 for gap in gaps), "per_phase": per_phase},
        "index": {key: index_load[key] for key in ("chunks", "chunk_rows", "padded_rows", "payload_bytes",
            "workspace_headroom_bytes", "norm_squared_max_abs_deviation", "load_cache_state")},
        "large_asset_receipts": {"index_and_metadata_recorded_hashes_match_pinned_receipt": True,
            "clip_cache_files_checked_on_compute_node": cache["files_checked"],
            "clip_cache_bytes_hashed_on_compute_node": cache["bytes_hashed"],
            "clip_cache_all_recorded_hashes_match": cache["all_sha256_match"]},
        "limitations": [
            "No new benchmark, PACE access or GPU code execution was performed by this audit.",
            "Large corpus/model/image payloads are excluded from the archive; their content hashes were checked by executed code, not independently recomputed from those absent bytes here.",
            "Eighteen synthetic CUDA cases are distinct from 54 measured conditions in each phase.",
            "Synthetic tie-order differences from FAISS are diagnostic; deterministic independent oracle passed.",
            "The 64-query sanity check is not full-study numerical or routing equivalence.",
            "Embedding receipt flags and the exact executed FP32/allclose predicate were verified; newly computed output vectors are absent, so their comparisons were not independently replayed.",
            "Memory peaks from periodic samples are lower bounds; sampling starts after initial GPU self-tests.",
            "Parent RSS excludes worker RSS; Slurm batch MaxRSS has a different scheduler scope.",
            "The memory sampler waited one second after each sample, so intervals were not exactly one second.",
            "Index device load follows a full hash scan and is not a cold-storage measurement.",
            "Search and embedding ran separately; combined index/model/VLM residency is unmeasured.",
            "Allocated GPU time is not active GPU compute time. Reported TotalCPU is separate scheduler accounting.",
            "The archive omits local-validation.json, but its intact delivered copy matches the manifest; no PACE rerun is needed."
        ]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--delivery", required=True, type=Path)
    parser.add_argument("--runner", required=True, type=Path)
    parser.add_argument("--accounting", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = audit(args.run, args.delivery, args.runner, args.accounting)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print("PASS runtime/provenance/accounting/memory audit")


if __name__ == "__main__":
    main()
