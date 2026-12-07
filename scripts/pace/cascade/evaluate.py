"""Stage 3 of the end-to-end cascade: accuracy and measured cost from one job's outputs.

Ground truth is read only here, after all inference. Accuracy uses the first measured
pass of each workload. Costs are measured walls of one allocation (one A40 plus the
same CPU cores and memory throughout), so any price per allocation-second cancels in
the savings ratio.

Views:
  steady state  cascade = retrieval loop + cascade VLM pass;  baseline = baseline VLM pass
  one session   both add VLM server startup; the cascade adds index/metadata/model loads
                and retrieval warmups. Integrity hashes and self-tests are reported apart.
"""
import argparse
import json
import math
from pathlib import Path

from geocache.contracts import km, write_json
from geocache.index.results import load_queries

RADII = (1, 25, 100, 200, 750, 1500, 2500)
AUTHOR_COLUMNS = {"im2gps3k": "AUTHOR", "yfcc4k": "3"}
# Offline expectation from frozen Task 4 answers with the same rule (exploratory analysis).
OFFLINE_25KM = {"im2gps3k": 1142, "yfcc4k": 842}
SESSION_SETUP = ("index_device_load_s", "metadata_load_s", "model_load_s", "warmup_s")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def json_lines(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def stage_walls(path):
    """Seconds between each stage's start and end event, from the job's stages.jsonl."""
    events = {}
    for event in json_lines(path):
        events.setdefault(event["stage"], {})[event["event"]] = float(event["unix_s"])
    return {stage: marks["end"] - marks["start"] for stage, marks in events.items()
            if "start" in marks and "end" in marks}


def error(answer, truth):
    return math.inf if answer is None else km(answer, truth)


def accuracy(errors):
    n = len(errors)
    return {str(r): {"correct": sum(e <= r for e in errors), "accuracy": sum(e <= r for e in errors) / n}
            for r in RADII}


def answers_by_pass(requests, name):
    rows = [r for r in requests if r["pass"] == name]
    answers = {r["query_id"]: (None if r["result"]["gps"] is None else tuple(r["result"]["gps"])) for r in rows}
    require(len(answers) == len(rows), "Duplicate requests in pass " + name)
    return answers


def mean(values):
    return sum(values) / len(values)


def evaluate(retrieval_dir, vlm_dir, query_csv, dataset, stages):
    retrieval_dir, vlm_dir = Path(retrieval_dir), Path(vlm_dir)
    r_summary = json.loads((retrieval_dir / "summary.json").read_text())
    v_summary = json.loads((vlm_dir / "summary.json").read_text())
    require(r_summary["status"] == "passed" and v_summary["status"] == "passed", "A stage did not pass")
    require(r_summary["mode"] == v_summary["mode"], "Retrieval and VLM stages ran in different modes")
    limit = r_summary.get("limit")
    records = json_lines(retrieval_dir / "records.jsonl")
    requests = json_lines(vlm_dir / "requests.jsonl")
    queries, truth = load_queries(query_csv, AUTHOR_COLUMNS[dataset])
    if limit is not None:
        queries, truth = queries[:limit], truth[:limit]
    require([q.query_id for q in queries] == [r["query_id"] for r in records], "Truth/record order differs")
    passes = {p["pass"]: p for p in v_summary["passes"]}
    cascade_names = sorted(n for n in passes if n.startswith("cascade-"))
    baseline_names = sorted(n for n in passes if n.startswith("baseline-"))
    cascade, baseline = answers_by_pass(requests, cascade_names[0]), answers_by_pass(requests, baseline_names[0])
    escalated = [r["query_id"] for r in records if r["route"] == "vlm"]
    require(set(cascade) == set(escalated), "Cascade pass does not match the routed photos")
    require(set(baseline) == {r["query_id"] for r in records}, "Baseline pass does not cover every photo")

    errors = {"retrieval": [], "vlm": [], "geocache": [], "oracle": []}
    wrong_kept = 0
    for record, target in zip(records, truth):
        e_ret = error(None if record["retrieval"] is None else tuple(record["retrieval"]), target)
        e_vlm = error(baseline[record["query_id"]], target)
        e_geo = e_ret if record["route"] == "retrieval" else error(cascade[record["query_id"]], target)
        errors["retrieval"].append(e_ret)
        errors["vlm"].append(e_vlm)
        errors["geocache"].append(e_geo)
        errors["oracle"].append(min(e_ret, e_vlm))
        wrong_kept += record["route"] == "retrieval" and e_ret > 25
    n = len(records)
    kept = n - len(escalated)
    stability = {"cascade_vs_baseline_same_answer": sum(cascade[q] == baseline[q] for q in escalated),
                 "escalated": len(escalated)}
    for names in (cascade_names, baseline_names):
        if len(names) > 1:
            a, b = answers_by_pass(requests, names[0]), answers_by_pass(requests, names[1])
            stability[names[0] + "_vs_" + names[1] + "_same_answer"] = sum(a[q] == b[q] for q in a)

    setup = r_summary["setup_s"]
    loop = r_summary["processing"]["loop_wall_s"]
    cascade_walls = [passes[name]["pass_wall_s"] for name in cascade_names]
    baseline_walls = [passes[name]["pass_wall_s"] for name in baseline_names]
    walls = stage_walls(stages)
    server = walls.get("vlm_server_startup")
    require(server is not None, "stages.jsonl lacks the VLM server startup stage")
    session_setup = sum(setup[key] for key in SESSION_SETUP)
    steady = {"cascade_s": loop + mean(cascade_walls), "baseline_s": mean(baseline_walls)}
    session = {"cascade_s": session_setup + loop + server + mean(cascade_walls),
               "baseline_s": server + mean(baseline_walls)}
    for view in (steady, session):
        view["saving"] = 1 - view["cascade_s"] / view["baseline_s"]
        view["cascade_s_per_1000_photos"] = 1000 * view["cascade_s"] / n
        view["baseline_s_per_1000_photos"] = 1000 * view["baseline_s"] / n
    tokens = {kind: {key: passes[names[0]][key] for key in ("prompt_tokens", "completion_tokens")}
              for kind, names in (("cascade", cascade_names), ("baseline", baseline_names))}
    return {
        "dataset": dataset, "mode": r_summary["mode"], "photos": n, "router": r_summary["router"],
        "routes": {"retrieval": kept, "vlm": len(escalated), "coverage": kept / n,
                   "retrieval_answers_wrong_25km": wrong_kept,
                   "retrieval_answer_error_rate_25km": wrong_kept / kept if kept else None},
        "accuracy": {method: accuracy(values) for method, values in errors.items()},
        "accuracy_passes": {"cascade": cascade_names[0], "baseline": baseline_names[0]},
        "pilot_limit": limit,
        "offline_expectation_25km": None if limit is not None else OFFLINE_25KM[dataset],
        "vlm_invalid_responses": {name: passes[name]["invalid"] for name in passes},
        "answer_stability": stability,
        "cost": {"allocation": "one A40 with the job's CPU cores and memory for every stage",
                 "steady_state": steady, "one_session": session,
                 "stage_s": {"retrieval_loop": loop, "retrieval_setup": setup, "vlm_server_startup": server,
                             "cascade_vlm_passes": cascade_walls, "baseline_vlm_passes": baseline_walls,
                             "job_stages": walls},
                 "tokens_first_pass": tokens,
                 "note": "Measured walls in one allocation; prices cancel in the ratio. Not PACE billing."},
        "retrieval_reconciliation": r_summary["reconciliation"],
        "label_use": "Ground truth read only by this evaluation, after all inference.",
        "exploratory": "The agreement >= 1 rule was chosen after inspecting Task 4 results; no risk bound.",
    }


def markdown(report):
    acc = report["accuracy"]
    lines = ["# Cascade run: %s, %s mode" % (report["dataset"], report["mode"]), "",
             "Router: retrieval if agreement >= 1, else VLM (exploratory, no risk bound).", "",
             "| Method | " + " | ".join("%d km" % r for r in RADII) + " |",
             "|---|" + "---:|" * len(RADII)]
    for method in ("retrieval", "vlm", "geocache", "oracle"):
        lines.append("| %s | " % method + " | ".join(
            "%d (%.2f%%)" % (acc[method][str(r)]["correct"], 100 * acc[method][str(r)]["accuracy"])
            for r in RADII) + " |")
    routes, cost = report["routes"], report["cost"]
    lines += ["", "Routes: %d retrieval, %d VLM (coverage %.1f%%); %d retrieval answers wrong at 25 km."
              % (routes["retrieval"], routes["vlm"], 100 * routes["coverage"], routes["retrieval_answers_wrong_25km"]),
              ("Pilot of the first %d photos; no offline expectation." % report["pilot_limit"]
               if report["pilot_limit"] else "Offline expectation at 25 km: %d." % report["offline_expectation_25km"]), "",
              "| Cost view | Cascade s | Always-VLM s | Saving |", "|---|---:|---:|---:|"]
    for view in ("steady_state", "one_session"):
        v = cost[view]
        lines.append("| %s | %.1f | %.1f | %.1f%% |" % (view.replace("_", " "), v["cascade_s"], v["baseline_s"], 100 * v["saving"]))
    lines += ["", "VLM invalid responses: %s." % json.dumps(report["vlm_invalid_responses"]),
              "Answer stability: %s." % json.dumps(report["answer_stability"]), ""]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=tuple(AUTHOR_COLUMNS), required=True)
    parser.add_argument("--images", required=True, help="staged image folder; its query CSV holds the truth")
    parser.add_argument("--retrieval-dir", required=True)
    parser.add_argument("--vlm-dir", required=True)
    parser.add_argument("--stages", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir()
    report = evaluate(args.retrieval_dir, args.vlm_dir,
                      Path(args.images) / (args.dataset + "_places365.csv"), args.dataset, args.stages)
    write_json(out / "report.json", report)
    (out / "report.md").write_text(markdown(report))
    print(markdown(report), flush=True)
    return report


if __name__ == "__main__":
    main()
