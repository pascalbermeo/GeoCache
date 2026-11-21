"""Fresh/frozen separation, keyed joins and dependent paired replay checks."""
import copy
import json
import unittest

import numpy as np

from analysis.task5_audit_gpu_numerical import distance, rates
from analysis.task6_common import HEADLINES, METHODS, RADII, cluster_weights
from analysis.task6_evidence import MODEL
from analysis.task6_gpu_accuracy import (
    DATASET_FOR, build_gpu_accuracy_tables, replay_gpu_workloads,
    verify_numerical_replay,
)


def fixture():
    groups = ("private-shared", "private-shared", "private-b", "private-c")
    split = {"photos": 4, "photographers": 3, "halves": {
        "0": {"photos": 2, "photographers": 1,
              "photographer_photo_counts": {"private-shared": 2}},
        "1": {"photos": 2, "photographers": 2,
              "photographer_photo_counts": {"private-b": 1, "private-c": 1}}}}
    gpu, frozen, truths = {}, {}, {}
    for name, dataset in DATASET_FOR.items():
        gpu[dataset], frozen[name], truths[dataset] = [], [], []
        for i, group in enumerate(groups):
            threshold = 8. if dataset == "im2gps3k" and i >= 2 else 7.
            retrieval = [0., .1 if i % 2 == 0 else 1.]
            vlm = [0., 1. if i % 2 == 0 else .1]
            score = 8. if i < 2 else 0.
            route = "retrieval" if score >= threshold else "vlm"
            predictions = {"retrieval": retrieval, "vlm": vlm,
                           "geocache": retrieval if route == "retrieval" else vlm}
            errors = {method: distance(gps, [0., 0.]) for method, gps in predictions.items()}
            errors["oracle"] = min(errors["retrieval"], errors["vlm"])
            signals = {"agreement": score, "top1_similarity": 2., "distance_margin": .1,
                       "gev_cdf": None}
            query = "private-query-" + str(i)
            frozen[name].append({"dataset": dataset, "query_id": query,
                "photographer": group, "score": score, "threshold": threshold,
                "route": route, "features": signals, "predictions": predictions,
                "errors_km": errors, "vlm": {"gps": vlm, "attempts": 1, "error": None,
                    "finish_reason": "stop", "provenance": "live", "model": MODEL}})
            new_score = (8., 0., 9., 9.)[i]
            gpu[dataset].append({"query_id": query, "manifest_row": i,
                "score": new_score, "threshold": threshold,
                "route": "retrieval" if new_score >= threshold else "vlm",
                "retrieval": [0., 2.] if i == 0 else retrieval,
                "signals": dict(signals, agreement=new_score),
                "filtering": {"complete": True, "returned": 20}})
            truths[dataset].append({"IMG_ID": query, "LAT": "0", "LON": "0"})
    return gpu, frozen, truths, split


def numerical_receipt(workloads):
    result = {"matched_cost_eligibility_independently_reconciled": True, "datasets": {}}
    for name, dataset in DATASET_FOR.items():
        rows = workloads[name]
        accepted = [row for row in rows if row["route"] == "retrieval"]
        result["datasets"][dataset] = {
            "queries": len(rows), "frozen_thresholds_preserved": sorted({r["threshold"] for r in rows}),
            "accepted_retrieval_at_25km": {"count": len(accepted),
                "errors": sum(row["errors_km"]["retrieval"] > 25 for row in accepted)},
            "accuracy_fixed_policy_saved_vlm_replay": {
                destination: rates(np.array([r["errors_km"][source] for r in rows]))
                for source, destination in (("vlm", "paired_vlm"), ("retrieval", "gpu_retrieval"),
                                             ("geocache", "gpu_geocache"))}}
    return result


