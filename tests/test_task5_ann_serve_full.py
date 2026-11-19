"""Small real-FAISS serving checks; no full corpus, GPU, or PACE timing claims."""
import ast
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

try:
    import faiss
    import numpy as np
except ImportError as error:
    raise unittest.SkipTest("ANN serving tests require real FAISS and NumPy") from error

from geocache.contracts import Query, RetrievalSpec
from geocache.index.results import Metadata
from geocache.router.scoring import ScoreModel

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts/pace/task5"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


ann = module("task5_ann_serve_under_test", SCRIPTS / "task5_ann_serve_full.py")
exact = module("task5_exact_reused_test", SCRIPTS / "task5_exact_full.py")


class ANNServingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.saved.cleanup)
        cls.base = Path(cls.saved.name)
        faiss.omp_set_num_threads(1)
        cls.vectors = np.random.default_rng(55).normal(size=(768, 24)).astype(np.float32)
        cls.vectors /= np.linalg.norm(cls.vectors, axis=1, keepdims=True)
        cls.exact_index = faiss.IndexFlatIP(24)
        cls.exact_index.add(cls.vectors)
        cls.indexes = {}
        hnsw = faiss.IndexHNSWFlat(24, 8, faiss.METRIC_INNER_PRODUCT)
        hnsw.hnsw.efConstruction = 40
        hnsw.add(cls.vectors)
        ivf = faiss.IndexIVFPQ(faiss.IndexFlatIP(24), 24, 4, 6, 4, faiss.METRIC_INNER_PRODUCT)
        ivf.cp.seed = ivf.pq.cp.seed = 55
        ivf.train(cls.vectors)
        ivf.add(cls.vectors)
        for kind, index in (("hnsw", hnsw), ("ivfpq", ivf)):
            cls.indexes[kind] = index
            faiss.write_index(index, str(cls.base / (kind + ".faiss")))
        cls.config = {"rows": 768, "dimension": 24, "hnsw_m": 8,
                      "ef_construction": 40, "nlist": 4, "pq_m": 6, "nbits": 4}
        cls.historical = exact.load_historical(ROOT / "geocache/index/g3_search.py")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)
        ids = ["target"] + ["photo-%d" % i for i in range(1, len(self.vectors))]
        authors = ["other"] * len(ids)
        authors[1] = authors[2] = "query-author"
        self.metadata = Metadata(ids, authors, np.zeros((len(ids), 2)))
        spec = RetrievalSpec("small-test-index", filter_policy="photographer")
        self.data = {"dataset": "yfcc4k", "queries": [Query("target.jpg", "query-author"),
                     Query("second.jpg", "unseen-author")], "vectors": self.vectors[[0, 1]].copy(),
                     "depth": 23, "spec": spec, "model": ScoreModel.agreement(spec),
                     "thresholds": [7.0, 10.0], "timing_rows": [1, 0]}

    def receipt(self, kind):
        path = self.base / (kind + ".faiss")
        return {"sha256": ann.digest(path), "serialized_bytes": path.stat().st_size}

    def refs(self):
        references = {}
        for size in ("full", 1, 2):
            positions = [0, 1] if size == "full" else self.data["timing_rows"]
            batch = 2 if size == "full" else size
            arrays = {key: [] for key in ("deep_rows", "deep_scores", "rows", "scores")}
            for first in range(0, len(positions), batch):
                _, result = exact.measure_batch(self.exact_index, self.metadata, self.data,
                                               positions[first:first + batch], self.historical)
                for key in arrays:
                    arrays[key].extend(result[key])
            references[size] = {key: np.asarray(value) for key, value in arrays.items()}
            if size != "full":
                references[size]["manifest_rows"] = np.asarray(positions)
        return references

    def test_load_both_saved_kinds_once_without_source_or_build(self):
        original_read = faiss.read_index
        for kind in ("hnsw", "ivfpq"):
            with self.subTest(kind=kind):
                folder = self.out / kind
                folder.mkdir()
                path = self.base / (kind + ".faiss")
                calls = []
                def guarded(name):
                    self.assertEqual(Path(name), path)
                    calls.append(name)
                    return original_read(name)
                with patch.object(faiss, "read_index", guarded), \
                     patch.object(faiss.IndexFlatIP, "reconstruct_n", side_effect=AssertionError("source reconstruction")):
                    index = ann.load_saved_index(path, self.receipt(kind), folder, kind, self.config)
                self.assertEqual(len(calls), 1)
                value = 128 if kind == "hnsw" else 4
                ann.set_search(index, kind, value)
                ann.set_search(self.indexes[kind], kind, value)
                actual = index.search(self.data["vectors"], 23)
                before_save = self.indexes[kind].search(self.data["vectors"], 23)
                np.testing.assert_array_equal(actual[1], before_save[1])
                np.testing.assert_allclose(actual[0], before_save[0])
                report = ann.read_json(folder / "index-load.json")
                self.assertFalse(report["exact_source_loaded"])
                self.assertGreater(report["memory_after_load_before_inputs"]["rss_bytes"], 0)
                self.assertIn("before query arrays", report["memory_scope"])
                self.assertIn("not a cold", report["cache_state"])
                self.assertGreaterEqual(report["hash"]["wall_s"], 0)
                self.assertGreaterEqual(report["load"]["wall_s"], 0)

    def test_corrupt_and_wrong_sized_indexes_fail_before_read(self):
        path = self.out / "bad.faiss"
        path.write_bytes((self.base / "hnsw.faiss").read_bytes())
        receipt = self.receipt("hnsw")
        original = path.read_bytes()
        for changed in (original[:-1], bytes([original[0] ^ 1]) + original[1:]):
            path.write_bytes(changed)
            with patch.object(faiss, "read_index") as read, self.assertRaises(ValueError):
                ann.load_saved_index(path, receipt, self.out, "hnsw", self.config)
            read.assert_not_called()
        self.assertFalse((self.out / "index-load.json").exists())

    def test_fresh_process_only_loads_one_saved_ann_before_any_inputs(self):
        code = """
import importlib.util,json,sys
from pathlib import Path
s=importlib.util.spec_from_file_location('ann',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
m.faiss.omp_set_num_threads(1)
path,out=Path(sys.argv[2]),Path(sys.argv[3]);original=m.faiss.read_index;calls=[]
def guarded(name):
    assert Path(name)==path
    calls.append(name)
    return original(name)
m.faiss.read_index=guarded
receipt={'sha256':m.digest(path),'serialized_bytes':path.stat().st_size}
m.load_saved_index(path,receipt,out,'hnsw',json.loads(sys.argv[4]))
assert len(calls)==1
assert 'torch' not in sys.modules
assert 'geocache' not in sys.modules
"""
        subprocess.run([sys.executable, "-c", code, str(SCRIPTS / "task5_ann_serve_full.py"),
                        str(self.base / "hnsw.faiss"), str(self.out), json.dumps(self.config)],
                       check=True, capture_output=True, text=True)
        saved = (self.out / "index-load.json").read_bytes()
        with patch.object(faiss, "read_index") as read, self.assertRaises(FileExistsError):
            ann.load_saved_index(self.base / "hnsw.faiss", self.receipt("hnsw"), self.out, "hnsw", self.config)
        read.assert_not_called()
        self.assertEqual((self.out / "index-load.json").read_bytes(), saved)

    def test_index_settings_and_metric_are_checked(self):
        ann.check_index(self.indexes["hnsw"], "hnsw", **self.config)
        ann.check_index(self.indexes["ivfpq"], "ivfpq", **self.config)
        for changed in ({"rows": 767}, {"dimension": 12}, {"hnsw_m": 16}, {"ef_construction": 99}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                ann.check_index(self.indexes["hnsw"], "hnsw", **{**self.config, **changed})
        with self.assertRaises(ValueError):
            ann.check_index(self.exact_index, "hnsw", **self.config)
        with self.assertRaises(ValueError):
            ann.check_index(self.indexes["ivfpq"], "ivfpq", **{**self.config, "nlist": 5})

    def test_requested_search_settings_are_applied_exactly(self):
        for kind, values in (("hnsw", (32, 64, 128, 256, 512)), ("ivfpq", (1, 2, 4))):
            for value in values:
                ann.set_search(self.indexes[kind], kind, value)
                observed = self.indexes[kind].hnsw.efSearch if kind == "hnsw" else self.indexes[kind].nprobe
                self.assertEqual(observed, value)
        for value in (0, -1, 1.5, True):
            with self.assertRaises(ValueError):
                ann.set_search(self.indexes["hnsw"], "hnsw", value)
        with self.assertRaises(ValueError):
            ann.set_search(self.indexes["ivfpq"], "ivfpq", 5)

    def test_real_ann_deeper_search_exclusion_and_exact_recall(self):
        reference = self.refs()["full"]
        for kind, value in (("hnsw", 256), ("ivfpq", 4)):
            with self.subTest(kind=kind):
                ann.set_search(self.indexes[kind], kind, value)
                row, output = ann.measure_batch(self.indexes[kind], self.metadata, self.data,
                                                [0, 1], self.historical, exact)
                self.assertEqual(output["deep_rows"].shape, (2, 23))
                self.assertEqual(output["rows"].shape, (2, 20))
                self.assertFalse(set(output["rows"][0]) & {0, 1, 2})
                self.assertEqual(row["incomplete_filtered_queries"], 0)
                comparison = ann.compare_reference(output, reference)
                for result_key, array_key in (("raw_deep", "deep_rows"), ("filtered_top20", "rows")):
                    hits = sum(len(set(a) & set(b)) for a, b in zip(output[array_key], reference[array_key]))
                    self.assertEqual(comparison[result_key]["hits"], hits)
                    self.assertEqual(comparison[result_key]["denominator"], reference[array_key].size)
                self.assertGreater(row["search_s"], 0)
                self.assertGreaterEqual(row["batch_wall_s"], sum(row[key] for key in exact.PHASES))

    def test_complete_exact_path_matches_pinned_exclusion_and_scoring(self):
        _, expected = exact.measure_batch(self.exact_index, self.metadata, self.data, [0, 1], self.historical)
        row, output = ann.measure_batch(self.exact_index, self.metadata, self.data, [0, 1], self.historical, exact)
        for key in ("deep_rows", "deep_scores", "rows", "scores"):
            np.testing.assert_array_equal(output[key], expected[key])
        for got, wanted in zip(output["records"], expected["records"]):
            for key in ("score", "threshold", "route", "signals", "retrieval", "filtering"):
                self.assertEqual(got[key], wanted[key])
        self.assertFalse(row["sentinel_safe_exclusion_fallback"])

    def test_missing_neighbors_never_enter_historical_lookup_or_gain_recall(self):
        scores = np.full((2, 23), -np.inf, dtype=np.float32)
        rows = np.full((2, 23), -1, dtype=np.int64)
        scores[:, :9] = np.linspace(.9, .1, 9)
        rows[:, :9] = np.arange(9)
        class MissingIndex:
            def search(self, vectors, depth):
                return scores, rows
        historical = {**self.historical, "exclude": lambda *a: self.fail("Unsafe historical sentinel lookup")}
        record, output = ann.measure_batch(MissingIndex(), self.metadata, self.data, [0, 1], historical, exact)
        self.assertEqual(record["missing_deep_slots"], 28)
        self.assertEqual(record["incomplete_filtered_queries"], 2)
        self.assertTrue(record["sentinel_safe_exclusion_fallback"])
        self.assertEqual(output["rows"][0, :6].tolist(), list(range(3, 9)))
        self.assertTrue(np.all(output["rows"][0, 6:] == -1))
        self.assertTrue(all(item["route"] == "vlm" and item["signals"] is None for item in output["records"]))
        recall = ann.recall_counts(output["rows"], np.tile(np.arange(20), (2, 1)))
        self.assertEqual(recall["hits"], 15)
        self.assertEqual(recall["denominator"], 40)

    def test_out_of_norm_pq_scores_remain_raw_and_skip_incompatible_router(self):
        scores, rows = self.exact_index.search(self.data["vectors"], 23)
        scores[:] = 3.5
        class OverscoreIndex:
            def search(self, vectors, depth):
                return scores, rows
        record, output = ann.measure_batch(OverscoreIndex(), self.metadata, self.data, [0, 1], self.historical, exact)
        self.assertEqual(record["norm_incompatible_queries"], 2)
        self.assertEqual(record["incomplete_filtered_queries"], 0)
        self.assertTrue(np.all(output["deep_scores"] == 3.5))
        for item in output["records"]:
            self.assertEqual(item["diagnostic_signal_invalid_reason"], "ann_score_outside_g3_norm")
            self.assertIsNone(item["score"])
            self.assertEqual(item["route"], "vlm")

    def test_invalid_or_duplicate_rows_are_rejected(self):
        valid_scores, valid_rows = self.exact_index.search(self.data["vectors"], 23)
        for bad in (-2, len(self.metadata), int(valid_rows[0, 1])):
            scores, rows = valid_scores.copy(), valid_rows.copy()
            rows[0, 0] = bad
            class BadIndex:
                def search(self, vectors, depth):
                    return scores, rows
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ann.measure_batch(BadIndex(), self.metadata, self.data, [0, 1], self.historical, exact)

    def test_reference_shapes_and_order_are_mandatory(self):
        path = self.out / "reference.npz"
        sample = self.refs()[1]
        ann.save_npz(path, **sample)
        result = ann.read_reference(path, 2, 23, [1, 0], 768)
        np.testing.assert_array_equal(result["manifest_rows"], [1, 0])
        for selected in ([0, 1], [1, 1]):
            with self.assertRaises(ValueError):
                ann.read_reference(path, 2, 23, selected, 768)
        with self.assertRaises(ValueError):
            ann.read_reference(path, 2, 24, [1, 0], 768)
        with self.assertRaises(ValueError):
            ann.read_reference(path, 2, 23, [1, 0], 1)
        with self.assertRaises(FileExistsError):
            ann.save_npz(path, **sample)

    def test_reference_hash_and_identity_alignment_are_checked(self):
        exact_dir = self.out / "exact"
        (exact_dir / "yfcc4k").mkdir(parents=True)
        inputs = {"datasets": {"yfcc4k": {"query_ids": ["target.jpg", "second.jpg"]}}}
        ann.write_json(exact_dir / "inputs.json", inputs)
        ann.write_json(self.out / "inputs.json", inputs)
        refs, hashes = self.refs(), {}
        for size in ("full", 1, 2):
            path = exact_dir / "yfcc4k" / ("full-reference.npz" if size == "full" else "sample-reference-b%d.npz" % size)
            ann.save_npz(path, **refs[size])
            hashes["full" if size == "full" else "small"] = ann.digest(path)
        # At this small shape the exact BLAS path is identical for B1 and B2.
        with patch.object(ann, "SIZES", (1, 2)):
            loaded = ann.load_references(exact_dir, {"yfcc4k": self.data}, self.out, {"yfcc4k": hashes})
        np.testing.assert_array_equal(loaded["yfcc4k"][2]["manifest_rows"], [1, 0])
        (exact_dir / "inputs.json").write_text(json.dumps({"datasets": {"yfcc4k": {"query_ids": ["second.jpg", "target.jpg"]}}}))
        with self.assertRaisesRegex(ValueError, "identities"):
            ann.load_references(exact_dir, {"yfcc4k": self.data}, self.out, {"yfcc4k": hashes})

    def test_repeated_study_uses_each_batch_reference_and_preserves_arrays(self):
        plan = [{"condition_id": 0, "dataset": "yfcc4k", "batch_size": 1, "repeat": 0},
                {"condition_id": 1, "dataset": "yfcc4k", "batch_size": 2, "repeat": 0},
                {"condition_id": 2, "dataset": "yfcc4k", "batch_size": 1, "repeat": 1}]
        refs = self.refs()
        # Change a B1 denominator neighbor to detect accidental reuse of B2/full.
        refs[1]["rows"][:, -1] = 767
        summary = ann.run_study(self.indexes["hnsw"], self.metadata, {"yfcc4k": self.data},
                {"yfcc4k": refs}, self.historical, exact, self.out, "hnsw",
                values=(64, 128), plan=plan, reference_batch=1)
        self.assertEqual(summary["conditions_completed"], 6)
        self.assertTrue(summary["same_shape_repeats_consistent"])
        self.assertEqual(len(summary["full_population"]), 2)
        for value in (64, 128):
            folder = self.out / ("search-%d/yfcc4k" % value)
            with np.load(folder / "sample-results-b1.npz") as saved:
                np.testing.assert_array_equal(saved["manifest_rows"], [1, 0])
                expected = ann.recall_counts(saved["rows"], refs[1]["rows"])
            for report in summary["conditions"]:
                if report["search_value"] == value and report["batch_size"] == 1:
                    self.assertEqual(report["recall"]["filtered_top20"], expected)
                    self.assertGreater(report["memory"]["rss_bytes"], 0)
            self.assertEqual(len((folder / "warmups.jsonl").read_text().splitlines()), 6)
            self.assertEqual(len((folder / "batches.jsonl").read_text().splitlines()), 5)
        self.assertTrue((self.out / "summary.json").is_file())
        before = (self.out / "summary.json").read_bytes()
        with self.assertRaises(FileExistsError):
            ann.run_study(self.indexes["hnsw"], self.metadata, {"yfcc4k": self.data},
                {"yfcc4k": refs}, self.historical, exact, self.out, "hnsw", values=(64,), plan=plan)
        self.assertEqual((self.out / "summary.json").read_bytes(), before)

    def test_main_refuses_existing_output_before_environment_or_index_access(self):
        ann.write_json(self.out / "run-start.json", {"existing": True})
        with patch.object(faiss, "read_index") as read, self.assertRaises(FileExistsError):
            ann.main(self.out / "root", self.out, "hnsw")
        read.assert_not_called()
        self.assertEqual(ann.read_json(self.out / "run-start.json"), {"existing": True})

    def test_pinned_helper_python39_and_import_without_gpu_runtime(self):
        self.assertEqual(ann.digest(SCRIPTS / "task5_exact_full.py"), ann.EXACT_HELPER_SHA)
        ast.parse((SCRIPTS / "task5_ann_serve_full.py").read_text(), feature_version=(3, 9))
        code = """
import importlib.util,sys
s=importlib.util.spec_from_file_location('ann',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
assert 'torch' not in sys.modules
assert 'transformers' not in sys.modules
"""
        subprocess.run([sys.executable, "-c", code, str(SCRIPTS / "task5_ann_serve_full.py")],
                       check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
