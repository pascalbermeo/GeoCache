"""Full-manifest wrapper checks using real file fixtures and a substituted VLM."""
from contextlib import contextmanager
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_task4_pilot as fixtures
from geocache.vlm.client import VisionClient, VLMResult
from scripts.pace.task4 import full
from scripts.pace.task4.pilot import WORKLOADS


class FakeFullClient:
    def __init__(self, fail=False, interrupt_after=None):
        self.calls = []
        self.fail, self.interrupt_after = fail, interrupt_after
        self.settings = VisionClient("http://unused.test/v1", full.MODEL,
                                     profile="task2").request_settings()

    def request_settings(self):
        return self.settings

    def predict(self, query):
        if self.interrupt_after is not None and len(self.calls) == self.interrupt_after:
            raise RuntimeError("synthetic interruption")
        self.calls.append(query.query_id)
        return VLMResult(None if self.fail else (35, -80), full.MODEL, 0.25, 1,
                         error="fixture_failure" if self.fail else None,
                         finish_reason=None if self.fail else "stop", provenance="live")


class FullTests(unittest.TestCase):
    def setUp(self):
        # Keep the original six-query fixtures and their non-lexical manifest order.
        self.fixture = fixtures.PilotTests("runTest")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.args = SimpleNamespace(
            prepare_dir=str(self.fixture.prepared),
            calibrate_dir=str(self.fixture.calibrated),
            photos_root=str(self.fixture.photos), workload="im2gps3k",
            out_dir=str(self.fixture.root / "full-output"),
            vlm_url="http://unused.test/v1", vlm_model=full.MODEL,
            validate_only=False)
        self.fixture_counts = {label: 6 for label, _, _, _ in WORKLOADS}

    @contextmanager
    def synthetic_limits(self):
        # Production constants are checked separately below and by the pilot tests.
        # All binding, calibration, route-count and artifact-integrity checks remain real.
        with patch.object(full, "EXPECTED_COUNTS", self.fixture_counts):
            with patch("scripts.pace.task4.pilot.check_task4_settings") as settings:
                yield settings

    def records(self):
        path = Path(self.args.out_dir) / "records.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()]

    def test_all_four_workloads_process_the_full_manifest_with_paired_baselines(self):
        original = {p: p.read_bytes() for folder in (self.fixture.prepared, self.fixture.calibrated)
                    for p in folder.iterdir()}
        real_evaluate = full.evaluate
        for label, dataset, _, policy_name in WORKLOADS:
            with self.subTest(workload=label):
                self.args.workload = label
                self.args.out_dir = str(self.fixture.root / ("full-" + label))
                client = FakeFullClient()
                with self.synthetic_limits():
                    with patch("analysis.framework_draft.VisionClient", return_value=client) as constructor:
                        with patch.object(full, "evaluate", wraps=real_evaluate) as evaluator:
                            result = full.run(self.args)
                records = self.records()
                expected_ids = [dataset + "-" + name + ".jpg" for name in ("c", "f", "b", "e", "a", "d")]
                self.assertEqual([r["query_id"] for r in records], expected_ids)
                self.assertEqual(client.calls, expected_ids)  # One invocation, including accepted baselines.
                self.assertEqual(sum(r["route"] == "retrieval" for r in records), 3)
                self.assertTrue(result["evaluation_complete"])
                self.assertEqual(result["expected_records"], 6)
                self.assertEqual(result["records"], 6)
                self.assertEqual(result["vlm_failures"], 0)
                self.assertEqual(result["unresolved"], 0)
                self.assertTrue(result["all_vlm_responses_valid"])
                constructor.assert_called_once()
                self.assertEqual(constructor.call_args.kwargs["profile"], "task2")
                settings = evaluator.call_args.args[0]
                self.assertEqual(settings.vlm_profile, "task2")
                self.assertEqual(settings.allow_transfer, dataset == "yfcc4k")
                self.assertEqual(Path(settings.features).name, label + "-features.json")
                self.assertEqual(Path(settings.policy).name, policy_name)
                self.assertEqual(Path(settings.photos), self.fixture.photos / dataset)
                summary = json.loads((Path(self.args.out_dir) / "summary.json").read_text())
                self.assertEqual(summary["n"], 6)
                self.assertIsNone(summary["latency_s"]["geocache"])
                self.assertIsNone(summary["savings_fraction"])
                self.assertTrue((Path(self.args.out_dir) / "completion.json").is_file())
        self.assertTrue(all(path.read_bytes() == before for path, before in original.items()))

    def test_failed_vlm_answers_are_complete_measured_outcomes(self):
        client = FakeFullClient(fail=True)
        with self.synthetic_limits(), patch("analysis.framework_draft.VisionClient", return_value=client):
            result = full.run(self.args)
        self.assertTrue(result["evaluation_complete"])
        self.assertFalse(result["all_vlm_responses_valid"])
        self.assertEqual(result["records"], 6)
        self.assertEqual(result["vlm_failures"], 6)
        self.assertEqual(result["unresolved"], 3)
        self.assertEqual(len(client.calls), 6)
        summary = json.loads((Path(self.args.out_dir) / "summary.json").read_text())
        self.assertEqual(summary["accuracy"]["vlm"]["25"], 0)
        for record in self.records():
            if record["route"] == "unresolved":
                self.assertIsNone(record["predictions"]["geocache"])
                self.assertIsNone(record["errors_km"]["geocache"])

    def test_validate_only_checks_full_inputs_without_model_calls(self):
        self.args.validate_only = True
        with self.synthetic_limits() as settings:
            with patch("analysis.framework_draft.VisionClient") as constructor:
                result = full.run(self.args)
        self.assertEqual(settings.call_count, 4)
        constructor.assert_not_called()
        self.assertTrue(result["inputs_verified"])
        self.assertEqual(result["expected_records"], 6)
        self.assertEqual(result["mode"], "validation_only")
        output = Path(self.args.out_dir)
        self.assertTrue((output / "full-plan.json").is_file())
        for name in ("records.jsonl", "summary.json", "completion.json"):
            self.assertFalse((output / name).exists())

    def test_production_counts_and_frozen_settings_cannot_be_skipped(self):
        with patch("scripts.pace.task4.pilot.check_task4_settings"):
            with patch("analysis.framework_draft.VisionClient") as constructor:
                with self.assertRaises(ValueError):
                    full.run(self.args)  # Six synthetic queries cannot satisfy 2,997/4,536.
        constructor.assert_not_called()
        self.assertFalse(Path(self.args.out_dir).exists())
        with patch.object(full, "EXPECTED_COUNTS", self.fixture_counts):
            with patch("analysis.framework_draft.VisionClient") as constructor:
                with self.assertRaisesRegex(ValueError, "Task 4 requires"):
                    full.run(self.args)  # Original synthetic top-k/cutoffs cannot pass production settings.
        constructor.assert_not_called()
        self.assertFalse(Path(self.args.out_dir).exists())

    def test_other_workload_tampering_fails_before_any_model_request(self):
        path = self.fixture.calibrated / "calibration-check.json"
        receipt = json.loads(path.read_text())
        receipt["workloads"]["yfcc4k_own_removed"]["accepted"] = 2
        path.write_text(json.dumps(receipt))
        with self.synthetic_limits(), patch("analysis.framework_draft.VisionClient") as constructor:
            with self.assertRaisesRegex(ValueError, "Routing differs"):
                full.run(self.args)  # Even an Im2 job must reject the inconsistent full preflight.
        constructor.assert_not_called()
        self.assertFalse(Path(self.args.out_dir).exists())

    def test_interruption_preserves_partial_records_and_rejects_reuse(self):
        client = FakeFullClient(interrupt_after=2)
        with self.synthetic_limits(), patch("analysis.framework_draft.VisionClient", return_value=client):
            with self.assertRaisesRegex(RuntimeError, "synthetic interruption"):
                full.run(self.args)
        output = Path(self.args.out_dir)
        self.assertEqual(len(self.records()), 2)
        self.assertTrue((output / "full-plan.json").exists())
        self.assertFalse((output / "summary.json").exists())
        self.assertFalse((output / "completion.json").exists())
        retained = {p.name: p.read_bytes() for p in output.iterdir()}
        with self.synthetic_limits(), patch("analysis.framework_draft.VisionClient") as constructor:
            with self.assertRaises((ValueError, FileExistsError)):
                full.run(self.args)
        constructor.assert_not_called()
        self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()}, retained)

    def test_incomplete_or_misaligned_records_cannot_receive_completion_receipt(self):
        real_evaluate = full.evaluate
        for corruption in ("truncate", "reorder", "policy", "route"):
            with self.subTest(corruption=corruption):
                self.args.out_dir = str(self.fixture.root / ("bad-records-" + corruption))

                def corrupt(settings):
                    real_evaluate(settings)
                    path = Path(settings.records)
                    rows = [json.loads(line) for line in path.read_text().splitlines()]
                    if corruption == "truncate":
                        rows.pop()
                    elif corruption == "reorder":
                        rows[0], rows[1] = rows[1], rows[0]
                    elif corruption == "policy":
                        rows[0]["policy_id"] = "different-policy"
                    else:
                        rows[0]["route"] = "vlm"
                    path.write_text("".join(json.dumps(row) + "\n" for row in rows))

                with self.synthetic_limits(), patch("analysis.framework_draft.VisionClient", return_value=FakeFullClient()):
                    with patch.object(full, "evaluate", side_effect=corrupt):
                        with self.assertRaises(ValueError):
                            full.run(self.args)
                self.assertFalse((Path(self.args.out_dir) / "completion.json").exists())

    def test_inconsistent_summary_cannot_receive_completion_receipt(self):
        real_evaluate = full.evaluate
        for field in ("n", "vlm_failures", "coverage"):
            with self.subTest(field=field):
                self.args.out_dir = str(self.fixture.root / ("bad-summary-" + field))

                def corrupt(settings):
                    real_evaluate(settings)
                    path = Path(settings.out)
                    report = json.loads(path.read_text())
                    report[field] = report[field] + 1
                    path.write_text(json.dumps(report))

                with self.synthetic_limits(), patch("analysis.framework_draft.VisionClient", return_value=FakeFullClient()):
                    with patch.object(full, "evaluate", side_effect=corrupt):
                        with self.assertRaises(ValueError):
                            full.run(self.args)
                self.assertFalse((Path(self.args.out_dir) / "completion.json").exists())


if __name__ == "__main__":
    unittest.main()
