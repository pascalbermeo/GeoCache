"""Cost-model and evidence-reuse regressions; no network, PACE or inference."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import numpy as np

from analysis.task5_full_report import cost_model
from analysis.task6_cost import (mixture_costs, resample_serial_mixtures,
                                 verify_published_costs, _mean_repeats, _unique)


REPO = Path(__file__).resolve().parents[1]
PUBLIC = REPO / "results/task5/full-study"


class CostModelTests(unittest.TestCase):
    def test_vector_model_matches_task5_with_unequal_conditional_vlm(self):
        startup = {"embedding": 20.0, "exact": 30.0, "vlm_shared": 40.0}
        values = np.array([[0.04, 2.5, 1.0, 0.9, 0.25], [0.03, 2.7, 1.2, 0.7, 0.3]])
        for rho in (0.0, 0.01, 0.1):
            for horizon in (None, 1000):
                output = mixture_costs(values, rho, startup, horizon)
                for i, row in enumerate(values):
                    expected = cost_model(*row, rho, startup_e=20, startup_cpu=30,
                                          startup_vlm=40, session_queries=horizon)
                    for key in ("baseline_normalized_cost", "geocache_normalized_cost",
                                "modeled_saving_fraction", "formal_h_star",
                                "conditional_vlm_s_per_escalated_query"):
                        self.assertAlmostEqual(output[key][i], expected[key], places=12)
        self.assertNotEqual(output["conditional_vlm_s_per_escalated_query"][0], values[0, 2])

    def test_no_escalations_has_defined_direct_cost_but_no_conditional_projection(self):
        result = mixture_costs([[0.1, 0.2, 1.0, 0.0, 1.0]], 0.01,
                               {"embedding": 0, "exact": 0, "vlm_shared": 0}, None)
        self.assertTrue(np.isfinite(result["modeled_saving_fraction"][0]))
        self.assertTrue(np.isnan(result["formal_h_star"][0]))
        self.assertTrue(np.isnan(result["conditional_vlm_s_per_escalated_query"][0]))

    def test_shared_startup_cancels_cost_difference_not_absolute_cost(self):
        values = [[0.1, 0.2, 1.0, 0.7, 0.2]]
        a = mixture_costs(values, .05, {"embedding": 20, "exact": 30, "vlm_shared": 0}, 1000)
        b = mixture_costs(values, .05, {"embedding": 20, "exact": 30, "vlm_shared": 400}, 1000)
        self.assertAlmostEqual(a["baseline_normalized_cost"][0] - a["geocache_normalized_cost"][0],
                               b["baseline_normalized_cost"][0] - b["geocache_normalized_cost"][0])
        self.assertGreater(b["baseline_normalized_cost"][0], a["baseline_normalized_cost"][0])
        self.assertEqual(a["formal_h_star"][0], b["formal_h_star"][0])

    def test_repeats_and_join_keys_cannot_silently_duplicate_or_drop(self):
        with self.assertRaisesRegex(ValueError, "Missing or extra repeat"):
            _mean_repeats({0: 1.0, 2: 2.0}, 3, "test")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            _unique([{"id": "a"}, {"id": "a"}], lambda r: r["id"], "test")
        with self.assertRaisesRegex(ValueError, "Invalid"):
            _mean_repeats({0: 1.0, 1: float("nan"), 2: 2.0}, 3, "test")

    def test_serial_resampling_is_deterministic_and_order_invariant(self):
        photos = {}
        for dataset, vb in (("im2gps3k", 2.0), ("yfcc4k", 1.0)):
            photos[dataset] = [{"dataset": dataset, "query_id": str(i), "photographer": "g%d" % (i//2),
                                "e": .1, "r": 1.0, "vb": vb + i*.01,
                                "vs": (vb + i*.01) if i % 2 else 0.0, "h": 0.0 if i % 2 else 1.0}
                               for i in range(8)]
        startup = {"embedding": 20.0, "exact": 30.0, "vlm_shared": 40.0}
        a = resample_serial_mixtures(photos, startup, replicates=30, seed=9)
        b = resample_serial_mixtures(photos, startup, replicates=30, seed=9)
        self.assertEqual(a, b)
        reverse = {k: list(reversed(v)) for k, v in photos.items()}
        c = resample_serial_mixtures(reverse, startup, replicates=30, seed=9)
        for left, right in zip(a, c):
            for key in left:
                if isinstance(left[key], float):
                    self.assertAlmostEqual(left[key], right[key], places=12)
                else:
                    self.assertEqual(left[key], right[key])
        # Dataset shares are exact weighted mixtures rather than pooling unequal
        # dataset sizes or reusing a fixed conditional VLM time for every mixture.
        center = next(r for r in a if r["im2gps3k_share"] == .5
                      and r["rho_cpu_core_price_per_gpu_price"] == 0 and r["session_queries"] is None)
        self.assertAlmostEqual(center["baseline_vlm_s_per_query"], 1.535)
        self.assertAlmostEqual(center["observed_coverage"], .5)
        self.assertEqual(center["observed_coverage_resample_p025"], .5)
        self.assertEqual(center["observed_coverage_resample_p975"], .5)


class PublishedCostTests(unittest.TestCase):
    def test_all_published_grid_cells_recompute(self):
        tables, settings, _ = verify_published_costs(PUBLIC)
        self.assertEqual(len(tables["cost-coverage.csv"]), 224)
        self.assertEqual(len(tables["ann-cost-diagnostic.csv"]), 128)
        self.assertEqual(settings["verified_grid_rows"]["ann-hypothetical-cost-sensitivity.csv"], 2240)
        self.assertEqual({r["observed_sample_coverage"] for r in tables["cost-coverage.csv"]},
                         {44/256, 25/256})
        self.assertTrue(all(r["positive_modeled_saving"] == (r["coverage_minus_h_star"] > 0)
                            for r in tables["cost-coverage.csv"]))

    def test_corrupt_published_data_rejected_even_with_updated_receipt(self):
        files = ("report.json", "matched-service.csv", "startup-components.csv", "index-resources.csv",
                 "exact-cost-sensitivity.csv", "ann-hypothetical-cost-sensitivity.csv")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for name in files:
                shutil.copyfile(PUBLIC/name, directory/name)
            target = directory/"exact-cost-sensitivity.csv"
            with target.open(newline="") as stream:
                reader = csv.DictReader(stream)
                names, rows = reader.fieldnames, list(reader)
            rows[0]["observed_sample_coverage"] = "0.191525"
            with target.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=names)
                writer.writeheader(); writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "hash differs"):
                verify_published_costs(directory)
            report = json.loads((directory/"report.json").read_text())
            report["files_sha256"][target.name] = hashlib.sha256(target.read_bytes()).hexdigest()
            (directory/"report.json").write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "coverage differs"):
                verify_published_costs(directory)


if __name__ == "__main__":
    unittest.main()
