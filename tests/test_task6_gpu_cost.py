"""Portable aggregate and mixture checks; no private evidence, PACE or inference."""
import copy
import csv
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from analysis.task6_gpu_cost import (DATASETS, HORIZONS, PRIMARY, RHOS, SHARES, SIZES,
                                     benchmark_mixture, build_gpu_cost_tables)


REPO = Path(__file__).resolve().parents[1]
GPU = REPO / "results/task5/gpu-addendum"
CPU = REPO / "results/task5/full-study"
INPUTS = ("matched-service.csv", "cost-sensitivity.csv", "cost-audit.json", "numerical-audit.json")


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class GpuCostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.output = build_gpu_cost_tables(GPU, CPU)
        cls.comparisons = cls.output["tables"]["cost-comparison"]
        cls.mixtures = cls.output["tables"]["synthetic-workload-mixes"]
        cls.cells = {r["dataset"]: r for r in read_csv(GPU / "matched-service.csv") if r["batch_size"] == "64"}
        cls.startup = cls.output["settings"]["gpu_startup_components_s"]

    def test_published_grids_and_hypothesis_signs_reconcile(self):
        self.assertEqual(len(self.comparisons), 224)
        self.assertEqual(len(self.mixtures), 560)
        self.assertEqual(self.output["settings"]["verified_gpu_cost_cells"], 448)
        expected = {(d, s, r, h) for d in DATASETS for s in SIZES for r in RHOS for h in HORIZONS}
        self.assertEqual({(r["dataset"], r["batch_and_client_concurrency"], r["rho_cpu_core_price_per_gpu_price"], r["session_queries"])
                          for r in self.comparisons}, expected)
        for row in self.comparisons:
            self.assertEqual(row["gpu_positive_modeled_saving"], row["gpu_coverage_minus_h_star"] > 0)
            self.assertEqual(row["cpu_positive_modeled_saving"], row["cpu_coverage_minus_h_star"] > 0)
        selected = [r for r in self.comparisons if r["rho_cpu_core_price_per_gpu_price"] == .05
                    and r["batch_and_client_concurrency"] == 64 and r["session_queries"] is None]
        self.assertAlmostEqual(selected[0]["gpu_modeled_saving_fraction"], .07856042312780131)
        self.assertAlmostEqual(selected[1]["gpu_modeled_saving_fraction"], -.07053603675681686)

    def test_all_mixture_endpoints_reproduce_measured_benchmark_models(self):
        indexed = {(r["dataset"], r["batch_and_client_concurrency"], r["rho_cpu_core_price_per_gpu_price"], r["session_queries"]): r
                   for r in self.comparisons}
        for row in self.mixtures:
            if row["im2_photo_share"] not in (0, 1):
                continue
            dataset = "im2gps3k" if row["im2_photo_share"] == 1 else "yfcc4k"
            source = indexed[(dataset, row["batch_and_client_concurrency"], row["rho_cpu_core_price_per_gpu_price"], row["session_queries"])]
            for field in ("geocache_normalized_cost", "modeled_saving_fraction", "formal_h_star"):
                self.assertAlmostEqual(row[field], source["gpu_" + field], places=12)

    def test_mixture_recomputes_conditional_vlm_from_joint_denominators(self):
        cells = copy.deepcopy(self.cells)
        cells["im2gps3k"].update(sample_retrieval_coverage=.25, escalated_vlm_s_per_original_query=.8)
        cells["yfcc4k"].update(sample_retrieval_coverage=.75, escalated_vlm_s_per_original_query=.6)
        row = benchmark_mixture(cells, .5, .05, None, self.startup)
        self.assertEqual(row["sample_retrieval_coverage"], .5)
        self.assertAlmostEqual(row["escalated_vlm_s_per_original_query"], .7)
        self.assertAlmostEqual(row["conditional_vlm_s_per_escalated_query"], 1.4)
        self.assertNotAlmostEqual(row["conditional_vlm_s_per_escalated_query"], (.8 / .75 + .6 / .25) / 2)

    def test_shared_startup_cancels_difference_and_incremental_startup_is_once(self):
        base = benchmark_mixture(self.cells, .5, .05, None, self.startup)
        finite = benchmark_mixture(self.cells, .5, .05, 1000, self.startup)
        increase = self.startup["gpu_search"] + self.startup["pipelined_embedding"]
        self.assertAlmostEqual((finite["geocache_normalized_cost"] - finite["baseline_normalized_cost"])
                               - (base["geocache_normalized_cost"] - base["baseline_normalized_cost"]),
                               1.2 * increase / 1000, places=12)
        altered = dict(self.startup, vlm_shared=self.startup["vlm_shared"] + 100)
        other = benchmark_mixture(self.cells, .5, .05, 1000, altered)
        self.assertAlmostEqual(other["baseline_normalized_cost"] - finite["baseline_normalized_cost"], .14)
        self.assertAlmostEqual(other["geocache_normalized_cost"] - finite["geocache_normalized_cost"], .14)
        self.assertEqual(other["formal_h_star"], finite["formal_h_star"])

    def test_intermediate_mixtures_preserve_linear_absolute_costs_not_savings(self):
        for share in SHARES:
            mixed = benchmark_mixture(self.cells, share, .05, 1000, self.startup)
            endpoints = [benchmark_mixture(self.cells, p, .05, 1000, self.startup) for p in (0, 1)]
            for field in ("baseline_normalized_cost", "geocache_normalized_cost"):
                self.assertAlmostEqual(mixed[field], share * endpoints[1][field] + (1-share) * endpoints[0][field])
        mixed = benchmark_mixture(self.cells, .5, .05, None, self.startup)
        endpoints = [benchmark_mixture(self.cells, p, .05, None, self.startup) for p in (0, 1)]
        self.assertNotAlmostEqual(mixed["modeled_saving_fraction"], sum(r["modeled_saving_fraction"] for r in endpoints) / 2)

    def test_deterministic_outputs_and_explicit_pipeline_mixture_limits(self):
        self.assertEqual(self.output, build_gpu_cost_tables(GPU, CPU))
        for row in self.mixtures:
            self.assertFalse(row["mixed_workload_measured"])
            self.assertFalse(row["resampling_performed"])
            self.assertFalse(row["measured_end_to_end"])
            self.assertEqual(row["embedding_variant"], PRIMARY)
        text = json.dumps(self.output)
        for forbidden in ("query_id", "photographer_id", "/workspace/", "/home/", "resample_p025"):
            self.assertNotIn(forbidden, text)
        endpoint = benchmark_mixture(self.cells, 1, .05, None, self.startup)
        self.assertEqual(endpoint["embedding_s_per_original_query"], float(self.cells["im2gps3k"]["embedding_prefix_s_per_query_including_iterator_launch"]))

    def test_invalid_synthetic_assumptions_fail(self):
        for share, rho, horizon in ((-1,.05,None), (1.01,.05,None), (float("nan"),.05,None),
                                    (.5,.03,None), (.5,.05,256)):
            with self.subTest(share=share, rho=rho, horizon=horizon), self.assertRaises(ValueError):
                benchmark_mixture(self.cells, share, rho, horizon, self.startup)
        cells = copy.deepcopy(self.cells)
        cells["yfcc4k"]["batch_size"] = 32
        with self.assertRaisesRegex(ValueError, "batch sizes differ"):
            benchmark_mixture(cells, .5, .05, None, self.startup)

    def test_input_mutations_rejected_before_export(self):
        mutations = (
            ("matched-service.csv", lambda rows: rows.append(dict(rows[0])), "Duplicate matched"),
            ("matched-service.csv", lambda rows: rows.pop(), "Matched cell grid"),
            ("matched-service.csv", lambda rows: rows[0].update(unique_images="512"), "denominators"),
            ("matched-service.csv", lambda rows: rows[0].update(sample_retrieval_coverage="0.1915"), "coverage"),
            ("matched-service.csv", lambda rows: rows[0].update(embedding_iterator_launch_s_per_query="nan"), "Invalid"),
            ("matched-service.csv", lambda rows: rows[0].update(embedding_iterator_launch_s_per_query="0"), "prefix plus launch"),
            ("matched-service.csv", lambda rows: rows[0].update(baseline_vlm_s_per_original_query="1"), "paired historical"),
            ("cost-sensitivity.csv", lambda rows: rows[0].update(modeled_saving_fraction="0.99"), "Published value differs"),
            ("cost-sensitivity.csv", lambda rows: rows[0].update(session_queries="256"), "price/session grid"),
            ("cost-sensitivity.csv", lambda rows: rows.pop(), "Incomplete GPU cost grid"),
            ("cost-sensitivity.csv", lambda rows: rows.append(dict(rows[0])), "Duplicate GPU cost"),
            ("matched-service.csv", lambda rows: [r.pop("repeats") for r in rows], "Invalid schema"),
        )
        for filename, mutate, reason in mutations:
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as temp:
                directory = Path(temp)
                for name in INPUTS:
                    shutil.copyfile(GPU / name, directory / name)
                changed = read_csv(directory / filename)
                mutate(changed)
                write_csv(directory / filename, changed)
                with self.assertRaisesRegex(ValueError, reason):
                    build_gpu_cost_tables(directory, CPU)

    def test_numerical_audit_binding_rejects_changed_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            for name in INPUTS:
                shutil.copyfile(GPU / name, directory / name)
            path = directory / "numerical-audit.json"
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "numerical eligibility"):
                build_gpu_cost_tables(directory, CPU)


if __name__ == "__main__":
    unittest.main()
