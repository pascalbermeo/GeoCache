"""Tiny real-FAISS checks for the full exact/reference measurement stage.

These tests do not load the full corpus, call a VLM, or measure PACE performance.
"""
import ast
import copy
import csv
from dataclasses import asdict
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

try:
    import faiss
    import numpy as np
except ImportError:
    raise unittest.SkipTest("Exact full-stage tests require faiss-cpu and numpy")

from geocache.contracts import Query, RetrievalSpec, fingerprint
from geocache.index.results import Metadata
from geocache.router.calibration import photographer_folds
from geocache.router.scoring import ScoreModel

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts/pace/task5"
HELPER = SCRIPTS / "task5_exact_full.py"
WRAPPER = SCRIPTS / "task5_exact_full.sbatch"
SPEC = importlib.util.spec_from_file_location("task5_exact_full_test", HELPER)
exact = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exact)


def python_blocks(text):
    return {match.group(1): match.group(2) for match in
            re.finditer(r"<<'([A-Z_]+)'\n(.*?)\n\1(?:\n|$)", text, re.S)}


def tiny_workload():
    """Make known score order and both own-image and author exclusions."""
    angles = np.arange(128, dtype=np.float32) / 200.0
    source = np.zeros((128, 2304), dtype=np.float32)
    for offset in (0, 768, 1536):
        source[:, offset] = np.cos(angles)
        source[:, offset + 1] = np.sin(angles)
    index = faiss.IndexFlatIP(2304)
    index.add(source)
    ids = ["target"] + ["photo" + str(i) for i in range(1, len(source))]
    authors = ["other"] * len(source)
    authors[1] = authors[2] = "query-author"
    metadata = Metadata(ids, authors, np.zeros((len(source), 2)))
    spec = RetrievalSpec("fixture-index", filter_policy="photographer")
    data = {"dataset": "yfcc4k", "queries": [Query("target.jpg", "query-author"),
                                                 Query("second.jpg", "unseen-author")],
            "vectors": source[[0, 0]].copy(), "depth": 23, "spec": spec,
            "model": ScoreModel.agreement(spec), "thresholds": [7.0, 10.0]}
    return index, metadata, data


def freeze(data, output):
    data["frozen_scores"] = output["scores"].copy()
    data["frozen_rows"] = output["rows"].copy()
    data["frozen_records"] = [{"score": row["score"], "threshold": row["threshold"],
                               "route": row["route"], "features": copy.deepcopy(row["signals"]),
                               "predictions": {"retrieval": row["retrieval"]}}
                              for row in output["records"]]
    data["timing_rows"] = [1, 0]


def file_hashes(folder):
    return {str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in folder.rglob("*") if path.is_file()}


