"""Reproduce the additive Task 6 GPU analysis using saved private evidence.

Only CPU aggregation and plots run. The existing Task 4, Task 5 and Task 6
results are inputs; the output directory must be new. No archived code executes.
"""
import argparse
import csv
import io
import json
from pathlib import Path

from analysis.task5_gpu_report import Evidence, file_sha, sha
from analysis.task6_common import HEADLINES, METHODS, RADII, require, sha256, write_csv, write_json
from analysis.task6_gpu_accuracy import DATASET_FOR, build_gpu_accuracy_tables
from analysis.task6_gpu_cost import build_gpu_cost_tables


LABELS = {"im2gps3k": "Im2GPS3k", "yfcc4k_photographer_removed": "YFCC · photographer removed"}
COLORS = {"vlm": "#596878", "retrieval": "#c77a25", "geocache": "#147c76", "oracle": "#875b9f"}
SOURCE_MODULES = ("task6_gpu_report.py", "task6_gpu_accuracy.py", "task6_gpu_cost.py",
                  "task6_common.py", "task6_accuracy.py", "task6_evidence.py", "task6_cost.py",
                  "task5_audit_gpu_numerical.py", "task5_gpu_report.py", "task5_full_report.py")


def load_accuracy_inputs(gpu_evidence, exact_archive, repo_root, numerical):
    """Read manifest-bound records, truth and the frozen split; export no raw data.

    GPU evidence may be the collected archive or its verified extraction root.
    The original CPU archive is required so its transport hash can be matched to
    the existing numerical audit before reading its comparison inputs.
    """
    repo_root = Path(repo_root)
    require(Path(exact_archive).is_file(), "Original CPU exact archive required")
    require(file_sha(exact_archive) == numerical["input_evidence"]["cpu_archive_sha256"],
            "CPU archive differs from numerical audit")
    gpu, exact = Evidence(gpu_evidence), Evidence(exact_archive)
    try:
        require(gpu.manifest_sha256 == numerical["input_evidence"]["gpu_collection_manifest_sha256"],
                "GPU manifest differs from numerical audit")
        prefix = gpu.prefix("gpu-exact")
        published_bytes = (repo_root / "results/task4/full-evaluation-audit-2026-11-18.json").read_bytes()
        published = {r["workload"]: r for r in json.loads(published_bytes)["workloads"]}
        checksums = dict((line.split()[1], line.split()[0]) for line in
                        (repo_root / "results/task3/SHA256SUMS").read_text().splitlines() if line.strip())
        split_name = "im2gps3k_photographer_split.json"
        split_bytes = (repo_root / "results/task3" / split_name).read_bytes()
        require(sha(split_bytes) == checksums[split_name], "Frozen photographer split hash differs")
        fresh, frozen, truth, hashes = {}, {}, {}, {}
        for workload, dataset in DATASET_FOR.items():
            gpu_bytes = gpu.read(prefix + "gpu-search/" + dataset + "/fresh-records.jsonl")
            frozen_bytes = exact.read("comparison/" + dataset + "/records.jsonl")
            truth_bytes = exact.read("comparison/" + dataset + "/query_csv.csv")
            require(sha(frozen_bytes) == published[workload]["records_sha256"],
                    "Paired records differ from published Task 4")
            fresh[dataset] = [json.loads(line) for line in gpu_bytes.splitlines() if line.strip()]
            frozen[workload] = [json.loads(line) for line in frozen_bytes.splitlines() if line.strip()]
            truth[dataset] = list(csv.DictReader(io.StringIO(truth_bytes.decode("utf-8"))))
            hashes[workload] = {"gpu_fresh_records_sha256": sha(gpu_bytes),
                "paired_task4_records_sha256": sha(frozen_bytes), "truth_csv_sha256": sha(truth_bytes)}
        receipts = {"gpu_collection_manifest_sha256": gpu.manifest_sha256,
            "cpu_archive_sha256": numerical["input_evidence"]["cpu_archive_sha256"],
            "cpu_collection_manifest_sha256": exact.manifest_sha256,
            "published_task4_audit_sha256": sha(published_bytes),
            "frozen_photographer_split_sha256": sha(split_bytes), "headline_inputs_sha256": hashes}
        return fresh, frozen, truth, json.loads(split_bytes), receipts
    finally:
        for source in (gpu, exact):
            if source.tar is not None:
                source.tar.close()


def positive_grid_counts(rows):
    """Scenario counts in the declared positive-price primary comparison grid."""
    selected = [row for row in rows if row["rho_cpu_core_price_per_gpu_price"] > 0]
    return {"positive_price_scenarios": len(selected),
        "cpu_positive_modeled_saving": sum(row["cpu_positive_modeled_saving"] for row in selected),
        "gpu_positive_modeled_saving": sum(row["gpu_positive_modeled_saving"] for row in selected),
        "interpretation": "Declared scenario counts, not success probabilities"}


