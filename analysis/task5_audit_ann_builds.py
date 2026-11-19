"""Audit privately extracted full ANN build evidence; never load FAISS indexes.

Only explicitly selected scientific fields are exported. Raw logs, quota,
account/node names, filesystem paths and timestamps remain in the private bundle.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

JOBS = {"hnsw": "7164448", "ivfpq": "7164449"}
SOURCE_COMMIT = "e491aaf5a466e613f0843c33d5b276bd1029dbb8"
SOURCE_SHA = "e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861"
SOURCE_BYTES = 37989448749
SOURCE_HASHES = {
    "submitted.sbatch": "5c639bb3c73cbdfd592039e9540f2386776fe326395127142e75c1470f2bb4a4",
    "ann_build_full.py": "725520a2d8e6d044d0b8aeb634560ea632b8740d4dd2ae222d0fd86a873b84d4",
    "ann_snapshot.py": "10beb6c944a15ae0841faab88827097ea69a163597601b6ce2ff2e016df52c07",
    "expected-checksums.sha256": "a98eeebbccc8dae30db364bab6c9f97672cca84b6b7e439627101e8d9013a44b",
}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def close(actual, expected, label):
    require(math.isfinite(actual) and math.isfinite(expected)
            and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-8), label)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def safe_file(root, name):
    relative = Path(name)
    require(relative.parts and not relative.is_absolute() and ".." not in relative.parts,
            "Unsafe evidence path")
    result = Path(root)
    for part in relative.parts:
        result = result / part
        require(not result.is_symlink(), "Evidence symlink")
    require(result.is_file() and result.stat().st_size <= 16 * 1024 ** 2, "Missing/oversized evidence")
    return result


def read_json(path):
    return json.loads(Path(path).read_text())


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def memory(value):
    keys = ("rss_bytes", "process_peak_rss_bytes")
    require(all(type(value[k]) is int and value[k] > 0 for k in keys), "Invalid memory counter")
    # /proc VmRSS and getrusage are distinct, non-atomic counters: do not require
    # the recorded peak to exceed the contemporaneous RSS by a few pages.
    return {k: value[k] for k in keys}


def phase(value):
    require(value["status"] == "passed", "Failed phase")
    for key in ("wall_s", "process_cpu_s"):
        require(type(value[key]) in (int, float) and math.isfinite(value[key]) and value[key] >= 0,
                "Invalid phase timer")
    return {"wall_s": value["wall_s"], "process_cpu_s": value["process_cpu_s"],
            "memory_before": memory(value["memory_before"]), "memory_after": memory(value["memory_after"])}


def expected_config(kind):
    return {"kind": kind, "source_rows": 4122119, "dimension": 2304,
            "chunk_size": 10000, "seed": 20261118, "hnsw_m": 32,
            "ef_construction": 100, "nlist": 4096, "pq_m": 96, "nbits": 8,
            "train_size": 262144, "roundtrip_queries": 16, "roundtrip_k": 20,
            "roundtrip_search_value": 128 if kind == "hnsw" else 32}


def validate_chunks(chunks, phases, build, kind):
    require(len(chunks) == build["chunk_count"] == 413, "Chunk count differs")
    prefix = ["source_hash", "source_load", "ann_create"]
    if kind == "ivfpq":
        prefix += ["training_sample", "train"]
    expected = prefix + [name for _ in chunks for name in ("reconstruct_chunk", "add_chunk")]
    expected += ["index_write", "index_hash"]
    require([p["phase"] for p in phases] == expected, "Build phase order/count differs")
    for record in phases:
        phase(record)
    for name in prefix + ["index_write", "index_hash"]:
        require(next(p for p in phases if p["phase"] == name) == build[name], "Phase/summary differs")
    for n, chunk in enumerate(chunks):
        offset, count = n * 10000, min(10000, 4122119 - n * 10000)
        require(chunk["offset"] == offset and chunk["count"] == count, "Chunk coverage/order differs")
        memory(chunk["memory_after_chunk_release"])
        for which, label in enumerate(("reconstruct", "add")):
            record = phases[len(prefix) + n * 2 + which]
            require(record["offset"] == offset and record["count"] == count, "Phase chunk identity differs")
            for suffix, field in (("wall_s", "wall_s"), ("process_cpu_s", "process_cpu_s")):
                close(chunk[label + "_" + suffix], record[field], "Chunk/phase timer differs")
        for key in ("validation_wall_s", "validation_process_cpu_s"):
            require(math.isfinite(chunk[key]) and chunk[key] >= 0, "Invalid validation timer")
    for key in ("add_wall_s", "add_process_cpu_s", "reconstruct_wall_s"):
        close(sum(c[key] for c in chunks), build[key], "Build aggregate differs: " + key)
    totals = {key: sum(c[key] for c in chunks) for key in (
        "reconstruct_wall_s", "reconstruct_process_cpu_s", "validation_wall_s",
        "validation_process_cpu_s", "add_wall_s", "add_process_cpu_s")}
    inside = build["ann_create"]["wall_s"] + sum(totals[k] for k in
        ("reconstruct_wall_s", "validation_wall_s", "add_wall_s"))
    if kind == "ivfpq":
        inside += build["training_sample"]["wall_s"] + build["train"]["wall_s"]
    overall = build["build_wall_s_including_sample_reconstruction_validation_and_record_writes"]
    require(math.isfinite(overall) and overall >= inside, "Build timer excludes recorded work")
    total = build["total_build_process_wall_s_after_imports"]
    enclosed = overall + sum(build[k]["wall_s"] for k in ("source_hash", "source_load", "index_write", "index_hash"))
    require(math.isfinite(total) and total >= enclosed, "Build-process timer excludes recorded work")
    return {"chunks": len(chunks), "rows_added": sum(c["count"] for c in chunks),
            "phase_records": len(phases), **totals, "build_scope_wall_s": overall,
            "build_scope_other_wall_s": overall - inside,
            "total_build_process_wall_s_after_imports": total,
            "build_process_other_wall_s": total - enclosed}


def validate_arrays(folder, storage, kind):
    q = np.load(folder / "roundtrip-queries.npy", allow_pickle=False)
    require(q.shape == (16, 2304) and q.dtype == np.float32 and np.isfinite(q).all(), "Invalid serialization queries")
    norms = np.linalg.norm(q.reshape(16, 3, 768), axis=2)
    require(np.allclose(norms, 1, atol=1e-4, rtol=1e-4), "Invalid serialization-query block norms")
    with np.load(folder / "roundtrip-reference.npz", allow_pickle=False) as z:
        require(set(z.files) == {"scores", "rows", "source_rows"}, "Unexpected serialization fields")
        scores, rows, source = z["scores"], z["rows"], z["source_rows"]
        require(scores.shape == rows.shape == (16, 20) and scores.dtype == np.float32
                and rows.dtype == np.int64 and np.isfinite(scores).all(), "Invalid serialization results")
        require(np.all((rows >= 0) & (rows < 4122119)) and all(len(set(row)) == 20 for row in rows),
                "Invalid serialization neighbor IDs")
        require(np.all(scores[:, 1:] <= scores[:, :-1] + 1e-6), "Serialization scores are not descending")
        require(source.dtype == np.int64 and np.array_equal(source, np.linspace(0, 4122118, 16, dtype=np.int64)),
                "Serialization source rows differ")
    result = {"query_rows": 16, "neighbors_per_query": 20,
              "max_query_block_norm_error": float(np.max(np.abs(norms - 1))),
              "scope": "Corpus-vector serialization consistency only; not evaluation-query recall"}
    training = storage["training"]
    if kind == "ivfpq":
        ids = np.load(folder / "training-source-rows.npy", allow_pickle=False)
        expected = np.sort(np.random.default_rng(20261118).choice(4122119, 262144, replace=False)).astype(np.int64)
        require(ids.dtype == np.int64 and np.array_equal(ids, expected), "IVF training source-row selection differs")
        require(training["trained"] is True and training["rows"] == 262144 and training["seed"] == 20261118
                and training["row_ids_file"] == "training-source-rows.npy"
                and training["training_array_bytes"] == 262144 * 2304 * 4, "IVF training receipt differs")
        clustering = {}
        for name, niter, spherical in (("coarse", 10, True), ("pq", 25, False)):
            expected = {"niter": niter, "nredo": 1, "min_points_per_centroid": 39,
                        "max_points_per_centroid": 256, "seed": 20261118, "spherical": spherical}
            require(training["clustering"][name] == expected, "Clustering settings differ")
            clustering[name] = expected
        result["training"] = {"rows_passed_to_train": len(ids), "selection_reproduced": True,
            "selection_audit_numpy": np.__version__, "training_array_bytes": training["training_array_bytes"],
            "row_ids_sha256": training["row_ids_sha256"], "clustering": clustering,
            "scope": "Corpus rows only; FAISS may internally subsample individual clustering stages"}
    else:
        require(training["trained"] is False, "Unexpected HNSW training")
        result["training"] = {"required": False}
    return result


def cpu_seconds(value):
    parts = value.split(":")
    require(len(parts) == 3, "Unexpected CPU duration")
    h, m, s = map(float, parts)
    require(h >= 0 and 0 <= m < 60 and 0 <= s < 60, "Invalid CPU duration")
    return 3600 * h + 60 * m + s


def accounting(root, kind, job):
    text = (root / "collection/sacct.txt").read_text().split("\nSTDERR:", 1)[0]
    rows = list(csv.DictReader(io.StringIO(text), delimiter="|"))
    selected = [r for r in rows if r["JobIDRaw"] in (job, job + ".batch", job + ".extern")]
    require(len(selected) == 3 and len({r["JobIDRaw"] for r in selected}) == 3, "Missing/duplicate scheduler rows")
    require(all(r["State"] == "COMPLETED" and r["ExitCode"] == "0:0" for r in selected), "Scheduler failure")
    records = {r["JobIDRaw"]: r for r in selected}
    top, batch = records[job], records[job + ".batch"]
    elapsed = int(top["ElapsedRaw"])
    require(int(batch["ElapsedRaw"]) == elapsed and int(top["AllocCPUS"]) == 16, "Scheduler allocation differs")
    require(int(top["CPUTimeRAW"]) == elapsed * 16, "Allocated CPU accounting differs")
    memory_kib = (192 if kind == "hnsw" else 64) * 1024 ** 2
    require(top["ReqMem"] == str(memory_kib) + "K", "Requested memory differs")
    tres = dict(item.split("=", 1) for item in top["AllocTRES"].split(","))
    require(tres.get("cpu") == "16" and tres.get("mem") == top["ReqMem"]
            and not any("gpu" in key for key in tres), "Allocated resources differ")
    require(batch["MaxRSS"].endswith("K"), "Unexpected MaxRSS units")
    return {"status": "COMPLETED", "exit_code": "0:0", "elapsed_s": elapsed,
            "allocated_cpu_cores": 16, "allocated_cpu_core_seconds": elapsed * 16,
            "reported_total_cpu_s": cpu_seconds(top["TotalCPU"]),
            "requested_host_memory_bytes": memory_kib * 1024,
            "batch_max_rss_bytes": int(batch["MaxRSS"][:-1]) * 1024,
            "scope": "Top-level allocation and TotalCPU counted once; batch MaxRSS is separately scoped accounting"}


def audit(root):
    root = Path(root)
    manifest = read_json(safe_file(root, "collection/manifest.json"))
    require(manifest["jobs"] == JOBS and len(manifest["files"]) == 39, "Collection membership differs")
    names = ("submitted.sbatch", "ann_build_full.py", "ann_snapshot.py", "expected-checksums.sha256",
             "inputs.json", "build-start.json", "index.json", "roundtrip-queries.npy", "roundtrip-reference.npz",
             "completed.json", "completed.txt", "build/summary.json", "build/phases.jsonl", "build/chunks.jsonl",
             "reload/summary.json", "reload/phases.jsonl")
    expected_files = {"collection/" + name for name in
        ("task5_collect_ann_builds.sh", "sacct.txt", "quota.txt", "PRIVATE-EVIDENCE.txt")}
    for kind, job in JOBS.items():
        prefix = "results/task5/ann-build-full-" + kind + "-" + job + "/"
        expected_files.update(prefix + name for name in names)
        expected_files.add("task5-ann-build-full-" + job + ".out")
        if kind == "ivfpq":
            expected_files.add(prefix + "training-source-rows.npy")
    require(set(manifest["files"]) == expected_files, "Unexpected collection files")
    for name, expected in manifest["files"].items():
        p = safe_file(root, name)
        require(p.stat().st_size == expected["bytes"] and digest(p) == expected["sha256"], "Payload hash differs")
    require(digest(root / "collection/task5_collect_ann_builds.sh") ==
            "a38bb9e5759667d8b69e96462b429e0b7ca457d584b60440226d38d5a4a5f116", "Collector source differs")
    require(manifest["diagnostics"]["sacct"]["status"] == "ok", "Accounting collection failed")
    result = {"status": "passed", "source_commit": SOURCE_COMMIT, "source_index_sha256": SOURCE_SHA,
              "source_index_bytes": SOURCE_BYTES, "source_rows": 4122119, "dimension": 2304,
              "verified_payload_hashes": len(manifest["files"]), "source_files_sha256": SOURCE_HASHES,
              "indexes": {}, "limits": [
                  "Large ANN/source indexes are excluded: current payload hashes and source reconstructions cannot be recomputed here",
                  "Build/reload identities and serialization success are supported by verified executed code and receipts",
                  "Serialization queries do not establish evaluation-query recall, geolocation accuracy or serving throughput",
                  "Hash scans warm filesystem cache; recorded loads are not cold-storage benchmarks",
                  "Process RSS/high-water and Slurm batch MaxRSS have distinct scopes; allocated core-seconds are not active CPU time",
                  "This audit establishes no full-system cost saving or break-even coverage"]}
    query_hashes = []
    for kind, job in JOBS.items():
        folder = root / ("results/task5/ann-build-full-" + kind + "-" + job)
        runtime, started, storage, build, reload, completed = [read_json(folder / name) for name in
            ("inputs.json", "build-start.json", "index.json", "build/summary.json", "reload/summary.json", "completed.json")]
        config = expected_config(kind)
        require(all(v["config"] == config for v in (runtime, started, storage, build, reload)), "Configuration differs")
        require(all(v["status"] == "passed" for v in (build, reload, completed))
                and completed["kind"] == kind and started["status"] == "in_progress", "Completion receipts differ")
        require(build["storage"] == storage and storage["filename"] == "index.faiss"
                and storage["source_sha256"] == runtime["source_sha256"] == SOURCE_SHA
                and storage["source_bytes"] == runtime["source_bytes"] == SOURCE_BYTES
                and runtime["source_commit"] == SOURCE_COMMIT, "Source/storage identity differs")
        require(runtime["source_files_sha256"] == SOURCE_HASHES and storage["helper_sha256"] == SOURCE_HASHES["ann_build_full.py"],
                "Executed source identity differs")
        for name, expected in SOURCE_HASHES.items():
            require(digest(folder / name) == expected, "Executed source hash differs")
        require(runtime["python"] == "3.9.23" and runtime["faiss"] == "1.13.0" and runtime["numpy"] == "1.26.4"
                and runtime["omp_threads"] == runtime["available_cpu_count"] == 16
                and runtime["blas_threads_requested"] == 1, "Runtime/thread settings differ")
        require(runtime["requested_allocation"]["cpus"] == 16
                and runtime["requested_allocation"]["host_memory_mib"] == (192 if kind == "hnsw" else 64) * 1024
                and runtime["requested_allocation"]["wall_cap_s"] == 28800, "Runtime allocation differs")
        for name, key in (("roundtrip-queries.npy", "roundtrip_queries_sha256"),
                          ("roundtrip-reference.npz", "roundtrip_reference_sha256")):
            require(digest(folder / name) == storage[key], "Serialization array hash differs")
        if kind == "ivfpq":
            require(digest(folder / "training-source-rows.npy") == storage["training"]["row_ids_sha256"], "Training rows hash differs")
        query_hashes.append(storage["roundtrip_queries_sha256"])
        require(storage["sha256"] == reload["index_sha256"] == completed["index_sha256"]
                == manifest["retained_indexes"][kind]["recorded_sha256"]
                and storage["serialized_bytes"] == manifest["retained_indexes"][kind]["bytes"], "Recorded ANN identity differs")
        require(len(storage["sha256"]) == 64 and all(c in "0123456789abcdef" for c in storage["sha256"])
                and type(storage["serialized_bytes"]) is int and storage["serialized_bytes"] > 0, "Invalid ANN storage identity")
        marker = "TASK5 FULL ANN BUILD COMPLETE"
        require((folder / "completed.txt").read_text().strip() == marker
                and marker + " " + kind in (root / ("task5-ann-build-full-" + job + ".out")).read_text().splitlines(),
                "Completion marker missing")
        chunks, build_phases = read_jsonl(folder / "build/chunks.jsonl"), read_jsonl(folder / "build/phases.jsonl")
        totals = validate_chunks(chunks, build_phases, build, kind)
        require(build["memory_end"]["process_peak_rss_bytes"] >= max(
            m["process_peak_rss_bytes"] for m in
            [p[key] for p in build_phases for key in ("memory_before", "memory_after")]
            + [c["memory_after_chunk_release"] for c in chunks]), "Build lifetime peak differs")
        arrays = validate_arrays(folder, storage, kind)
        phases = read_jsonl(folder / "reload/phases.jsonl")
        require([p["phase"] for p in phases] == ["index_hash", "ann_load", "serialization_check_search"], "Reload phase order differs")
        require(phases == [reload["index_hash"], reload["ann_load"], reload["serialization_check"]["timing"]], "Reload phase records differ")
        require(reload["memory_before_load"] == reload["ann_load"]["memory_before"], "Reload baseline memory differs")
        require(reload["memory_end"]["process_peak_rss_bytes"] >= max(
            p[key]["process_peak_rss_bytes"] for p in phases for key in ("memory_before", "memory_after")),
            "Reload lifetime peak differs")
        check = reload["serialization_check"]
        require(reload["source_index_loaded"] is False and check["same_rows"] is True and check["scores_consistent"] is True
                and check["max_absolute_score_difference"] == 0.0 and check["atol"] == 1e-6 and check["rtol"] == 1e-5,
                "Fresh-process serialization check differs")
        sched = accounting(root, kind, job)
        require(totals["total_build_process_wall_s_after_imports"] + sum(p["wall_s"] for p in phases) <= sched["elapsed_s"],
                "Measured stages exceed scheduler wall time")
        selected_config = {k: config[k] for k in (("hnsw_m", "ef_construction", "seed") if kind == "hnsw"
                           else ("nlist", "pq_m", "nbits", "train_size", "seed"))}
        result["indexes"][kind] = {"job_id": job, "configuration": selected_config,
            "runtime": {k: runtime[k] for k in ("python", "faiss", "numpy", "cpu_model", "omp_threads", "blas_threads_requested", "faiss_compile_options", "distance_compute_blas_threshold")},
            "recorded_index_sha256": storage["sha256"], "serialized_bytes": storage["serialized_bytes"],
            "build": {**totals, "phases": {k: phase(build[k]) for k in
                ("source_hash", "source_load", "ann_create", "training_sample", "train", "index_write", "index_hash") if build[k] is not None},
                "source_loaded_memory": memory(build["source_loaded_memory"]), "memory_end": memory(build["memory_end"])},
            "reload": {"phases": {p["phase"]: phase(p) for p in phases},
                "memory_before_load": memory(reload["memory_before_load"]),
                "memory_after_load_before_queries": memory(reload["memory_after_load_before_queries"]),
                "memory_end": memory(reload["memory_end"]), "source_index_loaded": False,
                "serialization_ids_and_scores_consistent": True, "serialization_max_abs_score_difference": 0.0,
                "serialization_search_value": config["roundtrip_search_value"]},
            "arrays": arrays, "scheduler": sched}
    require(len(set(query_hashes)) == 1, "Serialization queries differ across indexes")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="Privately extracted collector archive")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.bundle)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("TASK5 FULL ANN BUILD EVIDENCE AUDIT PASSED")


if __name__ == "__main__":
    main()
