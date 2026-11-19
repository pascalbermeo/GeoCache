"""Scientific guardrails for Task 6 signal analysis; standard-library runner."""

import copy
import json
import unittest

from analysis.task6_signals import (
    MARGIN_GRID, auroc, build_signal_tables, fit_signal_policies,
    oracle_accepted_ceiling, select_threshold, split_membership,
)
from geocache.router.calibration import calibrate


def records(dataset, n=400):
    rows = []
    for i in range(n):
        correct = i % 2 == 0
        agreement = 9 if correct else 0
        fold = i // (n // 2)
        threshold = 7.0 if dataset != "im2gps3k" or fold == 0 else 8.0
        rows.append({
            "dataset": dataset, "query_id": "synthetic-query-" + str(i),
            "photographer": "synthetic-group-" + str(fold),
            "features": {"agreement": agreement, "top1_similarity": 0.0,
                         "distance_margin": .8 if correct else .1, "gev_cdf": None},
            "errors_km": {"retrieval": 1.0 if correct else 100.0, "vlm": 30.0},
            "route": "retrieval" if agreement >= threshold else "vlm", "threshold": threshold})
    return rows


def fixture():
    im2 = records("im2gps3k")
    split = {"photos": 400, "photographers": 2, "halves": {
        str(k): {"photos": 200, "photographers": 1,
                 "photographer_photo_counts": {"synthetic-group-" + str(k): 200}}
        for k in (0, 1)}}
    workloads = {"im2gps3k": im2, **{
        "yfcc4k_" + variant: records("yfcc4k", 40)
        for variant in ("unfiltered", "own_removed", "photographer_removed")}}
    history = {"workloads": {name: {
        "queries": len(rows), "routers": {
            "agreement": {"accepted": len(rows) // 2, "accepted_errors": 0,
                          "auroc_retrieval_correct_at_25km": 1.0},
            "top1_distance": {"accepted": 0, "accepted_errors": 0,
                              "auroc_retrieval_correct_at_25km": .5}}}
        for name, rows in workloads.items()}}
    return workloads, split, history


class CalibrationTests(unittest.TestCase):
    def test_beta_quantiles_match_existing_calibration(self):
        scores = [.2] * 90 + [.8] * 110
        wrong = [True] * 30 + [False] * 60 + [False] * 109 + [True]
        grid = [.0, .2, .3, .8, 1.0]
        actual = select_threshold(scores, wrong, grid, .025)
        reference = calibrate(scores, wrong, grid, alpha=.1, delta=.025)
        self.assertEqual(actual["threshold"], reference["threshold"])
        for a, b in zip(actual["grid"], reference["grid"]):
            self.assertEqual(a["accepted"], b["accepted"])
            if a["upper_bound_iid"] is None:
                self.assertIsNone(b["upper_bound_iid"])
            else:
                self.assertAlmostEqual(a["upper_bound_iid"], b["upper_bound_iid"], places=10)

    def test_ties_and_no_feasible_cutoff(self):
        result = select_threshold([.5, .5, .8], [True, False, True], [0, .5, .6, 1], .05)
        self.assertIsNone(result["threshold"])
        self.assertEqual([r["accepted"] for r in result["grid"]], [3, 3, 1, 0])
        self.assertIsNone(result["grid"][-1]["empirical_risk"])

    def test_no_heldout_labels_in_threshold_selection(self):
        rows = records("im2gps3k")
        groups = {"synthetic-group-0": 0, "synthetic-group-1": 1}
        before = fit_signal_policies(rows, groups, "distance_margin", MARGIN_GRID)
        changed = copy.deepcopy(rows)
        for row in changed:
            if groups[row["photographer"]] == 0:
                row["errors_km"]["retrieval"] = 100
        after = fit_signal_policies(changed, groups, "distance_margin", MARGIN_GRID)
        self.assertEqual(before["0"], after["0"])
        self.assertIsNotNone(before["1"]["threshold"])
        self.assertIsNone(after["1"]["threshold"])

    def test_auroc_ties_and_single_class(self):
        self.assertEqual(auroc([1, 1, 1, 1], [True, False, True, False]), .5)
        self.assertEqual(auroc([1, 2, 3, 4], [False, False, True, True]), 1)
        self.assertIsNone(auroc([1, 2], [True, True]))

    def test_oracle_risk_ceiling_boundaries(self):
        self.assertEqual(oracle_accepted_ceiling(9, 20), 10)
        self.assertEqual(oracle_accepted_ceiling(8, 20), 8)
        self.assertEqual(oracle_accepted_ceiling(10, 10), 10)
        self.assertEqual(oracle_accepted_ceiling(0, 10), 0)
        for correct in range(21):
            accepted = oracle_accepted_ceiling(correct, 20)
            if accepted:
                self.assertLessEqual((accepted - correct) / accepted, .1)
            if accepted < 20:
                self.assertGreater((accepted + 1 - correct) / (accepted + 1), .1)


class SignalTablesTests(unittest.TestCase):
    def test_current_paired_baseline_and_aggregate_only_export(self):
        workloads, split, history = fixture()
        output = build_signal_tables(workloads, split, history)
        self.assertEqual(len(output["tables"]["signal_summary"]), 12)
        self.assertEqual(len(output["tables"]["signal_accuracy"]), 84)
        historical = [r for r in output["tables"]["signal_accuracy"]
                      if r["method"] == "top1_distance_historical"]
        self.assertTrue(all(r["correct"] == r["paired_task4_vlm_correct"] for r in historical))
        serialized = json.dumps(output)
        self.assertNotIn("synthetic-query-", serialized)
        self.assertNotIn("synthetic-group-", serialized)
        self.assertFalse(output["settings"]["guarantee_established"])
        self.assertTrue(all(r["delta_vs_paired_task4_vlm"] == 0 for r in historical))

    def test_row_permutation_does_not_change_results(self):
        workloads, split, history = fixture()
        before = build_signal_tables(workloads, split, history)
        after = build_signal_tables({k: list(reversed(v)) for k, v in workloads.items()}, split, history)
        self.assertEqual(before, after)

    def test_duplicate_query_rejected(self):
        workloads, split, history = fixture()
        workloads["im2gps3k"][1]["query_id"] = workloads["im2gps3k"][0]["query_id"]
        with self.assertRaisesRegex(ValueError, "duplicate query"):
            build_signal_tables(workloads, split, history)

    def test_frozen_cutoff_drift_rejected(self):
        workloads, split, history = fixture()
        workloads["im2gps3k"][0]["threshold"] = 6
        with self.assertRaisesRegex(ValueError, "frozen policy"):
            build_signal_tables(workloads, split, history)

    def test_photographer_overlap_rejected(self):
        workloads, split, _ = fixture()
        split["halves"]["1"]["photographer_photo_counts"] = {"synthetic-group-0": 200}
        with self.assertRaisesRegex(ValueError, "both folds"):
            split_membership(workloads["im2gps3k"], split)

    def test_changed_historical_diagnostics_rejected(self):
        workloads, split, history = fixture()
        history["workloads"]["im2gps3k"]["routers"]["agreement"]["accepted"] += 1
        with self.assertRaisesRegex(ValueError, "Task 3 retrieval diagnostics"):
            build_signal_tables(workloads, split, history)


if __name__ == "__main__":
    unittest.main()
