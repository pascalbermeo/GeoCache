"""Frozen evidence invariants, identity joins and actual saved-result replay."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from analysis.task6_evidence import (
    METHODS, MODEL, RADII, align_task3, check_records, check_yfcc_alignment,
    digest, indexed, load_verified_workloads, read_bytes, read_hashed,
    split_membership, check_run_identity,
)


def fixture():
    split = {"photos": 2, "photographers": 2, "halves": {
        "0": {"photos": 1, "photographers": 1, "photographer_photo_counts": {"group-a": 1}},
        "1": {"photos": 1, "photographers": 1, "photographer_photo_counts": {"group-b": 1}}}}
    rows, previous = [], []
    for i, group in enumerate(("group-a", "group-b")):
        accepted = i == 0
        retrieval, vlm = (10., 20.) if accepted else (100., 30.)
        row = {"dataset": "im2gps3k", "query_id": "query-" + str(i), "photographer": group,
               "score": 8. if accepted else 7., "threshold": 7. if accepted else 8.,
               "route": "retrieval" if accepted else "vlm",
               "features": {"agreement": 8. if accepted else 7., "top1_similarity": 2.5,
                            "distance_margin": .1, "gev_cdf": None},
               "errors_km": {"retrieval": retrieval, "vlm": vlm,
                             "geocache": retrieval if accepted else vlm, "oracle": min(retrieval, vlm)},
               "predictions": {"retrieval": [1., 2.], "vlm": [3., 4.],
                               "geocache": [1., 2.] if accepted else [3., 4.]},
               "vlm": {"gps": [3., 4.], "attempts": 1, "error": None,
                       "finish_reason": "stop", "provenance": "live", "model": MODEL,
                       "completion_tokens": 10, "prompt_tokens": 100}}
        rows.append(row)
        previous.append({"dataset": row["dataset"], "query_id": row["query_id"],
                         "retrieval_error_km": retrieval, "vlm_error_km": vlm + 1,
                         "agreement": row["score"], "top1_similarity": 2.5,
                         "agreement_accept": accepted,
                         "agreement_threshold_score": row["threshold"], "heldout_fold": i})
    return rows, previous, split


class EvidenceUnitTests(unittest.TestCase):
    def test_private_run_receipt_fingerprint_rejects_mismatch(self):
        summary = {"run_id": "synthetic-private-run"}
        fingerprint = digest(summary["run_id"].encode("utf-8"))
        check_run_identity(summary, dict(summary), fingerprint)
        for completion, expected in (({"run_id": "other-run"}, fingerprint),
                                     (dict(summary), "0" * 64),
                                     ({}, fingerprint)):
            with self.subTest(completion=completion), self.assertRaises(ValueError):
                check_run_identity(summary, completion, expected)

    def test_frozen_cutoffs_and_all_radii(self):
        rows, _, split = fixture()
        result = check_records(rows, "im2gps3k", split, 2)
        self.assertEqual(result["retrieval_answers"], 1)
        self.assertEqual(result["accepted_wrong_at_25km"], 0)
        self.assertEqual(result["threshold_counts"], {"7.0": 1, "8.0": 1})
        for method in METHODS:
            self.assertEqual(set(result["accuracy_correct_counts"][method]), set(map(str, RADII)))
        self.assertEqual(result["accuracy_correct_counts"]["oracle"]["25"], 1)

    def test_corrupted_record_semantics_rejected(self):
        changes = (
            lambda r: r.update(threshold=6.),
            lambda r: r.update(route="vlm"),
            lambda r: r.update(score=6.),
            lambda r: r["features"].update(distance_margin=float("nan")),
            lambda r: r["features"].update(agreement=8.1),
            lambda r: r["features"].update(gev_cdf=.8),
            lambda r: r["errors_km"].update(oracle=999.),
            lambda r: r["errors_km"].update(retrieval=-1.),
            lambda r: r["errors_km"].update(vlm=float("inf")),
            lambda r: r["predictions"].update(geocache=[9., 9.]),
            lambda r: r["predictions"].update(vlm=[91., 4.]),
            lambda r: r["vlm"].update(attempts=2),
            lambda r: r["vlm"].update(error="failure"),
            lambda r: r["vlm"].update(finish_reason="length"),
            lambda r: r.update(photographer="unknown-group"),
        )
        for change in changes:
            rows, _, split = fixture()
            change(rows[0])
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_records(rows, "im2gps3k", split, 2)

    def test_join_is_by_dataset_and_id_not_row_order(self):
        rows, old, split = fixture()
        report = align_task3(rows, old[::-1], split)
        self.assertEqual(report["matched_records"], 2)
        self.assertEqual(report["vlm_error_changed_since_task3"], 2)
        self.assertEqual(rows[0]["errors_km"]["vlm"], 20.)
        self.assertTrue(report["retrieval_and_routing_unchanged"])

    def test_join_rejects_identity_routing_and_fold_changes(self):
        for field, value in (("query_id", "missing"), ("dataset", "yfcc4k"),
                             ("retrieval_error_km", 11.), ("agreement_accept", False),
                             ("heldout_fold", 1)):
            rows, old, split = fixture()
            old[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                align_task3(rows, old, split)

    def test_duplicate_queries_fail_but_other_dataset_is_distinct(self):
        rows, _, _ = fixture()
        with self.assertRaises(ValueError):
            indexed(rows + [rows[0]])
        alternate = copy.deepcopy(rows[0])
        alternate["dataset"] = "yfcc4k"
        self.assertEqual(len(indexed(rows + [alternate])), 3)

    def test_photographer_split_overlap_or_wrong_counts_rejected(self):
        for overlap in (False, True):
            _, _, split = fixture()
            if overlap:
                split["halves"]["1"]["photographer_photo_counts"] = {"group-a": 1}
            else:
                split["halves"]["1"]["photos"] = 3
            with self.assertRaises(ValueError):
                split_membership(split)

    def test_yfcc_variants_join_and_preserve_paired_vlm(self):
        rows, _, _ = fixture()
        for row in rows:
            row["dataset"] = "yfcc4k"
        workloads = {name: copy.deepcopy(rows if i == 0 else rows[::-1])
                     for i, name in enumerate(("yfcc4k_photographer_removed",
                                               "yfcc4k_unfiltered", "yfcc4k_own_removed"))}
        check_yfcc_alignment(workloads)
        workloads["yfcc4k_own_removed"][0]["predictions"]["vlm"] = [8., 9.]
        with self.assertRaises(ValueError):
            check_yfcc_alignment(workloads)

    def test_raw_hash_and_safe_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data.json").write_bytes(b'{"value":1}\n')
            expected = digest((root / "data.json").read_bytes())
            self.assertEqual(read_hashed(root, "data.json", expected), b'{"value":1}\n')
            (root / "data.json").write_bytes(b'{"value":2}\n')
            with self.assertRaises(ValueError):
                read_hashed(root, "data.json", expected)
            with self.assertRaises(ValueError):
                read_bytes(root, "../escape.json")
            (root / "link.json").symlink_to(root / "data.json")
            with self.assertRaises(ValueError):
                read_bytes(root, "link.json")


REPO = Path(__file__).resolve().parents[1]
PRIVATE = REPO.parent / "private_extracted/task4-full-7152616-7152619"


@unittest.skipUnless(PRIVATE.exists(), "Private Task 4 evidence not staged")
class ActualEvidenceTests(unittest.TestCase):
    def test_all_112_fractions_and_redacted_audit(self):
        workloads, audit = load_verified_workloads(PRIVATE, REPO)
        self.assertEqual(audit["records"], 16605)
        self.assertEqual(audit["distinct_dataset_query_pairs"], 7533)
        self.assertEqual(audit["accuracy_fractions_verified"], 112)
        self.assertEqual(len(workloads), 4)
        self.assertTrue(audit["yfcc_variant_paired_vlm_identical"])
        self.assertFalse(audit["guarantee_established"])
        serialized = json.dumps(audit)
        for rows in workloads.values():
            self.assertNotIn(rows[0]["query_id"], serialized)
            self.assertNotIn(rows[0]["photographer"], serialized)
            self.assertNotIn(rows[0]["run_id"], serialized)
        self.assertNotIn(str(PRIVATE), serialized)


if __name__ == "__main__":
    unittest.main()
