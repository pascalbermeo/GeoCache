"""Verify frozen Task 4 evidence and align Task 3 records without running models.

Only an aggregate audit leaves this module. Per-photo identities, predictions and
photographer groups remain private in the returned in-memory workloads. Stored
errors are checked, not recomputed from unavailable original ground-truth CSVs.
"""
from collections import Counter
import gzip
import hashlib
import json
import math
from pathlib import Path


RADII = (1, 25, 100, 200, 750, 1500, 2500)
METHODS = ("retrieval", "vlm", "geocache", "oracle")
COUNTS = {"im2gps3k": 2997, "yfcc4k_unfiltered": 4536,
          "yfcc4k_own_removed": 4536, "yfcc4k_photographer_removed": 4536}
MODEL = "Qwen/Qwen3-VL-8B-Instruct"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(root, name):
    """Reject symlinks and escapes; do not execute archived source."""
    root = Path(root)
    relative = Path(name)
    require(not relative.is_absolute() and ".." not in relative.parts,
            "Unsafe input path")
    path = root
    require(not path.is_symlink(), "Input root cannot be a symlink")
    for part in relative.parts:
        path /= part
        require(not path.is_symlink(), "Input cannot contain symlinks")
    require(path.is_file() and path.stat().st_size < 128 * 1024 ** 2,
            "Expected a bounded regular input file")
    return path.read_bytes()


def read_hashed(root, name, expected):
    data = read_bytes(root, name)
    require(digest(data) == expected, "Evidence hash mismatch: " + Path(name).name)
    return data


def indexed(rows):
    """A dataset/query identity is unique within one experimental workload."""
    result = {}
    for row in rows:
        key = (row.get("dataset"), row.get("query_id"))
        require(all(isinstance(x, str) and x for x in key), "Missing query identity")
        require(key not in result, "Duplicate dataset/query identity")
        result[key] = row
    require(bool(result), "Empty workload")
    return result


def split_membership(split):
    require(set(split["halves"]) == {"0", "1"}, "Expected two frozen folds")
    assignment, counts = {}, {}
    for fold in (0, 1):
        half = split["halves"][str(fold)]
        groups = half["photographer_photo_counts"]
        require(len(groups) == half["photographers"] and sum(groups.values()) == half["photos"],
                "Inconsistent frozen split counts")
        for group, count in groups.items():
            require(group not in assignment and isinstance(group, str) and group and
                    type(count) is int and count > 0, "Invalid or overlapping photographer folds")
            assignment[group] = fold
            counts[group] = count
    require(len(assignment) == split["photographers"] and sum(counts.values()) == split["photos"],
            "Frozen split totals differ")
    return assignment, counts


def valid_number(value, nonnegative=False):
    return (not isinstance(value, bool) and isinstance(value, (int, float)) and
            math.isfinite(value) and (not nonnegative or value >= 0))


def valid_coordinates(value):
    return (isinstance(value, list) and len(value) == 2 and
            all(valid_number(x) for x in value) and
            -90 <= value[0] <= 90 and -180 <= value[1] <= 180)