def preflight_fixture(root):
    """Make self-consistent frozen artifacts; no data or model fitting is needed."""
    count = 512
    embed = root / exact.EMBED_REL
    embed.mkdir(parents=True)
    (embed / "completed.txt").write_text("fixture completed\n")
    metadata = root / "data/mp16pro/metadata/MP16_Pro_filtered.csv"
    metadata.parent.mkdir(parents=True)
    metadata.write_text("IMG_ID,AUTHOR,LAT,LON\nindex_0.jpg,fixture-author,0,0\n")
    metadata_hash = exact.digest(metadata)
    config, generations, artifacts = {}, {}, {}
    for dataset, author_column in (("im2gps3k", "AUTHOR"), ("yfcc4k", "3")):
        folder = root / "fixture" / dataset
        folder.mkdir(parents=True)
        base = embed / dataset
        base.mkdir()
        names = [dataset + "-%d.jpg" % row for row in range(count)]
        queries = [Query(name, "author-%d" % row) for row, name in enumerate(names)]
        query_path = folder / "queries.csv"
        with query_path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["IMG_ID", author_column, "LAT", "LON"])
            writer.writeheader()
            for query in queries:
                writer.writerow({"IMG_ID": query.query_id, author_column: query.photographer, "LAT": 0, "LON": 0})
        vectors = np.zeros((count, 2304), dtype=np.float32)
        vectors[:, [0, 768, 1536]] = 1
        array_path = base / ("E_g3_" + dataset + ".npy")
        np.save(array_path, vectors)
        selected = exact.timing_rows(dataset, names)
        selection = {"query_ids": names, "manifest_sha256": exact.digest(query_path),
                     "timing_rows": selected, "seed": 20261118}
        (base / "selection.json").write_text(json.dumps(selection))
        generation = {"status": "passed", "array": array_path.name, "rows": count,
                      "dimension": 2304, "dtype": "float32", "array_bytes": array_path.stat().st_size,
                      "array_sha256": exact.digest(array_path),
                      "selection_sha256": exact.digest(base / "selection.json")}
        (base / "generation.json").write_text(json.dumps(generation))
        generations[dataset] = generation
        scores_path, rows_path = folder / "scores.npy", folder / "rows.npy"
        np.save(scores_path, np.tile(np.linspace(2.9, 2.8, 20, dtype=np.float32), (count, 1)))
        np.save(rows_path, np.tile(np.arange(20, dtype=np.int64), (count, 1)))
        binding = {"index_id": "fixture-original-index", "query_ids": names, "input_filter": "photographer",
                   "sha256": {"metadata": metadata_hash, "queries": exact.digest(query_path),
                              "scores": exact.digest(scores_path), "rows": exact.digest(rows_path)}}
        binding_path = folder / "binding.json"
        binding_path.write_text(json.dumps(binding))
        resource_id = fingerprint({"declared_index": binding["index_id"], "metadata": metadata_hash,
                                   "index": None, "checkpoint": None})
        spec = RetrievalSpec(resource_id)
        feature = {"dataset": dataset, "spec": asdict(spec), "records": [],
                   "source": {"binding": str(binding_path.relative_to(root)),
                              "metadata": str(metadata.relative_to(root)),
                              "scores": str(scores_path.relative_to(root)),
                              "rows": str(rows_path.relative_to(root)),
                              "query_csv": str(query_path.relative_to(root)), "author_column": author_column}}
        artifact_id = fingerprint(feature)
        feature["artifact_id"] = artifact_id
        artifacts[dataset] = artifact_id
        feature_path = folder / "features.json"
        feature_path.write_text(json.dumps(feature))
        model = ScoreModel.agreement(spec)
        def cutoff(value):
            return {"threshold": value, "spec_id": spec.identity, "model_id": model.identity}
        if dataset == "im2gps3k":
            assignments = photographer_folds(queries, "im2gps3k-split-2026-11-13")
            policy = {"mode": "crossfit", "seed": "im2gps3k-split-2026-11-13",
                      "assignments": assignments, "policies": {"0": cutoff(7.0), "1": cutoff(8.0)}}
            cutoffs = [policy["policies"][str(assignments[query.query_id])] for query in queries]
        else:
            policy = {"mode": "single", "policy": cutoff(7.0)}
            cutoffs = [policy["policy"]] * count
        policy.update({"spec": asdict(spec), "model": model.payload,
                       "source_artifact": artifacts["im2gps3k"]})
        policy_path = folder / "policy.json"
        policy_path.write_text(json.dumps(policy))
        frozen = [{"query_id": query.query_id, "photographer": query.photographer, "dataset": dataset,
                   "policy_id": fingerprint(item), "spec_id": spec.identity, "model_id": model.identity,
                   "threshold": item["threshold"], "route": "retrieval"}
                  for query, item in zip(queries, cutoffs)]
        records_path = folder / "records.jsonl"
        records_path.write_text("".join(json.dumps(row) + "\n" for row in frozen))
        config[dataset] = {"count": count, "depth": 20 if dataset == "im2gps3k" else 220,
                           "author_column": author_column, "retrieval_count": count,
                           "query_sha256": exact.digest(query_path),
                           "array_sha256": exact.digest(array_path),
                           "selection_sha256": exact.digest(base / "selection.json"),
                           "features": str(feature_path.relative_to(root)), "features_sha256": exact.digest(feature_path),
                           "policy": str(policy_path.relative_to(root)), "policy_sha256": exact.digest(policy_path),
                           "records": str(records_path.relative_to(root)), "records_sha256": exact.digest(records_path),
                           "binding_sha256": exact.digest(binding_path)}
    (embed / "summary.json").write_text(json.dumps({"status": "passed", "generation": generations}))
    return config, metadata_hash, artifacts


