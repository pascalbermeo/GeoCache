"""Private ANN evidence transport tests; no FAISS build, load or scientific audit."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/pace/task5/task5_collect_ann_builds.sh"
JOBS = {"hnsw": "7164448", "ivfpq": "7164449"}
ARCHIVE = "task5-ann-builds-7164448-7164449.tar.gz"
SOURCE_SHA = "e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861"


def small_npy():
    """Real tiny NPY transport fixture, deliberately not a full scientific array."""
    header = repr({"descr": "<i8", "fortran_order": False, "shape": (3,)}).encode("ascii")
    header += b" " * ((64 - (10 + len(header) + 1) % 64) % 64) + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + struct.pack("<3q", 0, 2, 5)


class AnnBuildCollectorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / "project"
        self.root.mkdir()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.env = dict(os.environ, GEO_TASK5_ROOT=str(self.root),
                        PATH=str(self.bin) + os.pathsep + os.environ["PATH"])
        self.mock_command("sacct", "print('JobIDRaw|State|ExitCode|ElapsedRaw')\n"
                          "print('7164448|COMPLETED|0:0|1545')\nprint('7164449|COMPLETED|0:0|1331')")
        self.mock_command("pace-quota", "print('private fixture quota receipt')")
        self.fixture()

    def mock_command(self, name, source):
        path = self.bin / name
        path.write_text("#!" + sys.executable + "\n" + source + "\n")
        path.chmod(0o755)

    def folder(self, kind="hnsw"):
        return "results/task5/ann-build-full-" + kind + "-" + JOBS[kind]

    def write(self, name, value=b"fixture\n"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        return path

    def write_json(self, name, value):
        return self.write(name, (json.dumps(value) + "\n").encode())

    def mutate_json(self, name, mutation):
        path = self.root / name
        value = json.loads(path.read_text())
        mutation(value)
        path.write_text(json.dumps(value) + "\n")

    def fixture(self):
        for kind, job in JOBS.items():
            folder = self.folder(kind)
            config = {"kind": kind, "source_rows": 4122119, "dimension": 2304,
                      "chunk_size": 10000, "seed": 20261118, "hnsw_m": 32,
                      "ef_construction": 100, "nlist": 4096, "pq_m": 96,
                      "nbits": 8, "train_size": 262144, "roundtrip_queries": 16,
                      "roundtrip_k": 20, "roundtrip_search_value": 128 if kind == "hnsw" else 32}
            source_hashes = {}
            for name in ("submitted.sbatch", "ann_build_full.py", "ann_snapshot.py", "expected-checksums.sha256"):
                data = ("# transport fixture for " + name + "\n").encode()
                self.write(folder + "/" + name, data)
                source_hashes[name] = hashlib.sha256(data).hexdigest()
            self.write(folder + "/roundtrip-queries.npy", small_npy())
            packed = io.BytesIO()
            with zipfile.ZipFile(packed, "w") as archive:
                for name in ("scores.npy", "rows.npy", "source_rows.npy"):
                    archive.writestr(name, small_npy())
            self.write(folder + "/roundtrip-reference.npz", packed.getvalue())
            training = {"trained": False, "source": "corpus vectors only; no evaluation queries"}
            if kind == "ivfpq":
                self.write(folder + "/training-source-rows.npy", small_npy())
                training.update(trained=True, rows=262144, seed=20261118,
                                row_ids_file="training-source-rows.npy",
                                row_ids_sha256=hashlib.sha256(small_npy()).hexdigest())
            # Sparse excluded index is larger than the transport file limit. Its
            # receipt hash is intentionally not recomputed by this collector.
            index_bytes = 80 * 1024 * 1024
            with (self.root / folder / "index.faiss").open("wb") as stream:
                stream.truncate(index_bytes)
            storage = {"filename": "index.faiss", "serialized_bytes": index_bytes,
                       "sha256": "a" * 64, "config": config, "source_sha256": SOURCE_SHA,
                       "source_bytes": 37989448749, "helper_sha256": source_hashes["ann_build_full.py"],
                       "roundtrip_queries_sha256": hashlib.sha256(small_npy()).hexdigest(),
                       "roundtrip_reference_sha256": hashlib.sha256(packed.getvalue()).hexdigest(),
                       "training": training}
            memory = {"rss_bytes": 1048576, "process_peak_rss_bytes": 2097152}
            phase = {"phase": "ann_load", "status": "passed", "wall_s": 0.1,
                     "process_cpu_s": 0.05, "memory_before": memory, "memory_after": memory}
            self.write_json(folder + "/inputs.json", {"python": "3.9.23", "faiss": "1.13.0",
                "numpy": "1.26.4", "config": config, "source_sha256": SOURCE_SHA,
                "source_bytes": 37989448749, "source_files_sha256": source_hashes})
            self.write_json(folder + "/build-start.json", {"status": "in_progress", "config": config})
            self.write_json(folder + "/index.json", storage)
            self.write_json(folder + "/build/summary.json", {"status": "passed", "config": config,
                "storage": storage, "chunk_count": 413, "memory_end": memory})
            self.write_json(folder + "/build/phases.jsonl", dict(phase, phase="source_load"))
            self.write_json(folder + "/build/chunks.jsonl", {"offset": 0, "count": 10000,
                "add_wall_s": 0.2, "add_process_cpu_s": 0.3, "memory_after_chunk_release": memory})
            self.write_json(folder + "/reload/phases.jsonl", phase)
            self.write_json(folder + "/reload/summary.json", {"status": "passed", "config": config,
                "index_sha256": storage["sha256"], "source_index_loaded": False,
                "serialization_check": {"same_rows": True, "scores_consistent": True,
                                        "max_absolute_score_difference": 0.0},
                "memory_after_load_before_queries": memory})
            self.write_json(folder + "/completed.json", {"status": "passed", "kind": kind,
                "index_sha256": storage["sha256"], "scope": "Full build and fresh reload validation only"})
            self.write(folder + "/completed.txt", b"TASK5 FULL ANN BUILD COMPLETE\n")
            self.write("task5-ann-build-full-" + job + ".out",
                       ("private log\nTASK5 FULL ANN BUILD COMPLETE " + kind + "\nprivate epilog\n").encode())
            self.write(folder + "/unexpected.json", b"DO NOT ARCHIVE")
            self.write(folder + "/tmp/cache.json", b"DO NOT ARCHIVE")
        self.write("data/g3/g3.index", b"EXCLUDED EXACT SOURCE")
        self.write("data/g3/g3.pth", b"EXCLUDED MODEL")
        self.write("data/images/image.jpg", b"EXCLUDED IMAGE")

    def run_collector(self, *arguments, env=None):
        return subprocess.run(["bash", str(SCRIPT), *(arguments or tuple(JOBS.values()))],
                              env=self.env if env is None else env, text=True,
                              capture_output=True, timeout=20)

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns,
                None if p.name == "index.faiss" else hashlib.sha256(p.read_bytes()).hexdigest())
                for p in self.root.rglob("*") if p.is_file() and not p.name.startswith(ARCHIVE)}

    def assert_stopped(self):
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())
        return result

    def test_archive_hashes_headers_exact_allowlist_and_originals(self):
        before = self.snapshot()
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, self.snapshot())
        archive = self.root / ARCHIVE
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.assertEqual((self.root / (ARCHIVE + ".sha256")).read_text(), digest + "  " + ARCHIVE + "\n")
        with tarfile.open(archive) as bundle:
            manifest = json.load(bundle.extractfile("collection/manifest.json"))
            names = bundle.getnames()
            self.assertEqual(set(names), set(manifest["files"]) | {"collection/manifest.json"})
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(manifest["jobs"], JOBS)
            for member in bundle:
                self.assertTrue(member.isfile())
                self.assertEqual((member.uid, member.gid, member.uname, member.gname), (0, 0, "", ""))
                self.assertEqual((member.mode, member.mtime), (0o600, 0))
                self.assertFalse(member.name.startswith("/"))
                self.assertNotIn("..", Path(member.name).parts)
            for name, expected in manifest["files"].items():
                data = bundle.extractfile(name).read()
                self.assertEqual(expected, {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            for kind in JOBS:
                self.assertIn(self.folder(kind) + "/roundtrip-reference.npz", names)
                self.assertEqual(manifest["retained_indexes"][kind]["bytes"], 80 * 1024 * 1024)
            self.assertIn(self.folder("ivfpq") + "/training-source-rows.npy", names)
            for forbidden in ("index.faiss", "g3.index", "g3.pth", "image.jpg", "unexpected.json", "tmp/cache.json"):
                self.assertFalse(any(name.endswith(forbidden) for name in names))
            self.assertNotIn(str(self.root), json.dumps(manifest))

    def test_missing_receipt_and_failure_receipt_rejected(self):
        path = self.root / self.folder() / "build/chunks.jsonl"
        data = path.read_bytes()
        path.unlink()
        self.assert_stopped()
        path.write_bytes(data)
        self.write_json(self.folder() + "/failure.json", {"status": "failed"})
        self.assert_stopped()

    def test_missing_or_wrong_kind_log_marker_rejected(self):
        name = "task5-ann-build-full-" + JOBS["hnsw"] + ".out"
        self.write(name, b"Slurm epilog only\n")
        self.assert_stopped()
        self.write(name, b"TASK5 FULL ANN BUILD COMPLETE ivfpq\n")
        self.assert_stopped()

    def test_failed_or_inconsistent_completion_receipts_rejected(self):
        self.mutate_json(self.folder() + "/completed.json", lambda v: v.update(status="failed"))
        self.assert_stopped()
        self.mutate_json(self.folder() + "/completed.json", lambda v: v.update(status="passed", index_sha256="b" * 64))
        self.assert_stopped()

    def test_build_storage_or_reload_serialization_disagreement_rejected(self):
        self.mutate_json(self.folder() + "/build/summary.json", lambda v: v["storage"].update(sha256="b" * 64))
        self.assert_stopped()
        self.mutate_json(self.folder() + "/build/summary.json", lambda v: v["storage"].update(sha256="a" * 64))
        self.mutate_json(self.folder() + "/reload/summary.json", lambda v: v["serialization_check"].update(same_rows=False))
        self.assert_stopped()

    def test_captured_code_and_binary_hash_corruption_rejected(self):
        for kind, name in (("hnsw", "submitted.sbatch"), ("hnsw", "roundtrip-queries.npy"),
                           ("hnsw", "roundtrip-reference.npz"), ("ivfpq", "training-source-rows.npy")):
            with self.subTest(name=name):
                path = self.root / self.folder(kind) / name
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                self.assert_stopped()
                self.assertEqual(path.read_bytes(), original + b"changed")
                path.write_bytes(original)

    def test_saved_index_missing_wrong_size_or_nonregular_rejected(self):
        path = self.root / self.folder() / "index.faiss"
        with path.open("r+b") as stream:
            stream.truncate(1)
        self.assert_stopped()
        path.unlink()
        self.assert_stopped()
        path.mkdir()
        self.assert_stopped()

    def test_existing_archive_or_sidecar_never_overwritten(self):
        for suffix in ("", ".sha256"):
            path = self.root / (ARCHIVE + suffix)
            path.write_bytes(b"preserve")
            result = self.run_collector()
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(path.read_bytes(), b"preserve")
            path.unlink()

    def test_evidence_file_and_ancestor_symlinks_rejected(self):
        path = self.root / self.folder() / "inputs.json"
        target = self.base / "inputs.json"
        path.rename(target)
        path.symlink_to(target)
        self.assert_stopped()
        path.unlink()
        target.rename(path)
        path = self.root / self.folder() / "reload"
        target = self.base / "reload"
        path.rename(target)
        path.symlink_to(target, target_is_directory=True)
        self.assert_stopped()

    def test_saved_index_symlink_rejected_without_following(self):
        path = self.root / self.folder() / "index.faiss"
        target = self.base / "index.faiss"
        path.rename(target)
        path.symlink_to(target)
        self.assert_stopped()
        self.assertEqual(target.stat().st_size, 80 * 1024 * 1024)

    def test_root_alias_supported_output_symlink_rejected(self):
        alias = self.base / "root-alias"
        alias.symlink_to(self.root, target_is_directory=True)
        target = self.base / "outside-archive"
        target.write_bytes(b"preserve")
        output = self.root / ARCHIVE
        output.symlink_to(target)
        result = self.run_collector(env=dict(self.env, GEO_TASK5_ROOT=str(alias)))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(target.read_bytes(), b"preserve")
        output.unlink()
        result = self.run_collector(env=dict(self.env, GEO_TASK5_ROOT=str(alias)))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_optional_diagnostic_failure_retained_privately(self):
        self.mock_command("pace-quota", "import sys\nprint('PRIVATE_FIXTURE_METADATA')\nsys.exit(3)")
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("PRIVATE_FIXTURE_METADATA", result.stdout + result.stderr)
        with tarfile.open(self.root / ARCHIVE) as bundle:
            manifest = json.load(bundle.extractfile("collection/manifest.json"))
            self.assertEqual(manifest["diagnostics"]["quota"]["status"], "failed")
            self.assertIn(b"PRIVATE_FIXTURE_METADATA", bundle.extractfile("collection/quota.txt").read())

    def test_oversized_evidence_rejected_before_archive(self):
        with (self.root / self.folder() / "submitted.sbatch").open("wb") as stream:
            stream.truncate(16 * 1024 * 1024 + 1)
        self.assert_stopped()

    def test_invalid_duplicate_reversed_job_ids_and_source_guard(self):
        before = self.snapshot()
        for arguments in (("../7164448", "7164449"), ("0", "7164449"), ("7164448", "7164448"),
                          ("7164449", "7164448"), ("7164448",)):
            with self.subTest(arguments=arguments):
                self.assertNotEqual(self.run_collector(*arguments).returncode, 0)
        result = subprocess.run(["bash", "-c", 'source "$1" 7164448 7164449', "bash", str(SCRIPT)],
                                env=self.env, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before, self.snapshot())

    def test_bash_python39_syntax_and_stdlib_only(self):
        result = subprocess.run(["bash", "-n", str(SCRIPT)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        source = SCRIPT.read_text()
        delimiter = re.search(r"<<'([A-Z_]+)'\n", source).group(1)
        embedded = source.split("<<'" + delimiter + "'\n", 1)[1].split("\n" + delimiter + "\n", 1)[0]
        tree = ast.parse(embedded, feature_version=(3, 9))
        imports = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        self.assertFalse(imports & {"torch", "numpy", "faiss"})
        self.assertNotIn("read_index", embedded)
        self.assertNotIn("index_path.open", embedded)


if __name__ == "__main__":
    unittest.main()