def check_records(rows, workload, split, expected_count=None):
    """Validate the frozen route and all candidate outcomes before aggregation."""
    records = indexed(rows)
    if expected_count is not None:
        require(len(records) == expected_count, "Full workload count differs")
    assignment, photo_counts = split_membership(split)
    expected_dataset = "im2gps3k" if workload == "im2gps3k" else "yfcc4k"
    for row in rows:
        require(row["dataset"] == expected_dataset, "Unexpected dataset")
        group = row.get("photographer")
        require(isinstance(group, str) and bool(group), "Missing photographer")
        if workload == "im2gps3k":
            require(group in assignment, "Unknown frozen photographer")
            expected_cutoff = (7.0, 8.0)[assignment[group]]
        else:
            expected_cutoff = 7.0
        require(row["threshold"] == expected_cutoff, "Frozen cutoff changed")
        features = row["features"]
        require(all(valid_number(features.get(k)) for k in
                    ("agreement", "top1_similarity", "distance_margin")),
                "Missing or nonfinite routing feature")
        require(features.get("gev_cdf") is None, "Frozen GEV availability changed")
        require(0 <= features["agreement"] <= 9 and
                float(features["agreement"]).is_integer() and
                0 <= features["distance_margin"] <= 1,
                "Invalid agreement or margin feature")
        require(valid_number(row["score"]) and row["score"] == features["agreement"],
                "Frozen agreement score changed")
        route = "retrieval" if row["score"] >= expected_cutoff else "vlm"
        require(row["route"] == route, "Route differs from frozen cutoff")
        errors, predictions = row["errors_km"], row["predictions"]
        require(all(valid_number(errors.get(method), True) for method in METHODS),
                "Missing, negative or nonfinite geographical error")
        require(errors["oracle"] == min(errors["retrieval"], errors["vlm"]),
                "Paired oracle differs from the candidate minimum")
        require(errors["geocache"] == errors[route] and
                predictions["geocache"] == predictions[route], "Routed answer differs")
        require(all(valid_coordinates(predictions.get(method)) for method in
                    ("retrieval", "vlm", "geocache")), "Invalid prediction coordinates")
        response = row["vlm"]
        require(response["gps"] == predictions["vlm"] and response["attempts"] == 1 and
                response["error"] is None and response["finish_reason"] == "stop" and
                response["provenance"] == "live" and response["model"] == MODEL,
                "Unexpected VLM failure, retry or response provenance")
    if workload == "im2gps3k":
        require(dict(Counter(r["photographer"] for r in rows)) == photo_counts,
                "Photographer membership/count differs from frozen split")
    accepted = [r for r in rows if r["route"] == "retrieval"]
    counts = {method: {str(radius): sum(r["errors_km"][method] <= radius for r in rows)
                       for radius in RADII} for method in METHODS}
    return {"workload": workload, "records": len(rows),
            "photographers": len({r["photographer"] for r in rows}),
            "retrieval_answers": len(accepted),
            "accepted_wrong_at_25km": sum(r["errors_km"]["retrieval"] > 25 for r in accepted),
            "accuracy_correct_counts": counts,
            "threshold_counts": dict(sorted(Counter(str(float(r["threshold"])) for r in rows).items())),
            "missing_gev_scores": len(rows), "failures": 0, "retries": 0}


def align_task3(rows, previous, split):
    """Verify unchanged retrieval/policies while retaining experiment-specific VLMs."""
    current, historical = indexed(rows), indexed(previous)
    require(set(current) == set(historical), "Task 3/4 query identity sets differ")
    assignment, _ = split_membership(split)
    changed_vlm = 0
    for key, row in current.items():
        old = historical[key]
        require(math.isclose(row["errors_km"]["retrieval"], old["retrieval_error_km"],
                             rel_tol=0, abs_tol=1e-9), "Task 3/4 retrieval errors differ")
        require(row["features"]["agreement"] == old["agreement"] and
                row["features"]["top1_similarity"] == old["top1_similarity"],
                "Task 3/4 frozen features differ")
        require((row["route"] == "retrieval") == old["agreement_accept"] and
                row["threshold"] == old["agreement_threshold_score"],
                "Task 3/4 frozen routing differs")
        if row["dataset"] == "im2gps3k":
            require(old["heldout_fold"] == assignment[row["photographer"]],
                    "Task 3 fold differs from frozen photographer membership")
        # Do not overwrite the paired baseline with the historical VLM result.
        changed_vlm += row["errors_km"]["vlm"] != old["vlm_error_km"]
    return {"matched_records": len(rows), "vlm_error_changed_since_task3": changed_vlm,
            "retrieval_and_routing_unchanged": True,
            "join": "dataset_and_query_id", "task3_has_photographer_column": False}


