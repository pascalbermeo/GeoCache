"""Reproduce Task 5 scientific tables/figures from audited private evidence.

No model, FAISS index, GPU, cluster operation or archived source execution occurs.
The cost model uses measured stage walls and declared resource-slot assumptions;
it is not measured end-to-end latency, actual PACE billing or active GPU time.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re

import numpy as np


DATASETS = ("im2gps3k", "yfcc4k")
SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
SEARCH_VALUES = {"hnsw": (32, 64, 128, 256, 512), "ivfpq": (1, 4, 16, 64, 256)}
ANN_JOBS = {"hnsw": "7171465", "ivfpq": "7171481"}
BUILD_JOBS = {"hnsw": "7164448", "ivfpq": "7164449"}
E_PHASES = ("prepare_s", "host_to_device_s", "model_s", "device_to_host_s")
R_PHASES = ("search_s", "exclusion_s", "metadata_s", "signals_s", "score_s", "route_s")
RHOS = (0.0, 0.01, 0.05, 0.1)
REQUEST_HORIZONS = (None, 1000, 10000, 1000000)
AUDIT_NAMES = {"embedding": "embed-full-7162800-audit.json",
               "exact": "exact-full-7164446-audit.json",
               "builds": "ann-builds-7164448-7164449-audit.json",
               "ann": "ann-serve-7171465-7171481-audit.json",
               "vlm": "vlm-full-7163423-audit.json"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Bundle:
    """Read only named, manifest-hashed small files from an already audited bundle."""
    def __init__(self, root):
        self.root = Path(root)
        manifest_path = self.root / "collection/manifest.json"
        require(not manifest_path.is_symlink(), "Manifest cannot be a symlink")
        data = manifest_path.read_bytes()
        self.manifest_sha256 = digest(data)
        self.manifest = json.loads(data)
        self.reads = {}

    def read(self, name):
        relative = Path(name)
        require(not relative.is_absolute() and relative.parts and ".." not in relative.parts,
                "Unsafe evidence path")
        path = self.root
        for part in relative.parts:
            path /= part
            require(not path.is_symlink(), "Evidence cannot use symlinks")
        info = self.manifest["files"].get(relative.as_posix())
        require(info is not None and path.is_file(), "Required hashed evidence missing")
        require(path.stat().st_size == info["bytes"] <= 128 * 1024 ** 2, "Evidence size differs")
        data = path.read_bytes()
        require(digest(data) == info["sha256"], "Evidence hash differs")
        self.reads[relative.as_posix()] = info["sha256"]
        return data

    def js(self, name):
        return json.loads(self.read(name))

    def rows(self, name):
        return [json.loads(line) for line in self.read(name).splitlines() if line.strip()]


def pooled(records, phases):
    require(bool(records), "Cannot pool an empty workload")
    n = sum(r["count"] for r in records)
    wall = sum(r["batch_wall_s"] for r in records)
    require(n > 0 and math.isfinite(wall) and wall > 0, "Invalid measured workload")
    result = {"measured_batches": len(records), "query_executions": n,
              "sum_batch_wall_s": wall, "amortized_batch_wall_s_per_query": wall / n,
              "queries_per_s": n / wall,
              "batch_wall_p50_s": float(np.percentile([r["batch_wall_s"] for r in records], 50)),
              "batch_wall_p95_s": float(np.percentile([r["batch_wall_s"] for r in records], 95))}
    for key in phases:
        result[key + "_per_query"] = sum(r[key] for r in records) / n
    result["instrumentation_other_s_per_query"] = wall / n - sum(result[k + "_per_query"] for k in phases)
    for key in ("missing_deep_slots", "incomplete_filtered_queries", "norm_incompatible_queries"):
        result[key] = sum(r.get(key, 0) for r in records)
    return result


def matched_rows(records, selected, size, embedding=False):
    """Select the exact VLM256 prefix while checking every saved timing-batch identity."""
    offset_key, rows_key = ("offset", "query_rows") if embedding else ("sample_offset", "manifest_rows")
    candidates = [r for r in records if r["batch_size"] == size]
    require(len(selected) == 512 and len(set(selected)) == 512, "Expected 512 unique timing rows")
    require(len(candidates) == REPEATS[size] * 512 // size, "Timing workload count differs")
    seen = set()
    for row in candidates:
        offset, repeat = row[offset_key], row["repeat"]
        require(type(offset) is int and 0 <= offset < 512 and offset % size == 0,
                "Invalid sample offset")
        require(type(repeat) is int and 0 <= repeat < REPEATS[size], "Invalid repeat")
        require(row["count"] == size and row[rows_key] == selected[offset:offset + size],
                "Timing batch is not aligned with the matched sample")
        require((repeat, offset) not in seen, "Duplicate timing batch")
        seen.add((repeat, offset))
    matched = [r for r in candidates if r[offset_key] < 256]
    require(sum(r["count"] for r in matched) == 256 * REPEATS[size], "Matched count differs")
    return matched


def cpu_seconds(value):
    days, clock = (value.split("-", 1) if "-" in value else ("0", value))
    parts = [float(x) for x in clock.split(":")]
    require(1 <= len(parts) <= 3, "Invalid CPU time")
    return float(days) * 86400 + sum(x * 60 ** power for power, x in enumerate(reversed(parts)))


def memory_bytes(value):
    match = re.fullmatch(r"([0-9.]+)([KMGT]?)", value)
    require(match is not None, "Invalid scheduler memory")
    return int(float(match.group(1)) * 1024 ** {"": 0, "K": 1, "M": 2, "G": 3, "T": 4}[match.group(2)])


def allocation(bundle, job, stage):
    text = bundle.read("collection/sacct.txt").decode().split("\nSTDERR:")[0]
    rows = list(csv.DictReader(io.StringIO(text), delimiter="|"))
    main = [r for r in rows if r["JobIDRaw"] == job]
    batch = [r for r in rows if r["JobIDRaw"] == job + ".batch"]
    require(len(main) == len(batch) == 1, "Unique allocation and batch rows required")
    row, step = main[0], batch[0]
    require(row["State"] == step["State"] == "COMPLETED" and row["ExitCode"] == step["ExitCode"] == "0:0",
            "Job did not complete successfully")
    elapsed, cores = int(row["ElapsedRaw"]), int(row["AllocCPUS"])
    tres = dict(item.split("=", 1) for item in row["AllocTRES"].split(","))
    gpus = int(tres.get("gres/gpu", "0"))  # Do not double count generic and typed GPU TRES.
    require(int(row["CPUTimeRAW"]) == elapsed * cores, "CPU allocation arithmetic differs")
    return {"stage": stage, "job_id": job, "elapsed_s": elapsed, "allocated_cpu_cores": cores,
            "allocated_gpus": gpus, "allocated_cpu_core_s": elapsed * cores,
            "allocated_gpu_s": elapsed * gpus, "reported_cpu_execution_s": cpu_seconds(row["TotalCPU"]),
            "requested_host_memory_bytes": memory_bytes(tres["mem"]),
            "slurm_batch_maxrss_bytes": memory_bytes(step["MaxRSS"]),
            "active_gpu_s": None}


def cost_model(e, r, vb, vs, h, rho, startup_e=0.0, startup_cpu=0.0,
               startup_vlm=0.0, build_core_s=0.0, session_queries=None, rebuild_queries=None):
    """Normalized GPU-slot seconds; rho is core-second price / GPU-second price.

    Charge only measured active-stage WALL durations at declared slot sizes,
    assuming unused resources can be released/reassigned. Dedicated idle capacity
    and model-switch/co-residency costs are not measured by this model.
    """
    vals = (e, r, vb, vs, rho, startup_e, startup_cpu, startup_vlm, build_core_s)
    require(all(math.isfinite(x) and x >= 0 for x in vals) and vb > 0 and vs > 0 and 0 <= h < 1,
            "Invalid cost inputs")
    for horizon in (session_queries, rebuild_queries):
        require(horizon is None or (type(horizon) is int and horizon > 0), "Invalid amortization horizon")
    inv_session = 0.0 if session_queries is None else 1 / session_queries
    inv_rebuild = 0.0 if rebuild_queries is None else 1 / rebuild_queries
    baseline_gpu = vb + startup_vlm * inv_session
    baseline_cpu = 8 * baseline_gpu
    geo_gpu = e + vs + (startup_e + startup_vlm) * inv_session
    geo_cpu = (4 * (e + startup_e * inv_session) + 16 * (r + startup_cpu * inv_session)
               + 8 * (vs + startup_vlm * inv_session) + build_core_s * inv_rebuild)
    baseline = baseline_gpu + rho * baseline_cpu
    geo = geo_gpu + rho * geo_cpu
    fixed = ((1 + 4 * rho) * (e + startup_e * inv_session)
             + 16 * rho * (r + startup_cpu * inv_session) + rho * build_core_s * inv_rebuild)
    conditional = (1 + 8 * rho) * vs / (1 - h)
    h_star = 1 - ((1 + 8 * rho) * vb - fixed) / conditional
    return {"rho_cpu_core_price_per_gpu_price": rho,
            "session_queries": session_queries, "rebuild_queries": rebuild_queries,
            "baseline_gpu_slot_s_per_query": baseline_gpu, "baseline_cpu_core_slot_s_per_query": baseline_cpu,
            "geocache_gpu_slot_s_per_query": geo_gpu, "geocache_cpu_core_slot_s_per_query": geo_cpu,
            "baseline_normalized_cost": baseline, "geocache_normalized_cost": geo,
            "modeled_saving_fraction": 1 - geo / baseline,
            "formal_h_star": h_star,
            "h_star_interpretation": ("nonpositive_formal_threshold" if h_star <= 0 else
                "unattainable_under_fixed_conditional_cost" if h_star > 1 else "fixed_conditional_cost_projection"),
            "conditional_vlm_s_per_escalated_query": vs / (1 - h),
            "conditional_to_baseline_vlm_time_ratio": vs / (1 - h) / vb,
            "equal_vlm_cost_assumed": False}


def write_csv(path, rows):
    require(bool(rows), "Empty report table")
    names = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)


def prepare(roots, audit_dir):
    audits, identities = {}, {}
    for name, filename in AUDIT_NAMES.items():
        data = (Path(audit_dir) / filename).read_bytes()
        audits[name] = json.loads(data)
        require(str(audits[name].get("status", "")).startswith("passed"), "Required audit has not passed")
        identities[filename] = digest(data)
    bundles = {name: Bundle(root) for name, root in roots.items()}
    eb, xb, ab, vb, bb = (bundles[k] for k in ("embedding", "exact", "ann", "vlm", "builds"))
    ep, xp, vp = ("results/task5/embed-full-7162800/", "results/task5/exact-full-7164446/",
                  "results/task5/vlm-full-7163423/")
    selection = vb.js(vp + "selection.json")["datasets"]
    vlm = vb.js(vp + "summary.json")
    vlm_start = vb.js(vp + "startup.json")
    require(vlm["measurement_complete"] is True and vlm["all_recorded_responses_valid"] is True,
            "VLM measurements not complete and valid")
    paired = {(r["dataset"], r["client_group_size"]): r for r in vlm["paired_workloads"]}
    exact_inputs = xb.js(xp + "inputs.json")["datasets"]
    component, matched, full_recall, resources = [], [], [], []
    stages = {}
    for dataset in DATASETS:
        es = eb.js(ep + dataset + "/selection.json")
        xs = exact_inputs[dataset]
        require(es["timing_rows"] == xs["timing_rows"] and es["query_ids"] == xs["query_ids"],
                "Embedding and exact sample identity differs")
        selected = xs["timing_rows"]
        images = selection[dataset]["images"]
        require([v["manifest_row"] for v in images] == selected[:256] and
                [v["filename"] for v in images] == [xs["query_ids"][i] for i in selected[:256]],
                "VLM256 is not the exact/embedding timing prefix")
        require(sum(v["frozen_route"] == "retrieval" for v in images) / 256
                == selection[dataset]["sample_retrieval_coverage"], "VLM coverage differs")
        erows, xrows = eb.rows(ep + dataset + "/batches.jsonl"), xb.rows(xp + dataset + "/batches.jsonl")
        for size in SIZES:
            e = pooled(matched_rows(erows, selected, size, embedding=True), E_PHASES)
            x = pooled(matched_rows(xrows, selected, size), R_PHASES)
            stages[(dataset, "embedding", 0, size)] = e
            stages[(dataset, "exact", 0, size)] = x
            for kind, values, phases in (("embedding", erows, E_PHASES), ("exact", xrows, R_PHASES)):
                component.append({"dataset": dataset, "component": kind, "search_value": 0,
                    "batch_size": size, "unique_queries": 512, "repeats": REPEATS[size],
                    **pooled([r for r in values if r["batch_size"] == size], phases)})
    raw_ann = {}
    for kind, job in ANN_JOBS.items():
        prefix = "results/task5/ann-serve-full-" + kind + "-" + job + "/"
        raw_ann[kind] = {key: ab.js(prefix + key + ".json") for key in
                         ("summary", "inputs", "index-load", "metadata-load", "saved-index")}
        require(raw_ann[kind]["inputs"]["datasets"] == exact_inputs, "ANN/exact input identity differs")
        for row in raw_ann[kind]["summary"]["full_population"]:
            recall = row["recall"]
            full_recall.append({"index": kind, "search_value": row["search_value"], "dataset": row["dataset"],
                "full_queries": row["queries"], "reference_batch_size": 64,
                "raw_search_depth": 20 if row["dataset"] == "im2gps3k" else 220,
                "raw_deep_recall": recall["raw_deep"]["recall"],
                "filtered_top20_recall": recall["filtered_top20"]["recall"],
                "filtered_top1_agreement": recall["filtered_top20"]["top1_matches"] / row["queries"],
                "missing_deep_slots": row["missing_deep_slots"],
                "incomplete_filtered_queries": row["incomplete_filtered_queries"],
                "norm_incompatible_queries": row["norm_incompatible_queries"],
                "accuracy_claim": False})
        for dataset in DATASETS:
            for value in SEARCH_VALUES[kind]:
                rows = ab.rows(prefix + "search-%d/%s/batches.jsonl" % (value, dataset))
                for size in SIZES:
                    stages[(dataset, kind, value, size)] = pooled(
                        matched_rows(rows, exact_inputs[dataset]["timing_rows"], size), R_PHASES)
                    component.append({"dataset": dataset, "component": kind, "search_value": value,
                        "batch_size": size, "unique_queries": 512, "repeats": REPEATS[size],
                        **pooled([r for r in rows if r["batch_size"] == size], R_PHASES)})
    for (dataset, kind, value, size), r in stages.items():
        if kind == "embedding":
            continue
        pair = paired[(dataset, size)]
        require(pair["matched_workloads_complete"] is True and pair["equal_vlm_cost_assumed"] is False,
                "VLM matched workload incomplete")
        e = stages[(dataset, "embedding", 0, size)]
        vb_wall, vs_wall = (pair["baseline_group_wall_s_per_original_query"],
                            pair["escalated_group_wall_s_per_original_query"])
        matched.append({"dataset": dataset, "index": kind, "search_value": value,
            "embedding_search_batch_size": size, "vlm_client_concurrency_cap": size,
            "matched_unique_queries": 256, "retrieval_repeats": REPEATS[size], "vlm_repeats": 4,
            "sample_retrieval_coverage": pair["sample_retrieval_coverage"],
            "embedding_s_per_query": e["amortized_batch_wall_s_per_query"],
            "retrieval_s_per_query": r["amortized_batch_wall_s_per_query"],
            "search_only_s_per_query": r["search_s_per_query"],
            "downstream_s_per_query": r["amortized_batch_wall_s_per_query"] - r["search_s_per_query"],
            "baseline_vlm_group_s_per_original_query": vb_wall,
            "escalated_vlm_group_s_per_original_query": vs_wall,
            "summed_stage_wall_s_per_query": e["amortized_batch_wall_s_per_query"]
                + r["amortized_batch_wall_s_per_query"] + vs_wall,
            "norm_incompatible_executions": r["norm_incompatible_queries"],
            "cost_scope": "matched_exact_sample" if kind == "exact" else "hypothetical_unchanged_exact_routes_and_VLM_workload",
            "measured_end_to_end": False, "accuracy_claim": False})
    ledger = [allocation(eb, "7162800", "embedding"), allocation(xb, "7164446", "exact_search"),
              allocation(bb, "7164448", "hnsw_build_and_reload"),
              allocation(bb, "7164449", "ivfpq_build_and_reload"),
              allocation(ab, "7171465", "hnsw_serving"), allocation(ab, "7171481", "ivfpq_serving"),
              allocation(vb, "7163423", "vlm_timing")]
    startup_e = audits["embedding"]["timings"]["preflight_wall_s"] + audits["embedding"]["timings"]["model_load_wall_s"]
    xload = audits["exact"]["load"]
    startup_cpu = {"exact": sum(xload[k] for k in
        ("source_hash_wall_s", "load_wall_s", "metadata_hash_wall_s", "metadata_load_wall_s"))}
    startup_v = sum(vlm_start[k] for k in
                    ("client_preflight_wall_s", "model_environment_validation_wall_s", "server_ready_wall_s"))
    startup = [{"component": "embedding", "recorded_startup_wall_s": startup_e,
                "cpu_cores": 4, "gpus": 1, "scope": "preflight plus model load; excludes imports and unrecorded gaps"},
               {"component": "exact", "recorded_startup_wall_s": startup_cpu["exact"],
                "cpu_cores": 16, "gpus": 0, "scope": "index hash/load plus metadata hash/load; excludes other startup"},
               {"component": "vlm_shared", "recorded_startup_wall_s": startup_v,
                "cpu_cores": 8, "gpus": 1, "scope": "client preflight plus validation plus server ready; shared by both model scenarios"}]
    resources.append({"index": "exact", "serialized_bytes": 37989448749,
        "build_wall_s": None, "training_wall_s": None, "build_allocation_cpu_core_s": 0,
        "serving_load_wall_s": xload["load_wall_s"],
        "serving_loaded_rss_bytes": xload["memory_after_load_before_metadata"]["rss_bytes"],
        "serving_lifetime_peak_rss_bytes": xload["memory_end"]["process_lifetime_peak_rss_bytes"],
        "serving_slurm_batch_maxrss_bytes": audits["exact"]["scheduler"]["batch_max_rss_bytes"],
        "build_slurm_batch_maxrss_bytes": None})
    for kind in ANN_JOBS:
        load, metadata = raw_ann[kind]["index-load"], raw_ann[kind]["metadata-load"]
        startup_cpu[kind] = load["hash"]["wall_s"] + load["load"]["wall_s"] + metadata["hash_wall_s"] + metadata["load_wall_s"]
        startup.append({"component": kind, "recorded_startup_wall_s": startup_cpu[kind], "cpu_cores": 16,
            "gpus": 0, "scope": "index hash/load plus metadata hash/load; excludes other startup"})
        build = audits["builds"]["indexes"][kind]
        serving_allocation = next(r for r in ledger if r["stage"] == kind + "_serving")
        resources.append({"index": kind, "serialized_bytes": build["serialized_bytes"],
            "build_wall_s": build["build"]["build_scope_wall_s"],
            "training_wall_s": build["build"]["phases"].get("train", {}).get("wall_s", 0),
            "build_allocation_cpu_core_s": build["scheduler"]["allocated_cpu_core_seconds"],
            "serving_load_wall_s": load["load"]["wall_s"],
            "serving_loaded_rss_bytes": load["memory_after_load_before_inputs"]["rss_bytes"],
            "serving_lifetime_peak_rss_bytes": raw_ann[kind]["summary"]["memory_end"]["process_lifetime_peak_rss_bytes"],
            "serving_slurm_batch_maxrss_bytes": serving_allocation["slurm_batch_maxrss_bytes"],
            "build_slurm_batch_maxrss_bytes": build["scheduler"]["batch_max_rss_bytes"]})
    costs = []
    for row in matched:
        kind = row["index"]
        build_core = 0 if kind == "exact" else audits["builds"]["indexes"][kind]["scheduler"]["allocated_cpu_core_seconds"]
        for rho in RHOS:
            for horizon in REQUEST_HORIZONS:
                result = cost_model(row["embedding_s_per_query"], row["retrieval_s_per_query"],
                    row["baseline_vlm_group_s_per_original_query"], row["escalated_vlm_group_s_per_original_query"],
                    row["sample_retrieval_coverage"], rho, startup_e, startup_cpu[kind], startup_v,
                    build_core, horizon, horizon)
                costs.append({"dataset": row["dataset"], "index": kind, "search_value": row["search_value"],
                    "batch_and_concurrency": row["embedding_search_batch_size"], "scope": row["cost_scope"],
                    "observed_sample_coverage": row["sample_retrieval_coverage"], **result})
    vlm_rows = [{key: row[key] for key in ("dataset", "workload", "client_group_size", "measured_requests",
                  "timed_groups", "sum_group_wall_s", "request_client_wall_p50_s", "request_client_wall_p95_s",
                  "group_wall_p50_s", "group_wall_p95_s", "amortized_group_wall_s_per_request",
                  "valid_requests_per_s", "invalid_responses", "requests_with_retries",
                  "total_prompt_tokens", "total_completion_tokens")} for row in vlm["conditions"]]
    memory = []
    for key in ("max_recorded_python_rss_bytes", "max_recorded_python_lifetime_peak_rss_bytes",
                "max_recorded_cuda_peak_allocated_bytes", "max_recorded_cuda_peak_reserved_bytes"):
        memory.append({"component": "embedding", "metric": key,
            "bytes": audits["embedding"]["memory"][key],
            "scope": "recorded process or PyTorch allocator maximum; not device-wide sampled memory"})
    for window in ("all_samples", "server_startup", "client_window"):
        cell = audits["vlm"]["memory"][window]
        memory.extend([
            {"component": "vlm", "metric": "max_sampled_gpu_device_memory_used", "window": window,
             "bytes": int(cell["max_sampled_gpu_device_memory_used_mib"] * 1024 ** 2),
             "samples": cell["samples"], "scope": "one-second device-wide samples; not continuous peak"},
            {"component": "vlm", "metric": "max_sampled_server_tree_rss_sum", "window": window,
             "bytes": cell["max_sampled_server_tree_rss_sum_bytes"], "samples": cell["samples"],
             "scope": "sum of process RSS may double-count shared pages; not equivalent to Slurm MaxRSS"}])
    tables = {"component-timing.csv": component, "full-ann-recall.csv": full_recall,
              "matched-service.csv": matched, "vlm-performance.csv": vlm_rows,
              "allocation-ledger.csv": ledger, "index-resources.csv": resources,
              "accelerator-memory.csv": memory,
              "startup-components.csv": startup,
              "exact-cost-sensitivity.csv": [r for r in costs if r["index"] == "exact"],
              "ann-hypothetical-cost-sensitivity.csv": [r for r in costs if r["index"] != "exact"]}
    provenance = {name: {"manifest_sha256": bundle.manifest_sha256, "read_payload_sha256": bundle.reads}
                  for name, bundle in bundles.items()}
    return tables, {"audit_files_sha256": identities, "evidence": provenance}


def figures(out, tables):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    matplotlib.rcParams.update({"font.size": 10, "svg.hashsalt": "geocache-task5-final-study"})
    colors = {"im2gps3k": "#1764ab", "yfcc4k": "#0b8c75", "hnsw": "#1764ab", "ivfpq": "#b35b16"}
    labels = {"im2gps3k": "Im2GPS3k", "yfcc4k": "YFCC4k"}
    def style(ax):
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=.2)
    def save(fig, name, note):
        fig.text(.5, .02, note, ha="center", fontsize=9)
        fig.tight_layout(rect=(0, .075, 1, .93))
        fig.savefig(out / name, metadata={"Date": None, "Creator": "GeoCache Task 5 scientific report"})
        plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for ax, dataset in zip(axes, DATASETS):
        for kind, value, label in (("embedding", 0, "Embedding"), ("exact", 0, "Exact total"),
                                   ("hnsw", 512, "HNSW ef=512 total"), ("ivfpq", 256, "IVF-PQ nprobe=256 total")):
            rows = [r for r in tables["component-timing.csv"] if r["dataset"] == dataset
                    and r["component"] == kind and r["search_value"] == value]
            ax.plot([r["batch_size"] for r in rows], [1000*r["amortized_batch_wall_s_per_query"] for r in rows],
                    marker="o", label=label)
        ax.set_xscale("log", base=2);ax.set_yscale("log");ax.set_xticks(SIZES, [str(s) for s in SIZES])
        ax.set_title(labels[dataset]);ax.set_xlabel("Batch size");ax.set_ylabel("Amortized stage wall (ms/query)");style(ax)
    axes[0].legend(fontsize=8, frameon=False)
    fig.suptitle("Component performance on the repeated 512-query samples")
    save(fig, "component-performance.svg", "Selected upper search settings shown; complete sweeps in CSV. Amortized time is not request latency.")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for ax, dataset in zip(axes, DATASETS):
        for kind in ("hnsw", "ivfpq"):
            recall = [r for r in tables["full-ann-recall.csv"] if r["dataset"] == dataset and r["index"] == kind]
            x, y = [], []
            for row in recall:
                timing = next(r for r in tables["component-timing.csv"] if r["dataset"] == dataset
                    and r["component"] == kind and r["search_value"] == row["search_value"] and r["batch_size"] == 64)
                x.append(timing["search_s_per_query"]*1000);y.append(row["filtered_top20_recall"]*100)
                label_offset = (-12, -13) if kind == "ivfpq" and row["search_value"] == 4 else (3, 5)
                ax.annotate(str(row["search_value"]), (x[-1], y[-1]), xytext=label_offset,
                            textcoords="offset points", fontsize=8)
            ax.plot(x, y, marker="o", color=colors[kind], label=kind.upper())
        ax.set_xscale("log");ax.set_ylim(0, 103);ax.set_title(labels[dataset]);style(ax)
        ax.set_xlabel("Search phase at batch 64 (ms/query)");ax.set_ylabel("Full-query filtered recall@20 (%)")
    axes[0].legend(frameon=False)
    fig.suptitle("ANN full-corpus recall / search-time tradeoff")
    save(fig, "ann-recall-tradeoff.svg", "Recall: all 2,997 / 4,536 queries. Timing: repeated 512-query samples. Neighbor recall is not geolocation accuracy.")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for dataset in DATASETS:
        for workload, line in (("baseline", "-"), ("escalated", "--")):
            rows = sorted([r for r in tables["vlm-performance.csv"] if r["dataset"] == dataset and r["workload"] == workload],
                          key=lambda r:r["client_group_size"])
            label=labels[dataset]+" "+workload
            axes[0].plot([r["client_group_size"] for r in rows], [r["valid_requests_per_s"] for r in rows], line,
                         marker="o", color=colors[dataset], label=label)
            axes[1].plot([r["client_group_size"] for r in rows], [r["request_client_wall_p95_s"] for r in rows], line,
                         marker="o", color=colors[dataset], label=label)
    for ax in axes:
        ax.set_xscale("log", base=2);ax.set_xticks(SIZES, [str(s) for s in SIZES]);ax.set_xlabel("Client concurrency cap");style(ax)
    axes[0].set_ylabel("Completed requests / second");axes[1].set_ylabel("Request latency p95 (seconds)")
    axes[0].legend(frameon=False, fontsize=8);fig.suptitle("VLM throughput and request latency are different measurements")
    save(fig, "vlm-performance.svg", "One A40; server max-num-seqs=12; prefix and multimodal processor caches disabled; matched baseline / escalated workloads.")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for ax, dataset in zip(axes, DATASETS):
        for size in (1, 8, 64):
            rows = [r for r in tables["exact-cost-sensitivity.csv"] if r["dataset"] == dataset
                    and r["batch_and_concurrency"] == size and r["session_queries"] is None]
            ax.plot([r["rho_cpu_core_price_per_gpu_price"] for r in rows], [100*r["modeled_saving_fraction"] for r in rows],
                    marker="o", label="Batch / cap %d"%size)
        ax.axhline(0, color="#333", linewidth=1);ax.set_title(labels[dataset]);style(ax)
        ax.set_xlabel("Illustrative CPU-core / GPU slot price ratio ρ");ax.set_ylabel("Modeled cost saving (%)")
    axes[0].legend(frameon=False);fig.suptitle("Exact retrieval: matched-sample steady-state cost sensitivity")
    save(fig, "exact-cost-sensitivity.svg", "Model from separately measured stages with elastic capacity. No actual tariff, dedicated-idle cost or end-to-end latency claim.")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for ax, dataset in zip(axes, DATASETS):
        for horizon, label in ((None,"Steady state"),(10000,"10,000 requests/session"),(1000000,"1,000,000 requests/session")):
            rows = [r for r in tables["exact-cost-sensitivity.csv"] if r["dataset"] == dataset
                    and r["batch_and_concurrency"] == 64 and r["session_queries"] == horizon]
            ax.plot([r["rho_cpu_core_price_per_gpu_price"] for r in rows], [100*r["formal_h_star"] for r in rows],
                    marker="o", label=label)
        coverage=next(r["observed_sample_coverage"] for r in tables["exact-cost-sensitivity.csv"] if r["dataset"]==dataset)
        ax.axhline(100*coverage,color="#222",linestyle="--",label="Observed sample coverage")
        ax.axhline(100,color="#888",linewidth=.7);ax.set_title(labels[dataset]);style(ax)
        ax.set_xlabel("Illustrative CPU-core / GPU slot price ratio ρ");ax.set_ylabel("Formal break-even coverage h* (%)")
    axes[0].legend(frameon=False,fontsize=8);fig.suptitle("Exact retrieval: formal coverage projection at batch / cap 64")
    save(fig, "exact-break-even.svg", "Conditional escalated VLM cost held fixed as coverage varies. Startup includes recorded components only; thresholds are not calibrated guarantees.")


README = """# Task 5 reproducible measurement report

