"""Gate matched VLM timing reuse using every measured GPU-search batch.

This reads private evidence and returns a private audit result.  It does not
rewrite frozen records, infer geolocation accuracy, or perform inference.
The unchanged historical helper records every frozen comparison; a missing
mismatch entry means agreement only when complete batch/condition accounting
and the condition's mismatch total have also been checked here.
"""
import json
import math
import os
from pathlib import Path


DATASETS = ("im2gps3k", "yfcc4k")
SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
MATCHED_COUNT = 256
SAMPLE_COUNT = 512
RETRIEVAL_COUNTS = {"im2gps3k": 44, "yfcc4k": 25}
CONDITION_FIELDS = ("condition_id", "dataset", "batch_size", "repeat")


def _require(condition, message):
    if not condition:
        raise ValueError("Matched VLM audit: " + message)


def _read_json(path):
    return json.loads(Path(path).read_text())


def _read_lines(path, optional=False):
    path = Path(path)
    if optional and not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _integer(value, label):
    _require(isinstance(value, int) and not isinstance(value, bool), label + " must be an integer")
    return value


def _condition_matches(record, expected):
    _require(all(record.get(key) == expected[key] for key in CONDITION_FIELDS),
             "condition identity differs")


def _sample_identity(root, name, data, ex, vlm):
    """Match image identity, order and frozen membership, not merely counts."""
    names = [q.query_id for q in data["queries"]]
    _require(len(names) == len(set(names)), "query IDs are not unique within a dataset")
    selected = data["timing_rows"]
    _require(len(selected) == SAMPLE_COUNT and len(set(selected)) == SAMPLE_COUNT,
             "timing sample is not 512 unique manifest rows")
    for row in selected:
        _require(0 <= _integer(row, "manifest row") < len(names), "sample row is out of range")
    frozen = data["frozen_records"]
    _require(len(frozen) == len(names), "frozen population length differs")
    _require(all(r["query_id"] == name_id and r.get("dataset") == name
                 for r, name_id in zip(frozen, names)), "frozen dataset/query alignment differs")
    _require(all(r["route"] in ("retrieval", "vlm") for r in frozen), "unknown frozen route")
    selection = _read_json(root / ex.EMBED_REL / name / "selection.json")
    _require(selection["query_ids"] == names and selection["timing_rows"] == selected,
             "full E selection does not align with the timing sample")
    _require(vlm["sample_count"] == MATCHED_COUNT and len(vlm["images"]) == MATCHED_COUNT,
             "VLM sample must contain 256 images")
    _require(vlm["source"]["records_sha256"] == ex.CONFIG[name]["records_sha256"],
             "VLM frozen-record source differs")
    _require(vlm["source"]["manifest_sha256"] == ex.CONFIG[name]["query_sha256"],
             "VLM query-manifest source differs")
    _require([item["manifest_row"] for item in vlm["images"]] == selected[:MATCHED_COUNT],
             "VLM per-image order/membership differs from first256")
    for position, item in zip(selected[:MATCHED_COUNT], vlm["images"]):
        image = selection["images"][position]
        _require(image["manifest_row"] == position and item["filename"] == image["filename"],
                 "VLM image does not match the saved embedding image")
        _require(item["sha256"] == image["sha256"], "VLM image hash differs")
        _require(item["frozen_route"] == frozen[position]["route"],
                 "VLM per-photo escalation membership differs from frozen routing")
    retrieved = sum(frozen[row]["route"] == "retrieval" for row in selected[:MATCHED_COUNT])
    _require(retrieved == RETRIEVAL_COUNTS[name], "historical matched retrieval count differs")
    _require(vlm["sample_escalated_count"] == MATCHED_COUNT - retrieved,
             "VLM escalated count does not match per-photo membership")
    return names, selected, frozen


