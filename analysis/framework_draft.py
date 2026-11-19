"""Draft workflow. Run from repository root: python -m analysis.framework_draft --help.

Commands bind/prepare/fit/calibrate/crossfit/evaluate create new files only. All
thresholds, model artifacts, filters and photographer assignments are recorded.
See docs/findings/framework-draft-2026-11-11.md for executable examples and limits.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import uuid

from geocache.contracts import RetrievalSpec, fingerprint, km, sha256_file, write_json
from geocache.index.results import ArraySearch, Metadata, load_queries
from geocache.pipeline import GeoCache
from geocache.router.calibration import check_policy, photographer_folds, policy_for
from geocache.router.scoring import ScoreModel
from geocache.router.signals import GEVTail
from geocache.telemetry.records import CostRates, JsonlRecorder, sum_known
from geocache.vlm.client import VisionClient


def read_json(path):
    with open(path, encoding="utf-8") as stream:
        return json.load(stream)


def bind(args):
    queries, _ = load_queries(args.query_csv, args.author_column)
    import numpy as np
    scores, rows = np.load(args.scores, mmap_mode="r"), np.load(args.rows, mmap_mode="r")
    if scores.ndim != 2 or rows.shape != scores.shape or len(queries) != len(rows):
        raise ValueError("arrays must match the complete original query table in order")
    paths = {"scores": args.scores, "rows": args.rows, "queries": args.query_csv, "metadata": args.metadata}
    if args.index_file:
        paths["index"] = args.index_file
    if args.checkpoint_file:
        paths["checkpoint"] = args.checkpoint_file
    write_json(args.out, {"version": 1, "index_id": args.index_id,
                         "input_filter": args.input_filter,
                         "query_ids": [q.query_id for q in queries], "source_note": args.source_note,
                         "sha256": {key: sha256_file(path) for key, path in paths.items()}})


def resource_identity(binding):
    return fingerprint({"declared_index": binding["index_id"],
                        **{key: binding["sha256"].get(key) for key in ("metadata", "index", "checkpoint")}})


def source_from(payload, photos=""):
    source = payload["source"]
    binding = read_json(source["binding"])
    if sha256_file(source["metadata"]) != binding["sha256"]["metadata"]:
        raise ValueError("metadata differs from bound index metadata")
    spec = RetrievalSpec(**payload["spec"])
    if resource_identity(binding) != spec.index_id:
        raise ValueError("binding and retrieval index identity differ")
    order = {"none": 0, "own": 1, "photographer": 2}
    if order[binding["input_filter"]] > order[spec.filter_policy]:
        raise ValueError("cannot undo filtering already applied to the bound arrays")
    queries, truth = load_queries(source["query_csv"], source["author_column"], photos)
    if [q.query_id for q in queries] != binding["query_ids"]:
        raise ValueError("query order differs from binding")
    search = ArraySearch(source["scores"], source["rows"], source["query_csv"], source["binding"])
    return queries, truth, Metadata.from_csv(source["metadata"]), search, spec


def prepare(args):
    binding = read_json(args.binding)
    if args.index_id != binding["index_id"]:
        raise ValueError("declared index differs from binding")
    spec = RetrievalSpec(resource_identity(binding), args.filter, args.top_k, args.agreement_k, args.radius_km)
    payload = {"version": 1, "dataset": args.dataset, "spec": asdict(spec),
               "source": {key: getattr(args, key) for key in
                          ("binding", "metadata", "scores", "rows", "query_csv", "author_column")}}
    queries, truth, metadata, search, spec = source_from(payload)
    model = ScoreModel.agreement(spec)
    pipeline = GeoCache(search, metadata, spec, model,
                        {"spec_id": spec.identity, "model_id": model.identity, "threshold": None}, None)
    records = []
    for query, gps in zip(queries, truth):
        result = pipeline.retrieve(query)
        predicted = result["candidates"][0].gps if result["candidates"] else None
        records.append({"query_id": query.query_id, "photographer": query.photographer,
                        "truth": gps, "retrieval": predicted,
                        "retrieval_error_km": km(gps, predicted) if predicted else None,
                        "features": result["signals"], "filtering": result["filtering"]})
    payload["records"] = records
    payload["binding_sha256"] = sha256_file(args.binding)
    payload["artifact_id"] = fingerprint(payload)
    write_json(args.out, payload)


def feature_data(path):
    from geocache.contracts import Query
    data = read_json(path)
    saved_id = data.pop("artifact_id")
    if saved_id != fingerprint(data):
        raise ValueError("feature artifact fingerprint mismatch")
    data["artifact_id"] = saved_id
    queries = [Query(r["query_id"], r["photographer"]) for r in data["records"]]
    if not queries or len({q.query_id for q in queries}) != len(queries):
        raise ValueError("feature query IDs must be nonempty and unique")
    return data, queries, RetrievalSpec(**data["spec"])


def scores_labels(data, model, error_km):
    scores, wrong = [], []
    for record in data["records"]:
        features = record["features"]
        if features is not None:
            features = dict(features)
            if model.gev:
                features["gev_cdf"] = model.gev.cdf(features["top1_similarity"])
        scores.append(None if features is None else model.score(features))
        error = record["retrieval_error_km"]
        wrong.append(error is None or error > error_km)
    return scores, wrong


def fit(args):
    import math
    if not math.isfinite(args.error_km) or args.error_km <= 0:
        raise ValueError("error distance must be positive and finite")
    data, queries, spec = feature_data(args.features)
    eligible = [i for i, r in enumerate(data["records"]) if r["features"] is not None]
    features = [dict(data["records"][i]["features"]) for i in eligible]
    correct = [data["records"][i]["retrieval_error_km"] <= args.error_km for i in eligible]
    gev = GEVTail.fit([s["top1_similarity"] for s, good in zip(features, correct) if not good]) if args.with_gev else None
    if gev:
        for row in features:
            row["gev_cdf"] = gev.cdf(row["top1_similarity"])
    model = ScoreModel.fit(features, correct, spec, [queries[i].query_id for i in eligible],
                           [queries[i].photographer for i in eligible], gev)
    # Guard ALL inspected development queries, including incomplete rows excluded from fitting.
    model.payload.update({"development_ids": sorted(q.query_id for q in queries),
                          "development_groups": sorted(set(q.photographer for q in queries)),
                          "training_error_km": args.error_km, "development_artifact": data["artifact_id"]})
    write_json(args.out, model.payload)


def calibrate_command(args):
    data, queries, spec = feature_data(args.features)
    model = ScoreModel(read_json(args.model)) if args.model else ScoreModel.agreement(spec)
    if model.payload.get("training_error_km", args.error_km) != args.error_km:
        raise ValueError("training and calibration error distances differ")
    scores, wrong = scores_labels(data, model, args.error_km)
    policy = policy_for(model, spec, queries, scores, wrong, args.alpha, args.delta,
                        args.error_km, data["dataset"], args.min_accepted)
    write_json(args.out, {"version": 1, "mode": "single", "model": model.payload,
                         "spec": asdict(spec), "policy": policy, "source_artifact": data["artifact_id"]})


def crossfit(args):
    data, queries, spec = feature_data(args.features)
    model = ScoreModel(read_json(args.model)) if args.model else ScoreModel.agreement(spec)
    if model.payload.get("training_error_km", args.error_km) != args.error_km:
        raise ValueError("training and calibration error distances differ")
    assignments = photographer_folds(queries, args.seed)
    scores, wrong = scores_labels(data, model, args.error_km)
    policies = {}
    for test_fold in (0, 1):
        calibration = [i for i, q in enumerate(queries) if assignments[q.query_id] != test_fold]
        policies[str(test_fold)] = policy_for(model, spec, [queries[i] for i in calibration],
                                              [scores[i] for i in calibration], [wrong[i] for i in calibration],
                                              args.alpha, args.delta / 2, args.error_km,
                                              data["dataset"], args.min_accepted)
    write_json(args.out, {"version": 1, "mode": "crossfit", "model": model.payload,
                         "spec": asdict(spec), "policies": policies, "assignments": assignments,
                         "seed": args.seed, "family_delta": args.delta,
                         "source_artifact": data["artifact_id"]})


def summary(records, thresholds, error_km):
    import numpy as np
    n = len(records)
    if n == 0:
        raise ValueError("cannot summarize an empty evaluation")
    accuracy = {}
    for method in ("retrieval", "vlm", "geocache", "oracle"):
        accuracy[method] = {str(d): sum(r["errors_km"][method] is not None and r["errors_km"][method] <= d for r in records) / n for d in thresholds}
    accepted = [r for r in records if r["route"] == "retrieval"]
    baseline_cost = sum_known(r["cost_usd"]["vlm"] for r in records)
    mixed_cost = sum_known(r["cost_usd"]["geocache"] for r in records)
    overhead_cost = sum_known(r["cost_usd"]["overhead"] for r in records)
    retrieval_cost = sum_known(r["cost_usd"]["retrieval"] for r in records)
    oracle_cost = sum_known(r["cost_usd"]["oracle"] for r in records)
    def latency(key):
        values = [r["latency_s"][key] for r in records]
        if any(v is None for v in values):
            return None
        return {"mean": float(np.mean(values)), "p50": float(np.percentile(values, 50)), "p95": float(np.percentile(values, 95))}
    return {"n": n, "accuracy": accuracy, "coverage": len(accepted) / n,
            "retrieval_risk": sum(r["errors_km"]["retrieval"] is None or r["errors_km"]["retrieval"] > error_km for r in accepted) / len(accepted) if accepted else None,
            "error_km": error_km, "unresolved": sum(r["route"] == "unresolved" for r in records),
            "vlm_failures": sum(r["vlm"]["gps"] is None for r in records),
            "latency_s": {k: latency(k) for k in ("retrieval", "vlm", "geocache", "oracle")},
            "mean_cost_usd": {"always_vlm": None if baseline_cost is None else baseline_cost / n,
                              "geocache": None if mixed_cost is None else mixed_cost / n,
                              "always_retrieval": None if retrieval_cost is None else retrieval_cost / n,
                              "oracle_both_paths": None if oracle_cost is None else oracle_cost / n},
            "savings_fraction": None if not baseline_cost or mixed_cost is None else 1 - mixed_cost / baseline_cost,
            "h_star_constant_vlm_cost_reference": None if not baseline_cost or overhead_cost is None else overhead_cost / baseline_cost,
            "cost_note": "h* assumes constant VLM cost; direct paired cost sums account for differing query costs. Missing rates/times remain null.",
            "guarantee_established": False,
            "accuracy_delta_geocache_minus_vlm": {str(d): accuracy["geocache"][str(d)] - accuracy["vlm"][str(d)] for d in thresholds}}


def evaluate(args):
    data, _, _ = feature_data(args.features)
    if sha256_file(data["source"]["binding"]) != data["binding_sha256"]:
        raise ValueError("array binding changed since feature preparation")
    artifact = read_json(args.policy)
    model = ScoreModel(artifact["model"])
    queries, truth, metadata, search, spec = source_from(data, args.photos)
    policies = artifact["policies"] if artifact["mode"] == "crossfit" else {"single": artifact["policy"]}
    if artifact["mode"] == "crossfit" and artifact["source_artifact"] != data["artifact_id"]:
        raise ValueError("crossfit policies apply only to their frozen query manifest")
    selected = []
    for query in queries:
        key = str(artifact["assignments"][query.query_id]) if artifact["mode"] == "crossfit" else "single"
        policy = policies[key]
        check_policy(policy, model, spec, [query])
        if policy["dataset"] != data["dataset"] and not args.allow_transfer:
            raise ValueError("different dataset: explicitly use --allow-transfer (no transferred guarantee)")
        selected.append(policy)
    if len({p["error_km"] for p in selected}) != 1:
        raise ValueError("policies use different target distances")
    for query in queries:
        if not Path(query.image_path).is_file():
            raise ValueError(f"missing query image: {query.query_id}")
    for output in (args.records, args.out):
        if Path(output).exists():
            raise FileExistsError(output)
    if Path(args.records).resolve() == Path(args.out).resolve():
        raise ValueError("records and summary need different paths")
    if args.live:
        from geocache.index.live import LiveG3Search
        if not all((args.index, args.checkpoint, args.g3_code)):
            raise ValueError("--live needs --index, --checkpoint and --g3-code")
        binding = read_json(data["source"]["binding"])
        for key, path in (("index", args.index), ("checkpoint", args.checkpoint)):
            if key not in binding["sha256"] or sha256_file(path) != binding["sha256"][key]:
                raise ValueError(f"live {key} needs a matching hash recorded by bind")
        search = LiveG3Search(args.g3_code, args.checkpoint, args.index, metadata, queries,
                              spec, args.device, args.threads)
    import os
    vlm = VisionClient(args.vlm_url, args.vlm_model, os.environ.get(args.api_key_env),
                       args.timeout, args.retries, profile=args.vlm_profile)
    rates = CostRates(args.cpu_rate, args.embed_rate, args.vlm_rate, args.input_rate, args.output_rate,
                      args.setup_cost_per_query)
    run_id, records = str(uuid.uuid4()), []
    with JsonlRecorder(args.records) as recorder:
        for query, target, policy in zip(queries, truth, selected):
            pipeline = GeoCache(search, metadata, spec, model, policy, vlm)
            result = pipeline.predict(query)  # routing decision happens before any baseline call
            baseline = result["vlm_result"] or vlm.predict(query)
            retrieved = result["candidates"][0].gps if result["candidates"] else None
            errors = {"retrieval": None if retrieved is None else km(target, retrieved),
                      "vlm": None if baseline.gps is None else km(target, baseline.gps),
                      "geocache": None if result["answer"] is None else km(target, result["answer"])}
            valid = [v for k, v in errors.items() if k in {"retrieval", "vlm"} and v is not None]
            errors["oracle"] = min(valid) if valid else None
            overhead_cost, vlm_cost = rates.retrieval(result["timings"]), rates.vlm(baseline)
            retrieval_cost = rates.retrieval(result["timings"], include_router=False)
            mixed = sum_known([overhead_cost, 0.0 if result["route"] == "retrieval" else vlm_cost])
            retrieval_s = None if result["overhead_s"] is None else max(0.0, result["overhead_s"] - result["timings"]["router_s"])
            record = {"run_id": run_id, "query_id": query.query_id, "photographer": query.photographer,
                      "dataset": data["dataset"], "spec_id": spec.identity, "model_id": model.identity,
                      "policy_id": fingerprint(policy), "threshold": policy["threshold"],
                      "route": result["route"], "reason": result["reason"], "score": result["score"],
                      "features": result["signals"], "filtering": result["filtering"],
                      "predictions": {"retrieval": retrieved, "vlm": baseline.gps, "geocache": result["answer"]},
                      "errors_km": errors, "timings": result["timings"], "vlm": baseline.as_dict(),
                      "latency_s": {"retrieval": retrieval_s, "vlm": baseline.elapsed_s, "geocache": result["total_s"],
                                    "oracle": sum_known([retrieval_s, baseline.elapsed_s])},
                      "cost_usd": {"overhead": overhead_cost, "retrieval": retrieval_cost, "vlm": vlm_cost,
                                   "geocache": mixed, "oracle": sum_known([retrieval_cost, vlm_cost])}}
            recorder.write(record)
            records.append(record)
    target_km = selected[0]["error_km"]
    report = summary(records, [1, 25, 100, 200, 750, 1500, 2500], target_km)
    # Descriptive held-out curves; never feed these back into cutoff selection.
    grid = range(spec.agreement_k) if model.payload["kind"] == "agreement" else [i / 20 for i in range(21)]
    curve = []
    for threshold in grid:
        accepted = [r for r in records if r["score"] is not None and r["score"] >= threshold]
        errors = sum(r["errors_km"]["retrieval"] is None or r["errors_km"]["retrieval"] > target_km for r in accepted)
        curve.append({"threshold": threshold, "accepted": len(accepted), "coverage": len(accepted) / len(records),
                      "empirical_risk": errors / len(accepted) if accepted else None})
    report["heldout_risk_coverage_descriptive_only"] = curve
    report.update({"run_id": run_id, "created_utc": datetime.now(timezone.utc).isoformat(),
                   "python": platform.python_version(), "platform": platform.platform(),
                   "spec": asdict(spec), "source_artifact": data["artifact_id"],
                   "rates": asdict(rates), "mode": "live" if args.live else "saved_arrays",
                   "model": args.vlm_model, "vlm_request_settings": vlm.request_settings(),
                   "policy_artifact_sha256": sha256_file(args.policy),
                   "retrieval_setup_s": getattr(search, "setup_s", None),
                   "baseline_accounting": "one VLM invocation sequence per query; reuse fallback result for paired always-VLM; all failed answers count as wrong; setup excluded from latency"})
    write_json(args.out, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("bind", help="pin team array provenance and original query order")
    p = commands.add_parser("prepare", help="turn fresh arrays into filtered retrieval features")
    for command in (b, p):
        for name in ("scores", "rows", "query-csv", "author-column", "metadata", "index-id"):
            command.add_argument("--" + name, required=True)
    b.add_argument("--source-note", required=True)
    b.add_argument("--input-filter", choices=["none", "own", "photographer"], required=True)
    b.add_argument("--index-file", help="optional full index hash; required for later live evaluation")
    b.add_argument("--checkpoint-file", help="optional checkpoint hash; required for later live evaluation")
    p.add_argument("--binding", required=True)
    p.add_argument("--dataset", required=True)
    p.add_argument("--filter", choices=["none", "own", "photographer"], default="photographer")
    p.add_argument("--top-k", type=int, default=20)
    p.add_argument("--agreement-k", type=int, default=10)
    p.add_argument("--radius-km", type=float, default=25)
    f = commands.add_parser("fit", help="optional development-only learned score")
    f.add_argument("--with-gev", action="store_true")
    c = commands.add_parser("calibrate", help="one explicit calibration partition / transfer policy")
    x = commands.add_parser("crossfit", help="photographer-disjoint two-fold calibration")
    x.add_argument("--seed", required=True)
    for command in (c, x):
        command.add_argument("--model")
        command.add_argument("--alpha", type=float, required=True)
        command.add_argument("--delta", type=float, required=True)
        command.add_argument("--min-accepted", type=int, default=1)
    for command in (f, c, x):
        command.add_argument("--error-km", type=float, required=True)
    e = commands.add_parser("evaluate", help="integrated paired baselines; contacts the specified VLM")
    for name in ("policy", "photos", "vlm-url", "vlm-model", "records"):
        e.add_argument("--" + name, required=True)
    e.add_argument("--api-key-env", default="GEOCACHE_VLM_API_KEY")
    e.add_argument("--timeout", type=float, default=120)
    e.add_argument("--retries", type=int, default=None,
                   help="defaults to 0 for generic, 1 for the fixed Task 2 profile")
    e.add_argument("--vlm-profile", choices=["generic", "task2"], default="generic",
                   help="task2 matches the benchmark request; generic preserves the draft request")
    e.add_argument("--allow-transfer", action="store_true")
    e.add_argument("--live", action="store_true")
    for name in ("index", "checkpoint", "g3-code"):
        e.add_argument("--" + name)
    e.add_argument("--device", default="cuda")
    e.add_argument("--threads", type=int, default=4)
    for name in ("cpu-rate", "embed-rate", "vlm-rate", "input-rate", "output-rate"):
        e.add_argument("--" + name, type=float)
    e.add_argument("--setup-cost-per-query", type=float, default=0)
    for command in (f, c, x, e):
        command.add_argument("--features", required=True)
    for command in (b, p, f, c, x, e):
        command.add_argument("--out", required=True)
    args = parser.parse_args()
    {"bind": bind, "prepare": prepare, "fit": fit, "calibrate": calibrate_command,
     "crossfit": crossfit, "evaluate": evaluate}[args.command](args)


if __name__ == "__main__":
    main()