These tables use audited evidence from seven completed full-study jobs. The
plots describe measurements; the cost tables are explicitly modeled stage costs.
No new model execution, calibration or accuracy evaluation is performed here.

## Reproduce

Use Python with NumPy and matplotlib, the five scientific audit JSONs under
`results/task5/`, and the safely extracted private evidence bundles. Keep raw
bundles outside GitHub. Use a new output directory; existing outputs are preserved.

```bash
python -m analysis.task5_full_report --embed-root EMBEDDING_BUNDLE --exact-root EXACT_BUNDLE --build-root BUILD_BUNDLE --ann-root ANN_SERVING_BUNDLE --vlm-root VLM_BUNDLE --out-dir NEW_OUTPUT_DIRECTORY
```

The five audit helpers must be run successfully before this report. Source audit
hashes and each raw payload read by this report are recorded in `report.json`.
Only scientific aggregates are exported; image IDs and private system data are
not copied. SVG figures are deterministic with date metadata omitted.

## Read the measurements

- `component-timing.csv`: all seven batch sizes, all ANN search settings, 512
  unique timing queries per dataset, repeated 3/3/3/3/3/4/8 times. Batch completion
  percentiles and amortized per-query durations are not concurrent request latency.
- `full-ann-recall.csv`: all 2,997 / 4,536 queries against the full 4,122,119-vector
  exact reference. YFCC uses depth 220 before actual exclusions. Recall measures
  neighbor agreement, not location accuracy. No ANN configuration is calibrated.
