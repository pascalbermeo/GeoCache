"""Check frozen routing with saved retrieval arrays and fresh Task 2 VLM requests.

Run from the repository root with python -m scripts.pace.task4.pilot --help.
This deliberately balanced integration sample is not a benchmark accuracy or
coverage estimate. Replay does not measure embedding/search or full system cost.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import math
from pathlib import Path
import platform
import uuid

from analysis.framework_draft import feature_data, read_json, source_from, summary
from geocache.contracts import fingerprint, km, sha256_file, write_json
from geocache.pipeline import GeoCache
from geocache.router.calibration import check_policy, photographer_folds
from geocache.router.scoring import ScoreModel
from geocache.telemetry.records import JsonlRecorder
from geocache.vlm.client import VisionClient


WORKLOADS = (
    ("im2gps3k", "im2gps3k", "photographer", "im2gps3k-crossfit-policy.json"),
    ("yfcc4k_unfiltered", "yfcc4k", "none", "yfcc4k-none-transfer-policy.json"),
    ("yfcc4k_own_removed", "yfcc4k", "own", "yfcc4k-own-transfer-policy.json"),
    ("yfcc4k_photographer_removed", "yfcc4k", "photographer",
     "yfcc4k-photographer-transfer-policy.json"),
)
DISTANCES = (1, 25, 100, 200, 750, 1500, 2500)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def calibration_membership(policy, queries):
    require(policy["calibration_ids"] == sorted(q.query_id for q in queries),
            "Frozen calibration query membership differs")
    require(policy["calibration_groups"] == sorted({q.photographer for q in queries}),
            "Frozen calibration photographer membership differs")


def check_task4_settings(artifact, spec):
    """Optional production guard for the already verified Task 4 settings."""
    require((spec.top_k, spec.agreement_k, spec.radius_km) == (20, 10, 25),
            "Task 4 requires top-k 20, agreement-k 10 and radius 25 km")
    if artifact["mode"] == "crossfit":
        require(artifact["seed"] == "im2gps3k-split-2026-11-13", "Task 4 split seed changed")
        policies = [artifact["policies"][str(fold)] for fold in (0, 1)]
        require([p["threshold"] for p in policies] == [7.0, 8.0], "Task 4 held-out cutoffs changed")
    else:
        policies = [artifact["policy"]]
        require(policies[0]["threshold"] == 7.0, "Task 4 transfer cutoff changed")
    require(all(p["error_km"] == 25 for p in policies), "Task 4 error distance changed")


def policies_for(artifact, queries, spec, calibration_data, calibration_queries):
    """Check full artifacts before selecting a pilot subset; never recalibrate."""
    model = ScoreModel(artifact["model"])
    require(model.payload["kind"] == "agreement", "This pilot expects the verified agreement router")
    require(artifact["spec"] == asdict(spec), "Policy artifact retrieval specification differs")
    require(artifact["source_artifact"] == calibration_data["artifact_id"],
            "Policy source feature artifact differs")
    if artifact["mode"] == "crossfit":
        assignments = photographer_folds(queries, artifact["seed"])
        require(artifact["assignments"] == assignments, "Frozen crossfit assignments differ")
        require(set(artifact["policies"]) == {"0", "1"}, "Expected both crossfit policies")
        for fold in (0, 1):
            policy = artifact["policies"][str(fold)]
            calibration_membership(policy, [q for q in queries if assignments[q.query_id] != fold])
            check_policy(policy, model, spec, [q for q in queries if assignments[q.query_id] == fold])
        selected = [artifact["policies"][str(assignments[q.query_id])] for q in queries]
    else:
        require(artifact["mode"] == "single", "Unsupported policy mode")
        policy = artifact["policy"]
        calibration_membership(policy, calibration_queries)
        check_policy(policy, model, spec, queries)
        selected = [policy] * len(queries)
    require(all(p["dataset"] == calibration_data["dataset"] for p in selected),
            "Calibration dataset differs from the policy")
    distances = {p["error_km"] for p in selected}
    require(len(distances) == 1 and all(math.isfinite(d) and d > 0 for d in distances),
            "Policies need one positive error distance")
    return model, selected


def preflight(args):
    require(args.per_route >= 1, "per-route must be positive")
    prepared, calibrated, photos = map(Path, (args.prepare_dir, args.calibrate_dir, args.photos_root))
    calibration_check = read_json(calibrated / "calibration-check.json")
    require(Path(calibration_check["prepared_directory"]).resolve() == prepared.resolve(),
            "Calibration receipt names a different preparation directory")
    image_check = read_json(photos / "verified.json")
    im2_path = prepared / "im2gps3k-features.json"
    im2, im2_queries, _ = feature_data(im2_path)
    calibration = {"photographer": (im2, im2_queries)}
    for name in ("none", "own"):
        variant, queries, _ = feature_data(calibrated / ("im2gps3k-" + name + "-features.json"))
        require(variant["spec"] == {**im2["spec"], "filter_policy": name} and
                variant["source"] == im2["source"] and variant["binding_sha256"] == im2["binding_sha256"],
                "Im2 calibration variant source/specification differs")
        require(len(variant["records"]) == len(im2["records"]), "Im2 calibration variant length differs")
        for a, b in zip(variant["records"], im2["records"]):
            for key in ("query_id", "photographer", "truth", "retrieval", "retrieval_error_km", "features"):
                require(a[key] == b[key], "Im2 calibration variants differ: " + key)
        calibration[name] = (variant, queries)

    workloads, metadata_cache = [], {}
    for label, dataset, filtering, policy_name in WORKLOADS:
        features_path = prepared / (label + "-features.json")
        policy_path = calibrated / policy_name
        data, _, spec = feature_data(features_path)
        require(data["dataset"] == dataset and spec.filter_policy == filtering,
                "Unexpected dataset/filter: " + label)
        require(sha256_file(data["source"]["binding"]) == data["binding_sha256"],
                "Array binding changed since preparation: " + label)
        queries, truth, metadata, search, spec = source_from(data, photos / dataset)
        metadata_hash = search.binding["sha256"]["metadata"]
        metadata = metadata_cache.setdefault(metadata_hash, metadata)
        query_hash = search.binding["sha256"]["queries"]
        require(image_check[dataset] == len(queries), "Staged photo manifest count differs")
        require(image_check["manifests_sha256"][dataset] == query_hash and
                sha256_file(photos / (dataset + "_places365.csv")) == query_hash,
                "Staged photo manifest differs from retrieval queries")
        artifact = read_json(policy_path)
        require(artifact["mode"] == ("crossfit" if dataset == "im2gps3k" else "single"),
                "Unexpected policy mode: " + label)
        if dataset == "im2gps3k":
            require(artifact["seed"] == calibration_check["split_seed"],
                    "Crossfit seed differs from the verified calibration receipt")
        if getattr(args, "require_task4_settings", False):
            check_task4_settings(artifact, spec)
        calibration_data, calibration_queries = calibration[filtering]
        model, policies = policies_for(artifact, queries, spec, calibration_data, calibration_queries)
        require(len(data["records"]) == len(queries), "Prepared query count differs")
        eligible = {"retrieval": [], "vlm": []}
        for i, (query, target, policy, saved) in enumerate(zip(queries, truth, policies, data["records"])):
            require(query.query_id == saved["query_id"] and query.photographer == saved["photographer"],
                    "Prepared query identity/order differs")
            require(list(target) == saved["truth"], "Prepared truth differs from query manifest")
            require(Path(query.image_path).is_file(), "Missing query image: " + query.query_id)
            retrieval = GeoCache(search, metadata, spec, model, policy, None).retrieve(query)
            predicted = retrieval["candidates"][0].gps if retrieval["candidates"] else None
            require(fingerprint(retrieval["signals"]) == fingerprint(saved["features"]) and
                    retrieval["filtering"] == saved["filtering"] and
                    fingerprint(predicted) == fingerprint(saved["retrieval"]),
                    "Saved retrieval no longer reproduces prepared features: " + query.query_id)
            error = km(target, predicted) if predicted is not None else None
            saved_error = saved["retrieval_error_km"]
            require((error is None and saved_error is None) or
                    (error is not None and saved_error is not None and
                     math.isclose(error, saved_error, rel_tol=0, abs_tol=1e-9)),
                    "Prepared retrieval error differs: " + query.query_id)
            score, threshold = retrieval["score"], policy["threshold"]
            accepted = score is not None and threshold is not None and score >= threshold
            eligible["retrieval" if accepted else "vlm"].append(i)
        accepted_errors = sum(data["records"][i]["retrieval_error_km"] is None or
                              data["records"][i]["retrieval_error_km"] > policies[i]["error_km"]
                              for i in eligible["retrieval"])
        reference = calibration_check["workloads"][label]
        require(reference["queries"] == len(queries) and reference["accepted"] == len(eligible["retrieval"]) and
                reference["accepted_errors"] == accepted_errors,
                "Routing differs from the verified calibration receipt: " + label)
        selected = []
        for route in ("retrieval", "vlm"):
            positions = sorted(eligible[route], key=lambda i: queries[i].query_id)
            require(len(positions) >= args.per_route, label + ": too few queries for route " + route)
            selected.extend((i, route) for i in positions[:args.per_route])
        provenance = {"features_path": str(features_path), "features_sha256": sha256_file(features_path),
                      "feature_artifact_id": data["artifact_id"], "binding_sha256": data["binding_sha256"],
                      "policy_path": str(policy_path), "policy_sha256": sha256_file(policy_path),
                      "spec_id": spec.identity, "model_id": model.identity,
                      "full_query_count": len(queries), "available_routes": {k: len(v) for k, v in eligible.items()},
                      "selected": [{"query_id": queries[i].query_id, "expected_route": route,
                                    "policy_id": fingerprint(policies[i]), "threshold": policies[i]["threshold"],
                                    "image_sha256": sha256_file(queries[i].image_path)} for i, route in selected]}
        workloads.append({"label": label, "dataset": dataset, "queries": queries, "truth": truth,
                          "search": search, "metadata": metadata, "spec": spec, "model": model,
                          "policies": policies, "selected": selected, "provenance": provenance})
        print(label + ": full inputs verified; selected " + str(len(selected)) + " pilot queries", flush=True)
    return workloads


class CountingClient:
    def __init__(self, client):
        self.client, self.calls = client, 0

    def predict(self, query):
        self.calls += 1
        return self.client.predict(query)


def run(args, client=None):
    """Run the pilot; a supplied client is a test seam, not a replay option."""
    output = Path(args.out_dir)
    require(not output.exists(), "Output directory already exists: " + str(output))
    workloads = preflight(args)  # All four workloads must pass before any VLM call.
    output.mkdir(parents=True, exist_ok=False)
    run_id = str(uuid.uuid4())
    plan = {"run_id": run_id, "created_utc": datetime.now(timezone.utc).isoformat(),
            "python": platform.python_version(), "pilot_source_sha256": sha256_file(__file__),
            "mode": "validation_only" if args.validate_only else "saved_arrays_live_vlm",
            "per_route": args.per_route, "prepare_directory": str(args.prepare_dir),
            "require_task4_settings": getattr(args, "require_task4_settings", False),
            "calibrate_directory": str(args.calibrate_dir), "photos_root": str(args.photos_root),
            "image_verification_sha256": sha256_file(Path(args.photos_root) / "verified.json"),
            "calibration_verification_sha256": sha256_file(Path(args.calibrate_dir) / "calibration-check.json"),
            "selection": "first query IDs in lexicographic order within each frozen route; no truth used",
            "scope": "Balanced integration sample only; not full-dataset accuracy, coverage, latency or savings.",
            "guarantee_established": False,
            "workloads": {w["label"]: w["provenance"] for w in workloads}}
    write_json(output / "pilot-plan.json", plan)
    if args.validate_only:
        report = {**plan, "mode": "validation_only", "inputs_verified": True, "vlm_calls": 0}
        write_json(output / "summary.json", report)
        return report
    if client is None:
        client = VisionClient(args.vlm_url, args.vlm_model, profile="task2")
    settings = client.request_settings()
    require(settings["profile"] == "task2", "Pilot requires the Task 2 request profile")
    counted = CountingClient(client)
    reports, failures = {}, []
    with JsonlRecorder(output / "records.jsonl") as recorder:
        for workload in workloads:
            records = []
            for i, expected_route in workload["selected"]:
                query, target, policy = workload["queries"][i], workload["truth"][i], workload["policies"][i]
                pipeline = GeoCache(workload["search"], workload["metadata"], workload["spec"],
                                    workload["model"], policy, counted)
                before = counted.calls
                result = pipeline.predict(query)
                route_calls = counted.calls - before
                baseline = result["vlm_result"] or counted.predict(query)
                paired_calls = counted.calls - before
                expected_calls = 0 if expected_route == "retrieval" else 1
                route_ok = result["route"] == "retrieval" if expected_route == "retrieval" else result["route"] in {"vlm", "unresolved"}
                wiring_ok = route_ok and route_calls == expected_calls and paired_calls == 1
                valid_answer = baseline.gps is not None
                if not wiring_ok or not valid_answer:
                    failures.append({"workload": workload["label"], "query_id": query.query_id,
                                     "wiring_passed": wiring_ok, "vlm_error": baseline.error,
                                     "valid_vlm_answer": valid_answer})
                retrieved = result["candidates"][0].gps if result["candidates"] else None
                predictions = {"retrieval": retrieved, "vlm": baseline.gps, "geocache": result["answer"]}
                errors = {key: None if gps is None else km(target, gps) for key, gps in predictions.items()}
                valid_errors = [errors[key] for key in ("retrieval", "vlm") if errors[key] is not None]
                errors["oracle"] = min(valid_errors) if valid_errors else None
                record = {"run_id": run_id, "workload": workload["label"], "dataset": workload["dataset"],
                          "query_id": query.query_id, "photographer": query.photographer,
                          "spec_id": workload["spec"].identity, "model_id": workload["model"].identity,
                          "policy_id": fingerprint(policy), "threshold": policy["threshold"],
                          "expected_route": expected_route, "route": result["route"], "reason": result["reason"],
                          "score": result["score"], "features": result["signals"], "filtering": result["filtering"],
                          "predictions": predictions, "errors_km": errors, "vlm": baseline.as_dict(),
                          "timings": result["timings"], "pipeline_vlm_calls": route_calls,
                          "paired_vlm_calls": paired_calls, "wiring_passed": wiring_ok,
                          "latency_s": {"retrieval": None, "vlm": baseline.elapsed_s, "geocache": None, "oracle": None},
                          "cost_usd": {key: None for key in ("overhead", "retrieval", "vlm", "geocache", "oracle")}}
                recorder.write(record)
                records.append(record)
            report = summary(records, DISTANCES, workload["policies"][0]["error_km"])
            report["pilot_passed"] = all(r["wiring_passed"] and r["vlm"]["gps"] is not None for r in records)
            reports[workload["label"]] = report
            print(workload["label"] + ": pilot " + ("PASS" if report["pilot_passed"] else "FAIL"), flush=True)
    report = {**plan, "request_settings": settings, "model": args.vlm_model,
              "vlm_calls": counted.calls, "pilot_passed": not failures, "failures": failures,
              "metrics": reports,
              "baseline_accounting": "One VLM invocation sequence per selected workload/query; fallback reused, accepted baseline called after routing. Retries are recorded separately.",
              "cost_note": "No rates supplied; all dollar costs null. Saved arrays leave full retrieval and GeoCache latency null."}
    write_json(output / "summary.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prepare-dir", "calibrate-dir", "photos-root", "vlm-url", "vlm-model", "out-dir"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--per-route", type=int, default=2)
    parser.add_argument("--require-task4-settings", action="store_true",
                        help="require the verified Task 4 split seed, cutoffs and retrieval settings")
    parser.add_argument("--validate-only", action="store_true", help="check inputs and write the selection plan without VLM calls")
    args = parser.parse_args()
    report = run(args)
    if args.validate_only:
        print("TASK4 PILOT INPUTS VERIFIED")
    elif report["pilot_passed"]:
        print("TASK4 INTEGRATION PILOT PASSED")
    else:
        raise SystemExit("TASK4 INTEGRATION PILOT FAILED; inspect records.jsonl and summary.json")


if __name__ == "__main__":
    main()
