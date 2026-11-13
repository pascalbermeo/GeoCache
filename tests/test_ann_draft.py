"""Small exact-oracle ANN checks; these are not MP16-Pro performance results."""
import tempfile
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import patch
try:
    import faiss
    import numpy as np
except ImportError:
    raise unittest.SkipTest("ANN draft tests need faiss-cpu and numpy")
from geocache.index.ann import build, measure, recall_at_k


class ANNTests(unittest.TestCase):
    def setUp(self):
        faiss.omp_set_num_threads(1)
        self.vectors = np.random.default_rng(9).normal(size=(512, 16)).astype("float32")
        self.source = faiss.IndexFlatIP(16)
        self.source.add(self.vectors)
        self.queries = np.random.default_rng(10).normal(size=(10, 16)).astype("float32")

    def test_chunk_build_preserves_source_row_ids(self):
        exact, info = build(self.source, "exact", limit=200, chunk_size=37)
        np.testing.assert_array_equal(exact.reconstruct_n(0, 200), self.vectors[:200])
        self.assertEqual(info["selection"], "prefix")

    def test_hnsw_matches_exact_with_large_search_budget(self):
        ann, _ = build(self.source, "hnsw", hnsw_m=16, chunk_size=80)
        ann.hnsw.efSearch = 512
        expected, _ = measure(self.source, self.queries, 5, repeats=1)
        actual, timing = measure(ann, self.queries, 5, repeats=1)
        self.assertEqual(recall_at_k(actual, expected), 1)
        self.assertGreaterEqual(timing["single_p50_s"], 0)
        np.testing.assert_array_equal(ann.reconstruct(18), self.vectors[18])

    def test_ivfpq_build_search_and_roundtrip(self):
        ann, info = build(self.source, "ivfpq", nlist=4, pq_m=4, nbits=2, train_size=512)
        ann.nprobe = 4
        expected, _ = measure(self.source, self.queries, 5, repeats=1)
        actual, _ = measure(ann, self.queries, 5, repeats=1)
        self.assertTrue(0 <= recall_at_k(actual, expected) <= 1)
        self.assertEqual(info["vectors"], 512)
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "ann.index")
            faiss.write_index(ann, path)
            loaded = faiss.read_index(path)
            np.testing.assert_array_equal(loaded.search(self.queries, 5)[1], actual)

    def test_pq_parameter_and_training_checks(self):
        for kw in ({"pq_m": 3}, {"pq_m": 4, "train_size": 3}, {"pq_m": 4, "nbits": 9}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                build(self.source, "ivfpq", **kw)

    def test_missing_and_duplicate_results_do_not_inflate_recall(self):
        self.assertEqual(recall_at_k([[1, 1, -1]], [[1, 2, 3]]), 1 / 3)

    def test_live_adapter_sizes_search_for_global_exclusions(self):
        from geocache.contracts import Query, RetrievalSpec
        from geocache.index.live import LiveG3Search
        from geocache.index.results import Metadata
        source = faiss.IndexFlatIP(2304)
        source.add(np.zeros((6, 2304), dtype="float32"))
        meta = Metadata(["1", "2", "3", "4", "5", "6"], ["a", "a", "b", "c", "d", "e"], [[0, 0]] * 6)
        queries = [Query("1.jpg", "a"), Query("new.jpg", "z")]
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "index")
            faiss.write_index(source, path)
            fake_g3 = SimpleNamespace(load_model=lambda *a: object())
            with patch.dict("sys.modules", {"geocache.index.g3_search": fake_g3}):
                adapter = LiveG3Search("unused", "unused", path, meta, queries,
                                       RetrievalSpec("synthetic", "photographer", 3, 3), device="cpu", threads=1)
            self.assertEqual(adapter.depths, {"1.jpg": 6, "new.jpg": 3})


if __name__ == "__main__":
    unittest.main()