class ExactWrapperTests(unittest.TestCase):
    def test_helper_import_does_not_load_gpu_model_runtime(self):
        code = ("import importlib.util,sys; "
                "s=importlib.util.spec_from_file_location('exact',sys.argv[1]); "
                "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                "assert 'torch' not in sys.modules; "
                "assert 'transformers' not in sys.modules")
        subprocess.run([sys.executable, "-c", code, str(HELPER)], cwd=ROOT, check=True,
                       capture_output=True, text=True)

    def test_standalone_embeds_tested_helper_and_python39_syntax(self):
        text = WRAPPER.read_text()
        blocks = python_blocks(text)
        self.assertIn(HELPER.read_text(), [source + "\n" for source in blocks.values()])
        for name, source in blocks.items():
            with self.subTest(name=name):
                ast.parse(source, feature_version=(3, 9))
        ast.parse(HELPER.read_text(), feature_version=(3, 9))
        subprocess.run(["bash", "-n", str(WRAPPER)], check=True)

    def test_cpu_only_allocation_private_submission_and_no_install(self):
        text = WRAPPER.read_text()
        directives = "\n".join(line for line in text.splitlines() if line.startswith("#SBATCH"))
        for setting in ("--partition=coc-cpu", "--cpus-per-task=16", "--mem=64G",
                        "--time=08:00:00", "--mail-type=BEGIN,END,FAIL"):
            self.assertIn(setting, directives)
        self.assertNotIn("--gres", directives)
        self.assertNotIn("--gpus", directives)
        self.assertNotRegex(directives, r"--(?:account|mail-user)=")
        self.assertNotRegex(text, r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
        self.assertNotIn("pip install", text)
        self.assertNotIn("git pull", text)
        self.assertNotIn("git fetch", text)
        self.assertNotIn("git checkout", text)
        self.assertIn("e491aaf5a466e613f0843c33d5b276bd1029dbb8", text)

    def test_submission_guards_leave_results_untouched(self):
        self.assertTrue(WRAPPER.is_file())
        with tempfile.TemporaryDirectory() as directory:
            env = {key: value for key, value in os.environ.items() if key != "SLURM_JOB_ID"}
            env["GEO_TASK5_ROOT"] = directory
            direct = subprocess.run(["bash", str(WRAPPER)], env=env, capture_output=True, text=True)
            self.assertEqual(direct.returncode, 1)
            self.assertIn("Submit with sbatch", direct.stdout + direct.stderr)
            sourced = subprocess.run(["bash", "-c", 'source "$1"; printf "source-status=%s\\n" "$?"',
                                      "test", str(WRAPPER)], env=env, capture_output=True, text=True)
            self.assertIn("source-status=1", sourced.stdout)
            self.assertEqual(list(Path(directory).iterdir()), [])


class ExactPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config, self.metadata_hash, self.artifacts = preflight_fixture(self.root)
        self.out = self.root / "output"
        self.out.mkdir()

    def prepare(self):
        with patch.object(exact, "METADATA_SHA", self.metadata_hash):
            return exact.prepare_inputs(self.root, self.out, config=self.config)

    def test_valid_preflight_preserves_im2_calibration_source_for_yfcc_transfer(self):
        datasets = self.prepare()
        self.assertEqual(set(datasets), {"im2gps3k", "yfcc4k"})
        self.assertEqual(datasets["yfcc4k"]["vectors"].shape, (512, 2304))
        self.assertEqual(set(datasets["im2gps3k"]["thresholds"]), {7.0, 8.0})
        self.assertEqual(set(datasets["yfcc4k"]["thresholds"]), {7.0})
        public_receipt = (self.out / "inputs.json").read_text()
        self.assertNotIn(str(self.root), public_receipt)

    def test_yfcc_evaluation_artifact_cannot_replace_calibration_source(self):
        path = self.root / self.config["yfcc4k"]["policy"]
        policy = json.loads(path.read_text())
        policy["source_artifact"] = self.artifacts["yfcc4k"]
        path.write_text(json.dumps(policy))
        self.config["yfcc4k"]["policy_sha256"] = exact.digest(path)
        with self.assertRaisesRegex(ValueError, "policy|artifact|calibration"):
            self.prepare()
        self.assertFalse((self.out / "inputs.json").exists())

    def test_array_corruption_fails_before_any_receipt(self):
        path = self.root / exact.EMBED_REL / "im2gps3k/E_g3_im2gps3k.npy"
        with path.open("r+b") as stream:
            stream.seek(-1, 2)
            stream.write(b"x")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.prepare()
        self.assertFalse((self.out / "inputs.json").exists())

    def test_generation_receipt_cannot_redirect_verified_array(self):
        base = self.root / exact.EMBED_REL
        generation = json.loads((base / "im2gps3k/generation.json").read_text())
        generation["array"] = "redirected.npy"
        (base / "im2gps3k/generation.json").write_text(json.dumps(generation))
        summary = json.loads((base / "summary.json").read_text())
        summary["generation"]["im2gps3k"] = generation
        (base / "summary.json").write_text(json.dumps(summary))
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse((self.out / "inputs.json").exists())

    def test_rehashed_selection_cannot_reorder_original_query_rows(self):
        base = self.root / exact.EMBED_REL
        path = base / "im2gps3k/selection.json"
        selection = json.loads(path.read_text())
        selection["query_ids"][:2] = selection["query_ids"][:2][::-1]
        path.write_text(json.dumps(selection))
        self.config["im2gps3k"]["selection_sha256"] = exact.digest(path)
        generation = json.loads((base / "im2gps3k/generation.json").read_text())
        generation["selection_sha256"] = exact.digest(path)
        (base / "im2gps3k/generation.json").write_text(json.dumps(generation))
        summary = json.loads((base / "summary.json").read_text())
        summary["generation"]["im2gps3k"] = generation
        (base / "summary.json").write_text(json.dumps(summary))
        with self.assertRaisesRegex(ValueError, "order"):
            self.prepare()
        self.assertFalse((self.out / "inputs.json").exists())


class ExactNumericalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faiss.omp_set_num_threads(1)

    def setUp(self):
        self.index, self.metadata, self.data = tiny_workload()
        self.historical = exact.load_historical(ROOT / "geocache/index/g3_search.py")

    def test_historical_depth_counts_both_own_and_photographer_exclusions(self):
        depth = self.historical["exclusion_depth"](
            np.array(["target", "second"], dtype=object),
            np.array(["query-author", "unseen-author"], dtype=object),
            self.metadata.photo_ids, self.metadata.photographers)
        self.assertEqual(depth, 23)

    def test_real_search_uses_deeper_results_and_frozen_router_stages(self):
        timing, outputs = exact.measure_batch(self.index, self.metadata, self.data, [0, 1], self.historical)
        self.assertEqual(outputs["deep_rows"].shape, (2, 23))
        self.assertEqual(outputs["rows"].shape, (2, 20))
        np.testing.assert_array_equal(outputs["deep_rows"][0], np.arange(23))
        np.testing.assert_array_equal(outputs["rows"][0], np.arange(3, 23))
        np.testing.assert_array_equal(outputs["rows"][1], np.arange(20))
        self.assertEqual(timing["count"], 2)
        for phase in ("search_s", "exclusion_s", "metadata_s", "signals_s", "score_s", "route_s",
                      "batch_wall_s", "process_cpu_s"):
            self.assertGreaterEqual(timing[phase], 0.0, phase)
        phase_sum = sum(timing[phase] for phase in
                        ("search_s", "exclusion_s", "metadata_s", "signals_s", "score_s", "route_s"))
        self.assertGreaterEqual(timing["batch_wall_s"] + 1e-8, phase_sum)
        self.assertEqual([record["route"] for record in outputs["records"]], ["retrieval", "vlm"])
        self.assertEqual([record["score"] for record in outputs["records"]], [9.0, 9.0])
        np.testing.assert_array_equal(outputs["variants"]["as returned"][1][0], np.arange(20))
        np.testing.assert_array_equal(outputs["variants"]["own photo removed"][1][0], np.arange(1, 21))

    def test_batched_and_serial_exact_ids_agree_on_unambiguous_fixture(self):
        _, grouped = exact.measure_batch(self.index, self.metadata, self.data, [0, 1], self.historical)
        for row in (0, 1):
            _, single = exact.measure_batch(self.index, self.metadata, self.data, [row], self.historical)
            np.testing.assert_array_equal(single["deep_rows"][0], grouped["deep_rows"][row])
            np.testing.assert_array_equal(single["rows"][0], grouped["rows"][row])
            np.testing.assert_allclose(single["scores"][0], grouped["scores"][row], atol=1e-5)

    def test_insufficient_deep_results_are_not_silently_padded(self):
        self.data["depth"] = 20
        with self.assertRaises(ValueError):
            exact.measure_batch(self.index, self.metadata, self.data, [0], self.historical)

    def test_complete_production_condition_plan_and_fixed_selection(self):
        plan = exact.condition_plan()
        self.assertEqual(len(plan), 54)
        self.assertEqual(sum(512 // row["batch_size"] for row in plan), 6208)
        self.assertEqual(sum(512 for row in plan), 27648)
        self.assertEqual([row["condition_id"] for row in plan], list(range(54)))
        names = ["image%d.jpg" % i for i in range(600)]
        expected = sorted(range(len(names)), key=lambda i:
                          (hashlib.sha256(("20261118\nyfcc4k\n" + names[i]).encode()).hexdigest(), names[i]))[:512]
        self.assertEqual(exact.timing_rows("yfcc4k", names), expected)

    def test_vector_validation_rejects_corruption_dtype_and_shape(self):
        vectors = self.data["vectors"]
        self.assertLessEqual(exact.validate_vectors(vectors, 2), exact.ATOL)
        bad_nan = vectors.copy()
        bad_nan[0, 0] = np.nan
        bad_norm = vectors.copy()
        bad_norm[0, :768] = 0
        for invalid in (vectors[:, :-1], vectors.astype(np.float64), bad_nan, bad_norm):
            with self.subTest(shape=invalid.shape, dtype=str(invalid.dtype)), self.assertRaises(ValueError):
                exact.validate_vectors(invalid, 2)

    def test_frozen_reconciliation_distinguishes_tolerance_order_and_route(self):
        _, output = exact.measure_batch(self.index, self.metadata, self.data, [0, 1], self.historical)
        freeze(self.data, output)
        self.assertEqual(exact.compare_frozen(self.data, output)["status"], "matched")
        self.data["frozen_scores"][0, 0] += 1e-5
        self.assertEqual(exact.compare_frozen(self.data, output)["status"], "matched")
        self.data["frozen_rows"][0, :2] = self.data["frozen_rows"][0, :2][::-1]
        self.data["frozen_records"][1]["route"] = "retrieval"
        report = exact.compare_frozen(self.data, output)
        self.assertEqual(report["status"], "mismatch")
        self.assertEqual(report["mismatch_queries"], 2)
        self.assertIn("ordered_neighbor_ids", report["mismatches"][0]["reasons"])
        self.assertIn("route", report["mismatches"][1]["reasons"])

    def test_sentinel_neighbors_rejected_before_metadata_lookup(self):
        class InvalidIndex:
            def search(self, queries, depth):
                return np.zeros((len(queries), depth), dtype=np.float32), np.full((len(queries), depth), -1)
        with patch.object(self.metadata, "candidates", side_effect=AssertionError("must not reach lookup")):
            with self.assertRaisesRegex(ValueError, "Invalid exact neighbors"):
                exact.measure_batch(InvalidIndex(), self.metadata, self.data, [0], self.historical)

    def test_reference_and_repeated_sweep_save_shapes_and_preserve_frozen_evidence(self):
        _, output = exact.measure_batch(self.index, self.metadata, self.data, [0, 1], self.historical)
        freeze(self.data, output)
        datasets = {name: {**copy.deepcopy(self.data), "dataset": name} for name in ("im2gps3k", "yfcc4k")}
        original = {name: data["frozen_rows"].copy() for name, data in datasets.items()}
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            with patch.multiple(exact, CONFIG={name: {} for name in datasets}, BATCH_SIZES=(1, 2, 4),
                                REPEATS={1: 2, 2: 2, 4: 2}, WARMUPS=1, REFERENCE_BATCH=1):
                summary = exact.run_measurements(self.index, self.metadata, datasets, self.historical, out)
                self.assertTrue(summary["measurement_complete"])
                self.assertTrue(summary["frozen_coverage_applicable"])
                self.assertTrue(summary["repeated_shape_consistent"])
                self.assertEqual(len(summary["conditions"]), 12)
                self.assertEqual(sum(row["queries"] for row in summary["conditions"]), 24)
                for name, data in datasets.items():
                    np.testing.assert_array_equal(data["frozen_rows"], original[name])
                    with np.load(out / name / "full-reference.npz") as reference:
                        np.testing.assert_array_equal(reference["rows"], output["rows"])
                        self.assertEqual(reference["deep_rows"].shape, (2, 23))
                    for size in (1, 2, 4):
                        with np.load(out / name / ("sample-reference-b%d.npz" % size)) as sample:
                            np.testing.assert_array_equal(sample["manifest_rows"], [1, 0])
                            np.testing.assert_array_equal(sample["rows"], output["rows"][[1, 0]])
                    batches = [json.loads(line) for line in (out / name / "batches.jsonl").read_text().splitlines()]
                    self.assertTrue(all(not row["full_batch"] for row in batches if row["batch_size"] == 4))
                before = file_hashes(out)
                with self.assertRaises(FileExistsError):
                    exact.run_measurements(self.index, self.metadata, datasets, self.historical, out)
                self.assertEqual(file_hashes(out), before)

    def test_reconciliation_failure_does_not_erase_useful_measurements(self):
        _, output = exact.measure_batch(self.index, self.metadata, self.data, [0, 1], self.historical)
        freeze(self.data, output)
        self.data["frozen_records"][0]["route"] = "vlm"
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            with patch.multiple(exact, CONFIG={"yfcc4k": {}}, BATCH_SIZES=(2,), REPEATS={2: 1}, WARMUPS=1):
                summary = exact.run_measurements(self.index, self.metadata, {"yfcc4k": self.data}, self.historical, out)
            self.assertTrue(summary["measurement_complete"])
            self.assertFalse(summary["frozen_coverage_applicable"])
            self.assertEqual(summary["reconciliation"]["yfcc4k"]["mismatch_queries"], 1)
            self.assertTrue((out / "yfcc4k/full-reference.npz").is_file())

    def test_interrupted_reference_generation_keeps_completed_dataset(self):
        _, output = exact.measure_batch(self.index, self.metadata, self.data, [0, 1], self.historical)
        freeze(self.data, output)
        datasets = {name: {**copy.deepcopy(self.data), "dataset": name} for name in ("im2gps3k", "yfcc4k")}
        original_measure = exact.measure_batch
        calls = 0
        def fail_on_second_dataset(*args):
            nonlocal calls
            calls += 1
            if calls == 3:
                raise RuntimeError("fixture interruption")
            return original_measure(*args)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            with patch.object(exact, "REFERENCE_BATCH", 1), patch.object(exact, "measure_batch", fail_on_second_dataset):
                with self.assertRaisesRegex(RuntimeError, "fixture interruption"):
                    exact.run_measurements(self.index, self.metadata, datasets, self.historical, out)
            self.assertTrue((out / "im2gps3k/full-reference.npz").is_file())
            self.assertTrue((out / "im2gps3k/reconciliation.json").is_file())
            self.assertFalse((out / "summary.json").exists())


if __name__ == "__main__":
    unittest.main()
