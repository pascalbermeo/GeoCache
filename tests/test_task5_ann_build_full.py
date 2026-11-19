"""Real small-FAISS build/serialization tests; no full PACE benchmark."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

try:
    import faiss
    import numpy as np
except ImportError as error:
    raise unittest.SkipTest("Real FAISS and NumPy are required for ANN build tests") from error

REPO = Path(__file__).resolve().parents[1]
HELPER = REPO / "scripts/pace/task5/task5_ann_build_full.py"
WRAPPER = REPO / "scripts/pace/task5/task5_ann_build_full.sbatch"
spec = importlib.util.spec_from_file_location("ann_build_full_under_test", HELPER)
ann = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ann)


class FullANNBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source_path = self.base / "source.index"
        self.out = self.base / "out"
        self.out.mkdir()
        faiss.omp_set_num_threads(1)
        self.vectors = np.random.default_rng(19).normal(size=(768, 24)).astype(np.float32)
        self.vectors /= np.linalg.norm(self.vectors, axis=1, keepdims=True)
        source = faiss.IndexFlatIP(24)
        source.add(self.vectors)
        faiss.write_index(source, str(self.source_path))
        self.source_bytes = self.source_path.read_bytes()

    def config(self, kind):
        config = ann.default_config(kind)
        config.update(source_rows=768, dimension=24, chunk_size=113, hnsw_m=8,
                      ef_construction=40, nlist=4, pq_m=6, nbits=4, train_size=640,
                      roundtrip_queries=16, roundtrip_k=20,
                      roundtrip_search_value=64 if kind == "hnsw" else 4)
        return config

    def build(self, kind="hnsw"):
        config = self.config(kind)
        result = ann.build_index(self.source_path, self.out, config,
                                 hashlib.sha256(self.source_bytes).hexdigest(), len(self.source_bytes))
        return config, result

    def assert_phase_times(self, phase):
        self.assertEqual(phase["status"], "passed")
        self.assertGreaterEqual(phase["wall_s"], 0)
        self.assertGreaterEqual(phase["process_cpu_s"], 0)
        self.assertGreater(phase["memory_after"]["rss_bytes"], 0)
        # /proc RSS and getrusage high-water are separate kernel counters; their
        # non-atomic observations can briefly disagree even in this small fixture.
        self.assertGreater(phase["memory_after"]["process_peak_rss_bytes"], 0)

    def test_hnsw_build_uses_full_ordered_chunks_and_one_source_load(self):
        original_reconstruct = faiss.IndexFlatIP.reconstruct_n
        calls = []
        def reconstruct(source, first, count, *args, **kwargs):
            calls.append((first, count))
            return original_reconstruct(source, first, count, *args, **kwargs)
        with patch.object(faiss.IndexFlatIP, "reconstruct_n", reconstruct), \
             patch.object(faiss, "read_index", wraps=faiss.read_index) as read:
            config, report = self.build()
        self.assertEqual(read.call_count, 1)
        expected = [(i, min(113, 768 - i)) for i in range(0, 768, 113)]
        self.assertEqual(calls, expected)
        self.assertEqual(report["chunk_count"], len(expected))
        self.assertEqual(report["storage"]["source_sha256"], hashlib.sha256(self.source_bytes).hexdigest())
        saved = faiss.read_index(str(self.out / "index.faiss"))
        ann.check_index(saved, config)
        # HNSWFlat preserves every original vector and metadata row ID.
        self.assertTrue(np.array_equal(saved.reconstruct_n(0, 768), self.vectors))
        self.assertEqual(self.source_path.read_bytes(), self.source_bytes)
        self.assertFalse(report["storage"]["training"]["trained"])
        self.assertIsNone(report["train"])
        for name in ("source_hash", "source_load", "ann_create", "index_write", "index_hash"):
            self.assert_phase_times(report[name])
        chunks = [json.loads(line) for line in (self.out / "build/chunks.jsonl").read_text().splitlines()]
        self.assertEqual(sum(c["count"] for c in chunks), 768)
        self.assertAlmostEqual(report["add_wall_s"], sum(c["add_wall_s"] for c in chunks))
        self.assertAlmostEqual(report["add_process_cpu_s"], sum(c["add_process_cpu_s"] for c in chunks))
        self.assertGreaterEqual(report["build_wall_s_including_sample_reconstruction_validation_and_record_writes"],
                                report["add_wall_s"] + report["reconstruct_wall_s"])

    def test_ivfpq_training_uses_only_seeded_corpus_rows_and_persists_selection(self):
        config, report = self.build("ivfpq")
        ids = np.load(self.out / "training-source-rows.npy", allow_pickle=False)
        expected = np.sort(np.random.default_rng(config["seed"]).choice(768, 640, replace=False)).astype(np.int64)
        self.assertTrue(np.array_equal(ids, expected))
        self.assertEqual(report["storage"]["training"]["training_array_bytes"], 640 * 24 * 4)
        self.assertEqual(report["storage"]["training"]["row_ids_sha256"], ann.digest(self.out / "training-source-rows.npy"))
        for params in report["storage"]["training"]["clustering"].values():
            self.assertEqual(params["seed"], config["seed"])
            self.assertGreater(params["max_points_per_centroid"], 0)
            self.assertGreater(params["niter"], 0)
        self.assert_phase_times(report["training_sample"])
        self.assert_phase_times(report["train"])
        self.assertGreaterEqual(report["build_wall_s_including_sample_reconstruction_validation_and_record_writes"],
                                report["train"]["wall_s"] + report["add_wall_s"])
        index = faiss.read_index(str(self.out / "index.faiss"))
        ann.check_index(index, config)
        self.assertEqual(index.ntotal, 768)

    def test_fresh_reload_never_reads_source_and_matches_both_index_kinds(self):
        for kind in ("hnsw", "ivfpq"):
            with self.subTest(kind=kind):
                if kind == "ivfpq":
                    self.out = self.base / "ivf-out"
                    self.out.mkdir()
                config, report = self.build(kind)
                hidden = self.base / "source.temporarily-unavailable"
                self.source_path.rename(hidden)
                code = """
