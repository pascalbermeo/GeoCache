"""Private evidence transport tests; no GPU inference or scientific audit."""
import ast
import hashlib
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


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/pace/task5/task5_collect_embed_full.sh"
JOB = "7162800"
RESULT = "results/task5/embed-full-" + JOB
ARCHIVE = "task5-embed-full-" + JOB + ".tar.gz"
DATASETS = {"im2gps3k": 2997, "yfcc4k": 4536}


def small_npy():
    """Real tiny NPY payload; transport fixtures are not full scientific arrays."""
    header = repr({"descr": "<f4", "fortran_order": False, "shape": (2, 3)}).encode("ascii")
    header += b" " * ((64 - (10 + len(header) + 1) % 64) % 64) + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + struct.pack("<6f", *range(6))


class FullEmbeddingCollectorTests(unittest.TestCase):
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
        self.mock_command("sacct", "print('JobIDRaw|State|ExitCode|ElapsedRaw')\nprint('7162800|COMPLETED|0:0|1194')")
        self.mock_command("pace-quota", "print('private fixture quota receipt')")
        self.fixture()

    def mock_command(self, name, source):
        path = self.bin / name
        path.write_text("#!" + sys.executable + "\n" + source + "\n")
        path.chmod(0o755)

    def write(self, name, value=b"fixture\n"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        return path

    def write_json(self, name, value):
        return self.write(name, (json.dumps(value) + "\n").encode())

    def fixture(self):
        required = ("submitted.sbatch embed_full.py g3_search_snapshot.py expected-checksums.sha256 "
                    "checkout-head.txt started.txt completed.txt runtime.json provenance.json "
                    "study-manifest.json preflight.json model-load.json summary.json").split()
        for name in required:
            self.write(RESULT + "/" + name, b'{}\n' if name.endswith(".json") else b"fixture\n")
        generation = {}
        for dataset, count in DATASETS.items():
            directory = RESULT + "/" + dataset
            array = "E_g3_" + dataset + ".npy"
            data = small_npy()
            self.write(directory + "/" + array, data)
            for name in ("selection.json", "generation-start.json", "generation-batches.jsonl",
                         "warmups.jsonl", "batches.jsonl", "conditions.jsonl"):
                self.write(directory + "/" + name, b'{}\n')
            report = {"status": "passed", "dataset": dataset, "rows": count,
                      "dimension": 2304, "dtype": "float32", "array": array,
                      "array_bytes": len(data), "array_sha256": hashlib.sha256(data).hexdigest()}
            self.write_json(directory + "/generation.json", report)
            generation[dataset] = report
        self.write_json(RESULT + "/summary.json", {"status": "passed", "conditions": [{}] * 54,
                                                    "generation": generation})
        self.write("task5-embed-full-" + JOB + ".out", b"fixture startup\nTASK5 FULL EMBEDDING COMPLETE\nfixture epilog\n")
        self.write("results/task5/embed-pilot-7159137/E_g3_im2gps3k_pilot.npy", small_npy())
        self.write("results/task5/embed-pilot-7159137/summary.json", b'{"status":"passed"}\n')
        self.write("data/g3/im2gps3k_places365.csv", b"IMG_ID\nfixture.jpg\n")
        # Deliberately place temptingly named files beside evidence; none is allowed.
        self.write(RESULT + "/tmp/cache.json", b"EXCLUDED CACHE")
        self.write(RESULT + "/unexpected.json", b"EXCLUDED UNLISTED FILE")
        self.write("data/g3/g3.index", b"EXCLUDED FULL INDEX")
        self.write("data/g3/g3.pth", b"EXCLUDED CHECKPOINT")
        self.write("data/task4-images-7147482/im2gps3k/image.jpg", b"EXCLUDED IMAGE")

    def run_collector(self, *arguments, env=None):
        return subprocess.run(["bash", str(SCRIPT), *(arguments or (JOB,))],
                              env=self.env if env is None else env, text=True,
                              capture_output=True, timeout=20)

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns,
                hashlib.sha256(p.read_bytes()).hexdigest()) for p in self.root.rglob("*")
                if p.is_file() and not p.name.startswith(ARCHIVE)}

    def test_archive_roundtrip_manifest_headers_and_originals_preserved(self):
        before = self.snapshot()
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, self.snapshot())
        archive = self.root / ARCHIVE
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.assertEqual((self.root / (ARCHIVE + ".sha256")).read_text(), digest + "  " + ARCHIVE + "\n")
        with tarfile.open(archive, "r:gz") as bundle:
            manifest = json.load(bundle.extractfile("collection/manifest.json"))
            names = bundle.getnames()
            self.assertEqual(set(names), set(manifest["files"]) | {"collection/manifest.json"})
            self.assertEqual(len(names), len(set(names)))
            for member in bundle:
                self.assertTrue(member.isfile())
                self.assertEqual((member.uid, member.gid, member.uname, member.gname), (0, 0, "", ""))
                self.assertFalse(member.name.startswith("/"))
                self.assertNotIn("..", Path(member.name).parts)
            for name, expected in manifest["files"].items():
                data = bundle.extractfile(name).read()
                self.assertEqual(expected, {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            for dataset in DATASETS:
                self.assertIn(RESULT + "/" + dataset + "/E_g3_" + dataset + ".npy", names)
            self.assertIn("task5-embed-full-" + JOB + ".out", names)
            self.assertTrue(all(record["status"] == "ok" for record in manifest["diagnostics"].values()))
            for forbidden in ("g3.index", "g3.pth", "image.jpg", "unexpected.json", "tmp/cache.json"):
                self.assertFalse(any(name.endswith(forbidden) for name in names))
            self.assertNotIn(str(self.root), json.dumps(manifest))

    def test_required_receipt_missing_stops_before_creating_archive(self):
        (self.root / RESULT / "yfcc4k/generation.json").unlink()
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_missing_log_marker_and_failed_summary_are_not_success(self):
        path = self.root / ("task5-embed-full-" + JOB + ".out")
        original = path.read_bytes()
        path.write_text("Slurm epilog only\n")
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())
        path.write_bytes(original)
        self.write_json(RESULT + "/summary.json", {"status": "failed", "conditions": [{}] * 54})
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_wrong_condition_count_and_generation_identity_rejected(self):
        path = self.root / RESULT / "summary.json"
        summary = json.loads(path.read_text())
        summary["conditions"].pop()
        path.write_text(json.dumps(summary))
        self.assertNotEqual(self.run_collector().returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())
        summary["conditions"].append({})
        path.write_text(json.dumps(summary))
        path = self.root / RESULT / "im2gps3k/generation.json"
        report = json.loads(path.read_text())
        report["rows"] = 1
        path.write_text(json.dumps(report))
        self.assertNotEqual(self.run_collector().returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_array_hash_mismatch_rejected_and_originals_kept(self):
        path = self.root / RESULT / "yfcc4k/E_g3_yfcc4k.npy"
        value = path.read_bytes() + b"tamper"
        path.write_bytes(value)
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(path.read_bytes(), value)
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_existing_archive_or_sidecar_are_never_overwritten(self):
        for suffix in ("", ".sha256"):
            with self.subTest(suffix=suffix):
                path = self.root / (ARCHIVE + suffix)
                path.write_bytes(b"keep existing")
                result = self.run_collector()
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(path.read_bytes(), b"keep existing")
                path.unlink()

    def test_evidence_file_and_ancestor_symlinks_rejected(self):
        original = self.root / RESULT / "runtime.json"
        target = self.base / "runtime.json"
        original.rename(target)
        original.symlink_to(target)
        self.assertNotEqual(self.run_collector().returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())
        original.unlink()
        target.rename(original)
        folder = self.root / RESULT / "im2gps3k"
        moved = self.base / "im2gps3k"
        folder.rename(moved)
        folder.symlink_to(moved, target_is_directory=True)
        self.assertNotEqual(self.run_collector().returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_symlinked_project_root_supported_but_output_symlink_rejected(self):
        alias = self.base / "scratch-alias"
        alias.symlink_to(self.root, target_is_directory=True)
        outside = self.base / "outside-archive"
        outside.write_bytes(b"preserve outside")
        output = self.root / ARCHIVE
        output.symlink_to(outside)
        result = self.run_collector(env=dict(self.env, GEO_TASK5_ROOT=str(alias)))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(outside.read_bytes(), b"preserve outside")
        output.unlink()
        result = self.run_collector(env=dict(self.env, GEO_TASK5_ROOT=str(alias)))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_optional_diagnostic_failure_is_retained_privately(self):
        self.mock_command("pace-quota", "import sys\nprint('PRIVATE_FIXTURE_METADATA')\nsys.exit(3)")
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("PRIVATE_FIXTURE_METADATA", result.stdout + result.stderr)
        with tarfile.open(self.root / ARCHIVE) as bundle:
            manifest = json.load(bundle.extractfile("collection/manifest.json"))
            self.assertEqual(manifest["diagnostics"]["sacct"]["status"], "ok")
            self.assertEqual(manifest["diagnostics"]["quota"]["status"], "failed")
            self.assertIn(b"PRIVATE_FIXTURE_METADATA", bundle.extractfile("collection/quota.txt").read())

    def test_oversized_source_is_rejected_without_reading_it(self):
        path = self.root / RESULT / "submitted.sbatch"
        with path.open("wb") as stream:
            stream.truncate(64 * 1024 * 1024 + 1)
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_invalid_job_identifier_and_source_guard(self):
        before = self.snapshot()
        for value in ("../7162800", "abc", "0", "7162800/other"):
            with self.subTest(value=value):
                self.assertNotEqual(self.run_collector(value).returncode, 0)
        result = subprocess.run(["bash", "-c", 'source "$1" 7162800', "bash", str(SCRIPT)],
                                env=self.env, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_bash_and_embedded_python39_syntax(self):
        checked = subprocess.run(["bash", "-n", str(SCRIPT)], text=True, capture_output=True)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        source = SCRIPT.read_text()
        delimiter = re.search(r"<<'([A-Z_]+)'\n", source).group(1)
        embedded = source.split("<<'" + delimiter + "'\n", 1)[1].split("\n" + delimiter + "\n", 1)[0]
        ast.parse(embedded, feature_version=(3, 9))
        self.assertNotIn("import torch", embedded)
        self.assertNotIn("import numpy", embedded)


if __name__ == "__main__":
    unittest.main()