def figures(tables, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with plt.rc_context({"font.size": 10, "font.family": "DejaVu Sans",
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.hashsalt": "geocache-task6-gpu-20261121"}):
        def finish(fig, name, footnote):
            fig.text(.5, .02, footnote, ha="center", fontsize=8.5)
            fig.tight_layout(rect=(0, .09, 1, .94))
            fig.savefig(output/name, metadata={"Date": None, "Creator": "GeoCache Task 6 GPU analysis"})
            plt.close(fig)

        fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.8))
        for ax, name in zip(axes, HEADLINES):
            for method in METHODS:
                rows = [r for r in tables["accuracy"] if r["workload"] == name and r["method"] == method]
                ax.plot(range(7), [100*r["accuracy"] for r in rows], "o-", color=COLORS[method], label=method)
            ax.set_xticks(range(7), [str(radius) for radius in RADII])
            ax.set_ylim(0, 100)
            ax.set_title(LABELS[name])
            ax.set_xlabel("Radius (km; categorical spacing)")
            ax.set_ylabel("Correct photos (%)")
            ax.grid(alpha=.15)
        axes[0].legend(ncol=2, fontsize=9)
        fig.suptitle("Fresh GPU fixed-policy replay · same paired Task 4 VLM answers")
        finish(fig, "accuracy.svg", "Oracle is the truth-dependent candidate minimum. Frozen Task 4/6 remains a separate reference; no new calibration.")

        fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.9))
        for ax, dataset, workload in zip(axes, DATASET_FOR.values(), HEADLINES):
            rows = [r for r in tables["cost-comparison"] if r["dataset"] == dataset and
                    r["batch_and_client_concurrency"] == 64]
            for prefix, horizon, label, style in (
                    ("cpu", None, "CPU · large-session limit", "o--"),
                    ("gpu", None, "GPU · large-session limit", "o-"),
                    ("gpu", 10000, "GPU · 10,000-query session", "s-")):
                part = sorted((r for r in rows if r["session_queries"] == horizon),
                              key=lambda r: r["rho_cpu_core_price_per_gpu_price"])
                ax.plot([r["rho_cpu_core_price_per_gpu_price"] for r in part],
                        [100*r[prefix+"_formal_h_star"] for r in part], style, label=label)
            ax.axhline(100*rows[0]["sample_retrieval_coverage"], color="black", linestyle=":",
                       label="Matched256 retrieval coverage")
            ax.set_title(LABELS[workload])
            ax.set_xlabel("CPU-core / GPU-second price ratio ρ")
            ax.set_ylabel("Coverage / projected h* (%)")
            ax.grid(alpha=.15)
        axes[0].legend(fontsize=8)
        fig.suptitle("Coverage versus break-even h* · batch and client concurrency 64")
        finish(fig, "cost-coverage.svg", "Conditional VLM cost held fixed for h*. Values above 100% are unattainable; illustrative capacity prices, not PACE fees.")

        fig, axes = plt.subplots(1, 2, figsize=(11.5, 5))
        for method in METHODS:
            rows = [r for r in tables["accuracy-workload-mixes"] if r["radius_km"] == 25 and
                    r["metric"] == method+"_accuracy"]
            x = [r["im2_photo_share"] for r in rows]
            axes[0].plot(x, [100*r["estimate"] for r in rows], "o-", color=COLORS[method], label=method)
            axes[0].fill_between(x, [100*r["resample_p025"] for r in rows],
                                [100*r["resample_p975"] for r in rows], color=COLORS[method], alpha=.10)
        axes[0].set_title("Full-cohort accuracy · 25 km")
        axes[0].set_ylabel("Correct photos (%)")
        axes[0].legend(ncol=2, fontsize=8)
        for size in (1, 64):
            rows = [r for r in tables["synthetic-workload-mixes"] if r["batch_and_client_concurrency"] == size
                    and r["rho_cpu_core_price_per_gpu_price"] == .05 and r["session_queries"] is None]
            axes[1].plot([r["im2_photo_share"] for r in rows],
                         [100*r["modeled_saving_fraction"] for r in rows], "o-", label="Size "+str(size))
        axes[1].axhline(0, color="black", linewidth=.8)
        axes[1].set_title("Matched256 window cost · ρ=.05, large-session limit")
        axes[1].set_ylabel("Modeled saving versus paired baseline (%)")
        axes[1].legend(fontsize=8)
        for ax in axes:
            ax.set_xlabel("Synthetic Im2 photo share (remainder: YFCC removed)")
            ax.set_xticks([0, .25, .5, .75, 1])
            ax.grid(alpha=.15)
        fig.suptitle("Synthetic benchmark mixtures · separate accuracy and cost populations")
        finish(fig, "workload-mixes.svg", "Accuracy bands: descriptive photographer-resampling percentiles. Cost lines: deterministic homogeneous windows; no mixed-throughput claim.")