- `vlm-performance.csv`: separately measured baseline / nested escalated workloads
  across concurrency caps 1–64; server max-num-seqs remains 12. Client request
  latency differs from group-wall amortization and throughput.
- `matched-service.csv`: first 256 rows of the identical embedding/search sample,
  exactly matching VLM query identity. Embedding/search repeats differ from VLM's
  four repeats and execution orders differ; these are descriptive combinations
  of separate measurements, not a replay of an end-to-end system.
- `index-resources.csv`: build includes training; do not add training again.
  Storage, isolated loaded-process RSS, process lifetime peak and Slurm MaxRSS
  have distinct scopes. Hash scans warm files before load. CPU models differ
  between construction and serving; see the individual audit settings.
- `accelerator-memory.csv`: embedding process / PyTorch allocator peaks and VLM
  one-second device / server-process-tree samples retain their distinct scopes.
  Sampled maxima are not continuous peaks; summed process RSS can double-count
  shared pages. They are not directly comparable to scheduler MaxRSS.
- `allocation-ledger.csv`: actual whole-job elapsed × allocated cores / GPUs,
  with execution CPU and scheduler MaxRSS separately scoped. It includes warmups,
  references, checks, startup and writes. Do not add component/startup times to
  these totals. Allocated GPU seconds are not active GPU seconds. These seven jobs
  are the full-study ledger, excluding earlier setup, pilots and Tasks 2–4.