def validate_matched_vlm(root, search_folder, datasets, ex):
    """Return per-size/repeat eligibility, raising on incomplete or corrupt evidence.

Legitimate changed routes make affected cells ineligible while preserving their
diagnostic timings. All output query IDs are private evidence. No Task 4 accuracy
carryover is implied by an eligible result.
"""
    root, search_folder = Path(root), Path(search_folder)
    _require(set(datasets) == set(DATASETS), "unexpected datasets")
    _require(ex.SAMPLE_COUNT == SAMPLE_COUNT and tuple(ex.BATCH_SIZES) == SIZES
             and dict(ex.REPEATS) == REPEATS, "measurement design differs")
    plan = ex.condition_plan()
    _require(len(plan) == 54 and [c["condition_id"] for c in plan] == list(range(54)),
             "condition plan is incomplete or ambiguous")
    _require({(c["dataset"], c["batch_size"], c["repeat"]) for c in plan} ==
             {(name, size, repeat) for name in DATASETS for size in SIZES
              for repeat in range(REPEATS[size])}, "condition plan repeats differ")
    reports = _read_lines(search_folder / "conditions.jsonl")
    _require(len(reports) == len(plan), "completed condition count differs")
    for report, expected in zip(reports, plan):
        _condition_matches(report, expected)
        _require(report["queries"] == SAMPLE_COUNT and
                 report["batches"] == SAMPLE_COUNT // expected["batch_size"],
                 "condition workload is incomplete")
        _require(_integer(report["frozen_mismatch_queries"], "mismatch total") >= 0,
                 "negative mismatch total")
    vlm_selection = _read_json(root / os.environ["GEO_TASK5_VLM_RESULTS_REL"] / "selection.json")
    _require(vlm_selection["seed"] == ex.SEED and
             vlm_selection["selection_uses_truth_or_route"] is False,
             "VLM selection rule differs")
    _require(set(vlm_selection["datasets"]) == set(DATASETS), "VLM datasets differ")
    result = {"eligible": True, "scope": "matched first256 at every measured size and repeat",
              "conditions_checked": len(plan), "batches_checked": 0,
              "eligibility_basis": "Exact per-photo escalation membership; counts alone are insufficient",
              "accuracy_scope": "No frozen Task 4 accuracy carryover or new calibration guarantee",
              "datasets": {}}
    for name in DATASETS:
        names, selected, frozen = _sample_identity(root, name, datasets[name], ex,
                                                   vlm_selection["datasets"][name])
        folder = search_folder / name
        batches = _read_lines(folder / "batches.jsonl")
        reconciliations = _read_lines(folder / "sample-reconciliation-mismatches.jsonl", optional=True)
        expected_conditions = [c for c in plan if c["dataset"] == name]
        expected_batches = [(c, first) for c in expected_conditions
                            for first in range(0, SAMPLE_COUNT, c["batch_size"])]
        _require(len(batches) == len(expected_batches), "measured batch count differs")
        batch_keys = {}
        for batch, (condition, offset) in zip(batches, expected_batches):
            _condition_matches(batch, condition)
            size = condition["batch_size"]
            _require(batch["sample_offset"] == offset and batch["count"] == size and
                     batch["manifest_rows"] == selected[offset:offset + size],
                     "measured batch order, count or image membership differs")
            _require(batch.get("full_batch") is True, "incomplete measured batch")
            for key in ("batch_wall_s", "search_s"):
                value = batch[key]
                _require(isinstance(value, (int, float)) and not isinstance(value, bool)
                         and math.isfinite(value) and value >= 0, "invalid timing value")
            _require(batch["search_s"] <= batch["batch_wall_s"], "search exceeds batch wall time")
            key = (condition["condition_id"], offset)
            _require(key not in batch_keys, "duplicate measured batch")
            batch_keys[key] = batch
        result["batches_checked"] += len(batches)
        changes_by_condition = {c["condition_id"]: [] for c in expected_conditions}
        mismatch_totals = {c["condition_id"]: 0 for c in expected_conditions}
        seen_reconciliations = set()
        matched_positions = set(selected[:MATCHED_COUNT])
        for item in reconciliations:
            key = (item["condition_id"], item["sample_offset"])
            _require(key in batch_keys and key not in seen_reconciliations,
                     "unknown or duplicate reconciliation batch")
            seen_reconciliations.add(key)
            batch = batch_keys[key]
            _condition_matches(item, batch)
            differences = item["mismatches"]
            _require(item["queries"] == batch["count"] and item["status"] == "mismatch" and
                     item["mismatch_queries"] == len(differences) and len(differences) > 0,
                     "reconciliation counts or status differ")
            seen_positions = set()
            for difference in differences:
                position = difference["manifest_row"]
                _require(position in batch["manifest_rows"] and position not in seen_positions,
                         "duplicate or misplaced per-photo mismatch")
                seen_positions.add(position)
                _require(difference["query_id"] == names[position], "mismatch query identity differs")
                fresh_route, frozen_route = difference["fresh_route"], difference["frozen_route"]
                _require(frozen_route == frozen[position]["route"] and
                         fresh_route in ("retrieval", "vlm"), "mismatch route evidence differs")
                reasons = difference["reasons"]
                _require(isinstance(reasons, list) and len(reasons) > 0 and
                         all(isinstance(reason, str) for reason in reasons), "invalid mismatch reasons")
                changed = fresh_route != frozen_route
                _require(("route" in reasons) == changed, "route mismatch reason is inconsistent")
                if changed and position in matched_positions:
                    changes_by_condition[item["condition_id"]].append({
                        "query_id": names[position], "manifest_row": position,
                        "frozen_route": frozen_route, "gpu_route": fresh_route})
            mismatch_totals[item["condition_id"]] += len(differences)
        cells = {}
        for size in SIZES:
            repeats = []
            for condition in expected_conditions:
                if condition["batch_size"] != size:
                    continue
                cid = condition["condition_id"]
                _require(mismatch_totals[cid] == reports[cid]["frozen_mismatch_queries"],
                         "per-condition mismatch evidence is incomplete")
                changes = changes_by_condition[cid]
                repeats.append({"condition_id": cid, "repeat": condition["repeat"],
                                "eligible": not changes, "matched_queries": MATCHED_COUNT,
                                "route_changes": len(changes), "changes": changes})
            eligible = all(repeat["eligible"] for repeat in repeats)
            cells[str(size)] = {"eligible": eligible,
                "reason": "matched_per_photo_membership" if eligible else "matched256_route_changed",
                "baseline_queries": MATCHED_COUNT,
                "historical_retrieval_queries": RETRIEVAL_COUNTS[name],
                "historical_escalated_queries": MATCHED_COUNT - RETRIEVAL_COUNTS[name],
                "repeats": repeats}
        result["datasets"][name] = cells
        result["eligible"] = result["eligible"] and all(cell["eligible"] for cell in cells.values())
    _require(result["batches_checked"] == 6208, "total measured batch count differs")
    return result