def readme(tables, replicates, seed):
    counts = positive_grid_counts(tables["cost-comparison"])
    accuracy = {(r["workload"], r["method"]): r for r in tables["accuracy"] if r["radius_km"] == 25}
    lines = ["# Task 6 GPU follow-up — 2026-11-20", "",
        "This additive CPU analysis replays fresh GPU retrieval with the unchanged",
        "Task 4 cutoffs and the same paired VLM answers. The original",
        "[Task 6 tables](../README.md), [Task 4 results](../../task4/README.md) and",
        "[Task 5 CPU study](../../task5/full-study/README.md) remain separate.", "",
        "Read the [GPU evaluation findings](../../../docs/findings/task6-gpu-addendum-2026-11-20.md)",
        "for hypothesis diagnosis and remaining limits.", "",
        "| Accuracy within 25 km | Paired VLM | Fresh retrieval | Fresh GeoCache | Paired oracle |",
        "|---|---:|---:|---:|---:|"]
    for workload in HEADLINES:
        values = [accuracy[workload, method] for method in METHODS]
        lines.append("| "+LABELS[workload]+" | "+" | ".join(
            f"{r['correct']}/{r['photos']} ({100*r['accuracy']:.4f}%)" for r in values)+" |")
    lines += ["", "The fresh oracle chooses the better candidate using truth; it is not deployable.",
        "Frozen photographer folds and cutoffs 7/8 (Im2) and 7 (YFCC) are preserved.",
        "The truth CSVs are hash-bound inputs from the original CPU exact archive.",
        "All 42 overlapping fresh accuracy fractions match the completed",
        "[Task 5 numerical audit](../../task5/gpu-addendum/numerical-audit.json).", "",
        f"The primary GPU cost model has positive savings in {counts['gpu_positive_modeled_saving']}/{counts['positive_price_scenarios']}",
        "positive-price scenarios; the original CPU model has",
        f"{counts['cpu_positive_modeled_saving']}/{counts['positive_price_scenarios']}. These are declared scenario counts, not probabilities.",
        "All 448 published GPU cells are verified; 224 primary cells are compared with",
        "the original CPU grid. The other 224 use historical sequential embedding.", "",
        "## Artifacts and evidence boundaries", "",
        "- `accuracy.csv`, `paired-differences.csv`, `routing.csv`: all seven radii, paired",
        "  gains/losses, full-cohort route coverage and accepted errors beyond 25 km.",
        "- `gpu-vs-frozen.csv`, `fresh-reconciliation.csv`: additive fresh/frozen differences.",
        "- `agreement-risk-coverage.csv`: descriptive sweep only; no cutoff selection.",
        "- `accuracy-workload-mixes.csv`: synthetic full-cohort photo shares, normalized",
        f"  within benchmark; {replicates:,} global photographer Poisson(1) resamples, seed {seed}.",
        "  Percentiles describe sensitivity to observed photographer groups, not formal guarantees.",
        "- `cost-comparison.csv`: all 224 primary matched256 CPU/GPU comparisons, prices,",
        "  session horizons, startup amortization and coverage minus projected h*.",
        "- `synthetic-workload-mixes.csv`: 560 deterministic mixtures of homogeneous",
        "  matched256 benchmark windows. Conditional escalated VLM cost is recomputed.",
        "  These are not per-photo timing resamples or measurements of mixed-batch throughput.",
        "- `accuracy.svg`, `cost-coverage.svg`, `workload-mixes.svg`: selected views.",
        "- `settings.json`, `validation.json`: method/source receipts, completed checks",
        "  and deterministic output hashes. No raw query identities or operational paths.", "",
        "The primary embedding prefix includes readiness/fill and iterator launch.",
        "Partial incremental startup is charged once per shared session; the existing",
        "exact corpus is a shared sunk input whose historical build cost is unknown.",
        "The large-session limit removes one-time startup amortization; it is not a",
        "measurement of a persistent loader. CPU and GPU seconds use explicit capacity",
        "price ratios, never an invented PACE fee. Allocation is not active GPU time.",
        "h* holds conditional VLM cost fixed only for its coverage projection.", "",
        "Full-population accuracy and matched256 costs describe different populations.",
        "Synthetic benchmark shares are not scene labels. Simultaneous residency,",
        "model switching, dedicated idle capacity, RAM/storage prices and integrated",
        "service savings remain unmeasured. Existing signal comparisons remain tied",
        "to their original evidence; there is no new calibration, ANN accuracy claim",
        "or formal confidence guarantee. See the [GPU systems addendum](../../task5/gpu-addendum/README.md).", "",
        "## Reproduction", "",
        "From the repository root, use the saved evidence and a new output directory:", "",
        "```bash",
        "python -m analysis.task6_gpu_report \\",
        "  --gpu-evidence PRIVATE_GPU_COLLECTION_ROOT \\",
        "  --exact-archive PRIVATE_CPU_EXACT_ARCHIVE.tar.gz \\",
        "  --out-dir NEW_OUTPUT_DIRECTORY \\",
        f"  --replicates {replicates} --seed {seed}",
        "python -m unittest discover -s tests -p 'test_task6_gpu*.py'",
        "```", "",
        "The GPU input may also be the original collected archive. The loader checks",
        "its manifest fingerprint and every consumed payload, the original CPU archive",
        "hash, the published Task 4 record hashes and the frozen split checksum.",
        "The default numerical audit and CPU/GPU cost inputs are the published Task 5",
        "files in this repository. No model environment, GPU, search job or new inference",
        "is required. NumPy and Matplotlib are the analysis dependencies.", "",
        "Private integration tests use `GEO_TASK6_GPU_BUNDLE` and",
        "`GEO_TASK6_GPU_EXACT_ARCHIVE` when set; otherwise they are skipped.", ""]
    return "\n".join(lines)


