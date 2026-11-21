"""Additive report preservation, evidence binding and private reproduction."""
import ast
import csv
import json
import os
from pathlib import Path
import tempfile
import unittest

from analysis.task6_common import sha256
from analysis.task6_gpu_report import build_report, load_accuracy_inputs, positive_grid_counts


REPO = Path(__file__).resolve().parents[1]
GPU = os.environ.get("GEO_TASK6_GPU_BUNDLE")
EXACT = os.environ.get("GEO_TASK6_GPU_EXACT_ARCHIVE")


class ReportTests(unittest.TestCase):
    def test_existing_outputs_are_preserved_before_any_input_access(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"original.txt"
            path.write_text("untouched")
            with self.assertRaisesRegex(ValueError, "Output directory already exists"):
                build_report("absent", "absent", "absent", directory)
            self.assertEqual(path.read_text(), "untouched")

    def test_wrong_cpu_archive_is_rejected_before_opening_it(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"wrong.tar.gz"
            path.write_bytes(b"not an archive")
            with self.assertRaisesRegex(ValueError, "CPU archive differs"):
                load_accuracy_inputs("absent", path, REPO,
                    {"input_evidence": {"cpu_archive_sha256": "0"*64}})

    def test_wrong_numerical_audit_is_rejected_before_output_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory)/"wrong.json"
            audit.write_text('{"wrong_evidence":true}')
            target = Path(directory)/"output"
            with self.assertRaisesRegex(ValueError, "Numerical audit differs"):
                build_report("absent", "absent", REPO, target, numerical_audit=audit)
            self.assertFalse(target.exists())

    def test_scenario_counts_exclude_cpu_free_cases_and_preserve_denominator(self):
        rows = [{"rho_cpu_core_price_per_gpu_price": rho,
                 "cpu_positive_modeled_saving": cpu, "gpu_positive_modeled_saving": gpu}
                for rho, cpu, gpu in ((0., True, True), (.01, False, True), (.05, False, False))]
        result = positive_grid_counts(rows)
        self.assertEqual(result["positive_price_scenarios"], 2)
        self.assertEqual(result["cpu_positive_modeled_saving"], 0)
        self.assertEqual(result["gpu_positive_modeled_saving"], 1)
        self.assertIn("not success probabilities", result["interpretation"])

    def test_new_modules_parse_on_python39_without_model_or_process_imports(self):
        for name in ("task6_gpu_accuracy.py", "task6_gpu_cost.py", "task6_gpu_report.py"):
            tree = ast.parse((REPO/"analysis"/name).read_text(), feature_version=(3, 9))
            names = {a.name.split(".")[0] for node in ast.walk(tree)
                     if isinstance(node, ast.Import) for a in node.names}
            self.assertFalse(names & {"torch", "faiss", "transformers", "requests", "subprocess"})


@unittest.skipUnless(GPU and EXACT and Path(GPU).exists() and Path(EXACT).is_file(),
                     "Set private GPU collection and original CPU archive environment variables")
class PrivateReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.first, cls.second = Path(cls.temp.name)/"first", Path(cls.temp.name)/"second"
        cls.protected = {str(p): sha256(p) for directory in ("results/task4", "results/task5", "results/task6")
                         for p in (REPO/directory).glob("*") if p.is_file()}
        cls.result = build_report(GPU, EXACT, REPO, cls.first, replicates=40)
        build_report(GPU, EXACT, REPO, cls.second, replicates=40)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_deterministic_complete_outputs_and_historical_preservation(self):
        self.assertEqual({p.name for p in self.first.iterdir()}, {p.name for p in self.second.iterdir()})
        for path in self.first.iterdir():
            self.assertEqual(path.read_bytes(), (self.second/path.name).read_bytes(), path.name)
        self.assertEqual(self.protected, {p: sha256(p) for p in self.protected})
        self.assertEqual(self.result["full_headline_photos"], 7533)
        self.assertEqual(self.result["accuracy_fractions"], 56)
        self.assertEqual(self.result["numerical_audit_fractions_crosschecked"], 42)
        self.assertEqual(self.result["gpu_cost_cells_verified"], 448)
        self.assertEqual(self.result["table_rows"]["cost-comparison"], 224)
        self.assertEqual(self.result["table_rows"]["synthetic-workload-mixes"], 560)
        self.assertEqual(self.result["positive_price_grid"]["positive_price_scenarios"], 168)
        self.assertEqual(self.result["positive_price_grid"]["gpu_positive_modeled_saving"], 77)
        self.assertEqual(self.result["positive_price_grid"]["cpu_positive_modeled_saving"], 0)

    def test_privacy_and_output_hashes(self):
        text = "\n".join(path.read_text() for path in self.first.iterdir())
        for forbidden in ("/workspace/", "/home/", "CUDA_VISIBLE_DEVICES", "users.noreply.github.com"):
            self.assertNotIn(forbidden, text)
        for path in self.first.glob("*.csv"):
            with path.open() as stream:
                fields = csv.DictReader(stream).fieldnames
            self.assertFalse(set(fields) & {"query_id", "photographer", "run_id", "policy_id", "node", "hostname"})
        for name, expected in self.result["files_sha256"].items():
            self.assertEqual(sha256(self.first/name), expected)
        settings = json.loads((self.first/"settings.json").read_text())
        self.assertEqual(settings["accuracy"]["numerical_audit_fractions_crosschecked"], 42)
        self.assertFalse(settings["accuracy"]["new_inference"])


if __name__ == "__main__":
    unittest.main()
