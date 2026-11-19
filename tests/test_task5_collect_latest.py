"""Transport tests for the two completed jobs; no PACE or numerical benchmark run."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/pace/task5/task5_collect_latest.sh"
ARCHIVE = "task5-latest-7159893-7160156.tar.gz"
ANN = "results/task5/ann-scale-7159893"
VLM = "results/task5/vlm-pilot-7160156"


def npy_bytes(shape, dtype, value):
    """A real NumPy v1 header/payload, without a NumPy dependency in these tests."""
    header = repr({"descr": dtype, "fortran_order": False, "shape": shape}).encode("ascii")
    header += b" " * ((64 - (10 + len(header) + 1) % 64) % 64) + b"\n"
    count = 1
    for size in shape:
        count *= size
    packed = struct.pack("<f" if dtype == "<f4" else "<q", value)
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + packed * count


def npz_bytes():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("scores.npy", npy_bytes((64, 20), "<f4", 0.5))
        archive.writestr("rows.npy", npy_bytes((64, 20), "<i8", 1))
    return buffer.getvalue()


class LatestCollectorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / "geocache"
        self.root.mkdir()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.env = dict(os.environ, GEO_TASK5_ROOT=str(self.root), PATH=str(self.bin) + os.pathsep + os.environ["PATH"])
        for command in ("sacct", "pace-quota", "git", "squeue"):
            path = self.bin / command
            path.write_text("#!" + sys.executable + "\nimport sys\nprint(" + repr(command + " fixture output") + ")\n")
            path.chmod(0o755)
        self.fixture()

    def write(self, name, data=b"fixture\n"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def fixture(self):
        # Names independently transcribed from the published scale/pilot wrappers.
        ann_files = ("completed.txt started.txt submitted.sbatch ann_scale.py ann_snapshot.py "
                     "expected-checksums.sha256 checkout-head.txt inputs.json selection.json "
                     "queries.npy phases.jsonl cpu.txt filesystem.txt").split()
        vlm_files = ("completed.txt started.txt submitted.sbatch vlm_client.py monitor.py "
                     "expected-checksums.sha256 checkout-head.txt model-setup-manifest.json "
                     "selection.json client-preflight.json client-runtime.json server-runtime.json "
                     "server-settings.json server-launch.json startup.json server-health.json "
                     "requests.jsonl groups.jsonl conditions.jsonl summary.json memory-samples.jsonl "
                     "memory-summary.json server.log cpu.txt gpu.txt").split()
        for base, names in ((ANN, ann_files), (VLM, vlm_files)):
            for name in names:
                self.write(base + "/" + name, b'{"status":"fixture"}\n' if name.endswith((".json", ".jsonl")) else b"fixture\n")
        self.write(ANN + "/queries.npy", npy_bytes((64, 2304), "<f4", 0.0))
        for kind, values in (("hnsw", (32, 128)), ("ivfpq", (1, 8, 64, 256))):
            self.write(ANN + "/" + kind + "/index.json", b'{"sha256":"fixture-index-excluded"}\n')
            self.write(ANN + "/" + kind + "/roundtrip-reference.npz", npz_bytes())
            self.write(ANN + "/" + kind + "/index.faiss", b"EXCLUDED INDEX PAYLOAD")
            for phase in ("build", "serve"):
                for name in ("summary.json", "phases.jsonl", "conditions.jsonl", "batches.jsonl"):
                    self.write(ANN + "/" + kind + "/" + phase + "/" + name, b'{"status":"fixture"}\n')
            for size in (1, 2, 4, 8, 16, 32, 64):
                for repeat in range(3):
                    self.write(ANN + "/" + kind + "/build/exact-b%d-r%d.npz" % (size, repeat), npz_bytes())
                    for value in values:
                        self.write(ANN + "/" + kind + "/serve/%s-%d-b%d-r%d.npz" % (kind, value, size, repeat), npz_bytes())
        for name in ("geocache/__init__.py", "geocache/contracts.py", "geocache/vlm/__init__.py", "geocache/vlm/client.py"):
            self.write(VLM + "/code/" + name, b"# fixture source\n")
        self.write(VLM + "/vllm-cache/not-evidence.json", b"DO NOT TRAVERSE CACHE")
        self.write(VLM + "/tmp/not-evidence.txt", b"DO NOT TRAVERSE TMP")
        self.write("task5-ann-scale-7159893.out", b"TASK5 ANN SCALE COMPLETE\n")
        self.write("task5-vlm-pilot-7160156.out", b"TASK5 VLM PILOT COMPLETE\n")
        self.write("task4-vlm/setup-manifest.json", b'{"model":"fixture"}\n')
        self.write("results/task5/embed-pilot-7159137/selection.json", b'{"images":[]}\n')
        (self.root / "code").mkdir()

    def run_collector(self):
        return subprocess.run(["bash", str(SCRIPT)], env=self.env, capture_output=True, text=True, timeout=15)

    def source_snapshot(self):
        return {str(path.relative_to(self.root)): (path.stat().st_size, path.stat().st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest())
                for path in self.root.rglob("*") if path.is_file() and not path.name.startswith(ARCHIVE)}

    def test_complete_archive_manifest_checksum_and_source_preservation(self):
        before = self.source_snapshot()
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("TASK5 LATEST EVIDENCE ARCHIVE COMPLETE", result.stdout)
        self.assertEqual(before, self.source_snapshot())
        archive = self.root / ARCHIVE
        self.assertEqual((self.root / (ARCHIVE + ".sha256")).read_text(), hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + ARCHIVE + "\n")
        with tarfile.open(archive, "r:gz") as tar:
            names = tar.getnames()
            manifest = json.load(tar.extractfile("collection/manifest.json"))
            self.assertEqual(set(names), set(manifest["files"]) | {"collection/manifest.json"})
            self.assertEqual(sum(name.endswith(".npz") for name in names), 170)
            self.assertTrue(all(item["status"] == "ok" for item in manifest["diagnostics"].values()))
            self.assertIn("results/task5/g3-setup-7158725/runtime.json", manifest["optional_missing"])
            for name, expected in manifest["files"].items():
                actual = tar.extractfile(name).read()
                self.assertEqual(expected, {"bytes": len(actual), "sha256": hashlib.sha256(actual).hexdigest()})
            self.assertNotIn(ANN + "/hnsw/index.faiss", names)
            self.assertFalse(any("not-evidence" in name for name in names))
            self.assertIn(VLM + "/server.log", names)
            self.assertIn(VLM + "/code/geocache/vlm/client.py", names)
            self.assertIn("task4-vlm/setup-manifest.json", names)
            self.assertTrue(set(manifest["required_files"]) <= set(names))

    def test_missing_expected_array_stops_without_archive(self):
        (self.root / ANN / "ivfpq/serve/ivfpq-256-b64-r2.npz").unlink()
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Missing required evidence file", result.stderr)
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_overwrite_and_sidecar_only_rejected(self):
        sidecar = self.write(ARCHIVE + ".sha256", b"preserve sidecar\n")
        self.assertNotEqual(self.run_collector().returncode, 0)
        self.assertEqual(sidecar.read_bytes(), b"preserve sidecar\n")
        sidecar.unlink()
        archive = self.write(ARCHIVE, b"preserve archive\n")
        self.assertNotEqual(self.run_collector().returncode, 0)
        self.assertEqual(archive.read_bytes(), b"preserve archive\n")

    def test_evidence_parent_symlink_rejected(self):
        directory = self.root / ANN / "hnsw/build"
        moved = self.base / "moved-build"
        directory.rename(moved)
        directory.symlink_to(moved, target_is_directory=True)
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Symlink in evidence path", result.stderr)
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_evidence_file_symlink_rejected(self):
        path = self.root / VLM / "server.log"
        path.unlink()
        path.symlink_to(self.root / "task5-vlm-pilot-7160156.out")
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Symlink in evidence path", result.stderr)

    def test_oversized_evidence_rejected_without_reading_large_indexes(self):
        path = self.root / VLM / "server.log"
        with path.open("wb") as stream:
            stream.truncate(16 * 1024 * 1024 + 1)
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Not a small regular evidence file", result.stderr)
        self.assertFalse((self.root / ARCHIVE).exists())

    def test_diagnostic_failure_retained_and_visible(self):
        (self.bin / "pace-quota").write_text("#!" + sys.executable + "\nimport sys\nprint('quota unavailable', file=sys.stderr)\nsys.exit(7)\n")
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("WARNING: quota failed", result.stdout)
        with tarfile.open(self.root / ARCHIVE, "r:gz") as tar:
            manifest = json.load(tar.extractfile("collection/manifest.json"))
            self.assertEqual(manifest["diagnostics"]["quota"]["returncode"], 7)
            self.assertEqual(manifest["diagnostics"]["quota"]["status"], "failed")
            self.assertIn(b"quota unavailable", tar.extractfile("collection/quota.txt").read())

    def test_shell_and_python39_syntax_and_source_guard(self):
        result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        source = SCRIPT.read_text().split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
        ast.parse(source, feature_version=(3, 9))
        result = subprocess.run(["bash", "-c", 'source "$1"', "fixture", str(SCRIPT)], env=self.env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("do not source", result.stdout)
        self.assertFalse((self.root / ARCHIVE).exists())


if __name__ == "__main__":
    unittest.main()