def build_report(gpu_evidence, exact_archive, repo_root, out_dir, replicates=1000,
                 seed=20261121, numerical_audit=None):
    repo_root, out_dir = Path(repo_root), Path(out_dir)
    require(not out_dir.exists(), "Output directory already exists; use a new directory")
    costs = build_gpu_cost_tables(repo_root/"results/task5/gpu-addendum", repo_root/"results/task5/full-study")
    numerical_path = Path(numerical_audit) if numerical_audit is not None else repo_root/"results/task5/gpu-addendum/numerical-audit.json"
    numerical_bytes = numerical_path.read_bytes()
    require(sha(numerical_bytes) == costs["settings"]["gpu_input_sha256"]["numerical-audit.json"],
            "Numerical audit differs from published cost eligibility")
    inputs = load_accuracy_inputs(gpu_evidence, exact_archive, repo_root, json.loads(numerical_bytes))
    accuracy = build_gpu_accuracy_tables(*inputs[:4], numerical_audit=json.loads(numerical_bytes),
                                         replicates=replicates, seed=seed)
    tables = dict(accuracy["tables"])
    require(not set(tables).intersection(costs["tables"]), "Duplicate aggregate output table")
    tables.update(costs["tables"])
    require(accuracy["settings"]["numerical_audit_fractions_crosschecked"] == 42, "Incomplete paired replay")
    settings = {"schema": "task6-gpu-follow-up-v1", "seed": seed, "replicates": replicates,
        "scope": "Additive CPU analysis; fresh GPU fixed-policy accuracy and sampled modeled costs remain distinct",
        "accuracy": accuracy["settings"], "cost": costs["settings"],
        "source_receipts": {**inputs[4], "numerical_audit_sha256": sha(numerical_bytes)},
        "source_modules_sha256": {"analysis/"+name: sha256(repo_root/"analysis"/name) for name in SOURCE_MODULES}}
    validation = {"status": "passed", "accuracy_fractions": len(tables["accuracy"]),
        "numerical_audit_fractions_crosschecked": 42,
        "full_headline_photos": sum(row["photos"] for row in tables["fresh-reconciliation"]),
        "identity_join": "dataset_and_query_id", "frozen_cutoffs_preserved": True,
        "truth_distances_recomputed": True, "gpu_cost_cells_verified": costs["settings"]["verified_gpu_cost_cells"],
        "positive_price_grid": positive_grid_counts(tables["cost-comparison"]),
        "table_rows": {name: len(rows) for name, rows in tables.items()},
        "new_inference": False, "historical_outputs_replaced": False,
        "guarantee_established": False}
    out_dir.mkdir(parents=True)
    for name, rows in tables.items():
        write_csv(out_dir/(name+".csv"), rows)
    figures(tables, out_dir)
    (out_dir/"README.md").write_text(readme(tables, replicates, seed), encoding="utf-8")
    write_json(out_dir/"settings.json", settings)
    validation["files_sha256"] = {path.name: sha256(path) for path in sorted(out_dir.iterdir())}
    write_json(out_dir/"validation.json", validation)
    return validation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpu-evidence", type=Path, required=True)
    parser.add_argument("--exact-archive", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--numerical-audit", type=Path)
    parser.add_argument("--replicates", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261121)
    args = parser.parse_args()
    result = build_report(args.gpu_evidence, args.exact_archive, args.repo_root, args.out_dir,
                          args.replicates, args.seed, args.numerical_audit)
    print(json.dumps({key: result[key] for key in
                     ("status", "accuracy_fractions", "gpu_cost_cells_verified", "positive_price_grid", "table_rows")}, sort_keys=True))


if __name__ == "__main__":
    main()
