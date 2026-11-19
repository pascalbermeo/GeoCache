"""Private full VLM evidence transport tests; no model or inference is invoked."""
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/pace/task5/task5_collect_vlm_full.sh"
JOB = "7163423"
FOLDER = "results/task5/vlm-full-" + JOB
ARCHIVE = "task5-vlm-full-" + JOB + ".tar.gz"
SOURCES = ("submitted.sbatch", "vlm_client.py", "monitor.py", "expected-checksums.sha256",
           "code/geocache/__init__.py", "code/geocache/contracts.py",
           "code/geocache/vlm/__init__.py", "code/geocache/vlm/client.py")


class VlmFullCollectorTests(unittest.TestCase):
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
                          "print('7163423|COMPLETED|0:0|12666')\n"
                          "print('7163423.batch|COMPLETED|0:0|12666')\n"
                          "print('7163423.extern|COMPLETED|0:0|12666')")
        self.mock_command("pace-quota", "print('PRIVATE_FIXTURE_QUOTA')")
        self.fixture()

    def mock_command(self, name, source):
        path = self.bin / name
        path.write_text("#!" + sys.executable + "\n" + source + "\n")
        path.chmod(0o755)

    def write(self, name, value=b"fixture\n", outside=False):
        path = self.root / ("" if outside else FOLDER) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        return path

    def write_json(self, name, value):
        return self.write(name, (json.dumps(value) + "\n").encode())

    def write_jsonl(self, name, rows):
        return self.write(name, b"".join((json.dumps(row) + "\n").encode() for row in rows))

    def mutate(self, name, **fields):
        path = self.root / FOLDER / name
        value = json.loads(path.read_text())
        value.update(fields)
        path.write_text(json.dumps(value) + "\n")

    def fixture(self):
        # Correct production counts, deliberately minimal synthetic transport
        # records. Scientific timing/order/paired aggregates are audited elsewhere.
        hashes = {}
        for name in SOURCES:
            path = self.write(name, ("# transport fixture: " + name + "\n").encode())
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        selection = self.write_json("selection.json", {"fixture": "private selection"})
        selection_sha = hashlib.sha256(selection.read_bytes()).hexdigest()
        plan = []
        for repeat in range(4):
            for size in (1, 2, 4, 8, 16, 32, 64):
                for count in (256, 212, 256, 231):
                    plan.append({"condition_id": len(plan), "repeat": repeat, "client_group_size": size,
                                 "measured_requests_planned": count, "warmup_requests_planned": 2 * size,
                                 "measured_groups_planned": math.ceil(count / size), "warmup_groups_planned": 2})
        self.plan = plan
        settings = {"profile": "fixture"}
        self.write_json("client-runtime.json", {"source_sha256": hashes, "request_settings": settings})
        self.write_json("client-preflight.json", {"status": "passed", "selection_sha256": selection_sha,
            "measurement_source_sha256": hashes["vlm_client.py"], "request_settings": settings,
            "condition_plan": plan, "concurrency_caps": [1, 2, 4, 8, 16, 32, 64], "repeats": 4,
            "warmup_groups_per_condition": 2, "measured_requests_planned": 26740,
            "warmup_requests_planned": 4064})
        self.write_json("summary.json", {"status": "passed", "measurement_complete": True, "error": None,
            "all_recorded_responses_valid": True, "requests_with_retries_including_warmup": 0,
            "invalid_responses_including_warmup": 0, "selection_sha256": selection_sha,
            "request_settings": settings, "finished_conditions": 112, "conditions_planned": 112,
            "measured_requests": 26740, "measured_requests_planned": 26740,
            "warmup_requests": 4064, "warmup_requests_planned": 4064})
        self.write_jsonl("requests.jsonl", ({"phase": phase, "clean_timing": True,
            "valid_response": True, "result": {"attempts": 1}}
            for phase, count in (("measured", 26740), ("warmup", 4064)) for _ in range(count)))
        self.write_jsonl("conditions.jsonl", plan)
        self.write_jsonl("groups.jsonl", ({"phase": phase} for phase in ("measured", "warmup")
                            for _ in range(sum(p[phase + "_groups_planned"] for p in plan))))
        self.write_jsonl("memory-samples.jsonl", [{"fixture": "memory sample"}])
        self.write_json("memory-summary.json", {"status": "passed", "all_samples": {"samples": 1}})
        self.write_json("memory-monitor-finished.json", {"status": "stopped_cleanly"})
        self.write_json("server-health.json", {"healthy_at_end": True})
        self.write_jsonl("events.jsonl", ({"event": name} for name in (
            "preflight_start", "preflight_end", "validation_start", "validation_end",
            "server_launch", "server_ready", "client_start", "client_end", "health_passed")))
        for name in ("server-runtime.json", "server-settings.json", "startup.json"):
            self.write_json(name, {"fixture": name})
        self.write("PRIVATE-LOGS.txt", b"private archive only\n")
        self.write("monitor.stop", b"")
        self.write("completed.txt", b"TASK5 FULL VLM COMPLETE\n")
        self.write("server.log", b"PRIVATE_SERVER_LOG\nserver shutdown\n")
        self.write("task5-vlm-full-" + JOB + ".out",
                   b"private Slurm prelude\nTASK5 FULL VLM COMPLETE\nprivate Slurm epilog\n", outside=True)
        self.write("unexpected.json", b"EXCLUDED")
        self.write("vllm-cache/private.json", b"EXCLUDED")
        self.write("task4-vlm/model/weights.safetensors", b"EXCLUDED MODEL", outside=True)
        self.write("data/images/image.jpg", b"EXCLUDED IMAGE", outside=True)
        self.write("data/g3/g3.index", b"EXCLUDED INDEX", outside=True)

    def run_collector(self, *arguments, env=None):
        return subprocess.run(["bash", str(SCRIPT), *(arguments or (JOB,))],
                              env=self.env if env is None else env, text=True,
                              capture_output=True, timeout=20)

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns,
                hashlib.sha256(p.read_bytes()).hexdigest()) for p in self.root.rglob("*")
                if p.is_file() and not p.name.startswith(ARCHIVE)}

    def assert_stopped(self):
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())
        return result

    def test_archive_hashes_exact_allowlist_headers_and_originals(self):
        before = self.snapshot()
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, self.snapshot())
        self.assertNotIn("PRIVATE_SERVER_LOG", result.stdout + result.stderr)
        self.assertNotIn("PRIVATE_FIXTURE_QUOTA", result.stdout + result.stderr)
        archive = self.root / ARCHIVE
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.assertEqual((self.root / (ARCHIVE + ".sha256")).read_text(), digest + "  " + ARCHIVE + "\n")
        with tarfile.open(archive) as bundle:
            manifest = json.load(bundle.extractfile("collection/manifest.json"))
            names = bundle.getnames()
            self.assertEqual(set(names), set(manifest["files"]) | {"collection/manifest.json"})
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(manifest["job"], JOB)
            self.assertEqual(manifest["accounting_check"], "completed_zero_exit_job_and_steps")
            self.assertEqual(manifest["record_counts"]["requests"], {"measured": 26740, "warmup": 4064})
            self.assertEqual(manifest["record_counts"]["conditions"], 112)
            self.assertEqual(len(names), 33)
            for member in bundle:
                self.assertTrue(member.isfile())
                self.assertEqual((member.uid, member.gid, member.uname, member.gname), (0, 0, "", ""))
                self.assertEqual((member.mode, member.mtime), (0o600, 0))
                self.assertFalse(member.name.startswith("/"))
                self.assertNotIn("..", Path(member.name).parts)
            for name, expected in manifest["files"].items():
                data = bundle.extractfile(name).read()
                self.assertEqual(expected, {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            for forbidden in ("unexpected.json", "private.json", "weights.safetensors", "image.jpg", "g3.index"):
                self.assertFalse(any(name.endswith(forbidden) for name in names))
            self.assertNotIn(str(self.root), json.dumps(manifest))

    def test_missing_receipt_and_only_client_marker_rejected(self):
        path = self.root / FOLDER / "server-health.json"
        data = path.read_bytes()
        path.unlink()
        self.assert_stopped()
        path.write_bytes(data)
        self.write("task5-vlm-full-" + JOB + ".out", b"TASK5 FULL VLM CLIENT COMPLETE\n", outside=True)
        self.assert_stopped()

    def test_failed_summary_monitor_or_health_rejected(self):
        for name, changes in (("summary.json", {"measurement_complete": False}),
                              ("memory-summary.json", {"status": "incomplete"}),
                              ("memory-monitor-finished.json", {"status": "failed"}),
                              ("server-health.json", {"healthy_at_end": False})):
            with self.subTest(name=name):
                path = self.root / FOLDER / name
                original = path.read_bytes()
                self.mutate(name, **changes)
                self.assert_stopped()
                path.write_bytes(original)

    def test_source_and_selection_hash_corruption_rejected(self):
        for name in ("submitted.sbatch", "code/geocache/vlm/client.py", "vlm_client.py", "selection.json"):
            with self.subTest(name=name):
                path = self.root / FOLDER / name
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                self.assert_stopped()
                self.assertEqual(path.read_bytes(), original + b"changed")
                path.write_bytes(original)

    def test_missing_request_and_retry_rejected(self):
        path = self.root / FOLDER / "requests.jsonl"
        data = path.read_bytes()
        path.write_bytes(data.split(b"\n", 1)[1])
        self.assert_stopped()
        path.write_bytes(data.replace(b'"attempts": 1', b'"attempts": 2', 1))
        self.assert_stopped()

    def test_group_condition_and_memory_count_corruption_rejected(self):
        for name in ("groups.jsonl", "conditions.jsonl", "memory-samples.jsonl"):
            with self.subTest(name=name):
                path = self.root / FOLDER / name
                original = path.read_bytes()
                path.write_bytes(original.split(b"\n", 1)[1])
                self.assert_stopped()
                path.write_bytes(original)

    def test_json_corruption_and_invalid_event_order_rejected(self):
        path = self.root / FOLDER / "memory-samples.jsonl"
        data = path.read_bytes()
        path.write_bytes(data + b'{"truncated":')
        self.assert_stopped()
        path.write_bytes(data)
        self.write_jsonl("events.jsonl", [{"event": "health_passed"}])
        self.assert_stopped()

    def test_settings_and_production_plan_mismatch_rejected(self):
        self.mutate("client-runtime.json", request_settings={"profile": "changed"})
        self.assert_stopped()
        self.mutate("client-runtime.json", request_settings={"profile": "fixture"})
        self.mutate("client-preflight.json", concurrency_caps=[1, 8, 64])
        self.assert_stopped()

    def test_evidence_symlink_and_ancestor_symlink_rejected(self):
        path = self.root / FOLDER / "summary.json"
        target = self.base / "summary.json"
        path.rename(target)
        path.symlink_to(target)
        self.assert_stopped()
        path.unlink()
        target.rename(path)
        path = self.root / FOLDER / "code"
        target = self.base / "code"
        path.rename(target)
        path.symlink_to(target, target_is_directory=True)
        self.assert_stopped()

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

    def test_existing_archive_or_sidecar_never_overwritten(self):
        for suffix in ("", ".sha256"):
            path = self.root / (ARCHIVE + suffix)
            path.write_bytes(b"preserve")
            result = self.run_collector()
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(path.read_bytes(), b"preserve")
            path.unlink()

    def test_accounting_running_failed_nonzero_or_missing_rows_rejected(self):
        for state, exit_code in (("RUNNING", "0:0"), ("FAILED", "1:0"), ("COMPLETED", "0:9")):
            with self.subTest(state=state, exit_code=exit_code):
                self.mock_command("sacct", "print('JobIDRaw|State|ExitCode')\n"
                    "print('7163423|COMPLETED|0:0')\n"
                    + "print('7163423.batch|" + state + "|" + exit_code + "')")
                self.assert_stopped()
        self.mock_command("sacct", "print('JobIDRaw|State|ExitCode')\nprint('7163423|COMPLETED|0:0')")
        self.assert_stopped()

    def test_diagnostic_failures_preserved_privately_without_completed_claim(self):
        self.mock_command("sacct", "import sys\nprint('PRIVATE_ACCOUNTING_FAILURE')\nsys.exit(2)")
        self.mock_command("pace-quota", "import sys\nprint('PRIVATE_QUOTA_FAILURE')\nsys.exit(3)")
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("PRIVATE_ACCOUNTING_FAILURE", result.stdout + result.stderr)
        self.assertNotIn("PRIVATE_QUOTA_FAILURE", result.stdout + result.stderr)
        with tarfile.open(self.root / ARCHIVE) as bundle:
            manifest = json.load(bundle.extractfile("collection/manifest.json"))
            self.assertEqual(manifest["diagnostics"]["sacct"]["status"], "failed")
            self.assertEqual(manifest["diagnostics"]["quota"]["status"], "failed")
            self.assertEqual(manifest["accounting_check"], "unavailable")
            self.assertIn(b"PRIVATE_ACCOUNTING_FAILURE", bundle.extractfile("collection/sacct.txt").read())

    def test_oversized_and_nonregular_evidence_rejected(self):
        path = self.root / FOLDER / "server.log"
        with path.open("wb") as stream:
            stream.truncate(128 * 1024 * 1024 + 1)
        self.assert_stopped()
        path.unlink()
        path.mkdir()
        self.assert_stopped()

    def test_invalid_job_ids_and_source_guard(self):
        before = self.snapshot()
        for arguments in (("../7163423",), ("0",), ("7163423", "7163424"), ("abc",)):
            self.assertNotEqual(self.run_collector(*arguments).returncode, 0)
        result = subprocess.run(["bash", "-c", 'source "$1" 7163423', "bash", str(SCRIPT)],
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
        self.assertFalse(imports & {"torch", "numpy", "faiss", "vllm", "requests"})
        self.assertNotIn("urlopen", embedded)
        self.assertNotIn("sbatch", [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant)])


if __name__ == "__main__":
    unittest.main()
