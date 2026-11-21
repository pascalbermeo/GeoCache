"""Synthetic evidence tests; no GPU, models, scientific payloads or third-party imports."""
import copy
import importlib.util
import os
from unittest.mock import patch
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

_source = Path(__file__).resolve().parents[1] / "scripts/pace/task5/task5_gpu_eligibility.py"
_spec = importlib.util.spec_from_file_location("gpu_addendum_eligibility", _source)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
DATASETS, REPEATS, RETRIEVAL_COUNTS, SIZES = (_module.DATASETS, _module.REPEATS, _module.RETRIEVAL_COUNTS, _module.SIZES)
validate_matched_vlm = _module.validate_matched_vlm


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def write_lines(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def read_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


class EligibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        environment = patch.dict(os.environ, {"GEO_TASK5_VLM_RESULTS_REL": "private-vlm"})
        environment.start()
        self.addCleanup(environment.stop)
        self.search = self.root / "new-search"
        self.plan = []
        for name in DATASETS:
            for size in SIZES:
                for repeat in range(REPEATS[size]):
                    self.plan.append({"condition_id": len(self.plan), "dataset": name,
                                      "batch_size": size, "repeat": repeat})
        self.ex = SimpleNamespace(SAMPLE_COUNT=512, BATCH_SIZES=SIZES,
            REPEATS=REPEATS, SEED=20261118, EMBED_REL="saved-embeddings",
            CONFIG={name: {"records_sha256": name + "-records",
                           "query_sha256": name + "-queries"} for name in DATASETS},
            condition_plan=lambda: self.plan)
        self.datasets = {}
        selection = {"seed": self.ex.SEED, "selection_uses_truth_or_route": False,
                     "datasets": {}}
        reports = []
        for name in DATASETS:
            names = [name + "-query-" + str(i) for i in range(512)]
            frozen = [{"dataset": name, "query_id": query,
                       "route": "retrieval" if i < RETRIEVAL_COUNTS[name] else "vlm"}
                      for i, query in enumerate(names)]
            images = [{"manifest_row": i, "filename": "image-" + str(i) + ".jpg",
                       "sha256": "image-hash-" + str(i)} for i in range(512)]
            self.datasets[name] = {"queries": [SimpleNamespace(query_id=q) for q in names],
                "timing_rows": list(range(512)), "frozen_records": frozen}
            write_json(self.root / self.ex.EMBED_REL / name / "selection.json",
                {"query_ids": names, "timing_rows": list(range(512)), "images": images})
            selection["datasets"][name] = {"sample_count": 256,
                "sample_escalated_count": 256 - RETRIEVAL_COUNTS[name],
                "source": {"records_sha256": self.ex.CONFIG[name]["records_sha256"],
                           "manifest_sha256": self.ex.CONFIG[name]["query_sha256"]},
                "images": [{**image, "frozen_route": frozen[i]["route"]}
                           for i, image in enumerate(images[:256])]}
            batches = []
            for condition in (c for c in self.plan if c["dataset"] == name):
                size = condition["batch_size"]
                reports.append({**condition, "queries": 512, "batches": 512 // size,
                                "frozen_mismatch_queries": 0})
                for offset in range(0, 512, size):
                    batches.append({**condition, "sample_offset": offset, "count": size,
                        "manifest_rows": list(range(offset, offset + size)), "full_batch": True,
                        "batch_wall_s": 0.2, "search_s": 0.1})
            write_lines(self.search / name / "batches.jsonl", batches)
        write_lines(self.search / "conditions.jsonl", reports)
        self.vlm_path = self.root / "private-vlm/selection.json"
        write_json(self.vlm_path, selection)

    def validate(self):
        return validate_matched_vlm(self.root, self.search, self.datasets, self.ex)

    def add_change(self, name="im2gps3k", size=64, repeat=2, row=0, route="vlm",
                   reasons=None):
        condition = next(c for c in self.plan if
            (c["dataset"], c["batch_size"], c["repeat"]) == (name, size, repeat))
        path = self.search / name / "sample-reconciliation-mismatches.jsonl"
        entries = read_lines(path) if path.exists() else []
        offset = (row // size) * size
        entry = next((e for e in entries if e["condition_id"] == condition["condition_id"]
                      and e["sample_offset"] == offset), None)
        if entry is None:
            entry = {**condition, "sample_offset": offset, "queries": size,
                     "mismatch_queries": 0, "status": "mismatch", "mismatches": []}
            entries.append(entry)
        old = self.datasets[name]["frozen_records"][row]
        entry["mismatches"].append({"manifest_row": row, "query_id": old["query_id"],
            "fresh_route": route, "frozen_route": old["route"],
            "reasons": reasons if reasons is not None else ["route"]})
        entry["mismatch_queries"] += 1
        write_lines(path, entries)
        reports = read_lines(self.search / "conditions.jsonl")
        reports[condition["condition_id"]]["frozen_mismatch_queries"] += 1
        write_lines(self.search / "conditions.jsonl", reports)

    def test_all_sizes_and_repeats_match(self):
        result = self.validate()
        self.assertTrue(result["eligible"])
        self.assertEqual(result["conditions_checked"], 54)
        self.assertEqual(result["batches_checked"], 6208)
        for name in DATASETS:
            for size in SIZES:
                self.assertEqual(len(result["datasets"][name][str(size)]["repeats"]), REPEATS[size])

    def test_changed_membership_same_counts_is_ineligible(self):
        self.add_change(row=0, route="vlm")
        self.add_change(row=44, route="retrieval")
        result = self.validate()
        self.assertFalse(result["eligible"])
        self.assertFalse(result["datasets"]["im2gps3k"]["64"]["eligible"])
        self.assertTrue(result["datasets"]["im2gps3k"]["32"]["eligible"])
        repeat = result["datasets"]["im2gps3k"]["64"]["repeats"][2]
        self.assertEqual(repeat["route_changes"], 2)

    def test_change_outside_first256_is_not_matched_cost_failure(self):
        self.add_change(row=300, route="retrieval")
        self.assertTrue(self.validate()["eligible"])

    def test_neighbor_change_without_route_change_is_eligible(self):
        self.add_change(row=0, route="retrieval", reasons=["ordered_neighbor_ids"])
        self.assertTrue(self.validate()["eligible"])

    def test_missing_condition_rejected(self):
        path = self.search / "conditions.jsonl"
        write_lines(path, read_lines(path)[:-1])
        with self.assertRaises(ValueError): self.validate()

    def test_missing_batch_rejected(self):
        path = self.search / "im2gps3k/batches.jsonl"
        write_lines(path, read_lines(path)[:-1])
        with self.assertRaises(ValueError): self.validate()

    def test_wrong_batch_offset_rejected(self):
        path = self.search / "im2gps3k/batches.jsonl"
        rows = read_lines(path); rows[0]["sample_offset"] = 1
        write_lines(path, rows)
        with self.assertRaises(ValueError): self.validate()

    def test_same_count_wrong_batch_images_rejected(self):
        path = self.search / "im2gps3k/batches.jsonl"
        rows = read_lines(path); rows[0]["manifest_rows"] = [1]
        write_lines(path, rows)
        with self.assertRaises(ValueError): self.validate()

    def test_missing_reconciliation_rejected(self):
        self.add_change()
        (self.search / "im2gps3k/sample-reconciliation-mismatches.jsonl").unlink()
        with self.assertRaises(ValueError): self.validate()

    def test_duplicate_mismatch_rejected(self):
        self.add_change()
        path = self.search / "im2gps3k/sample-reconciliation-mismatches.jsonl"
        rows = read_lines(path); rows.append(copy.deepcopy(rows[0]))
        write_lines(path, rows)
        with self.assertRaises(ValueError): self.validate()

    def test_duplicate_query_id_rejected(self):
        self.datasets["im2gps3k"]["queries"][1].query_id = self.datasets["im2gps3k"]["queries"][0].query_id
        with self.assertRaises(ValueError): self.validate()

    def test_permuted_vlm_sample_rejected(self):
        data = json.loads(self.vlm_path.read_text())
        images = data["datasets"]["im2gps3k"]["images"]
        images[0], images[1] = images[1], images[0]
        write_json(self.vlm_path, data)
        with self.assertRaises(ValueError): self.validate()

    def test_changed_vlm_frozen_route_rejected(self):
        data = json.loads(self.vlm_path.read_text())
        data["datasets"]["im2gps3k"]["images"][0]["frozen_route"] = "vlm"
        write_json(self.vlm_path, data)
        with self.assertRaises(ValueError): self.validate()

    def test_changed_vlm_source_rejected(self):
        data = json.loads(self.vlm_path.read_text())
        data["datasets"]["im2gps3k"]["source"]["records_sha256"] = "different"
        write_json(self.vlm_path, data)
        with self.assertRaises(ValueError): self.validate()

    def test_nonfinite_timing_rejected(self):
        path = self.search / "im2gps3k/batches.jsonl"
        rows = read_lines(path); rows[0]["search_s"] = float("nan")
        write_lines(path, rows)
        with self.assertRaises(ValueError): self.validate()


if __name__ == "__main__":
    unittest.main()
