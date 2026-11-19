"""Reproduce Task 6 CPU-only evaluation aggregates from private saved evidence.

No inference, index loading, search, cluster access, or public per-photo output.
The output directory must be new. Task 4 accuracy and Task 5 sampled costs remain
separate experiments. See results/task6/README.md for scope and interpretation.
"""
import argparse
import json
from pathlib import Path

from analysis.task6_accuracy import build_accuracy_tables
from analysis.task6_common import HEADLINES, METHODS, RADII, require, sha256, write_csv, write_json
from analysis.task6_cost import build_cost_tables
from analysis.task6_evidence import load_verified_workloads
from analysis.task6_signals import build_signal_tables


LABELS = {"im2gps3k":"Im2GPS3k", "yfcc4k_photographer_removed":"YFCC · photographer removed",
          "yfcc4k_own_removed":"YFCC · own image removed", "yfcc4k_unfiltered":"YFCC · unfiltered"}
COLORS = {"vlm":"#596878", "retrieval":"#c77a25", "geocache":"#147c76", "oracle":"#875b9f"}


def figures(tables, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,
                         "svg.hashsalt":"geocache-task6-20261119","font.family":"DejaVu Sans"})
    def finish(fig, name, footnote):
        fig.text(.5,.02,footnote,ha="center",fontsize=9)
        fig.tight_layout(rect=(0,.07,1,.95))
        fig.savefig(output/name,metadata={"Date":None,"Creator":"GeoCache Task 6 analysis"})
        plt.close(fig)

    fig,axes=plt.subplots(2,2,figsize=(11,8.5))
    order=("im2gps3k","yfcc4k_photographer_removed","yfcc4k_own_removed","yfcc4k_unfiltered")
    for ax,name in zip(axes.flat,order):
        for method in METHODS:
            rows=[r for r in tables["accuracy"] if r["workload"]==name and r["method"]==method]
            ax.plot(range(7),[100*r["accuracy"] for r in rows],"o-",color=COLORS[method],label=method)
        ax.set_xticks(range(7),[str(x) for x in RADII]);ax.set_ylim(0,100)
        ax.set_title(LABELS[name]);ax.set_xlabel("Radius (km; categorical spacing)")
        ax.set_ylabel("Correct photos (%)");ax.grid(alpha=.15)
    axes[0,0].legend(ncol=2,fontsize=9)
    fig.suptitle("Frozen Task 4 accuracy · paired outcomes at seven radii")
    finish(fig,"accuracy.svg","Oracle uses ground truth. YFCC variants share photos and VLM outcomes; they are not independent tests.")

    fig,axes=plt.subplots(1,2,figsize=(11,4.8))
    for ax,name in zip(axes,HEADLINES):
        rows=[r for r in tables["agreement-risk-coverage"] if r["workload"]==name and r["accepted"]]
        ax.plot([100*r["coverage"] for r in rows],[100*r["accepted_risk"] for r in rows],"o-",color=COLORS["geocache"],label="Descriptive threshold sweep")
        frozen=next(r for r in tables["routing"] if r["workload"]==name)
        ax.scatter([100*frozen["retrieval_coverage"]],[100*frozen["accepted_risk"]],marker="*",s=180,color="#b5303c",zorder=4,label="Frozen evaluated policy")
        ax.axhline(10,color="black",linestyle="--",linewidth=1,label="Configured risk target")
        ax.set_title(LABELS[name]);ax.set_xlabel("Retrieval coverage (%)");ax.set_ylabel("Accepted retrieval error >25 km (%)");ax.grid(alpha=.15)
    axes[0].legend(fontsize=8)
    fig.suptitle("Agreement risk and coverage · held-out/transfer diagnostics")
    finish(fig,"risk-coverage.svg","No test-label threshold tuning. Im2 frozen point combines cutoffs 7 and 8; the sweep uses one cutoff at a time.")

    fig,axes=plt.subplots(1,2,figsize=(11,4.9))
    for ax,dataset in zip(axes,("im2gps3k","yfcc4k")):
        rows=[r for r in tables["cost-coverage"] if r["dataset"]==dataset and r["batch_and_concurrency"]==64]
        for horizon,label in [(None,"Steady state"),(10000,"10,000 requests/session"),(1000000,"1,000,000 requests/session")]:
            part=sorted([r for r in rows if r["session_queries"]==horizon],key=lambda r:r["rho_cpu_core_price_per_gpu_price"])
            ax.plot([r["rho_cpu_core_price_per_gpu_price"] for r in part],[100*r["formal_h_star"] for r in part],"o-",label=label)
        ax.axhline(100*rows[0]["observed_sample_coverage"],color="black",linestyle="--",label="Matched sample coverage")
        ax.set_title("Im2GPS3k" if dataset=="im2gps3k" else "YFCC · photographer removed")
        ax.set_xlabel("CPU-core / GPU-second price ratio ρ");ax.set_ylabel("Coverage / projected h* (%)");ax.grid(alpha=.15)
    axes[0].legend(fontsize=8)
    fig.suptitle("Matched256 exact cost model · batch and concurrency cap 64")
    finish(fig,"cost-coverage.svg","Conditional VLM cost held fixed for h* only. Illustrative rates; no PACE fee or fresh-accuracy claim.")

    fig,axes=plt.subplots(1,2,figsize=(11,4.9))
    methods=("agreement_frozen","top1_distance_historical","distance_margin_exploratory")
    names=("Agreement","Top-1 distance","Distance margin")
    x=np.arange(3);width=.34
    for i,name in enumerate(HEADLINES):
        rows=[next(r for r in tables["signal-summary"] if r["workload"]==name and r["method"]==m) for m in methods]
        offset=(i-.5)*width
        axes[0].bar(x+offset,[r["auroc_retrieval_correct_25km"] for r in rows],width,label=LABELS[name])
        axes[1].bar(x+offset,[100*r["coverage"] for r in rows],width,label=LABELS[name])
    for ax in axes:ax.set_xticks(x,names);ax.grid(axis="y",alpha=.15)
    axes[0].set_ylabel("AUROC for retrieval correctness within 25 km");axes[0].set_ylim(0,1)
    axes[0].axhline(.5,color="black",linestyle="--",linewidth=.8,label="Chance ranking")
    axes[1].set_ylabel("Calibrated retrieval coverage (%)");axes[1].set_ylim(0,25)
    axes[0].legend(fontsize=8)
    fig.suptitle("Routing signals · frozen policy and exploratory margin comparator")
    finish(fig,"signals.svg","Top-1 and margin have no feasible cutoff on their specified grids. GEV and learned fusion are unevaluated.")

    fig,axes=plt.subplots(1,2,figsize=(11.5,5.0))
    for method in METHODS:
        rows=[r for r in tables["accuracy-workload-mixes"] if r["radius_km"]==25 and r["metric"]==method+"_accuracy"]
        x=[r["im2_photo_share"] for r in rows]
        axes[0].plot(x,[100*r["estimate"] for r in rows],"o-",color=COLORS[method],label=method)
        axes[0].fill_between(x,[100*r["resample_p025"] for r in rows],[100*r["resample_p975"] for r in rows],color=COLORS[method],alpha=.10)
    axes[0].set_title("Frozen full-population accuracy · 25 km");axes[0].set_ylabel("Correct photos (%)");axes[0].legend(fontsize=8,ncol=2)
    for rho in (0.,.01,.05,.1):
        rows=[r for r in tables["synthetic-serial-cost-mixtures"] if r["rho_cpu_core_price_per_gpu_price"]==rho and r["session_queries"] is None]
        x=[r["im2gps3k_share"] for r in rows]
        axes[1].plot(x,[100*r["modeled_saving_fraction"] for r in rows],"o-",label=f"ρ = {rho:g}")
        axes[1].fill_between(x,[100*r["modeled_saving_fraction_resample_p025"] for r in rows],[100*r["modeled_saving_fraction_resample_p975"] for r in rows],alpha=.10)
    axes[1].axhline(0,color="black",linewidth=.8);axes[1].set_ylabel("Modeled saving vs paired baseline (%)")
    axes[1].set_title("Matched256 serial cost · steady state");axes[1].legend(fontsize=8)
    for ax in axes:ax.set_xlabel("Synthetic Im2 photo share (remainder: YFCC removed)");ax.grid(alpha=.15);ax.set_xticks([0,.25,.5,.75,1])
    fig.suptitle("Synthetic benchmark mixtures · separate accuracy and cost evidence")
    finish(fig,"workload-mixes.svg","Bands: photographer-block 2.5th–97.5th resampling percentiles. Not scene classes or formal confidence guarantees.")


