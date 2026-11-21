"""Additive Task 6 CPU/GPU cost comparisons from published Task 5 aggregates.

Synthetic scenarios mix benchmark-homogeneous 256-image windows. They do not
resample individual pipeline timings or measure mixed-benchmark throughput.
Historical Task 5/6 artifacts are read only and are not replaced.
"""
import csv
import hashlib
import io
import json
import math
from pathlib import Path

from analysis.task5_gpu_report import cost_model
from analysis.task6_cost import verify_published_costs


DATASETS = ("im2gps3k", "yfcc4k")
SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
RHOS = (0.0, 0.01, 0.05, 0.1)
HORIZONS = (None, 1000, 10000, 1000000)
SHARES = (0.0, 0.25, 0.5, 0.75, 1.0)
PRIMARY = "pipelined_embedding_gpu_search"
VARIANTS = (PRIMARY, "sequential_embedding_gpu_search")
MODEL_FIELDS = ("embedding_prefix_s_per_query_including_iterator_launch",
                "embedding_sequential_s_per_query", "gpu_retrieval_s_per_query",
                "baseline_vlm_s_per_original_query", "escalated_vlm_s_per_original_query",
                "sample_retrieval_coverage")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(value, label, positive=False):
    try:
        result = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError("Invalid " + label) from error
    require(math.isfinite(result) and (result > 0 if positive else result >= 0),
            "Invalid " + label)
    return result


def integer(value, label):
    result = number(value, label)
    require(result == int(result), "Noninteger " + label)
    return int(result)


def close(actual, expected, label):
    try:
        actual = float(actual)
    except (TypeError, ValueError) as error:
        raise ValueError("Invalid " + label) from error
    require(math.isfinite(actual) and math.isclose(actual, expected, rel_tol=1e-11, abs_tol=1e-12),
            "Published value differs: " + label)


def unique(rows, key, label):
    result = {}
    for row in rows:
        identity = key(row)
        require(identity not in result, "Duplicate " + label)
        result[identity] = row
    return result


def benchmark_mixture(cells, im2_share, rho, horizon, startup):
    """Combine fixed benchmark window costs, recomputing conditional VLM cost.

Shares describe original-photo/request shares across homogeneous windows, not
interleaving within a batch. Startup is charged once per shared service session.
No image-independence assumption, resampling interval or throughput claim is made.
"""
    share = number(im2_share, "Im2 photo share")
    require(share <= 1 and set(cells) == set(DATASETS), "Invalid benchmark mixture")
    require(rho in RHOS and horizon in HORIZONS, "Undeclared price or session horizon")
    sizes = {integer(cells[name]["batch_size"], "batch size") for name in DATASETS}
    require(len(sizes) == 1 and sizes <= set(SIZES), "Mixture batch sizes differ")
    mixed = {"dataset": "synthetic_benchmark_windows", "batch_size": sizes.pop()}
    for field in MODEL_FIELDS:
        a = number(cells[DATASETS[0]][field], field, positive=field != "sample_retrieval_coverage")
        b = number(cells[DATASETS[1]][field], field, positive=field != "sample_retrieval_coverage")
        if field == "sample_retrieval_coverage":
            require(a < 1 and b < 1, "Mixture requires measured escalated workloads")
        mixed[field] = share * a + (1 - share) * b
    startup = {field: number(startup[field], "startup " + field) for field in
               ("gpu_search", "pipelined_embedding", "sequential_embedding", "vlm_shared")}
    result = cost_model(mixed, rho, horizon, startup, PRIMARY)
    return {"im2_photo_share": share, "yfcc_photographer_removed_photo_share": 1 - share,
            **result, "coverage_minus_h_star": mixed["sample_retrieval_coverage"] - result["formal_h_star"],
            "embedding_s_per_original_query": mixed[MODEL_FIELDS[0]],
            "gpu_retrieval_s_per_original_query": mixed["gpu_retrieval_s_per_query"],
            "baseline_vlm_s_per_original_query": mixed["baseline_vlm_s_per_original_query"],
            "escalated_vlm_s_per_original_query": mixed["escalated_vlm_s_per_original_query"],
            "positive_modeled_saving": result["modeled_saving_fraction"] > 0,
            "scenario_scope": "deterministic_mixture_of_measured_homogeneous_matched256_windows",
            "mixed_workload_measured": False, "resampling_performed": False}