## Explicit cost basis

Let ρ be the price of one CPU-core-second divided by the price of one A40 GPU-
second. The illustrative values 0, .01, .05 and .1 are sensitivity scenarios,
not PACE prices or dollars. ρ=0 isolates GPU-slot cost and treats CPU as free.
Host RAM and storage are reported but unpriced. Normalized cost is GPU-slot
seconds + ρ × CPU-core-slot seconds, assuming capacity can be released or
reassigned outside each measured stage. Dedicated idle GPU/CPU time, model
switching, co-residency and production orchestration are unmeasured and excluded.

E and R are matched embedding and complete retrieval-stage wall per original
query. Vb and Vs are measured baseline and escalated VLM group-wall per original
query, respectively. Stage resource slots match the experiments: embedding one
GPU + four cores, VLM one GPU + eight cores, retrieval sixteen CPU cores.

    baseline = (1 + 8ρ) Vb
    GeoCache = (1 + 4ρ) E + 16ρ R + (1 + 8ρ) Vs

`exact-cost-sensitivity.csv` is the primary matched-sample model. The ANN table
is hypothetical: it holds exact-sample routing coverage and VLM workload fixed
while substituting ANN measured retrieval time. It is not realized ANN-based
system saving or a claim of maintained accuracy. Incompatible ANN diagnostic
signals would also condition downstream timings; counts are retained.

