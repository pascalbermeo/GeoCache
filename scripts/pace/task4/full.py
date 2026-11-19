"""Evaluate one complete frozen Task 4 workload with the verified VLM profile.

This wraps the existing evaluator; it does not recalibrate or change baselines.
Each run uses a new directory. Interrupted records are preserved, not resumed.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from types import SimpleNamespace

from analysis.framework_draft import evaluate, read_json
from geocache.contracts import fingerprint, sha256_file, write_json
from scripts.pace.task4.pilot import preflight, require


MODEL = "Qwen/Qwen3-VL-8B-Instruct"
EXPECTED_COUNTS = {"im2gps3k": 2997, "yfcc4k_unfiltered": 4536,
                   "yfcc4k_own_removed": 4536, "yfcc4k_photographer_removed": 4536}


def evaluation_arguments(args, workload, output):
    """Keep request settings and paired-baseline behavior in the existing CLI."""
    return SimpleNamespace(
        features=str(Path(args.prepare_dir) / (args.workload + "-features.json")),
        policy=workload["provenance"]["policy_path"],
        photos=str(Path(args.photos_root) / workload["dataset"]),
        vlm_url=args.vlm_url, vlm_model=args.vlm_model, vlm_profile="task2",
        records=str(output / "records.jsonl"), out=str(output / "summary.json"),
        allow_transfer=workload["dataset"] == "yfcc4k", live=False,
        api_key_env="GEOCACHE_VLM_API_KEY", timeout=120, retries=None,
        cpu_rate=None, embed_rate=None, vlm_rate=None, input_rate=None,
        output_rate=None, setup_cost_per_query=0)


def verify_outputs(output, plan, expected):
    """Require a full matching manifest; model failures remain measured outcomes."""
    report = read_json(output / "summary.json")
    require(report["n"] == len(expected), "Summary query count differs from the full manifest")
    require(report["mode"] == "saved_arrays", "Unexpected evaluation mode")
    require(report["model"] == MODEL and report["vlm_request_settings"]["profile"] == "task2",
            "Full evaluation request profile/model changed")
    require(report["source_artifact"] == plan["provenance"]["feature_artifact_id"] and
            report["policy_artifact_sha256"] == plan["provenance"]["policy_sha256"],
            "Evaluation artifact identity changed")
    count, accepted, failures, unresolved = 0, 0, 0, 0
    with (output / "records.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            require(count < len(expected), "More records than the full manifest")
            for key, value in expected[count].items():
                require(record[key] == value, "Full record differs: " + key)
            require(record["run_id"] == report["run_id"] and
                    record["spec_id"] == plan["provenance"]["spec_id"] and
                    record["model_id"] == plan["provenance"]["model_id"],
                    "Full record run/spec/model identity differs")
            use_retrieval = (record["score"] is not None and record["threshold"] is not None and
                             record["score"] >= record["threshold"])
            route = record["route"]
            require(route == "retrieval" if use_retrieval else route in {"vlm", "unresolved"},
                    "Full record route differs from frozen cutoff")
            selected = "retrieval" if use_retrieval else "vlm"
            require(record["predictions"]["geocache"] == record["predictions"][selected] and
                    record["errors_km"]["geocache"] == record["errors_km"][selected],
                    "Full record answer differs from its route")
            failed = record["vlm"]["gps"] is None
            require(record["predictions"]["vlm"] == record["vlm"]["gps"],
                    "VLM prediction differs from its response record")
            require(not (route == "vlm" and failed) and
                    (route != "unresolved" or failed), "VLM failure/route mismatch")
            accepted += int(use_retrieval)
            failures += int(failed)
            unresolved += int(route == "unresolved")
            count += 1
    require(count == len(expected), "Incomplete full evaluation records")
    require(accepted == plan["provenance"]["available_routes"]["retrieval"],
            "Full routing count differs from preflight")
    require(report["coverage"] == accepted / count and report["vlm_failures"] == failures and
            report["unresolved"] == unresolved, "Summary counters differ from full records")
    return {"evaluation_complete": True, "workload": plan["workload"],
            "run_id": report["run_id"], "expected_records": len(expected), "records": count,
            "retrieval_answers": accepted, "vlm_failures": failures, "unresolved": unresolved,
            "all_vlm_responses_valid": failures == 0,
            "records_sha256": sha256_file(output / "records.jsonl"),
            "summary_sha256": sha256_file(output / "summary.json"),
            "scope": "Full saved-array evaluation; no fresh search or full-system cost claim."}


def run(args):
    require(args.workload in EXPECTED_COUNTS, "Unknown Task 4 workload")
    require(args.vlm_model == MODEL, "Use the verified Task 4 VLM model")
    output = Path(args.out_dir)
    require(not output.exists(), "Output directory already exists: " + str(output))
    print("Checking all frozen inputs; preflight sample messages do not limit the full run.", flush=True)
    workloads = preflight(SimpleNamespace(
        prepare_dir=args.prepare_dir, calibrate_dir=args.calibrate_dir,
        photos_root=args.photos_root, per_route=1, require_task4_settings=True))
    for item in workloads:
        require(len(item["queries"]) == EXPECTED_COUNTS[item["label"]],
                "Unexpected full query count: " + item["label"])
    workload = next(item for item in workloads if item["label"] == args.workload)
    expected = [{"query_id": query.query_id, "photographer": query.photographer,
                 "dataset": workload["dataset"], "policy_id": fingerprint(policy),
                 "threshold": policy["threshold"]}
                for query, policy in zip(workload["queries"], workload["policies"])]
    provenance = dict(workload["provenance"])
    provenance.pop("selected")  # Selection is only a side effect of the reused input validator.
    plan = {"created_utc": datetime.now(timezone.utc).isoformat(), "workload": args.workload,
            "mode": "validation_only" if args.validate_only else "saved_arrays_live_vlm",
            "inputs_verified": True, "expected_records": len(expected),
            "query_order_sha256": fingerprint([row["query_id"] for row in expected]),
            "provenance": provenance, "model": MODEL, "vlm_profile": "task2",
            "full_source_sha256": sha256_file(__file__),
            "calibration_receipt_sha256": sha256_file(Path(args.calibrate_dir) / "calibration-check.json"),
            "image_receipt_sha256": sha256_file(Path(args.photos_root) / "verified.json"),
            "scope": "Complete frozen workload, paired baselines, saved retrieval arrays.",
            "guarantee_established": False}
    evaluate_args = evaluation_arguments(args, workload, output)
    # Release preflight metadata/array objects before the evaluator loads its one workload.
    del workloads, workload, item
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "full-plan.json", plan)
    if args.validate_only:
        print("TASK4 FULL INPUTS VERIFIED", flush=True)
        return plan
    print("Evaluating " + args.workload + ": " + str(len(expected)) + " full queries", flush=True)
    evaluate(evaluate_args)
    completion = verify_outputs(output, plan, expected)
    write_json(output / "completion.json", completion)
    print("TASK4 FULL EVALUATION COMPLETED: " + args.workload, flush=True)
    print("Response outcomes: " + str(completion["vlm_failures"]) + " VLM failures; " +
          str(completion["unresolved"]) + " unresolved GeoCache answers", flush=True)
    return completion


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prepare-dir", "calibrate-dir", "photos-root", "vlm-url", "out-dir"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--workload", choices=tuple(EXPECTED_COUNTS), required=True)
    parser.add_argument("--vlm-model", default=MODEL, choices=(MODEL,))
    parser.add_argument("--validate-only", action="store_true", help="check frozen inputs without model calls")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