def check_yfcc_alignment(workloads):
    reference = indexed(workloads["yfcc4k_photographer_removed"])
    for name in ("yfcc4k_unfiltered", "yfcc4k_own_removed"):
        candidate = indexed(workloads[name])
        require(set(candidate) == set(reference), "YFCC variant query identities differ")
        for key, row in candidate.items():
            paired = reference[key]
            require(row["photographer"] == paired["photographer"] and
                    row["predictions"]["vlm"] == paired["predictions"]["vlm"] and
                    row["errors_km"]["vlm"] == paired["errors_km"]["vlm"] and
                    all(row["vlm"][k] == paired["vlm"][k] for k in
                        ("completion_tokens", "prompt_tokens")),
                    "YFCC paired VLM or photographer differs across variants")


def check_run_identity(summary, completion, expected_digest):
    """Authenticate a private run identifier without publishing its literal value."""
    run_id = summary.get("run_id")
    require(isinstance(run_id, str) and bool(run_id) and
            completion.get("run_id") == run_id and
            digest(run_id.encode("utf-8")) == expected_digest,
            "Artifact/run receipt differs")


def load_verified_workloads(task4_root, repo_root):
    """Read verified private outcomes; return workloads and a redacted audit.

    task4_root is the safely extracted Task 4 archive root, not a run directory.
    Published Task 4 hashes and Task 3 SHA256SUMS are the trusted reference inputs.
    The caller separately checks the transport archive hash when bytes are present.
    """
    task4_root, repo_root = Path(task4_root), Path(repo_root)
    audit_name = "results/task4/full-evaluation-audit-2026-11-18.json"
    published = json.loads(read_bytes(repo_root, audit_name))
    sha_lines = read_bytes(repo_root, "results/task3/SHA256SUMS").decode().splitlines()
    checksums = dict((line.split()[1], line.split()[0]) for line in sha_lines if line.strip())
    split_name = "im2gps3k_photographer_split.json"
    split_bytes = read_hashed(repo_root, "results/task3/" + split_name, checksums[split_name])
    split = json.loads(split_bytes)
    task3_summary_name = "task3-summary.json"
    read_hashed(repo_root, "results/task3/" + task3_summary_name, checksums[task3_summary_name])
    require(split["dataset"] == "im2gps3k" and split["photos"] == 2997 and
            split["photographers"] == 198, "Wrong frozen split")
    sources = {r["workload"]: r for r in published["workloads"]}
    require(set(sources) == set(COUNTS), "Published workload set differs")
    workloads, aggregates, hashes = {}, [], {}
    for name in COUNTS:
        source = sources[name]
        folder = "full-" + name + "-" + source["job_id"] + "/results"
        relative = folder + "/evaluation/"
        data = read_hashed(task4_root, relative + "records.jsonl", source["records_sha256"])
        summary_bytes = read_hashed(task4_root, relative + "summary.json", source["summary_sha256"])
        rows = [json.loads(line) for line in data.splitlines() if line.strip()]
        summary = json.loads(summary_bytes)
        completion = json.loads(read_bytes(task4_root, relative + "completion.json"))
        plan = json.loads(read_bytes(task4_root, relative + "full-plan.json"))
        health = json.loads(read_bytes(task4_root, folder + "/server-health.json"))
        require(health["healthy_at_end"] is True, "Server did not finish healthy")
        require(completion["workload"] == name and completion["evaluation_complete"] is True and
                completion["all_vlm_responses_valid"] is True and
                completion["records"] == completion["expected_records"] == COUNTS[name] and
                completion["vlm_failures"] == completion["unresolved"] == 0,
                "Invalid completion receipt")
        require(completion["records_sha256"] == source["records_sha256"] and
                completion["summary_sha256"] == source["summary_sha256"],
                "Completion hashes differ from published evidence")
        require(plan["workload"] == name and plan["inputs_verified"] is True and
                plan["expected_records"] == COUNTS[name] and
                plan["model"] == MODEL and plan["vlm_profile"] == "task2",
                "Full-plan identity differs")
        order_hash = digest(json.dumps([r["query_id"] for r in rows],
                                       sort_keys=True, allow_nan=False).encode())
        require(order_hash == plan["query_order_sha256"], "Full-plan query order differs")
        require(summary["n"] == COUNTS[name] and summary["mode"] == "saved_arrays" and
                summary["model"] == MODEL and summary["vlm_request_settings"]["profile"] == "task2" and
                summary["guarantee_established"] is False,
                "Task 4 summary scope differs")
        require(summary["source_artifact"] == plan["provenance"]["feature_artifact_id"] and
                summary["policy_artifact_sha256"] == plan["provenance"]["policy_sha256"],
                "Artifact/run receipt differs")
        check_run_identity(summary, completion, source["run_id_sha256"])
        require(all(r["run_id"] == summary["run_id"] and
                    r["spec_id"] == plan["provenance"]["spec_id"] and
                    r["model_id"] == plan["provenance"]["model_id"] for r in rows),
                "Per-record artifact identity differs")
        metrics = check_records(rows, name, split, COUNTS[name])
        for key in ("records", "retrieval_answers", "accepted_wrong_at_25km", "accuracy_correct_counts",
                    "threshold_counts"):
            require(metrics[key] == source[key], "Published Task 4 aggregate differs: " + key)
        n, accepted, wrong = metrics["records"], metrics["retrieval_answers"], metrics["accepted_wrong_at_25km"]
        require(summary["coverage"] == source["coverage"] == accepted / n and
                summary["retrieval_risk"] == source["retrieval_risk"] == wrong / accepted and
                completion["retrieval_answers"] == accepted, "Coverage/risk counters differ")
        for method in METHODS:
            for radius in RADII:
                require(summary["accuracy"][method][str(radius)] ==
                        metrics["accuracy_correct_counts"][method][str(radius)] / n,
                        "Stored accuracy fraction differs")
        previous_name = "per-query-" + name + ".jsonl.gz"
        compressed = read_hashed(repo_root, "results/task3/" + previous_name, checksums[previous_name])
        previous = [json.loads(line) for line in gzip.decompress(compressed).splitlines() if line.strip()]
        metrics["task3_alignment"] = align_task3(rows, previous, split)
        hashes[name] = {"task4_records": source["records_sha256"],
                        "task4_summary": source["summary_sha256"], "task3_records": checksums[previous_name]}
        workloads[name] = rows
        aggregates.append(metrics)
    check_yfcc_alignment(workloads)
    unique_pairs = {key for rows in workloads.values() for key in indexed(rows)}
    require(len(unique_pairs) == 7533, "Distinct dataset/query count differs")
    return workloads, {
        "scope": "Frozen saved retrieval and Task 4 paired VLM; stored geographical errors reaggregated",
        "source_archive": published["source_archive"],
        "archive_sha256_from_published_audit": published["archive_sha256"],
        "raw_payload_hashes": hashes, "split_sha256": checksums[split_name],
        "task3_summary_sha256": checksums[task3_summary_name],
        "records": sum(len(r) for r in workloads.values()), "distinct_dataset_query_pairs": len(unique_pairs),
        "accuracy_fractions_verified": len(COUNTS) * len(METHODS) * len(RADII),
        "yfcc_variant_paired_vlm_identical": True, "guarantee_established": False,
        "workloads": aggregates,
        "limitations": ["Original truth CSVs are absent; distances are not independently recomputed.",
                        "Task 3 per-query records have no photographer column; Im2 fold membership is checked against the frozen split.",
                        "Task 3 VLM outcomes are retained as a separate historical experiment.",
                        "No inference, new search, policy tuning or PACE execution occurs."]}