For finite horizons, embedding preflight/model-load and index/metadata hash/load
components are charged once per session. These omit imports and other unrecorded
startup work, and the embedding preflight includes full-manifest validations.
Shared VLM preflight/validation/server-ready components are charged equally to
both scenarios; they cancel from the difference but remain in both cost totals.
ANN construction is charged using the entire measured build/reload CPU allocation
once per index rebuild. The CSV grid sets requests/session = requests/rebuild
to the same illustrative horizon (1,000 / 10,000 / 1,000,000); the function allows
them to differ. Blank horizons mean the steady-state limit. No corpus-embedding
construction cost is known; the existing source index is a shared sunk input.

Using observed sample coverage h, conditional VLM cost is Ve=(1+8ρ)Vs/(1-h).
For retrieval cost Rcost including incremental startup/build amortization:

    h* = 1 - ((1+8ρ)Vb - Rcost) / Ve

This projection holds conditional Ve fixed as coverage varies; no equal-VLM-cost
assumption is used. It is not a fitted coverage/accuracy frontier. Negative
formal thresholds and thresholds above 100% are retained and labeled rather than
clamped. A negative formal threshold is not evidence of saving at h=0: changing
coverage changes the conditional workload, whose cost has not been measured.
Direct costs at the observed matched h are the primary comparison.