def build_gpu_cost_tables(gpu_dir, cpu_dir):
    """Return {'tables': {stem: rows}, 'settings': {...}}; write no files.

Validates both published GPU embedding variants (448 cells), compares the 224
primary GPU cells with the frozen CPU grid, and returns 560 synthetic mixtures.
This validates published arithmetic and provenance bindings, not raw GPU records.
"""
    gpu_dir = Path(gpu_dir)
    hashes = {}

    def read(name):
        data = (gpu_dir / name).read_bytes()
        hashes[name] = hashlib.sha256(data).hexdigest()
        return data

    def rows(name, required):
        reader = csv.DictReader(io.StringIO(read(name).decode("utf-8")))
        fields = reader.fieldnames or []
        require(len(fields) == len(set(fields)) and set(required) <= set(fields), "Invalid schema: " + name)
        result = list(reader)
        require(all(None not in row and None not in row.values() for row in result), "Malformed rows: " + name)
        return result

    audit = json.loads(read("cost-audit.json"))
    numerical = json.loads(read("numerical-audit.json"))
    checks = audit["checks"]
    require(checks["status"] == "passed" and checks["recomputed_matched_cells"] == 14 and
            checks["cost_sensitivity_rows"] == 448 and checks["all_exported_timing_values_match_raw_batches"] is True and
            checks["historical_vlm_pair_values_match_raw_groups"] is True and
            checks["independent_routing_eligibility_audit"] == "passed" and
            checks["independent_numerical_audit_sha256"] == hashes["numerical-audit.json"] and
            numerical["matched_cost_eligibility_independently_reconciled"] is True and
            numerical["matched_per_photo_comparisons"] == 13824,
            "GPU numerical eligibility or cost audit differs")
    binding = checks["independent_numerical_evidence_binding"]
    require(all(numerical["input_evidence"].get(k) == v for k, v in binding.items()) and
            binding["gpu_collection_manifest_sha256"] == checks["manifest_sha256"]["gpu"],
            "Numerical/cost evidence binding differs")
    basis = audit["cost_basis"]
    require(tuple(basis["rho_scenarios"]) == RHOS and
            basis["gpu_retrieval_and_embedding_cpu_cores"] == 4 and basis["vlm_cpu_cores"] == 8 and
            basis["equal_vlm_cost_assumed"] is False and basis["actual_fees"] is False,
            "GPU cost basis differs")
    startup = {key: number(audit["recorded_startup_components_s"][key], "startup") for key in
               ("gpu_search", "pipelined_embedding", "sequential_embedding", "vlm_shared")}
    cpu_tables, cpu_settings, cpu_services = verify_published_costs(cpu_dir)
    cpu = unique(cpu_tables["cost-coverage.csv"], lambda r: (r["dataset"], r["batch_and_concurrency"],
                 r["rho_cpu_core_price_per_gpu_price"], r["session_queries"]), "CPU cost cell")
    expected = {(dataset, size, rho, horizon) for dataset in DATASETS for size in SIZES
                for rho in RHOS for horizon in HORIZONS}
    require(set(cpu) == expected, "CPU price/session grid differs")
    close(startup["sequential_embedding"], cpu_settings["startup_wall_s"]["embedding"], "historical embedding startup")
    close(startup["vlm_shared"], cpu_settings["startup_wall_s"]["vlm_shared"], "shared VLM startup")
    extra = ("dataset", "batch_size", "scope", "unique_images", "repeats", "query_executions", "measured_batches",
             "embedding_pipelined_batch_s_per_query", "embedding_iterator_launch_s_per_query",
             "cpu_retrieval_s_per_query", "cpu_search_s_per_query", "gpu_search_s_per_query", "gpu_downstream_s_per_query",
             "retrieval_wall_speedup", "embedding_wall_speedup_including_iterator_launch")
    matched = rows("matched-service.csv", extra + MODEL_FIELDS)
    cells = {}
    for row in matched:
        row["batch_size"] = integer(row["batch_size"], "batch size")
        dataset, size = row["dataset"], row["batch_size"]
        require(dataset in DATASETS and size in SIZES and row["scope"] == "matched256", "Unrecognized matched scope")
        require(integer(row["unique_images"], "images") == 256 and integer(row["repeats"], "repeats") == REPEATS[size] and
                integer(row["query_executions"], "executions") == 256 * REPEATS[size] and
                integer(row["measured_batches"], "batches") == 256 * REPEATS[size] // size, "Matched denominators differ")
        for key in MODEL_FIELDS + extra[7:]:
            row[key] = number(row[key], key, positive=key in MODEL_FIELDS[:-1])
        require(row["sample_retrieval_coverage"] == {"im2gps3k": 44 / 256, "yfcc4k": 25 / 256}[dataset],
                "Matched coverage differs")
        close(row[MODEL_FIELDS[0]], row["embedding_pipelined_batch_s_per_query"] + row["embedding_iterator_launch_s_per_query"],
              "embedding prefix plus launch")
        close(row["gpu_retrieval_s_per_query"], row["gpu_search_s_per_query"] + row["gpu_downstream_s_per_query"], "GPU retrieval phases")
        close(row["retrieval_wall_speedup"], row["cpu_retrieval_s_per_query"] / row["gpu_retrieval_s_per_query"], "retrieval speedup")
        close(row["embedding_wall_speedup_including_iterator_launch"], row["embedding_sequential_s_per_query"] / row[MODEL_FIELDS[0]], "embedding speedup")
        old = cpu_services[(dataset, "exact", 0, size)]
        for fresh_key, old_key in (("embedding_sequential_s_per_query", "embedding_s_per_query"),
                ("cpu_retrieval_s_per_query", "retrieval_s_per_query"), ("cpu_search_s_per_query", "search_only_s_per_query"),
                ("baseline_vlm_s_per_original_query", "baseline_vlm_group_s_per_original_query"),
                ("escalated_vlm_s_per_original_query", "escalated_vlm_group_s_per_original_query")):
            close(row[fresh_key], float(old[old_key]), "paired historical " + fresh_key)
        require((dataset, size) not in cells, "Duplicate matched cell")
        cells[(dataset, size)] = row
    require(set(cells) == {(d, s) for d in DATASETS for s in SIZES}, "Matched cell grid differs")
    published = rows("cost-sensitivity.csv", ("dataset", "batch_and_client_concurrency", "embedding_variant",
                     "rho_cpu_core_price_per_gpu_price", "session_queries", "sample_retrieval_coverage"))
    verified = {}
    for row in published:
        dataset, size = row["dataset"], integer(row["batch_and_client_concurrency"], "cost batch")
        rho, horizon = number(row["rho_cpu_core_price_per_gpu_price"], "price"), row["session_queries"]
        horizon = integer(horizon, "horizon") if horizon else None
        variant = row["embedding_variant"]
        key = (dataset, size, rho, horizon, variant)
        require((dataset, size, rho, horizon) in expected and variant in VARIANTS, "GPU price/session grid differs")
        require(key not in verified, "Duplicate GPU cost cell")
        calculated = cost_model(cells[(dataset, size)], rho, horizon, startup, variant)
        require(set(calculated) <= set(row), "GPU cost output schema differs")
        for field, value in calculated.items():
            if value is None:
                require(row[field] == "", "GPU horizon differs")
            elif isinstance(value, bool):
                require(row[field] == str(value), "GPU cost flag differs")
            elif isinstance(value, (int, float)):
                close(row[field], value, "GPU " + field)
            else:
                require(row[field] == value, "GPU cost label differs")
        verified[key] = calculated
    require(len(verified) == 448, "Incomplete GPU cost grid")
    comparisons, mixtures = [], []
    for dataset in DATASETS:
        for size in SIZES:
            for rho in RHOS:
                for horizon in HORIZONS:
                    old, new = cpu[(dataset, size, rho, horizon)], verified[(dataset, size, rho, horizon, PRIMARY)]
                    close(new["baseline_normalized_cost"], old["baseline_normalized_cost"], "paired baseline cost")
                    h = new["sample_retrieval_coverage"]
                    comparisons.append({"dataset": dataset, "batch_and_client_concurrency": size,
                        "rho_cpu_core_price_per_gpu_price": rho, "session_queries": horizon,
                        "sample_retrieval_coverage": h, "gpu_embedding_variant": PRIMARY,
                        "baseline_normalized_cost": new["baseline_normalized_cost"],
                        **{prefix + "_" + field: source[field] for prefix, source in (("cpu", old), ("gpu", new))
                           for field in ("geocache_normalized_cost", "modeled_saving_fraction", "formal_h_star")},
                        "cpu_coverage_minus_h_star": h - old["formal_h_star"],
                        "gpu_coverage_minus_h_star": h - new["formal_h_star"],
                        "gpu_minus_cpu_normalized_cost": new["geocache_normalized_cost"] - old["geocache_normalized_cost"],
                        "gpu_saving_fraction_vs_cpu_geocache": 1 - new["geocache_normalized_cost"] / old["geocache_normalized_cost"],
                        "cpu_positive_modeled_saving": old["modeled_saving_fraction"] > 0,
                        "gpu_positive_modeled_saving": new["modeled_saving_fraction"] > 0,
                        "comparison_scope": "separately_measured_configurations_same_matched256_and_VLM",
                        "measured_end_to_end": False})
    for share in SHARES:
        for size in SIZES:
            for rho in RHOS:
                for horizon in HORIZONS:
                    mixtures.append(benchmark_mixture({d: cells[(d, size)] for d in DATASETS}, share, rho, horizon, startup))
    return {"tables": {"cost-comparison": comparisons, "synthetic-workload-mixes": mixtures},
            "settings": {"gpu_input_sha256": hashes, "cpu_input_sha256": cpu_settings["task5_table_sha256"],
                "verified_gpu_cost_cells": len(verified), "cpu_gpu_comparison_cells": len(comparisons),
                "synthetic_mixture_cells": len(mixtures), "gpu_startup_components_s": startup,
                "cpu_startup_components_s": cpu_settings["startup_wall_s"], "im2_photo_shares": SHARES,
                "ratios": RHOS, "session_horizons": HORIZONS, "source_scope": "published_aggregate_reanalysis",
                "limitations": [
                    "Raw GPU evidence is audited by Task 5; this module rechecks published arithmetic and evidence bindings.",
                    "GPU primary embedding includes matched-prefix readiness/fill and iterator launch; not persistent-loader steady state.",
                    "Synthetic mixtures combine benchmark-homogeneous 256-image windows; within-batch mixed throughput is unmeasured.",
                    "No per-photo resampling: pipeline timing has shared waits, readiness and batch dependence.",
                    "Conditional VLM time is recomputed from mixture-weighted escalated wall and coverage; h* then holds it fixed.",
                    "Partial startup is charged once per shared service session; unmeasured bookkeeping/shutdown/model-switch gaps remain excluded.",
                    "CPU/GPU contrasts change allocation, placement and embedding scheduling; they do not isolate a GPU-kernel causal effect.",
                    "Resource slots are elastically released/reassigned; simultaneous residency, idle capacity and RAM/storage prices are unmeasured.",
                    "Illustrative price ratios are not PACE fees; no new accuracy or integrated-deployment claim."]}}