def build_report(task4_root, roots, repo_root, out_dir, replicates=1000, seed=20261119):
    repo_root,out_dir=Path(repo_root),Path(out_dir)
    require(not out_dir.exists(), "Output directory already exists; use a new directory")
    workloads,evidence=load_verified_workloads(task4_root,repo_root)
    accuracy=build_accuracy_tables(workloads,replicates,seed)
    split=json.loads((repo_root/"results/task3/im2gps3k_photographer_split.json").read_text())
    historical=json.loads((repo_root/"results/task3/task3-summary.json").read_text())
    signals=build_signal_tables(workloads,split,historical)
    costs,cost_settings=build_cost_tables(repo_root/"results/task5/full-study",roots,workloads,replicates,seed)
    tables={}
    for collection in (accuracy["tables"],signals["tables"],costs):
        for name,rows in collection.items():
            stem=name.removesuffix(".csv").replace("_","-")
            require(stem not in tables,"Duplicate output table")
            tables[stem]=rows
    out_dir.mkdir(parents=True)
    for name,rows in tables.items():write_csv(out_dir/(name+".csv"),rows)
    figures(tables,out_dir)
    modules=("task6_common.py","task6_accuracy.py","task6_cost.py","task6_evidence.py","task6_signals.py","task6_report.py","task5_full_report.py")
    group_sets={name:{r["photographer"] for r in workloads[name]} for name in HEADLINES}
    report={"scope":"Task6 CPU analysis only; frozen accuracy and sampled modeled costs are separate",
        "baseline_source_commit":"c885d2f5647b89606b2b7878a0412462e742680d",
        "task5_scientific_commit":"63cb58c63efdc0fa8a569d2aeadd55813fc69999",
        "evidence_audit":evidence,"accuracy_settings":accuracy["settings"],
        "signal_settings":signals["settings"],"cost_settings":cost_settings,
        "shared_photographers_between_full_headline_datasets":len(group_sets[HEADLINES[0]]&group_sets[HEADLINES[1]]),
        "analysis_source_sha256":{name:sha256(repo_root/"analysis"/name) for name in modules},
        "table_rows":{name:len(rows) for name,rows in tables.items()},
        "files_sha256":{p.name:sha256(p) for p in sorted(out_dir.iterdir())},
        "limitations":["No original truth CSV re-derivation, new inference, or live end-to-end timing.",
            "Synthetic benchmark shares are not landmark/street scene labels.",
            "Photographer resampling holds fitted policies and observed timings fixed; no formal guarantee.",
            "No GEV/learned-fusion development data; no new ANN calibration/accuracy.",
            "Task7 deliverables, history cleanup and team reassignment are outside scope."]}
    write_json(out_dir/"report.json",report)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task4-root",required=True)
    for name in ("embedding","exact","vlm"):parser.add_argument("--"+name+"-root",required=True)
    parser.add_argument("--repo-root",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out-dir",type=Path,required=True)
    parser.add_argument("--replicates",type=int,default=1000)
    parser.add_argument("--seed",type=int,default=20261119)
    args=parser.parse_args()
    roots={name:getattr(args,name+"_root") for name in ("embedding","exact","vlm")}
    result=build_report(args.task4_root,roots,args.repo_root,args.out_dir,args.replicates,args.seed)
    print(json.dumps({"tables":result["table_rows"],"accuracy_fractions_verified":result["evidence_audit"]["accuracy_fractions_verified"]},sort_keys=True))


if __name__=="__main__":main()
