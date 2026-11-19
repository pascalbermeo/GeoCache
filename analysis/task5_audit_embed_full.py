"""Audit a privately extracted full embedding bundle without loading G3 or CUDA.

The output is a scientific-field allowlist. Raw logs, quota, paths, timestamps,
account/node/device identities and image filenames are not copied into it.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np


JOB = "7162800"
FOLDER = Path("results/task5/embed-full-" + JOB)
SOURCE_COMMIT = "e491aaf5a466e613f0843c33d5b276bd1029dbb8"
SCRIPT_SHA256 = "49ab0df54c3172d51ed1b174de4f51bedd80b3217b2f36e6d3e3fd77b20e70c0"
DATASETS = {"im2gps3k": 2997, "yfcc4k": 4536}
SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
PHASES = ("prepare_s", "host_to_device_s", "model_s", "device_to_host_s")
PARTS = ("decode_rgb_s", "processor_stack_s", "prepare_other_s")
PACKAGES = {"numpy": "1.26.4", "faiss-cpu": "1.13.0", "torch": "2.1.1+cu121",
            "transformers": "4.42.0", "pandas": "2.3.3", "Pillow": "11.3.0"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(actual, expected, label, atol=1e-9, rtol=1e-9):
    require(math.isfinite(actual) and math.isfinite(expected)
            and math.isclose(actual, expected, abs_tol=atol, rel_tol=rtol),
            "Numeric mismatch: " + label)


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def safe_file(root, relative):
    relative = Path(relative)
    require(not relative.is_absolute() and relative.parts
            and not any(part in {".", ".."} for part in relative.parts), "Unsafe evidence path")
    path = root
    for part in relative.parts:
        path = path / part
        require(not path.is_symlink(), "Evidence symlink is not allowed")
    require(path.is_file(), "Required evidence is missing")
    return path


def read_json(path):
    return json.loads(Path(path).read_text())


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def validate_vectors(array, count):
    require(array.shape == (count, 2304) and array.dtype == np.float32,
            "Embedding shape/dtype differs")
    require(np.isfinite(array).all(), "Embedding contains nonfinite values")
    norms = np.linalg.norm(array.reshape(count, 3, 768), axis=2)
    require(np.allclose(norms, 1, atol=1e-4, rtol=1e-4), "Embedding block norms differ")
    return float(np.max(np.abs(norms - 1)))


def validate_timing(record):
    for key in PHASES + PARTS + ("batch_wall_s",):
        require(type(record[key]) in (int, float) and math.isfinite(record[key])
                and record[key] >= 0, "Invalid phase timer")
    require(record["batch_wall_s"] > 0, "Batch wall must be positive")
    close(sum(record[key] for key in PHASES), record["batch_wall_s"], "batch phase partition")
    close(sum(record[key] for key in PARTS), record["prepare_s"], "preparation phase partition")
    start, end = record["started_unix_ns"], record["finished_unix_ns"]
    require(type(start) is int and type(end) is int and 0 < start <= end,
            "Invalid wall-clock interval")
    # The Unix-clock envelope includes calls just outside the perf-counter timer.
    close((end - start) / 1e9, record["batch_wall_s"], "clock envelope", atol=0.01, rtol=1e-5)


def validate_memory(record):
    keys = ("rss_bytes", "process_peak_rss_bytes", "cuda_allocated_bytes",
            "cuda_reserved_bytes", "cuda_peak_allocated_bytes", "cuda_peak_reserved_bytes")
    require(all(type(record[key]) is int and record[key] >= 0 for key in keys), "Invalid memory record")
    require(record["process_peak_rss_bytes"] >= record["rss_bytes"], "RSS exceeds recorded peak")
    require(record["cuda_allocated_bytes"] <= record["cuda_reserved_bytes"]
            and record["cuda_allocated_bytes"] <= record["cuda_peak_allocated_bytes"]
            and record["cuda_reserved_bytes"] <= record["cuda_peak_reserved_bytes"]
            and record["cuda_peak_allocated_bytes"] <= record["cuda_peak_reserved_bytes"],
            "CUDA memory relationships differ")


def planned_conditions():
    plan = []
    for repeat in range(8):
        sizes = [size for size in SIZES if repeat < REPEATS[size]]
        if repeat % 2:
            sizes.reverse()
        shift = repeat % len(sizes)
        sizes = sizes[shift:] + sizes[:shift]
        for size in sizes:
            datasets = list(DATASETS)
            if (repeat + SIZES.index(size)) % 2:
                datasets.reverse()
            for dataset in datasets:
                plan.append({"condition": len(plan), "dataset": dataset,
                             "repeat": repeat, "batch_size": size})
    return plan


def selected_rows(dataset, names):
    def key(row):
        data = "20261118\n" + dataset + "\n" + names[row]
        return hashlib.sha256(data.encode()).hexdigest(), names[row]
    return sorted(range(len(names)), key=key)[:512]


def cpu_seconds(value):
    fields = [float(field) for field in value.split(":")]
    require(len(fields) in (2, 3) and all(v >= 0 for v in fields), "Invalid CPU time")
    return sum(number * 60 ** offset for offset, number in enumerate(reversed(fields)))


def audit(root, archive=None, sidecar=None):
    root = Path(root)
    folder = root / FOLDER
    transport = read_json(safe_file(root, "collection/manifest.json"))
    for name, expected in transport["files"].items():
        path = safe_file(root, name)
        require(path.stat().st_size == expected["bytes"] and digest(path) == expected["sha256"],
                "Collected payload hash/size mismatch")
    require(transport["job_id"] == JOB and not transport["optional_missing"], "Collection is incomplete")
    require(set(transport["required_files"]) <= set(transport["files"]), "Missing required collection member")
    require(len(transport["files"]) == 45, "Unexpected collection member count")
    archive_evidence = {"verified_payload_files": len(transport["files"])}
    if archive is not None:
        require(sidecar is not None, "Archive checksum sidecar is required")
        expected = Path(sidecar).read_text().split()
        actual = digest(archive)
        require(expected == [actual, Path(archive).name], "Outer archive checksum mismatch")
        archive_evidence.update(archive_sha256=actual, archive_bytes=Path(archive).stat().st_size)

    require(digest(folder / "submitted.sbatch") == SCRIPT_SHA256, "Submitted measurement script differs")
    submitted = (folder / "submitted.sbatch").read_text()
    embedded = submitted.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0] + "\n"
    require(embedded == (folder / "embed_full.py").read_text(), "Embedded measurement source differs")
    require((folder / "completed.txt").read_text().strip(), "Completion receipt is empty")
    require(not (folder / "failure.json").exists(), "Failure receipt is present")
    log = (root / ("task5-embed-full-" + JOB + ".out")).read_text()
    require("TASK5 FULL EMBEDDING COMPLETE" in log.splitlines(), "Completion marker is missing")
    runtime = read_json(folder / "runtime.json")
    summary = read_json(folder / "summary.json")
    study = read_json(folder / "study-manifest.json")
    provenance = read_json(folder / "provenance.json")
    require(summary["status"] == "passed" and summary["runtime"] == runtime, "Summary/runtime differs")
    require(runtime["packages"] == PACKAGES and runtime["python"] == "3.9.23"
            and runtime["source_commit"] == SOURCE_COMMIT and runtime["dtype"] == "float32"
            and runtime["gpu"] == "NVIDIA A40" and runtime["available_cpu_count"] == 4
            and runtime["threads"] == 4 and runtime["loader_workers"] == 0
            and runtime["offline"] is True and runtime["full_index_loaded"] is False
            and runtime["matmul_tf32"] is False and runtime["cudnn_tf32"] is True
            and runtime["cudnn_benchmark"] is False, "Frozen runtime settings differ")
    require(provenance["source_commit"] == SOURCE_COMMIT, "Source revision differs")
    for entry in provenance["files"].values():
        require(digest(safe_file(root, entry["relative_path"])) == entry["sha256"], "Provenance hash differs")
    pilot = root / "results/task5/embed-pilot-7159137"
    pilot_provenance = read_json(pilot / "provenance.json")
    require(provenance["g3_python_sources"] == pilot_provenance["g3_python_sources"], "G3 source manifest differs")
    require(digest(folder / "g3_search_snapshot.py") == pilot_provenance["files"]["embedding_source"]["sha256"],
            "Embedding source differs from verified pilot")
    require(read_json(root / "results/task5/g3-setup-7158725/runtime.json")["packages"] == PACKAGES
            and read_json(pilot / "runtime.json")["packages"] == PACKAGES, "Runtime receipt chain differs")
    checksums = {line.split(maxsplit=1)[1]: line.split(maxsplit=1)[0]
                 for line in (folder / "expected-checksums.sha256").read_text().splitlines()}
    require(provenance["checkpoint_sha256"] == checksums["g3/g3.pth"], "Checkpoint identity differs")
    staged = read_json(root / "results/task5/assets-7158886/completion.json")
    require(staged["all_assets_verified"] is True and staged["asset_count"] == 10
            and staged["g3_revision"] == "12d886fc2a1e59b3b52821acee193084420409cc"
            and staged["clip_revision"] == "32bd64288804d66eefd0ccbe215aa642df71cc41", "Asset staging identity differs")
    image_receipt = read_json(root / "data/task4-images-7147482/verified.json")
    pilot_selection = read_json(pilot / "selection.json")
    pilot_array = np.load(pilot / "E_g3_im2gps3k_pilot.npy", allow_pickle=False)
    validate_vectors(pilot_array, 64)
    for key, name in (("array_sha256", "E_g3_im2gps3k_pilot.npy"), ("summary_sha256", "summary.json"),
                      ("selection_sha256", "selection.json")):
        require(digest(pilot / name) == provenance["pilot_reference"][key], "Pilot reference hash differs")

    plan = planned_conditions()
    require(study["condition_plan"] == plan and study["batch_sizes"] == list(SIZES)
            and study["seed"] == 20261118 and study["generation_batch_size"] == 64
            and study["timing_sample_count_per_dataset"] == 512 and study["warmup_batches_per_condition"] == 2
            and study["repeats_by_batch_size"] == {str(k): v for k, v in REPEATS.items()}
            and study["consistency_atol"] == 5e-5 and study["consistency_rtol"] == 1e-4,
            "Study design differs")
    datasets, pooled, conditions, all_timing, memory_records = {}, [], [], [], []
    count_measured = count_warmup = measured_images = warmup_images = 0
    generation_total = measured_total = warmup_total = 0.0
    for dataset, count in DATASETS.items():
        directory = folder / dataset
        with (root / "data/g3" / (dataset + "_places365.csv")).open() as stream:
            names = [row["IMG_ID"] for row in csv.DictReader(stream)]
        selection = read_json(directory / "selection.json")
        manifest_hash = digest(root / "data/g3" / (dataset + "_places365.csv"))
        rows = selected_rows(dataset, names)
        require(len(names) == len(set(names)) == count and selection["query_ids"] == names
                and selection["manifest_sha256"] == manifest_hash == checksums["g3/" + dataset + "_places365.csv"]
                and image_receipt["manifests_sha256"][dataset] == manifest_hash
                and image_receipt[dataset] == count and selection["timing_rows"] == rows
                and selection["selection_uses_truth_or_route"] is False and selection["seed"] == 20261118,
                "Manifest/selection identity or sample order differs")
        require([item["filename"] for item in selection["images"]] == names
                and [item["manifest_row"] for item in selection["images"]] == list(range(count)),
                "Image receipt order differs")
        require(study["datasets"][dataset] == {"rows": count, "query_ids": names,
                "selection_sha256": digest(directory / "selection.json"), "timing_rows": rows}, "Study row binding differs")
        array_path = directory / ("E_g3_" + dataset + ".npy")
        array = np.load(array_path, mmap_mode="r", allow_pickle=False)
        norm_error = validate_vectors(array, count)
        generation = read_json(directory / "generation.json")
        generation_start = read_json(directory / "generation-start.json")
        require(generation_start["rows"] == count and generation_start["batch_size"] == 64
                and generation_start["array"] == array_path.name and generation_start["status"] == "in_progress",
                "Generation start receipt differs")
        require(generation == summary["generation"][dataset] and generation["status"] == "passed"
                and generation["rows"] == count and generation["dimension"] == 2304
                and generation["dtype"] == "float32" and generation["batch_size"] == 64
                and generation["array"] == array_path.name and generation["array_bytes"] == array_path.stat().st_size
                and generation["array_sha256"] == digest(array_path)
                and generation["selection_sha256"] == digest(directory / "selection.json"), "Generation receipt differs")
        pilot_difference = None
        if dataset == "im2gps3k":
            require(all([item[key] for item in selection["images"][:64]] ==
                        [item[key] for item in pilot_selection["images"]]
                        for key in ("manifest_row", "filename", "sha256")), "Pilot image bindings differ")
            pilot_difference = float(np.max(np.abs(array[:64] - pilot_array)))
            require(np.allclose(array[:64], pilot_array, atol=5e-5, rtol=1e-4), "Pilot embeddings disagree")
            require(generation["pilot_comparison"]["consistent"] is True, "Pilot consistency flag differs")
            close(pilot_difference, generation["pilot_comparison"]["max_abs_difference"], "pilot vector comparison")
        else:
            require(generation["pilot_comparison"] is None, "Unexpected YFCC pilot claim")
        generated = read_jsonl(directory / "generation-batches.jsonl")
        require(len(generated) == generation["batches"] == math.ceil(count / 64), "Generation batch count differs")
        for record, offset in zip(generated, range(0, count, 64)):
            require(record["dataset"] == dataset and record["offset"] == offset
                    and record["count"] == min(64, count - offset), "Generation coverage/tail differs")
            validate_timing(record)
            close(record["max_block_norm_error"], validate_vectors(array[offset:offset + record["count"]], record["count"]),
                  "generation norm receipt", atol=3e-7)
        close(generation["sum_batch_wall_s"], sum(r["batch_wall_s"] for r in generated), "generation batch wall")
        for key in PHASES + PARTS:
            close(generation["phase_sums"][key], sum(r[key] for r in generated), "generation " + key)
        require(generation["generation_wall_s"] >= generation["sum_batch_wall_s"], "Generation wall omits batch work")
        generation_total += generation["generation_wall_s"]
        all_timing.extend(generated)
        memory_records.append(generation["memory_end"])
        batches, warmups = read_jsonl(directory / "batches.jsonl"), read_jsonl(directory / "warmups.jsonl")
        reports = read_jsonl(directory / "conditions.jsonl")
        expected_plan = [item for item in plan if item["dataset"] == dataset]
        require(len(reports) == len(expected_plan), "Condition report count differs")
        require(len(batches) == 3104 and len(warmups) == 54, "Raw batch/warmup counts differ")
        for report, expected in zip(reports, expected_plan):
            require(all(report[key] == value for key, value in expected.items()), "Condition identity/order differs")
            size, condition = expected["batch_size"], expected["condition"]
            selected = [record for record in batches if record["condition"] == condition]
            warmed = [record for record in warmups if record["condition"] == condition]
            require(len(selected) == 512 // size and len(warmed) == 2, "Condition workload size differs")
            for phase_records, phase in ((warmed, "warmup"), (selected, "measured")):
                for index, record in enumerate(phase_records):
                    offset = index * size
                    require(all(record[key] == value for key, value in expected.items())
                            and record["query_rows"] == rows[offset:offset + size] and record["count"] == size
                            and record["consistent"] is True and 0 <= record["max_abs_difference"] <= 1.5e-4,
                            "Batch identity/row selection/consistency differs")
                    require(record["warmup"] == index if phase == "warmup" else record["offset"] == offset,
                            "Batch offset differs")
                    validate_timing(record)
            wall = sum(r["batch_wall_s"] for r in selected)
            require(report["consistent"] is True and report["measured_images"] == 512
                    and report["measured_batches"] == len(selected), "Condition workload report differs")
            for key, expected_value in (("sum_batch_wall_s", wall), ("amortized_wall_s_per_image", wall / 512),
                ("batch_wall_p50_s", float(np.median([r["batch_wall_s"] for r in selected]))),
                ("batch_wall_p95_s", float(np.percentile([r["batch_wall_s"] for r in selected], 95))),
                ("max_abs_difference_from_reference", max(r["max_abs_difference"] for r in selected))):
                close(report[key], expected_value, key)
            for key in PHASES + PARTS:
                close(report["phase_sums"][key], sum(r[key] for r in selected), "condition " + key)
            memory_records.extend((report["memory_baseline_after_warmup"], report["memory_end"]))
            conditions.append(report)
            all_timing.extend(warmed + selected)
        count_measured += len(batches)
        count_warmup += len(warmups)
        measured_images += sum(record["count"] for record in batches)
        warmup_images += sum(record["count"] for record in warmups)
        measured_total += sum(record["batch_wall_s"] for record in batches)
        warmup_total += sum(record["batch_wall_s"] for record in warmups)
        datasets[dataset] = {"rows": count, "dimension": 2304, "dtype": "float32",
            "array_sha256": digest(array_path), "selection_sha256": digest(directory / "selection.json"),
            "manifest_sha256": manifest_hash, "max_block_norm_error": norm_error,
            "pilot_max_abs_difference": pilot_difference, "generation_wall_s": generation["generation_wall_s"],
            "generation_batches": len(generated), "generation_image_executions": count,
            "timing_unique_images": 512}
        for size in SIZES:
            selected = [record for record in batches if record["batch_size"] == size]
            matching = [report for report in reports if report["batch_size"] == size]
            total = sum(record["batch_wall_s"] for record in selected)
            n = sum(record["count"] for record in selected)
            pooled.append({"dataset": dataset, "batch_size": size, "repeats": REPEATS[size],
                "measured_batches": len(selected), "image_executions": n, "unique_images": 512,
                "sum_batch_wall_s": total, "mean_batch_wall_s": total / len(selected),
                "batch_wall_p50_s": float(np.median([record["batch_wall_s"] for record in selected])),
                "batch_wall_p95_s": float(np.percentile([record["batch_wall_s"] for record in selected], 95)),
                "amortized_wall_s_per_image": total / n, "sequential_batch_images_per_s": n / total,
                "phase_sums": {key: sum(record[key] for record in selected) for key in PHASES + PARTS},
                "max_recorded_abs_difference_from_saved_E": max(record["max_abs_difference"] for record in selected),
                "max_recorded_cuda_allocated_bytes": max(report["memory_end"]["cuda_allocated_bytes"] for report in matching),
                "max_recorded_cuda_reserved_bytes": max(report["memory_end"]["cuda_reserved_bytes"] for report in matching),
                "cuda_peak_allocated_bytes": max(report["memory_end"]["cuda_peak_allocated_bytes"] for report in matching),
                "cuda_peak_reserved_bytes": max(report["memory_end"]["cuda_peak_reserved_bytes"] for report in matching)})
    conditions.sort(key=lambda item: item["condition"])
    require(summary["conditions"] == conditions and len(conditions) == 54, "Summary condition aggregation differs")
    require((count_measured, measured_images, count_warmup, warmup_images) == (6208, 27648, 108, 2932),
            "Overall execution accounting differs")
    ordered = sorted(all_timing, key=lambda item: item["started_unix_ns"])
    require(all(a["finished_unix_ns"] <= b["started_unix_ns"] for a, b in zip(ordered, ordered[1:])),
            "Sequential batch time intervals overlap")
    preflight, model = read_json(folder / "preflight.json"), read_json(folder / "model-load.json")
    require(preflight["status"] == "passed", "Preflight failed")
    memory_records.append(model["memory"])
    for record in memory_records:
        validate_memory(record)
        require(record["cuda_peak_reserved_bytes"] <= runtime["gpu_total_bytes"], "CUDA peak exceeds device memory")
    accounted = preflight["wall_s"] + model["wall_s"] + generation_total + measured_total + warmup_total
    require(summary["main_wall_s"] >= accounted, "Main wall omits timed work")
    sacct = (root / "collection/sacct.txt").read_text().split("\nSTDERR:")[0]
    accounting = {row["JobIDRaw"]: row for row in csv.DictReader(io.StringIO(sacct), delimiter="|")}
    require(all(accounting[key]["State"] == "COMPLETED" and accounting[key]["ExitCode"] == "0:0"
                for key in (JOB, JOB + ".batch", JOB + ".extern")), "Scheduler completion differs")
    job, batch = accounting[JOB], accounting[JOB + ".batch"]
    elapsed, cpus = int(job["ElapsedRaw"]), int(job["AllocCPUS"])
    require(elapsed == 1194 and cpus == 4 and int(job["CPUTimeRAW"]) == elapsed * cpus
            and elapsed >= summary["main_wall_s"] and job["ReqMem"] == "33554432K"
            and "gres/gpu:a40=1" in job["AllocTRES"], "Allocation accounting differs")
    require(batch["MaxRSS"].endswith("K"), "Expected scoped KiB accounting")
    return {"status": "passed", "job_id": JOB, "source_commit": SOURCE_COMMIT,
        "submitted_script_sha256": SCRIPT_SHA256, "transport": archive_evidence,
        "runtime": {key: runtime[key] for key in ("python", "packages", "torch_cuda_build", "gpu", "cpu_model",
                    "available_cpu_count", "dtype", "matmul_tf32", "cudnn_tf32", "cudnn_benchmark", "threads", "loader_workers")},
        "datasets": datasets, "measurement_counts": {"conditions": 54, "measured_batches": count_measured,
            "measured_image_executions": measured_images, "warmup_batches": count_warmup,
            "warmup_image_executions": warmup_images, "timing_unique_images": 1024},
        "timings": {"job_elapsed_s": elapsed, "main_wall_s": summary["main_wall_s"],
            "preflight_wall_s": preflight["wall_s"], "model_load_wall_s": model["wall_s"],
            "generation_wall_s": generation_total, "measured_batch_wall_s": measured_total,
            "warmup_batch_wall_s": warmup_total, "other_main_wall_s": summary["main_wall_s"] - accounted},
        "memory": {"max_recorded_python_rss_bytes": max(r["rss_bytes"] for r in memory_records),
            "max_recorded_python_lifetime_peak_rss_bytes": max(r["process_peak_rss_bytes"] for r in memory_records),
            "max_recorded_cuda_allocated_bytes": max(r["cuda_allocated_bytes"] for r in memory_records),
            "max_recorded_cuda_reserved_bytes": max(r["cuda_reserved_bytes"] for r in memory_records),
            "max_recorded_cuda_peak_allocated_bytes": max(r["cuda_peak_allocated_bytes"] for r in memory_records),
            "max_recorded_cuda_peak_reserved_bytes": max(r["cuda_peak_reserved_bytes"] for r in memory_records),
            "slurm_batch_max_rss_kib": int(batch["MaxRSS"][:-1])},
        "allocation": {"cpus": cpus, "gpus": 1, "host_memory_bytes": 32 * 1024 ** 3,
            "cpu_allocation_seconds": int(job["CPUTimeRAW"]), "gpu_allocation_seconds": elapsed,
            "reported_total_cpu_seconds": cpu_seconds(job["TotalCPU"]), "active_gpu_seconds": None},
        "pooled_measurements": pooled,
        "limitations": [
            "Archive and receipt hashes, full array values/order and timing aggregates were independently checked; no new G3 inference ran during audit",
            "Image/model payloads are excluded from the archive; their execution-time hash checks are supported by pinned code and recorded provenance, not independently rehashed here",
            "Timing outputs themselves were not saved; their repeated-vector consistency is recorded by the pinned executed script, not recomputed from GPU activations",
            "Repeated execution of fixed 512-image samples per dataset; not independent new images or cold-storage latency",
            "Preparation includes decode/processor/other parts; do not add parent and children",
            "Batch amortization and sequential throughput are distinct from serial request latency and concurrent throughput",
            "Generation and warmups include cold runtime effects and are excluded from measured batch throughput",
            "Python RSS, Slurm step MaxRSS and Torch allocator peaks have different scopes; Torch memory is not whole-device memory",
            "Allocated GPU seconds are not active GPU seconds; no combined CPU/GPU monetary cost is inferred",
            "No full-index search, routing reconciliation, end-to-end savings or new geolocation accuracy claim"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Privately extracted collection root")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--sha256", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.root, args.archive, args.sha256)
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("TASK5 FULL EMBEDDING AUDIT PASSED")


if __name__ == "__main__":
    main()
