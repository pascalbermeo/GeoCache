"""Render held-out and transfer risk–coverage curves from Task 3 outputs."""

import csv
from collections import defaultdict
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter


def main():
    out = Path(sys.argv[1])
    metrics = json.loads((out / "task3-summary.json").read_text())
    points = defaultdict(list)
    with (out / "task3-risk-coverage.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            points[r["workload"], r["method"]].append((float(r["coverage"]), float(r["empirical_risk"])))
    styles = {
        "agreement": ("#006986", "Agreement", "o"),
        "top1_distance": ("#A84716", "Top-1 distance", None),
    }
    panels = [
        ("im2gps3k", "Im2GPS3k", "Two photographer-disjoint test folds"),
        ("yfcc4k_photographer_removed", "YFCC4k", "Same photographer removed • cutoff from Im2GPS3k"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.2), sharex=True, sharey=True, facecolor="white")
    fig.suptitle("GeoCache · Retrieval risk vs. coverage", x=0.075, y=0.96, ha="left",
                 fontweight="bold", fontsize=19, color="#14232E")
    for ax, (key, title, subtitle) in zip(axes, panels):
        ax.set_title(title, loc="left", fontsize=13, fontweight="bold", pad=20, color="#14232E")
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=8.8, color="#485C69")
        ax.axhline(metrics["alpha"], color="#66737C", linestyle=(0, (5, 3)), linewidth=1.1, zorder=1)
        for m, (color, _, marker) in styles.items():
            x, y = zip(*points[key, m])
            ax.plot(x, y, color=color, marker=marker, markersize=3.8, linewidth=1.65, alpha=0.95, zorder=2)
            point = metrics["workloads"][key]["routers"][m]
            if point["empirical_accepted_risk"] is not None:
                ax.scatter(point["coverage"], point["empirical_accepted_risk"],
                           s=82, marker="D", c=color, edgecolors="white", linewidth=1.05, zorder=3)
        ax.set_xlim(0, 1.02)
        ax.set_ylim(0, 1.02)
        ax.set_xlabel("Coverage · share answered by retrieval", fontsize=9.5, labelpad=8, color="#14232E")
        ax.xaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
        ax.tick_params(axis="both", labelsize=8.5, color="#BAC7CE", labelcolor="#485C69")
        ax.grid(axis="y", color="#E0E8EB", linewidth=0.75)
        ax.spines[["top", "right"]].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#BAC7CE")
    axes[0].set_ylabel("Risk · share of accepted answers >25 km off", fontsize=9.5, labelpad=8, color="#14232E")
    legend = [Line2D([0], [0], color=v[0], label=v[1], marker=v[2], markersize=4) for v in styles.values()]
    legend.extend([
        Line2D([0], [0], color="#66737C", label="10% target risk", linestyle=(0, (5, 3))),
        Line2D([0], [0], color="#415B6B", label="Calibrated policy", marker="D", linestyle="None", markersize=6),
    ])
    fig.legend(handles=legend, loc="lower left", bbox_to_anchor=(0.065, 0.012),
               ncol=4, frameon=False, fontsize=9, labelcolor="#273C47")
    fig.subplots_adjust(left=0.075, right=0.98, top=0.77, bottom=0.19, wspace=0.14)
    fig.savefig(out / "task3-risk-coverage.png", dpi=190, facecolor="white")


if __name__ == "__main__":
    main()
