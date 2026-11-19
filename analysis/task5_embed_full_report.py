"""Export the audited embedding table and descriptive figure; no inference.

python -m analysis.task5_embed_full_report --out-dir results/task5/embed-full-7162800
Requires the scientific audit JSON, matplotlib and an unused output directory.
Repeated image executions are not independent images; no confidence claim is made.
"""
import argparse
import csv
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path,
                        default=Path("results/task5/embed-full-7162800-audit.json"))
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--preview-png", type=Path,
                        help="Optional local PNG for visual inspection")
    args = parser.parse_args()
    data = json.loads(args.audit.read_text())
    if data.get("status") != "passed" or len(data["pooled_measurements"]) != 14:
        raise ValueError("Expected the passed two-dataset, seven-batch audit")
    if args.out_dir.exists() or (args.preview_png and args.preview_png.exists()):
        raise FileExistsError("Use unused output paths; existing evidence is preserved")
    rows = []
    for record in data["pooled_measurements"]:
        rows.append({"dataset": record["dataset"], "batch_size": record["batch_size"],
                     "unique_images": record["unique_images"], "repeats": record["repeats"],
                     "measured_batches": record["measured_batches"],
                     "image_executions": record["image_executions"],
                     "sum_batch_wall_s": record["sum_batch_wall_s"],
                     "amortized_ms_per_image": record["amortized_wall_s_per_image"] * 1000,
                     "sequential_batch_images_per_s": record["sequential_batch_images_per_s"],
                     "batch_wall_p50_s": record["batch_wall_p50_s"],
                     "batch_wall_p95_s": record["batch_wall_p95_s"],
                     "torch_peak_allocated_gib": record["cuda_peak_allocated_bytes"] / 2 ** 30,
                     "torch_peak_reserved_gib": record["cuda_peak_reserved_bytes"] / 2 ** 30})
    args.out_dir.mkdir(parents=True)
    with (args.out_dir / "embedding-batches.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    matplotlib.rcParams.update({"font.size": 10, "svg.hashsalt": "task5-embedding-7162800"})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    for dataset, label, color in (("im2gps3k", "Im2GPS3k", "#1565c0"),
                                  ("yfcc4k", "YFCC4k", "#00897b")):
        selected = [row for row in rows if row["dataset"] == dataset]
        x = [row["batch_size"] for row in selected]
        axes[0].plot(x, [row["amortized_ms_per_image"] for row in selected],
                     marker="o", color=color, label=label)
        axes[1].plot(x, [row["batch_wall_p95_s"] for row in selected],
                     marker="o", color=color, label=label)
    for axis in axes:
        axis.set_xscale("log", base=2)
        axis.set_xticks([1, 2, 4, 8, 16, 32, 64], ["1", "2", "4", "8", "16", "32", "64"])
        axis.set_xlabel("Batch size")
        axis.grid(alpha=0.2)
        axis.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Amortized wall time (ms/image)")
    axes[1].set_ylabel("Batch completion p95 (seconds)")
    axes[0].legend(frameon=False)
    fig.suptitle("G3 embedding performance on one A40", fontsize=14)
    fig.text(0.5, 0.9, "512 fixed images per dataset; repeated sequential batches", ha="center")
    fig.text(0.5, 0.035, "Includes image preparation and transfers. Excludes startup, checks and writes.\n"
             "Amortized time is not request latency; descriptive results from one job.",
             ha="center", fontsize=9)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.8, bottom=0.22, wspace=0.3)
    fig.savefig(args.out_dir / "embedding-batches.svg", metadata={"Date": None,
                "Creator": "GeoCache Task 5 scientific report"})
    if args.preview_png:
        fig.savefig(args.preview_png, dpi=150, metadata={"Software": "GeoCache Task 5 scientific report"})
    plt.close(fig)


if __name__ == "__main__":
    main()
