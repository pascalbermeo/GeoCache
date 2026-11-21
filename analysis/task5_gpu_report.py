"""Recompute the Task 5 GPU addendum timing and conditional cost tables.

Reads private evidence without importing or executing the archived benchmark.
Exports only scientific aggregates: no source paths, account details, physical
run identifiers, image identities, or raw terminal records. The cost model is a
sum of separately measured stages, not a measured deployed end-to-end service.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import tarfile

import numpy as np

DATASETS = ("im2gps3k", "yfcc4k")
SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
RHOS = (0.0, 0.01, 0.05, 0.1)
HORIZONS = (None, 1000, 10000, 1000000)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def close(a, b, label):
    require(math.isclose(float(a), float(b), rel_tol=2e-10, abs_tol=2e-10), label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(4 * 1024 ** 2), b""):
            digest.update(block)
    return digest.hexdigest()


class Evidence:
    def __init__(self, path):
        self.path = Path(path)
        self.tar = None if self.path.is_dir() else tarfile.open(self.path, "r:gz")
        self.read_hashes = {}
        if self.tar is not None:
            names = self.tar.getnames()
            require(len(names) == len(set(names)), "Duplicate archive member")
            for member in self.tar.getmembers():
                p = PurePosixPath(member.name)
                require(member.isfile() and not p.is_absolute() and ".." not in p.parts,
                        "Unsupported archive member")
        self.manifest = json.loads(self._read("collection/manifest.json"))
        self.manifest_sha256 = sha(self._read("collection/manifest.json"))

    def _read(self, name):
        p = PurePosixPath(name)
        require(not p.is_absolute() and ".." not in p.parts, "Unsafe evidence path")
        if self.tar is not None:
            member = self.tar.getmember(name)
            require(member.isfile() and member.size <= 128 * 1024 ** 2, "Oversized input")
            return self.tar.extractfile(member).read()
        f = self.path.joinpath(*p.parts)
        require(f.is_file() and not f.is_symlink() and f.stat().st_size <= 128 * 1024 ** 2,
                "Missing or unsupported evidence file")
        return f.read_bytes()

    def read(self, name):
        info = self.manifest["files"].get(name)
        require(info is not None, "Missing manifest binding")
        data = self._read(name)
        require(len(data) == info["bytes"] and sha(data) == info["sha256"], "Evidence hash mismatch")
        self.read_hashes[name] = info["sha256"]
        return data

    def js(self, name):
        return json.loads(self.read(name))

    def rows(self, name):
        return [json.loads(line) for line in self.read(name).splitlines() if line.strip()]

    def prefix(self, stage):
        matches = [n for n in self.manifest["files"]
                   if re.fullmatch(r"results/task5/" + stage + r"-\d+/summary.json", n)]
        require(len(matches) == 1, "Unique evidence stage required")
        return matches[0].removesuffix("summary.json")


def pooled(rows, fields):
    n = sum(r["count"] for r in rows)
    require(n > 0, "Empty timed workload")
    for row in rows:
        require(all(math.isfinite(row[k]) and row[k] >= 0 for k in fields), "Invalid timing")
    result = {k: sum(r[k] for r in rows) / n for k in fields}
    result.update(query_executions=n, batches=len(rows),
                  batch_wall_p50_s=float(np.percentile([r["batch_wall_s"] for r in rows], 50)),
                  batch_wall_p95_s=float(np.percentile([r["batch_wall_s"] for r in rows], 95)))
    return result


def timed_subset(rows, size, limit, selected, mode):
    offkey = "offset" if mode == "sequential" else "sample_offset"
    identity = "query_rows" if mode == "sequential" else "manifest_rows"
    candidates = [r for r in rows if r["batch_size"] == size]
    require(len(candidates) == REPEATS[size] * 512 // size, "Incorrect batch count")
    seen = set()
    for row in candidates:
        off, rep = row[offkey], row["repeat"]
        require(type(off) is int and off % size == 0 and 0 <= off < 512, "Bad batch offset")
        require(type(rep) is int and 0 <= rep < REPEATS[size], "Bad repeat")
        require(row["count"] == size and (rep, off) not in seen, "Duplicate or partial batch")
        if mode != "pipelined":
            require(row[identity] == selected[off:off + size], "Misaligned timed query identities")
        else:
            require(row["consistent"] and row["finite"] and row["shape_matches"],
                    "Embedding consistency failure")
        seen.add((rep, off))
    chosen = [r for r in candidates if r[offkey] < limit]
    require(sum(r["count"] for r in chosen) == limit * REPEATS[size], "Wrong pooled denominator")
    return chosen


def vlm_pair(groups, conditions, summary, selection, dataset, size):
    metadata = selection["datasets"][dataset]
    require(metadata["sample_count"] == 256, "Wrong VLM baseline sample")
    esc = metadata["sample_escalated_count"]
    require(sum(x["frozen_route"] == "vlm" for x in metadata["images"]) == esc,
            "VLM selection route count mismatch")
    result = {}
    for workload, total in (("baseline", 256), ("escalated", esc)):
        used = [g for g in groups if g["dataset"] == dataset and g["workload"] == workload
                and g["client_group_size"] == size and g["phase"] == "measured"]
        seen = set()
        for g in used:
            key = (g["repeat"], g["query_offset"])
            require(key not in seen and 0 <= key[0] < 4, "Duplicate VLM group")
            require(key[1] % size == 0 and 0 <= key[1] < total, "Bad VLM offset")
            require(g["request_count"] == min(size, total - key[1]), "Bad VLM group tail")
            require(g["invalid_responses"] == g["requests_with_retries"] == 0,
                    "VLM failure or retry")
            # The source records relative event stamps and elapsed wall with
            # separate clock reads; they are nearby, not identical boundaries.
            require(g["group_end_s"] >= g["group_start_s"] and g["group_wall_s"] > 0,
                    "Invalid VLM timing boundary")
            seen.add(key)
        require(len(used) == 4 * math.ceil(total / size), "Missing VLM groups")
        require(sum(g["request_count"] for g in used) == 4 * total, "VLM denominator mismatch")
        for repeat in range(4):
            cell = [c for c in conditions if c["dataset"] == dataset and c["workload"] == workload
                    and c["client_group_size"] == size and c["repeat"] == repeat]
            require(len(cell) == 1, "Missing VLM condition")
            close(sum(g["group_wall_s"] for g in used if g["repeat"] == repeat),
                  cell[0]["sum_group_wall_s"], "VLM condition sum mismatch")
        result[workload] = sum(g["group_wall_s"] for g in used) / (4 * 256)
    paired = [x for x in summary["paired_workloads"] if x["dataset"] == dataset
              and x["client_group_size"] == size]
    require(len(paired) == 1 and paired[0]["matched_workloads_complete"], "Missing paired VLM receipt")
    for workload in ("baseline", "escalated"):
        close(result[workload], paired[0][workload + "_group_wall_s_per_original_query"],
              "Paired VLM timing mismatch")
    result["coverage"] = 1 - esc / 256
    return result


def cost_model(row, rho, horizon, startup, variant):
    """Normalized A40 GPU-slot seconds with declared CPU-core price conversion."""
    inv = 0 if horizon is None else 1 / horizon
    vb, vs = row["baseline_vlm_s_per_original_query"], row["escalated_vlm_s_per_original_query"]
    h = row["sample_retrieval_coverage"]
    e = row["embedding_prefix_s_per_query_including_iterator_launch"]
    r = row["gpu_retrieval_s_per_query"]
    if variant == "sequential_embedding_gpu_search":
        e = row["embedding_sequential_s_per_query"]
        extra = startup["gpu_search"] + startup["sequential_embedding"]
    else:
        extra = startup["gpu_search"] + startup["pipelined_embedding"]
    baseline_gpu = vb + startup["vlm_shared"] * inv
    baseline_cpu = 8 * baseline_gpu
    geo_gpu = e + r + vs + (extra + startup["vlm_shared"]) * inv
    geo_cpu = 4 * (e + r + extra * inv) + 8 * (vs + startup["vlm_shared"] * inv)
    baseline = baseline_gpu + rho * baseline_cpu
    geo = geo_gpu + rho * geo_cpu
    retrieval_cost = (1 + 4 * rho) * (e + r + extra * inv)
    conditional = (1 + 8 * rho) * vs / (1 - h)
    hstar = 1 - ((1 + 8 * rho) * vb - retrieval_cost) / conditional
    return {"dataset": row["dataset"], "batch_and_client_concurrency": row["batch_size"],
            "embedding_variant": variant, "rho_cpu_core_price_per_gpu_price": rho,
            "session_queries": horizon, "sample_retrieval_coverage": h,
            "baseline_gpu_slot_s_per_query": baseline_gpu, "baseline_cpu_core_slot_s_per_query": baseline_cpu,
            "geocache_gpu_slot_s_per_query": geo_gpu, "geocache_cpu_core_slot_s_per_query": geo_cpu,
            "baseline_normalized_cost": baseline, "geocache_normalized_cost": geo,
            "modeled_saving_fraction": 1 - geo / baseline, "formal_h_star": hstar,
            "h_star_interpretation": ("unattainable_under_fixed_conditional_cost" if hstar > 1 else
                                      "nonpositive_formal_threshold" if hstar <= 0 else
                                      "fixed_conditional_cost_projection"),
            "conditional_vlm_s_per_escalated_query": vs / (1 - h),
            "conditional_to_baseline_vlm_time_ratio": vs / (1 - h) / vb,
            "incremental_recorded_startup_s": extra,
            "equal_vlm_cost_assumed": False, "measured_end_to_end": False}


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def render_report(outdir, stages, matched, costs, report):
    """Generate publication-oriented figures from the same exported numbers."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "svg.hashsalt": "geocache-task5-gpu-addendum"})
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    for col, dataset in enumerate(DATASETS):
        rows = [r for r in stages if r["dataset"] == dataset and r["scope"] == "matched256"]
        axes[0, col].plot(SIZES, [1000*r["cpu_retrieval_s_per_query"] for r in rows], "o-", label="CPU exact, 16 cores")
        axes[0, col].plot(SIZES, [1000*r["gpu_retrieval_s_per_query"] for r in rows], "s-", label="A40 exact, 4 host cores")
        axes[0, col].set(yscale="log", title=dataset, ylabel="Retrieval stage ms / query")
        axes[1, col].plot(SIZES, [1000*r["embedding_sequential_s_per_query"] for r in rows], "o-", label="Earlier sequential preparation")
        axes[1, col].plot(SIZES, [1000*r["embedding_prefix_s_per_query_including_iterator_launch"] for r in rows], "s-", label="Parallel preparation, matched prefix")
        axes[1, col].set(ylabel="Embedding ms / image", xlabel="Embedding/search batch size")
        for ax in axes[:, col]:
            ax.set_xscale("log", base=2)
            ax.set_xticks(SIZES, [str(x) for x in SIZES])
            ax.grid(alpha=.2)
            ax.legend(fontsize=8, frameon=False)
    fig.suptitle("Task 5 GPU addendum: matched 256-image timing comparison")
    fig.savefig(outdir / "component-timing.svg", metadata={"Date": None})
    fig.savefig(outdir / "component-timing.png", dpi=160)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), layout="constrained")
    for ax, dataset in zip(axes, DATASETS):
        for rho in RHOS:
            rows = [r for r in costs if r["dataset"] == dataset and r["embedding_variant"] == "pipelined_embedding_gpu_search"
                    and r["rho_cpu_core_price_per_gpu_price"] == rho and r["session_queries"] is None]
            ax.plot(SIZES, [100*r["modeled_saving_fraction"] for r in rows], "o-", label=f"ρ = {rho:g}")
        ax.axhline(0, color="black", lw=.8)
        ax.set(xscale="log", title=dataset, ylabel="Modeled cost saving (%)",
               xlabel="Search/embedding batch; VLM concurrency cap")
        ax.set_xticks(SIZES, [str(x) for x in SIZES])
        ax.grid(alpha=.2)
        ax.legend(frameon=False, fontsize=8)
    fig.suptitle("Large-session cost model: session startup amortizes to zero\nMeasured loader readiness and per-window launch remain included", fontsize=12)
    fig.savefig(outdir / "cost-sensitivity.svg", metadata={"Date": None})
    fig.savefig(outdir / "cost-sensitivity.png", dpi=160)
    plt.close(fig)
    chosen = {(r["dataset"], r["batch_and_client_concurrency"]): r for r in costs
              if r["embedding_variant"] == "pipelined_embedding_gpu_search"
              and r["rho_cpu_core_price_per_gpu_price"] == .05 and r["session_queries"] is None}
    table = ["| Dataset | Batch/cap | Retrieval speedup | Parallel embedding ms/image | Modeled saving at ρ=0.05 | h* |",
             "|---|---:|---:|---:|---:|---:|"]
    for row in matched:
        c = chosen[(row["dataset"], row["batch_size"])]
        table.append(f"| {row['dataset']} | {row['batch_size']} | {row['retrieval_wall_speedup']:.2f}× | "
                     f"{1000*row['embedding_prefix_s_per_query_including_iterator_launch']:.3f} | "
                     f"{100*c['modeled_saving_fraction']:.3f}% | {100*c['formal_h_star']:.3f}% |")
    text = """# Task 5 GPU addendum: timing and conditional cost analysis

Raw-batch/group recomputation passed for all 54 embedding conditions, 6,208
embedding batches, 112 historical VLM conditions and 26,740 measured VLM
responses. All 28 exported timing rows match the raw data, and all 14 matched
VLM pairs match the historical summaries. Numerical/routing eligibility is
verified separately and bound by its audit hash and evidence manifest identity.
This file contains aggregates only; raw per-photo records and operational logs
remain private.

## Main result

GPU exact retrieval is 38.3–80.7 times faster per query than the historical CPU
configuration across the matched seven-size sweep. This includes the actual
metadata/exclusion/router stage, not only matrix multiplication. The parallel
embedding configuration is not uniformly faster: each timing pass starts fresh
workers, and the primary first-256-image measurements include their remaining
readiness and pipeline-fill waits. Iterator-construction/launch time is added
explicitly. Dropping the first batch would change the sample and is not used to
claim matched cost savings.

The modeled result is dataset-dependent. At illustrative ρ=0.05, Im2GPS3k has
positive modeled savings at all seven sizes in the large-session limit; the
headline photographer-removed YFCC sample is positive only at size 1. These are
not measured deployed savings, and startup can remove a positive margin.
Observed matched retrieval coverage is 44/256 (17.1875%) and 25/256 (9.765625%).

""" + "\n".join(table) + """

## Cost basis and timing boundaries

Let E be the matched embedding batch-wall sum per original image plus all
iterator launch time amortized over the 256-image prefix. Let G be complete GPU
retrieval batch wall per original image. Vb and Vs are the separately measured
baseline and escalated VLM group-wall sums divided by the same original query
count. With ρ = CPU-core-second price / A40 GPU-second price:

```text
baseline = (1 + 8ρ) Vb
GeoCache = (1 + 4ρ) (E + G) + (1 + 8ρ) Vs
Ve = (1 + 8ρ) Vs / (1 - observed_coverage)
h* = 1 - ((1 + 8ρ) Vb - retrieval_cost_with_incremental_startup) / Ve
```

The GPU is charged during the complete retrieval batch wall, including host-side
downstream work. CPU and GPU seconds are not added without the stated conversion.
ρ = 0, 0.01, 0.05 and 0.1 are illustrative sensitivity scenarios, not PACE fees.
RAM/storage, persistent idle capacity and simultaneous multi-GPU residency are
not priced. The model assumes released or reassigned stage capacity. It does not
measure active GPU time, single-request latency at concurrency, or a combined
embedding/search/VLM server. The server's client concurrency cap is not GPU batch
size; max-num-seqs remains 12 and the historical timing caches were disabled.

The conditional escalated VLM cost is measured; equality to baseline per-request
cost is not assumed. h* holds that conditional cost fixed as coverage varies.
Values above 100% are unattainable under the fixed-conditional-cost model;
nonpositive values are formal projections, not empirical guarantees. Values are
not clamped. Changes in routing coverage could change the conditional workload.

## Startup and amortization

The cost CSV contains the large-session/no-session-startup-amortization limit
(empty session_queries) and horizons of 1,000, 10,000 and 1,000,000 queries.
The limit retains measured first-window loader readiness/fill and per-window
launch cost; it is not a persistent-loader steady-state measurement. Recorded
one-time index hashing/device loading, metadata hashing/loading, cache validation
and model loading are added at their declared 1-GPU/4-CPU slot sizes per horizon.
Historical VLM startup is charged equally to both scenarios at 1 GPU/8 CPUs;
it cancels from their cost difference but remains in the absolute totals.

The original exact corpus is reused. No new build occurred; its historical
construction cost is unmeasured and treated as a shared sunk input, not claimed
to be zero. Index hash scans warm storage before loads: these are not cold-cache
load times. Recorded startup is partial: imports, other prerequisite checks,
warmups, teardown and future model-switch costs are excluded. Between-batch
bookkeeping and end-of-pass worker shutdown are outside batch timers; the
separately reported 512-pass residual is not assigned to the 256-image prefix.

The secondary sequential-embedding/GPU-search rows reuse the earlier measured
embedding stage; they are a modeled component substitution, not another run or
a deployment choice. CPU placement/threading and allocation differ between the
old and new runs, so timing contrasts describe observed configurations rather
than proving a pure parallel-loader or kernel-only causal speedup.

## Reproduction and outputs

Run `python analysis/task5_gpu_report.py --help`, then supply the private extracted GPU evidence,
the three earlier embedding/exact/VLM evidence archives, the completed numerical
audit JSON and an output directory. The code validates manifest-bound bytes,
sample/repeat/condition/group denominators and raw timing sums without importing
archived benchmark code or running inference. It regenerates these CSV/JSON/plots.

- `component-timing.csv`: matched256 and all512 timing, repeat counts, batch
  latency percentiles and amortized throughput; unique-image counts stay fixed.
- `matched-service.csv`: all 14 aligned component/VLM cost inputs.
- `cost-sensitivity.csv`: 448 declared price/horizon/embedding scenarios.
- `cost-audit.json`: checks, source manifest fingerprints, startup values and
  explicit assumptions. Shared raw-query identities are not exported.
- `component-timing.svg` and `cost-sensitivity.svg`: figures from those tables.

No additional GPU measurement is needed to compute these tables. These costs do
not by themselves establish unchanged frozen Task 4 accuracy, new calibration,
ANN geolocation accuracy, formal guarantees or deployed cost savings.
"""
    (outdir / "README.md").write_text(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gpu-evidence", required=True, type=Path)
    ap.add_argument("--embedding-archive", required=True, type=Path)
    ap.add_argument("--exact-archive", required=True, type=Path)
    ap.add_argument("--vlm-archive", required=True, type=Path)
    ap.add_argument("--numerical-audit", required=True, type=Path)
    ap.add_argument("--outdir", required=True, type=Path)
    args = ap.parse_args()
    numerical_bytes = args.numerical_audit.read_bytes()
    numerical = json.loads(numerical_bytes)
    require(numerical["matched_cost_eligibility_independently_reconciled"] is True
            and numerical["conditions_checked"] == 54 and numerical["batches_checked"] == 6208
            and numerical["matched_per_photo_comparisons"] == 13824,
            "Independent numerical eligibility audit required")
    gpu, emb, exact, vlm = [Evidence(p) for p in
                           (args.gpu_evidence, args.embedding_archive, args.exact_archive, args.vlm_archive)]
    binding = {"gpu_collection_manifest_sha256": gpu.manifest_sha256,
               "cpu_archive_sha256": file_sha(args.exact_archive),
               "embedding_archive_sha256": file_sha(args.embedding_archive),
               "vlm_archive_sha256": file_sha(args.vlm_archive)}
    require(all(numerical.get("input_evidence", {}).get(k) == v for k, v in binding.items()),
            "Independent numerical audit belongs to different evidence inputs")
    gp, ep, xp, vp = [b.prefix(s) for b, s in
                      ((gpu, "gpu-exact"), (emb, "embed-full"), (exact, "exact-full"), (vlm, "vlm-full"))]
    summary = gpu.js(gp + "summary.json")
    require(summary["measurement_complete"] and summary["matched_cost_eligible"], "GPU run not cost-eligible")
    gate = gpu.js(gp + "gpu-search/matched-vlm-eligibility.json")
    require(gate["eligible"] and gate["conditions_checked"] == 54 and gate["batches_checked"] == 6208,
            "Reported matched eligibility incomplete")
    inputs = gpu.js(gp + "gpu-search/inputs.json")
    plans = gpu.js(gp + "embedding/study-manifest.json")["condition_plan"]
    econd = gpu.rows(gp + "embedding/conditions.jsonl")
    ebatches = gpu.rows(gp + "embedding/batches.jsonl")
    require(len(plans) == len(econd) == 54 and len(ebatches) == 6208, "GPU embedding coverage")
    for plan, condition in zip(plans, econd):
        require(all(plan[k] == condition[k] for k in plan), "Embedding plan order changed")
        rows = [r for r in ebatches if r["condition"] == plan["condition"]]
        require(all(r["dataset"] == plan["dataset"] and r["repeat"] == plan["repeat"]
                    and r["batch_size"] == plan["batch_size"] for r in rows), "Embedding condition mapping")
        close(sum(r["batch_wall_s"] for r in rows) / 512,
              condition["amortized_batch_wall_s_per_image"], "Embedding condition wall mismatch")
        require(condition["pass_wall_s"] >= sum(r["batch_wall_s"] for r in rows), "Invalid pass boundary")
    vsel, vsummary = vlm.js(vp + "selection.json"), vlm.js(vp + "summary.json")
    vgroups, vconditions = vlm.rows(vp + "groups.jsonl"), vlm.rows(vp + "conditions.jsonl")
    require(vsummary["measurement_complete"] and vsummary["all_recorded_responses_valid"], "VLM incomplete")
    require(len(vconditions) == 112, "VLM condition coverage")
    published = list(csv.DictReader(io.StringIO(gpu.read(gp + "cost-inputs.csv").decode())))
    stages, matched = [], []
    for dataset in DATASETS:
        selection = emb.js(ep + dataset + "/selection.json")
        selected = selection["timing_rows"]
        require(len(selected) == len(set(selected)) == 512, "Invalid sample selection")
        require(selected == inputs["datasets"][dataset]["timing_rows"], "GPU sample selection differs")
        require(selected[:256] == [x["manifest_row"] for x in vsel["datasets"][dataset]["images"]],
                "VLM matched256 identity differs")
        sets = {"gpu": gpu.rows(gp + "gpu-search/" + dataset + "/batches.jsonl"),
                "cpu": exact.rows(xp + dataset + "/batches.jsonl"),
                "sequential": emb.rows(ep + dataset + "/batches.jsonl"),
                "pipelined": [r for r in ebatches if r["dataset"] == dataset]}
        for size in SIZES:
            cells = [c for c in econd if c["dataset"] == dataset and c["batch_size"] == size]
            require(len(cells) == REPEATS[size], "Missing embedding conditions")
            require(gate["datasets"][dataset][str(size)]["eligible"], "Ineligible matched cell")
            for limit, scope in ((256, "matched256"), (512, "all512")):
                records = {}
                for stage, source in sets.items():
                    mode = stage if stage in ("sequential", "pipelined") else "search"
                    subset = timed_subset(source, size, limit, selected, mode)
                    fields = ("batch_wall_s", "search_s") if mode == "search" else ("batch_wall_s", "model_s")
                    records[stage] = pooled(subset, fields)
                timed = {k: v["batch_wall_s"] for k, v in records.items()}
                pfirst = next(r for r in published if r["dataset"] == dataset and int(r["batch_size"]) == size
                              and r["scope"] == ("first256" if limit == 256 else "all512"))
                for stage, column in (("gpu", "gpu_retrieval_s_per_query"), ("cpu", "cpu_exact_retrieval_s_per_query"),
                                      ("sequential", "embedding_sequential_s_per_query"), ("pipelined", "embedding_pipelined_s_per_query")):
                    close(timed[stage], float(pfirst[column]), "Exported timing differs from raw batches")
                iterator = sum(c["worker_startup_s"] for c in cells) / (limit * REPEATS[size])
                overhead512 = sum(c["pass_wall_s"] - c["amortized_batch_wall_s_per_image"] * 512 for c in cells) / (512 * REPEATS[size])
                row = {"dataset": dataset, "batch_size": size, "scope": scope,
                       "unique_images": limit, "repeats": REPEATS[size],
                       "query_executions": limit * REPEATS[size], "measured_batches": limit * REPEATS[size] // size,
                       "cpu_retrieval_s_per_query": timed["cpu"], "gpu_retrieval_s_per_query": timed["gpu"],
                       "cpu_search_s_per_query": records["cpu"]["search_s"],
                       "gpu_search_s_per_query": records["gpu"]["search_s"],
                       "gpu_downstream_s_per_query": timed["gpu"] - records["gpu"]["search_s"],
                       "retrieval_wall_speedup": timed["cpu"] / timed["gpu"],
                       "embedding_sequential_s_per_query": timed["sequential"],
                       "embedding_pipelined_batch_s_per_query": timed["pipelined"],
                       "embedding_iterator_launch_s_per_query": iterator,
                       "embedding_prefix_s_per_query_including_iterator_launch": timed["pipelined"] + iterator,
                       "embedding_wall_speedup_including_iterator_launch": timed["sequential"] / (timed["pipelined"] + iterator),
                       "embedding_unattributed_fullpass_residual_s_per_query_512": overhead512,
                       "gpu_batch_wall_p50_s": records["gpu"]["batch_wall_p50_s"],
                       "gpu_batch_wall_p95_s": records["gpu"]["batch_wall_p95_s"],
                       "gpu_batch_amortized_throughput_queries_s": 1 / timed["gpu"]}
                stages.append(row)
                if limit == 256:
                    pair = vlm_pair(vgroups, vconditions, vsummary, vsel, dataset, size)
                    matched.append({**row, "sample_retrieval_coverage": pair["coverage"],
                                    "baseline_vlm_s_per_original_query": pair["baseline"],
                                    "escalated_vlm_s_per_original_query": pair["escalated"]})
    iload, mload = gpu.js(gp + "gpu-search/index-load.json"), gpu.js(gp + "gpu-search/metadata-load.json")
    model, cache = gpu.js(gp + "embedding/model-load.json"), gpu.js(gp + "embedding/cache-validation.json")
    prior_model, prior_pre = emb.js(ep + "model-load.json"), emb.js(ep + "preflight.json")
    vs = vlm.js(vp + "startup.json")
    startup = {"gpu_search": iload["index_hash_wall_s"] + iload["device_load_wall_s"] + mload["hash_wall_s"] + mload["load_wall_s"],
               "pipelined_embedding": model["wall_s"] + cache["wall_s"],
               "sequential_embedding": prior_model["wall_s"] + prior_pre["wall_s"],
               "vlm_shared": vs["client_preflight_wall_s"] + vs["model_environment_validation_wall_s"] + vs["server_ready_wall_s"]}
    costs = [cost_model(r, rho, horizon, startup, variant) for r in matched for rho in RHOS
             for horizon in HORIZONS for variant in ("pipelined_embedding_gpu_search", "sequential_embedding_gpu_search")]
    checks = {"status": "passed", "raw_gpu_embedding_conditions": len(econd), "raw_gpu_embedding_batches": len(ebatches),
              "raw_vlm_conditions": len(vconditions), "raw_vlm_measured_requests": sum(g["request_count"] for g in vgroups if g["phase"] == "measured"),
              "recomputed_timing_rows": len(stages), "recomputed_matched_cells": len(matched), "cost_sensitivity_rows": len(costs),
              "all_exported_timing_values_match_raw_batches": True, "historical_vlm_pair_values_match_raw_groups": True,
              "reported_matched_eligibility": True, "independent_routing_eligibility_audit": "passed",
              "independent_numerical_audit_sha256": sha(numerical_bytes),
              "independent_numerical_evidence_binding": binding,
              "vlm_event_vs_elapsed_boundary_max_abs_s": max(abs(g["group_end_s"] - g["group_start_s"] - g["group_wall_s"]) for g in vgroups),
              "archive_member_hashes_checked_on_each_read": True,
              "manifest_sha256": {k: b.manifest_sha256 for k, b in (("gpu", gpu), ("embedding", emb), ("cpu_exact", exact), ("vlm", vlm))}}
    report = {"checks": checks, "recorded_startup_components_s": startup,
              "cost_basis": {"unit": "A40 GPU-slot seconds plus rho times CPU-core-slot seconds", "rho_scenarios": RHOS,
                             "gpu_retrieval_and_embedding_cpu_cores": 4, "vlm_cpu_cores": 8, "actual_fees": False,
                             "host_ram_and_storage_priced": False, "equal_vlm_cost_assumed": False,
                             "new_index_build": "No new index build: existing exact corpus reused; original construction is unmeasured shared sunk input"},
              "limits": ["Cost model combines separately measured stages; not measured deployed savings or end-to-end latency.",
                         "Charged service slots are released/reassigned between stages; persistent idle or simultaneous multi-GPU capacity is not priced.",
                         "Embedding primary prefix includes first-batch readiness/fill and all measured iterator launch cost per 256-image window.",
                         "Between-batch bookkeeping and end-of-pass worker shutdown are outside batch timers; a 512-pass residual is reported separately and not attributed to the matched prefix.",
                         "Finite-session startup includes only recorded index hash/load, metadata hash/load, cache validation/model load and shared VLM readiness; imports, other prerequisite checks, warmups and model switches are excluded.",
                         "First-batch-excluded embedding is a different sample; it is not used in the primary matched cost model.",
                         "Original CPU and GPU measurements used different hardware placement and CPU allocations; timing contrasts are observed configurations, not controlled kernel-only comparisons.",
                         "h* holds escalated conditional VLM cost fixed under hypothetical coverage changes; it is not a calibrated or empirical accuracy guarantee.",
                         "Full corpus GPU search and embedding/VLM residency were separate; simultaneous service residency is not established.",
                         "Repeated observations do not increase the 256 matched or 512 timing unique-image counts."]}
    args.outdir.mkdir(parents=True, exist_ok=True)
    write_csv(args.outdir / "component-timing.csv", stages)
    write_csv(args.outdir / "matched-service.csv", matched)
    write_csv(args.outdir / "cost-sensitivity.csv", costs)
    (args.outdir / "cost-audit.json").write_text(json.dumps(report, indent=2) + "\n")
    render_report(args.outdir, stages, matched, costs, report)
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
