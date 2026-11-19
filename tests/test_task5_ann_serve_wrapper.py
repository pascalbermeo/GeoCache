"""CPU-only tests for saved-index submission, frozen-source and completion guards."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts/pace/task5"
WRAPPER = SCRIPTS / "task5_ann_serve_full.sbatch"
LAUNCHER = SCRIPTS / "task5_submit_ann_serve_full.sh"


def python_blocks(text):
    return {match.group(1): match.group(2) for match in
            re.finditer(r"<<'([A-Z_]+_PY)'\n(.*?)\n\1(?:\n|$)", text, re.S)}


def load_block(path, name):
    namespace = {"__name__": "test_import"}
    exec(compile(python_blocks(path.read_text())[name], name, "exec"), namespace)
    return namespace


SUBMIT = load_block(LAUNCHER, "SUBMIT_PY")
FROZEN = load_block(WRAPPER, "FROZEN_SOURCES_PY")


class FakeSlurm:
    def __init__(self, row="7164446|COMPLETED|0:0|1|fixture-node\n", job="9999999\n", failure=None):
        self.row, self.job, self.failure = row, job, failure
        self.calls = []

    def __call__(self, command, **kwargs):
        self.calls.append((command, kwargs))
        if command[0] == "sacct":
            return subprocess.CompletedProcess(command, 0, self.row, "")
        if command[0] != "sbatch":
            raise AssertionError("Unexpected external command")
        if self.failure:
            raise self.failure
        return subprocess.CompletedProcess(command, 0, self.job, "")


def submission_root(folder):
    root = Path(folder)
    (root / "results/task5").mkdir(parents=True)
    (root / "task5_ann_serve_full.sbatch").write_text(WRAPPER.read_text())
    return root


class LauncherTests(unittest.TestCase):
    def test_success_memory_cpu_mail_and_private_placement(self):
        for kind, memory in (("hnsw", "96G"), ("ivfpq", "64G")):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temp:
                root, runner = submission_root(temp), FakeSlurm(job="9999999;private-cluster\n")
                with patch.dict(os.environ, {"SBATCH_GRES": "gpu:1", "SBATCH_MEM_PER_CPU": "999G"}):
                    SUBMIT["submit"](root, kind, "fixture-account", "fixture@example.invalid", runner)
                query, submit = [call[0] for call in runner.calls]
                self.assertEqual(query, ["sacct", "-X", "-n", "-P", "-j", "7164446",
                                         "--format=JobIDRaw,State,ExitCode,NNodes,NodeList"])
                for arg in ("--nodelist=fixture-node", "--account=fixture-account",
                            "--mail-user=fixture@example.invalid", "--mail-type=BEGIN,END,FAIL",
                            "--mem=" + memory, "--cpus-per-task=16", "--nodes=1", "--ntasks=1",
                            "--time=08:00:00", "--partition=coc-cpu", "--qos=coc-ice", "--no-requeue"):
                    self.assertIn(arg, submit)
                self.assertEqual(submit[-2:], [str(root / "task5_ann_serve_full.sbatch"), kind])
                self.assertFalse(any(key.startswith("SBATCH_") for key in runner.calls[1][1]["env"]))
                self.assertEqual(runner.calls[1][1]["env"]["GEO_TASK5_ROOT"], str(root))
                self.assertNotIn("shell", runner.calls[1][1])
                receipt = root / "results/task5" / ("ann-serve-submit-" + kind + ".json")
                payload = receipt.read_text()
                record = json.loads(payload)
                self.assertEqual(record["status"], "submitted")
                self.assertEqual(record["job_id"], "9999999")
                self.assertIsNone(record["dependency_afterany_job_id"])
                self.assertFalse(any(arg.startswith("--dependency") for arg in submit))
                for private in ("fixture-node", "fixture-account", "fixture@example.invalid", "private-cluster", temp):
                    self.assertNotIn(private, payload)

    def test_second_kind_waits_for_first_to_end_even_on_failure(self):
        for first, second in (("hnsw", "ivfpq"), ("ivfpq", "hnsw")):
            with self.subTest(first=first), tempfile.TemporaryDirectory() as temp:
                root = submission_root(temp)
                SUBMIT["submit"](root, first, "fixture-account", "fixture@example.invalid", FakeSlurm(job="9999998\n"))
                runner = FakeSlurm()
                SUBMIT["submit"](root, second, "fixture-account", "fixture@example.invalid", runner)
                self.assertIn("--dependency=afterany:9999998", runner.calls[1][0])
                receipt = root / "results/task5" / ("ann-serve-submit-" + second + ".json")
                self.assertEqual(json.loads(receipt.read_text())["dependency_afterany_job_id"], "9999998")

    def test_unconfirmed_or_mismatched_other_receipt_refuses_before_slurm(self):
        mutations = [{"status": value} for value in ("submitting", "submission_failed_or_unknown", "failed")]
        mutations += [{"job_id": value} for value in ("", "0", "123;cluster", "123:456", 123)]
        mutations += [{"index_kind": "ivfpq"}, {"exact_reference_job": "wrong"}, {"wrapper_sha256": "wrong"}]
        for mutation in mutations:
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temp:
                root = submission_root(temp)
                record = {"status": "submitted", "index_kind": "hnsw", "exact_reference_job": "7164446",
                          "wrapper_sha256": hashlib.sha256((root / "task5_ann_serve_full.sbatch").read_bytes()).hexdigest(),
                          "job_id": "9999998"}
                record.update(mutation)
                (root / "results/task5/ann-serve-submit-hnsw.json").write_text(json.dumps(record))
                runner = FakeSlurm()
                with self.assertRaises(ValueError):
                    SUBMIT["submit"](root, "ivfpq", "fixture-account", "fixture@example.invalid", runner)
                self.assertEqual(runner.calls, [])
                self.assertFalse((root / "results/task5/ann-serve-submit-ivfpq.json").exists())

    def test_other_submission_appearing_during_accounting_prevents_overlap(self):
        with tempfile.TemporaryDirectory() as temp:
            root = submission_root(temp)
            runner = FakeSlurm()
            def racing_runner(command, **kwargs):
                if command[0] == "sacct":
                    (root / "results/task5/ann-serve-submit-hnsw.json").write_text('{"status":"submitting"}')
                return runner(command, **kwargs)
            with self.assertRaisesRegex(RuntimeError, "not confirmed"):
                SUBMIT["submit"](root, "ivfpq", "fixture-account", "fixture@example.invalid", racing_runner)
            self.assertEqual(len(runner.calls), 1)
            receipt = json.loads((root / "results/task5/ann-serve-submit-ivfpq.json").read_text())
            self.assertEqual(receipt["status"], "submission_failed_or_unknown")

    def test_bad_exact_accounting_stops_before_submission(self):
        invalid = ["", "7164446|FAILED|0:0|1|fixture-node\n", "7164446|COMPLETED|1:0|1|fixture-node\n",
                   "7164446|COMPLETED|0:0|2|fixture-node\n", "7164447|COMPLETED|0:0|1|fixture-node\n",
                   "7164446|COMPLETED|0:0|1|node[1-2]\n", "7164446|COMPLETED|0:0|1|node1,node2\n",
                   "7164446|COMPLETED|0:0|1|(null)\n", "7164446|COMPLETED|0:0|1|None\n",
                   "7164446|COMPLETED|0:0|1|node;cmd\n", "7164446|COMPLETED|0:0|1|--bad\n",
                   "7164446|COMPLETED|0:0|1|node\n7164446.batch|COMPLETED|0:0|1|node\n"]
        for row in invalid:
            with self.subTest(row=row), tempfile.TemporaryDirectory() as temp:
                root, runner = submission_root(temp), FakeSlurm(row=row)
                with self.assertRaises(ValueError):
                    SUBMIT["submit"](root, "hnsw", "fixture-account", "fixture@example.invalid", runner)
                self.assertEqual(len(runner.calls), 1)
                self.assertEqual(list((root / "results/task5").iterdir()), [])

    def test_duplicate_receipt_or_output_refuses_without_slurm(self):
        for existing in ("ann-serve-submit-hnsw.json", "ann-serve-full-hnsw-9999999"):
            with self.subTest(existing=existing), tempfile.TemporaryDirectory() as temp:
                root, runner = submission_root(temp), FakeSlurm()
                path = root / "results/task5" / existing
                path.write_text("preserve evidence")
                with self.assertRaisesRegex(ValueError, "already exists"):
                    SUBMIT["submit"](root, "hnsw", "fixture-account", "fixture@example.invalid", runner)
                self.assertEqual(runner.calls, [])
                self.assertEqual(path.read_text(), "preserve evidence")

    def test_failed_or_ambiguous_submission_keeps_receipt_and_private_diagnostics(self):
        for runner in (FakeSlurm(job="unexpected Slurm output"), FakeSlurm(failure=
                       subprocess.CalledProcessError(1, "sbatch", output="", stderr="private account detail")),
                       FakeSlurm(failure=subprocess.TimeoutExpired("sbatch", 30, output=b"pending private output"))):
            with tempfile.TemporaryDirectory() as temp:
                root = submission_root(temp)
                with self.assertRaisesRegex(RuntimeError, "not confirmed"):
                    SUBMIT["submit"](root, "hnsw", "fixture-account", "fixture@example.invalid", runner)
                receipt = root / "results/task5/ann-serve-submit-hnsw.json"
                self.assertEqual(json.loads(receipt.read_text())["status"], "submission_failed_or_unknown")
                self.assertNotIn("private account detail", receipt.read_text())
                self.assertTrue((root / "task5-ann-serve-submit-hnsw-private-error.log").is_file())
                fresh = FakeSlurm()
                with self.assertRaises(ValueError):
                    SUBMIT["submit"](root, "hnsw", "fixture-account", "fixture@example.invalid", fresh)
                self.assertEqual(fresh.calls, [])

    def test_invalid_kind_or_private_arguments_do_not_contact_slurm(self):
        for args in (("flat", "fixture-account", "fixture@example.invalid"),
                     ("hnsw", "--account=bad", "fixture@example.invalid"),
                     ("ivfpq", "fixture-account", "not-an-email"),
                     ("hnsw", "fixture-account", "first@example.invalid,second@example.invalid")):
            with tempfile.TemporaryDirectory() as temp:
                runner = FakeSlurm()
                with self.assertRaises(ValueError):
                    SUBMIT["submit"](submission_root(temp), *args, runner=runner)
                self.assertEqual(runner.calls, [])

    def test_command_line_uses_verified_python_and_private_file_permissions(self):
        with tempfile.TemporaryDirectory() as temp:
            root = submission_root(temp)
            (root / "env/bin").mkdir(parents=True)
            (root / "env/bin/python").symlink_to(sys.executable)
            binary = root / "bin"
            binary.mkdir()
            for name, stdout in (("sacct", "7164446|COMPLETED|0:0|1|fixture-node"), ("sbatch", "9999999")):
                path = binary / name
                path.write_text("#!/bin/sh\nprintf '%s\\n' '" + stdout + "'\n")
                path.chmod(0o700)
            environment = dict(os.environ, GEO_TASK5_ROOT=str(root), PATH=str(binary) + os.pathsep + os.environ["PATH"])
            result = subprocess.run(["bash", str(LAUNCHER), "ivfpq", "fixture-account", "fixture@example.invalid"],
                                    env=environment, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Submitted ivfpq serving job 9999999", result.stdout)
            self.assertNotIn("fixture-node", result.stdout + result.stderr)
            receipt = root / "results/task5/ann-serve-submit-ivfpq.json"
            self.assertEqual(receipt.stat().st_mode & 0o777, 0o600)


class WrapperTests(unittest.TestCase):
    def test_embedded_helper_exact_bytes_python39_and_shell_syntax(self):
        blocks = python_blocks(WRAPPER.read_text())
        self.assertEqual(set(blocks), {"FROZEN_SOURCES_PY", "ANN_SERVE_PY", "COMPLETE_PY"})
        self.assertEqual(blocks["ANN_SERVE_PY"] + "\n", (SCRIPTS / "task5_ann_serve_full.py").read_text())
        for path in (WRAPPER, LAUNCHER):
            for name, code in python_blocks(path.read_text()).items():
                with self.subTest(name=name):
                    ast.parse(code, feature_version=(3, 9))
            subprocess.run(["bash", "-n", str(path)], check=True)

    def test_direct_and_sourced_guards_never_create_output(self):
        with tempfile.TemporaryDirectory() as temp:
            environment = {key: value for key, value in os.environ.items() if key != "SLURM_JOB_ID"}
            environment["GEO_TASK5_ROOT"] = temp
            direct = subprocess.run(["bash", str(WRAPPER), "hnsw"], env=environment, capture_output=True, text=True)
            self.assertEqual(direct.returncode, 1)
            for path in (WRAPPER, LAUNCHER):
                sourced = subprocess.run(["bash", "-c", 'source "$1"; status=$?; echo "source-status=$status"',
                                          "test", str(path)], env=environment, capture_output=True, text=True)
                self.assertEqual(sourced.returncode, 0)
                self.assertIn("source-status=1", sourced.stdout)
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_resource_guards_reject_wrong_cpu_and_memory_before_writes(self):
        for cpus, memory, kind in (("8", "98304", "hnsw"), ("16", "65536", "hnsw"),
                                    ("16", "32000", "ivfpq"), ("16", "", "ivfpq")):
            with self.subTest(cpus=cpus, memory=memory, kind=kind), tempfile.TemporaryDirectory() as temp:
                environment = dict(os.environ, GEO_TASK5_ROOT=temp, SLURM_JOB_ID="9999999",
                                   SLURM_CPUS_PER_TASK=cpus, SLURM_MEM_PER_NODE=memory)
                result = subprocess.run(["bash", str(WRAPPER), kind], env=environment, capture_output=True, text=True)
                self.assertEqual(result.returncode, 1)
                self.assertIn("Expected 16 CPUs", result.stdout)
                self.assertEqual(list(Path(temp).iterdir()), [])

    def test_frozen_copy_checks_all_bytes_before_writing_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temp:
            source, out = Path(temp) / "source", Path(temp) / "out"
            source.mkdir()
            out.mkdir()
            expected = {}
            for name in FROZEN["EXPECTED_SOURCES"]:
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("frozen fixture " + name)
                expected[name] = hashlib.sha256(path.read_bytes()).hexdigest()
            summary = b'{"frozen_coverage_applicable":false}\n'
            summary_hash = hashlib.sha256(summary).hexdigest()
            (source / "summary.json").write_bytes(summary)
            (source / "completed.txt").write_text("TASK5 FULL EXACT MEASUREMENTS COMPLETE\n")
            (source / "completion.json").write_text(json.dumps({"measurement_complete": True,
                "repeated_shape_consistent": True, "summary_sha256": summary_hash}))
            corrupt = source / "task5_exact_full.py"
            original = corrupt.read_bytes()
            corrupt.write_bytes(b"unexpected change")
            with self.assertRaisesRegex(ValueError, "checksum differs"):
                FROZEN["copy_frozen_sources"](source, out, expected, summary_hash)
            self.assertEqual(list(out.iterdir()), [])
            corrupt.write_bytes(original)
            FROZEN["copy_frozen_sources"](source, out, expected, summary_hash)
            self.assertEqual({str(path.relative_to(out)) for path in out.rglob("*.py")}, set(expected))
            for name in expected:
                self.assertEqual((out / name).read_bytes(), (source / name).read_bytes())
            with self.assertRaises(FileExistsError):
                FROZEN["copy_frozen_sources"](source, out, expected, summary_hash)

    def test_invalid_exact_receipt_and_source_symlinks_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            source, out = Path(temp) / "source", Path(temp) / "out"
            source.mkdir()
            out.mkdir()
            (source / "completion.json").write_text('{"measurement_complete":false}')
            with self.assertRaisesRegex(ValueError, "completion/summary"):
                FROZEN["copy_frozen_sources"](source, out)
            (source / "link.py").symlink_to(source / "completion.json")
            with self.assertRaisesRegex(ValueError, "regular frozen"):
                FROZEN["checked_bytes"](source / "link.py")
            self.assertEqual(list(out.iterdir()), [])

    def test_completion_requires_matching_kind_summary_and_nonoverwrite(self):
        code = python_blocks(WRAPPER.read_text())["COMPLETE_PY"]
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            summary = b'{"status":"passed"}\n'
            (out / "summary.json").write_bytes(summary)
            completion = {"measurement_complete": True, "kind": "hnsw",
                          "summary_sha256": hashlib.sha256(summary).hexdigest()}
            for change in ({"measurement_complete": False}, {"kind": "ivfpq"}, {"summary_sha256": "wrong"}):
                (out / "completion.json").write_text(json.dumps(dict(completion, **change)))
                with patch("sys.argv", ["complete", temp, "hnsw"]), self.assertRaises(RuntimeError):
                    exec(compile(code, "complete", "exec"), {})
                self.assertFalse((out / "completed.txt").exists())
            (out / "completion.json").write_text(json.dumps(completion))
            with patch("sys.argv", ["complete", temp, "hnsw"]):
                exec(compile(code, "complete", "exec"), {})
            self.assertEqual((out / "completed.txt").read_text(), "TASK5 FULL ANN SERVING COMPLETE hnsw\n")
            with patch("sys.argv", ["complete", temp, "hnsw"]), self.assertRaises(FileExistsError):
                exec(compile(code, "complete", "exec"), {})

    def test_cpu_only_snapshot_execution_and_private_settings(self):
        text = WRAPPER.read_text()
        shell = text.split("<<'ANN_SERVE_PY'", 1)[0]
        for setting in ("--cpus-per-task=16", "--mem=96G", "--time=08:00:00", "--mail-type=BEGIN,END,FAIL",
                        'mkdir "$GEO_T5_OUT"', "umask 077", 'CUDA_VISIBLE_DEVICES=""',
                        '"$GEO_T5_PYTHON" -I -B - "$GEO_T5_EXACT"', "OPENBLAS_NUM_THREADS=1"):
            self.assertIn(setting, shell)
        self.assertNotIn('mkdir -p "$GEO_T5_OUT"', shell)
        self.assertNotRegex(text, r"#SBATCH --(?:account|mail-user|nodelist)=")
        self.assertNotIn("--gres=", text)
        self.assertNotIn("pip install", text)
        self.assertNotIn("git pull", text)
        self.assertNotIn("git checkout", text)
        self.assertIn('"$GEO_T5_PYTHON" -B "$GEO_T5_OUT/task5_ann_serve_full.py"', text)
        self.assertEqual(len(FROZEN["EXPECTED_SOURCES"]), 10)


if __name__ == "__main__":
    unittest.main()