class GPUAccuracyTests(unittest.TestCase):
    def test_independent_source_permutations_preserve_all_results(self):
        args = fixture()
        expected = build_gpu_accuracy_tables(*args, replicates=70, seed=4)
        gpu, frozen, truths, split = copy.deepcopy(args)
        for dataset in gpu:
            gpu[dataset] = gpu[dataset][::-1]
            truths[dataset] = truths[dataset][2:] + truths[dataset][:2]
        for name in frozen:
            frozen[name] = [frozen[name][i] for i in (1, 3, 0, 2)]
        self.assertEqual(expected, build_gpu_accuracy_tables(
            gpu, frozen, truths, split, replicates=70, seed=4))

    def test_duplicate_missing_and_cross_dataset_identities_rejected(self):
        for source_index in (0, 1, 2):
            for missing in (False, True):
                args = list(fixture())
                key = "im2gps3k"
                rows = args[source_index][key]
                args[source_index][key] = rows[:-1] if missing else rows + [rows[0]]
                with self.subTest(source=source_index, missing=missing), self.assertRaises(ValueError):
                    replay_gpu_workloads(*args)
        args = fixture()
        args[0]["im2gps3k"][0]["dataset"] = "yfcc4k"
        with self.assertRaisesRegex(ValueError, "Unexpected source dataset"):
            replay_gpu_workloads(*args)

    def test_unchanged_cutoffs_and_paired_truth_are_required(self):
        changes = (
            lambda a: a[0]["im2gps3k"][0].update(threshold=6.),
            lambda a: a[0]["im2gps3k"][0].update(route="vlm"),
            lambda a: a[0]["im2gps3k"][0].update(retrieval=[91., 0.]),
            lambda a: a[0]["im2gps3k"][0].update(manifest_row=1),
            lambda a: a[2]["im2gps3k"][0].update(LAT="nan"),
            lambda a: a[2]["im2gps3k"][0].update(LAT="1"),
            lambda a: a[1]["im2gps3k"][2].update(photographer="private-shared"),
        )
        for change in changes:
            args = fixture()
            change(args)
            with self.subTest(change=change), self.assertRaises(ValueError):
                replay_gpu_workloads(*args)

    def test_fresh_oracle_and_paired_discordance_do_not_copy_frozen_results(self):
        args = fixture()
        before = copy.deepcopy(args)
        result = build_gpu_accuracy_tables(*args, replicates=60, seed=8)
        rows = result["tables"]["gpu-vs-frozen"]
        geo = next(r for r in rows if r["workload"] == "im2gps3k" and
                   r["radius_km"] == 25 and r["method"] == "geocache")
        self.assertEqual((geo["gains"], geo["losses"], geo["net_correct"]), (2, 2, 0))
        oracle = next(r for r in rows if r["workload"] == "im2gps3k" and
                      r["radius_km"] == 25 and r["method"] == "oracle")
        self.assertEqual((oracle["gpu_correct"], oracle["frozen_correct"], oracle["losses"]), (3, 4, 1))
        vlm = [r for r in rows if r["method"] == "vlm"]
        self.assertTrue(all(r["gains"] == r["losses"] == 0 for r in vlm))
        routing = result["tables"]["routing"][0]
        self.assertEqual((routing["retrieval_answers"], routing["accepted_errors_gt25km"]), (3, 2))
        self.assertAlmostEqual(routing["accepted_risk"], 2/3)
        self.assertFalse(routing["guarantee_established"])
        self.assertEqual(args, before)
        self.assertEqual(len(result["tables"]["accuracy"]), 2*len(RADII)*len(METHODS))
        self.assertEqual(len(rows), 2*len(RADII)*len(METHODS))

    def test_photographer_multipliers_shared_within_and_across_benchmarks(self):
        workloads, _ = replay_gpu_workloads(*fixture())
        weights = cluster_weights(workloads, 80, 5)
        im2, yfcc = HEADLINES
        np.testing.assert_array_equal(weights[im2][:, 0], weights[im2][:, 1])
        np.testing.assert_array_equal(weights[im2], weights[yfcc])
        # Identical observed cohorts with the same photographer identities must
        # not acquire spurious additional precision when synthetically mixed.
        tables = build_gpu_accuracy_tables(*fixture(), replicates=80, seed=5)["tables"]
        for radius in RADII:
            for method in METHODS:
                mixes = [r for r in tables["accuracy-workload-mixes"]
                         if r["radius_km"] == radius and r["metric"] == method+"_accuracy"]
                self.assertEqual(len(mixes), 5)
                for mix in mixes[1:]:
                    self.assertAlmostEqual(mix["estimate"], mixes[0]["estimate"])
                    self.assertAlmostEqual(mix["resample_p025"], mixes[0]["resample_p025"])
                    self.assertAlmostEqual(mix["resample_p975"], mixes[0]["resample_p975"])

    def test_numerical_audit_crosscheck_catches_different_replay(self):
        args = fixture()
        workloads, _ = replay_gpu_workloads(*args)
        receipt = numerical_receipt(workloads)
        self.assertEqual(verify_numerical_replay(workloads, receipt), 42)
        result = build_gpu_accuracy_tables(*args, numerical_audit=receipt, replicates=20)
        self.assertEqual(result["settings"]["numerical_audit_fractions_crosschecked"], 42)
        receipt["datasets"]["im2gps3k"]["accuracy_fixed_policy_saved_vlm_replay"]["gpu_geocache"]["25"]["correct"] += 1
        with self.assertRaisesRegex(ValueError, "Numerical audit accuracy differs"):
            verify_numerical_replay(workloads, receipt)

    def test_published_result_contains_only_aggregates_and_explicit_scope(self):
        result = build_gpu_accuracy_tables(*fixture(), replicates=20)
        serialized = json.dumps(result, allow_nan=False)
        self.assertNotIn("private-query", serialized)
        self.assertNotIn("private-shared", serialized)
        self.assertFalse(result["settings"]["new_inference"])
        self.assertIn("Fresh GPU", result["settings"]["accuracy_source"])
        self.assertIn("not formal", result["settings"]["interpretation"])
        self.assertIn("not the matched256", result["settings"]["population"])


if __name__ == "__main__":
    unittest.main()