Fresh exact full-population outputs differ from frozen Task 4 evidence. The
matched timing/VLM subsets retain routing membership, which supports these cost
samples, not unchanged coordinates, accuracy, or full-population savings.
"""


def build_report(roots, audit_dir, out_dir, make_figures=True):
    out = Path(out_dir)
    if out.exists():
        raise FileExistsError("Use a new report output directory; existing outputs are preserved")
    tables, provenance = prepare(roots, audit_dir)
    out.mkdir(parents=True)
    for filename, rows in tables.items():
        write_csv(out / filename, rows)
    if make_figures:
        figures(out, tables)
    (out / "README.md").write_text(README)
    report = {"status": "complete_with_explicit_model_limits", "source_audits": provenance["audit_files_sha256"],
        "private_evidence_identities": provenance["evidence"],
        "cost_basis": {"unit": "GPU-slot seconds plus rho times CPU-core-slot seconds",
            "rho_scenarios": list(RHOS), "actual_prices_used": False, "ram_storage_priced": False,
            "service_capacity": "elastic/reassignable stage slots; dedicated idle/model switching excluded",
            "h_star": "fixed conditional VLM cost projection; no calibration or equal-cost claim",
            "session_and_rebuild_request_horizons": list(REQUEST_HORIZONS),
            "startup_scope": "recorded components only, shared VLM startup equal in both scenarios",
            "ann_scope": "hypothetical fixed exact routes and VLM workload, not realized savings"},
        "matched_unique_queries_per_dataset": 256, "timing_unique_queries_per_dataset": 512,
        "full_recall_queries": {"im2gps3k": 2997, "yfcc4k": 4536},
        "observed_ledger_totals": {key: sum(row[key] for row in tables["allocation-ledger.csv"])
            for key in ("allocated_cpu_core_s", "allocated_gpu_s", "reported_cpu_execution_s")},
        "table_rows": {name: len(rows) for name, rows in tables.items()},
        "files_sha256": {p.name: digest(p.read_bytes()) for p in sorted(out.iterdir())}}
    with (out / "report.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return tables, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("embed", "exact", "build", "ann", "vlm"):
        parser.add_argument("--" + name + "-root", type=Path, required=True)
    parser.add_argument("--audit-dir", type=Path, default=Path("results/task5"))
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    roots = {"embedding": args.embed_root, "exact": args.exact_root, "builds": args.build_root,
             "ann": args.ann_root, "vlm": args.vlm_root}
    _, report = build_report(roots, args.audit_dir, args.out_dir)
    print("TASK5 REPORT COMPLETE", json.dumps(report["table_rows"], sort_keys=True))


if __name__ == "__main__":
    main()