import importlib.util,json,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location('buildhelper',sys.argv[1])
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.faiss.omp_set_num_threads(1)
out=Path(sys.argv[2]);config=json.loads((out/'index.json').read_text())['config']
original=m.faiss.read_index
def guarded(path,*a,**kw):
    assert Path(path)==out/'index.faiss'
    return original(path,*a,**kw)
m.faiss.read_index=guarded
m.reload_index(out,config)
"""
                try:
                    result = subprocess.run([sys.executable, "-c", code, str(HELPER), str(self.out)],
                                            capture_output=True, text=True, timeout=30)
                finally:
                    hidden.rename(self.source_path)
                self.assertEqual(result.returncode, 0, result.stderr)
                reload = json.loads((self.out / "reload/summary.json").read_text())
                self.assertEqual(reload["status"], "passed")
                self.assertFalse(reload["source_index_loaded"])
                self.assertTrue(reload["serialization_check"]["same_rows"])
                self.assertTrue(reload["serialization_check"]["scores_consistent"])
                self.assertEqual(reload["index_sha256"], report["storage"]["sha256"])
                self.assert_phase_times(reload["ann_load"])
                self.assertFalse((self.out / "completed.json").exists())  # CLI writes final marker only.

    def test_changed_source_hash_or_dimension_fails_before_ann_file(self):
        with self.assertRaisesRegex(RuntimeError, "identity changed"):
            ann.build_index(self.source_path, self.out, self.config("hnsw"), "0" * 64, len(self.source_bytes))
        self.assertFalse((self.out / "index.faiss").exists())
        self.assertTrue((self.out / "build-start.json").exists())
        self.assertEqual(self.source_path.read_bytes(), self.source_bytes)
        new_out = self.base / "bad-dimension"
        new_out.mkdir()
        config = self.config("hnsw")
        config["dimension"] = 48
        with self.assertRaisesRegex(ValueError, "complete exact"):
            ann.build_index(self.source_path, new_out, config)
        self.assertFalse((new_out / "index.faiss").exists())

    def test_existing_build_or_reload_is_never_overwritten(self):
        config, _ = self.build()
        before = {p.relative_to(self.out): p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        with self.assertRaises(FileExistsError):
            ann.build_index(self.source_path, self.out, config)
        after = {p.relative_to(self.out): p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        ann.reload_index(self.out, config)
        with self.assertRaises(FileExistsError):
            ann.reload_index(self.out, config)

    def test_prior_full_or_partial_build_requires_reviewed_reuse(self):
        root = self.base / "project"
        parent = root / "results/task5"
        parent.mkdir(parents=True)
        current = parent / "ann-build-full-hnsw-2"
        current.mkdir()
        prior = parent / "ann-build-full-hnsw-1"
        prior.mkdir()
        ann.guard_prior_builds(root, current, "hnsw")
        (prior / "build-start.json").write_text("{}")
        with self.assertRaisesRegex(RuntimeError, "Prior full/partial"):
            ann.guard_prior_builds(root, current, "hnsw")
        ann.guard_prior_builds(root, current, "ivfpq")

    def test_corrupted_saved_index_and_queries_fail_reload(self):
        config, _ = self.build()
        bad_index = self.base / "bad-index"
        bad_queries = self.base / "bad-queries"
        shutil.copytree(self.out, bad_index)
        shutil.copytree(self.out, bad_queries)
        path = bad_index / "index.faiss"
        contents = bytearray(path.read_bytes())
        contents[-1] ^= 1
        path.write_bytes(contents)
        with self.assertRaisesRegex(RuntimeError, "checksum changed"):
            ann.reload_index(bad_index, config)
        path = bad_queries / "roundtrip-queries.npy"
        contents = bytearray(path.read_bytes())
        contents[-1] ^= 1
        path.write_bytes(contents)
        with self.assertRaisesRegex(RuntimeError, "reference identity changed"):
            ann.reload_index(bad_queries, config)
        self.assertFalse((bad_index / "reload/summary.json").exists())
        self.assertFalse((bad_queries / "reload/summary.json").exists())

    def test_changed_config_or_helper_receipt_fails_reload(self):
        config, _ = self.build()
        wrong = dict(config, ef_construction=41)
        with self.assertRaisesRegex(RuntimeError, "Build receipt or helper"):
            ann.reload_index(self.out, wrong)

    def test_invalid_training_or_roundtrip_configuration_rejected(self):
        for kind, change in (("hnsw", {"chunk_size": 0}), ("hnsw", {"roundtrip_k": 900}),
                             ("ivfpq", {"train_size": 1}), ("ivfpq", {"pq_m": 7}),
                             ("ivfpq", {"roundtrip_search_value": 5})):
            with self.subTest(kind=kind, change=change), self.assertRaises(ValueError):
                ann.validate_config({**self.config(kind), **change})

    def test_serialization_records_have_no_private_runtime_identifiers(self):
        config, _ = self.build()
        ann.reload_index(self.out, config)
        text = "\n".join(p.read_text() for p in self.out.rglob("*.json"))
        self.assertNotIn(str(self.base), text)
        self.assertNotIn("hostname", text)
        self.assertNotIn("cpu_affinity", text)
        self.assertNotIn("mail-user", text)

    def test_bash_and_python39_syntax_and_exact_embedded_helper(self):
        text = WRAPPER.read_text()
        result = subprocess.run(["bash", "-n", str(WRAPPER)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        embedded = text.split("<<'ANN_BUILD_PY'\n", 1)[1].split("\nANN_BUILD_PY", 1)[0] + "\n"
        self.assertEqual(embedded, HELPER.read_text())
        ast.parse(embedded, feature_version=(3, 9))
        self.assertNotRegex(text, r"#SBATCH --(?:account|mail-user)=")
        self.assertIn("#SBATCH --mail-type=BEGIN,END,FAIL", text)
        self.assertIn('export CUDA_VISIBLE_DEVICES=""', text)
        self.assertLess(text.index('"$GEO_T5_OUT" build '), text.index('"$GEO_T5_OUT" reload '))

    def test_direct_source_and_insufficient_resource_guards_do_not_write(self):
        env = dict(os.environ, GEO_TASK5_ROOT=str(self.base / "not-created"))
        env.pop("SLURM_JOB_ID", None)
        result = subprocess.run(["bash", str(WRAPPER), "hnsw"], env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Submit with sbatch", result.stdout)
        result = subprocess.run(["bash", "-c", 'source "$1"', "test", str(WRAPPER)],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        env.update(SLURM_JOB_ID="1", SLURM_CPUS_PER_TASK="16", SLURM_MEM_PER_NODE="131072")
        result = subprocess.run(["bash", str(WRAPPER), "hnsw"], env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("192G", result.stdout)
        self.assertFalse((self.base / "not-created").exists())


if __name__ == "__main__":
    unittest.main()
