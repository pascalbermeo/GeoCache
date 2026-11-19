"""Synthetic files exercise frozen-artifact pilot wiring, without model requests."""
import csv
from dataclasses import asdict
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("pilot tests need numpy; original cutoff tests remain standard-library only")

from analysis.framework_draft import bind, feature_data, prepare
from geocache.contracts import RetrievalSpec, fingerprint, sha256_file, write_json
from geocache.pipeline import GeoCache
from geocache.router.calibration import photographer_folds
from geocache.router.scoring import ScoreModel
from geocache.vlm.client import VLMResult
from scripts.pace.task4.pilot import WORKLOADS, check_task4_settings, run


class FakeClient:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def request_settings(self):
        return {"profile": "task2", "synthetic_transport": True}

    def predict(self, query):
        self.calls.append(query.query_id)
        return VLMResult(None if self.fail else (35, -80), "fixture-model", 0.25, 1,
                         error="fixture_failure" if self.fail else None, provenance="synthetic")


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.prepared, self.calibrated, self.photos = [self.root / p for p in ("prepare", "calibrate", "photos")]
        for path in (self.prepared, self.calibrated, self.photos):
            path.mkdir()
        metadata = self.root / "metadata.csv"
        write_csv(metadata, ["IMG_ID", "AUTHOR", "LAT", "LON"],
                  [["index_100.jpg", "index-a", 0, 0], ["index_101.jpg", "index-b", .01, 0],
                   ["index_102.jpg", "index-c", .02, 0], ["index_103.jpg", "index-d", 50, 50],
                   ["index_104.jpg", "index-e", -50, -50]])
        checks = {"manifests_sha256": {}}
        self.sources = {}
        for dataset in ("im2gps3k", "yfcc4k"):
            photo_dir = self.photos / dataset
            photo_dir.mkdir()
            # Input order is intentionally not lexical; each route has an unused query.
            ids = [dataset + "-" + name + ".jpg" for name in ("c", "f", "b", "e", "a", "d")]
            csv_path = self.photos / (dataset + "_places365.csv")
            author = "AUTHOR" if dataset == "im2gps3k" else "3"
            write_csv(csv_path, ["IMG_ID", author, "LAT", "LON"],
                      [[name, dataset + "-person-" + str(i), 0, 0] for i, name in enumerate(ids)])
            for name in ids:
                (photo_dir / name).write_bytes(b"synthetic image bytes: client is mocked")
            rows_path, scores_path = self.root / (dataset + "-rows.npy"), self.root / (dataset + "-scores.npy")
            np.save(rows_path, np.array([[0, 1, 2] if i % 2 == 0 else [0, 3, 4] for i in range(6)], dtype=np.int64))
            np.save(scores_path, np.tile(np.array([2.8, 2.7, 2.6], dtype=np.float32), (6, 1)))
            self.sources[dataset] = dict(scores=str(scores_path), rows=str(rows_path), query_csv=str(csv_path),
                                         author_column=author, metadata=str(metadata), index_id="synthetic-index")
            checks[dataset] = 6
            checks["manifests_sha256"][dataset] = sha256_file(csv_path)
        write_json(self.photos / "verified.json", checks)
        for label, dataset, filtering, _ in WORKLOADS:
            source = self.sources[dataset]
            binding = self.prepared / (label + "-binding.json")
            bind(SimpleNamespace(**source, input_filter="none", index_file=None, checkpoint_file=None,
                                 source_note="Synthetic fixture in its complete CSV order", out=str(binding)))
            prepare(SimpleNamespace(**source, binding=str(binding), dataset=dataset, filter=filtering,
                                    top_k=3, agreement_k=3, radius_km=25,
                                    out=str(self.prepared / (label + "-features.json"))))
        im2_path = self.prepared / "im2gps3k-features.json"
        im2, queries, spec = feature_data(im2_path)
        seed = "pilot-test-seed"
        assignments = photographer_folds(queries, seed)
        model = ScoreModel.agreement(spec)
        policies = {str(fold): self.policy(model, spec, [q for q in queries if assignments[q.query_id] != fold],
                                           threshold=1.0 + fold) for fold in (0, 1)}
        write_json(self.calibrated / "im2gps3k-crossfit-policy.json",
                   {"version": 1, "mode": "crossfit", "model": model.payload, "spec": asdict(spec),
                    "source_artifact": im2["artifact_id"], "seed": seed,
                    "assignments": assignments, "policies": policies})
        for filtering in ("none", "own", "photographer"):
            path = im2_path
            if filtering != "photographer":
                path = self.calibrated / ("im2gps3k-" + filtering + "-features.json")
                prepare(SimpleNamespace(**self.sources["im2gps3k"],
                                        binding=str(self.prepared / "im2gps3k-binding.json"),
                                        dataset="im2gps3k", filter=filtering, top_k=3,
                                        agreement_k=3, radius_km=25, out=str(path)))
            data, queries, spec = feature_data(path)
            model = ScoreModel.agreement(spec)
            write_json(self.calibrated / ("yfcc4k-" + filtering + "-transfer-policy.json"),
                       {"version": 1, "mode": "single", "model": model.payload, "spec": asdict(spec),
                        "source_artifact": data["artifact_id"], "policy": self.policy(model, spec, queries, 1.5)})
        write_json(self.calibrated / "calibration-check.json",
                   {"prepared_directory": str(self.prepared), "split_seed": seed,
                    "workloads": {label: {"queries": 6, "accepted": 3, "accepted_errors": 0}
                                  for label, _, _, _ in WORKLOADS}})
        self.args = SimpleNamespace(prepare_dir=str(self.prepared), calibrate_dir=str(self.calibrated),
                                    photos_root=str(self.photos), vlm_url="http://unused.test/v1",
                                    vlm_model="fixture-model", out_dir=str(self.root / "output"),
                                    per_route=2, validate_only=False)

    @staticmethod
    def policy(model, spec, queries, threshold):
        # Explicit frozen synthetic cutoffs exercise different held-out policies.
        return {"version": 1, "model_id": model.identity, "spec_id": spec.identity,
                "calibration_ids": sorted(q.query_id for q in queries),
                "calibration_groups": sorted({q.photographer for q in queries}),
                "dataset": "im2gps3k", "error_km": 25, "threshold": threshold}

    def records(self):
        path = Path(self.args.out_dir) / "records.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()]

    def test_full_artifacts_preserved_and_both_routes_use_one_paired_call(self):
        frozen = {p: p.read_bytes() for folder in (self.prepared, self.calibrated) for p in folder.iterdir()}
        client = FakeClient()
        report = run(self.args, client)
        self.assertTrue(report["pilot_passed"])
        self.assertEqual(len(client.calls), 16)
        for label, dataset, _, _ in WORKLOADS:
            selected = report["workloads"][label]["selected"]
            self.assertEqual([r["query_id"] for r in selected],
                             [dataset + "-" + name + ".jpg" for name in ("a", "b", "d", "e")])
            self.assertEqual(report["workloads"][label]["full_query_count"], 6)
            metrics = report["metrics"][label]
            self.assertEqual(metrics["n"], 4)
            self.assertEqual(metrics["accuracy"]["vlm"]["25"], 0)  # Geographic accuracy is not a pass criterion.
            self.assertIsNone(metrics["latency_s"]["geocache"])
            self.assertIsNone(metrics["mean_cost_usd"]["geocache"])
        artifact = json.loads((self.calibrated / "im2gps3k-crossfit-policy.json").read_text())
        self.assertEqual({r["threshold"] for r in self.records() if r["dataset"] == "im2gps3k"}, {1.0, 2.0})
        for record in self.records():
            self.assertEqual(record["paired_vlm_calls"], 1)
            expected = 0 if record["expected_route"] == "retrieval" else 1
            self.assertEqual(record["pipeline_vlm_calls"], expected)
            self.assertEqual(record["route"], record["expected_route"])
            if record["dataset"] == "im2gps3k":
                policy = artifact["policies"][str(artifact["assignments"][record["query_id"]])]
                self.assertEqual(record["policy_id"], fingerprint(policy))
        self.assertTrue(all(p.read_bytes() == original for p, original in frozen.items()))

    def test_validate_only_checks_all_workloads_without_constructing_client(self):
        self.args.validate_only = True
        with patch("scripts.pace.task4.pilot.VisionClient") as constructor:
            report = run(self.args)
        constructor.assert_not_called()
        self.assertEqual(report["vlm_calls"], 0)
        self.assertEqual(len(report["workloads"]), 4)
        plan = json.loads((Path(self.args.out_dir) / "pilot-plan.json").read_text())
        self.assertEqual(plan["mode"], "validation_only")
        self.assertFalse((Path(self.args.out_dir) / "records.jsonl").exists())

    def test_feature_binding_and_crossfit_tampering_fail_before_any_request(self):
        features = self.prepared / "yfcc4k_photographer_removed-features.json"
        policy = self.calibrated / "im2gps3k-crossfit-policy.json"
        scores = Path(self.sources["yfcc4k"]["scores"])
        cases = [(features, "features"), (policy, "assignments"), (policy, "source_artifact"),
                 (policy, "threshold"), (policy, "seed"), (scores, "scores")]
        for path, kind in cases:
            with self.subTest(kind=kind):
                original = path.read_bytes()
                if kind == "scores":
                    values = np.load(path)
                    values[0, 0] = 2.9
                    np.save(path, values)
                else:
                    data = json.loads(original)
                    if kind == "features":
                        data["records"][0]["features"]["agreement"] = 99
                    elif kind == "assignments":
                        query_id = next(iter(data["assignments"]))
                        data["assignments"][query_id] = 1 - data["assignments"][query_id]
                    elif kind == "threshold":
                        data["policies"]["0"]["threshold"] = 0
                    elif kind == "seed":
                        data["seed"] = "changed-seed"
                    else:
                        data["source_artifact"] = "wrong full artifact"
                    path.write_text(json.dumps(data))
                client = FakeClient()
                try:
                    with self.assertRaises(ValueError):
                        run(self.args, client)
                    self.assertEqual(client.calls, [])
                    self.assertFalse(Path(self.args.out_dir).exists())
                finally:
                    path.write_bytes(original)

    def test_vlm_failures_are_recorded_as_unresolved_without_retrieval_substitution(self):
        client = FakeClient(fail=True)
        report = run(self.args, client)
        self.assertFalse(report["pilot_passed"])
        self.assertEqual(len(report["failures"]), 16)
        self.assertEqual(len(client.calls), 16)
        for record in self.records():
            self.assertTrue(record["wiring_passed"])
            if record["expected_route"] == "vlm":
                self.assertEqual(record["route"], "unresolved")
                self.assertIsNone(record["predictions"]["geocache"])
                self.assertIsNone(record["errors_km"]["geocache"])
            else:
                self.assertEqual(record["route"], "retrieval")

    def test_insufficient_route_examples_and_existing_output_fail_before_requests(self):
        client = FakeClient()
        self.args.per_route = 4
        with self.assertRaisesRegex(ValueError, "too few queries"):
            run(self.args, client)
        self.assertEqual(client.calls, [])
        self.args.per_route = 2
        output = Path(self.args.out_dir)
        output.mkdir()
        (output / "keep.txt").write_text("preserve")
        with self.assertRaisesRegex(ValueError, "already exists"):
            run(self.args, client)
        self.assertEqual((output / "keep.txt").read_text(), "preserve")

    def test_duplicate_fallback_call_fails_wiring_check(self):
        original = GeoCache.predict

        def duplicate(pipeline, query):
            result = original(pipeline, query)
            if result["route"] == "vlm":
                pipeline.vlm.predict(query)
            return result

        with patch.object(GeoCache, "predict", duplicate):
            report = run(self.args, FakeClient())
        self.assertFalse(report["pilot_passed"])
        self.assertEqual(len(report["failures"]), 8)
        self.assertTrue(all(not failure["wiring_passed"] for failure in report["failures"]))

    def test_production_flag_rejects_different_fixture_settings_before_requests(self):
        self.args.require_task4_settings = True
        client = FakeClient()
        with self.assertRaisesRegex(ValueError, "Task 4 requires"):
            run(self.args, client)
        self.assertEqual(client.calls, [])

    def test_production_settings_guard_accepts_frozen_values_and_rejects_changed_cutoffs(self):
        spec = RetrievalSpec("fixture-index", "photographer", 20, 10, 25)
        artifact = {"mode": "crossfit", "seed": "im2gps3k-split-2026-11-13",
                    "policies": {"0": {"threshold": 7, "error_km": 25},
                                 "1": {"threshold": 8, "error_km": 25}}}
        check_task4_settings(artifact, spec)
        artifact["policies"]["0"]["threshold"] = 8
        with self.assertRaisesRegex(ValueError, "held-out cutoffs changed"):
            check_task4_settings(artifact, spec)
        transfer = {"mode": "single", "policy": {"threshold": 7, "error_km": 25}}
        check_task4_settings(transfer, spec)
        transfer["policy"]["threshold"] = 8
        with self.assertRaisesRegex(ValueError, "transfer cutoff changed"):
            check_task4_settings(transfer, spec)


if __name__ == "__main__":
    unittest.main()
