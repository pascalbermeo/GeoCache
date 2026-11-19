"""CPU-only tests for the standalone wrapper and conservative telemetry joins."""
import ast
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import types
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts/pace/task5"
WRAPPER = SCRIPTS / "task5_vlm_full.sbatch"
SPEC = importlib.util.spec_from_file_location("task5_full_monitor", SCRIPTS / "task5_vlm_full_monitor.py")
monitor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(monitor)


def python_blocks(text):
    return {match.group(1): match.group(2) for match in
            re.finditer(r"<<'([A-Z_]+_PY)'\n(.*?)\n\1(?:\n|$)", text, re.S)}


def event_rows():
    return [{"event": name, "relative_s": value} for name, value in
            (("preflight_start", 0), ("preflight_end", .1), ("validation_start", .1),
             ("validation_end", .2), ("server_launch", 1), ("server_ready", 3),
             ("client_start", 4), ("client_end", 10))]


def group(start, end, phase="measured", condition_id=1, repeat=0):
    return {"group_start_s": start, "group_end_s": end, "phase": phase,
            "condition_id": condition_id, "dataset": "im2gps3k", "workload": "baseline",
            "repeat": repeat, "client_group_size": 64}


def sample(start, end, used=40000, rss=1000):
    return {"sample_start_s": start, "sample_end_s": end, "sample_wall_s": end - start,
            "gpu": {"memory_used_mib": used, "memory_total_mib": 46068},
            "server_process_count": 2, "server_tree_rss_sum_bytes": rss}


class WrapperTests(unittest.TestCase):
    def test_standalone_python_matches_tested_modules_and_39_grammar(self):
        text = WRAPPER.read_text()
        blocks = python_blocks(text)
        self.assertEqual(set(blocks), {"CLIENT_PY", "MONITOR_PY", "CLIENT_RUNTIME_PY",
                                       "SERVER_RUNTIME_PY", "SETTINGS_PY", "COMPLETE_PY"})
        self.assertEqual(blocks["CLIENT_PY"] + "\n", (SCRIPTS / "task5_vlm_full_client.py").read_text())
        self.assertEqual(blocks["MONITOR_PY"] + "\n", (SCRIPTS / "task5_vlm_full_monitor.py").read_text())
        for name, source in blocks.items():
            with self.subTest(name=name):
                ast.parse(source, feature_version=(3, 9))
        subprocess.run(["bash", "-n", str(WRAPPER)], check=True)

    def test_direct_and_sourced_guards_do_not_write(self):
        with tempfile.TemporaryDirectory() as temp:
            env = {key: value for key, value in os.environ.items() if key != "SLURM_JOB_ID"}
            env["GEO_TASK5_ROOT"] = temp
            direct = subprocess.run(["bash", str(WRAPPER)], env=env, capture_output=True, text=True)
            self.assertEqual(direct.returncode, 1)
            self.assertIn("Submit with sbatch", direct.stdout)
            sourced = subprocess.run(["bash", "-c", 'source "$1"; status=$?; echo "source-status=$status"',
                                      "test", str(WRAPPER)], env=env, capture_output=True, text=True)
            self.assertEqual(sourced.returncode, 0)
            self.assertIn("source-status=1", sourced.stdout)
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_frozen_settings_and_privacy_guards(self):
        text = WRAPPER.read_text()
        header = text.split("cat >", 1)[0]
        for setting in ("--gres=gpu:a40:1", "--cpus-per-task=8", "--mem=48G", "--time=06:00:00",
                        "--mail-type=BEGIN,END,FAIL", "GEO_T5_BASE=e491aaf5a466e613f0843c33d5b276bd1029dbb8"):
            self.assertIn(setting, header)
        self.assertNotRegex(text, r"#SBATCH --(?:account|mail-user)=")
        self.assertNotRegex(text, r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
        for setting in ("--dtype bfloat16 --max-model-len 4096 --max-num-seqs 12",
                        "--max-num-batched-tokens 8192 --gpu-memory-utilization 0.86",
                        "--generation-config vllm --enforce-eager",
                        "--no-enable-prefix-caching --mm-processor-cache-gb 0",
                        "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b",
                        'version("vllm") != "0.11.2"', '"2.9.0"',
                        'show "$GEO_T5_BASE:$file"', 'show "$GEO_T5_BASE:scripts/pace/checksums.sha256"'):
            self.assertIn(setting, text)
        self.assertNotIn('"gpu_uuid":', text)
        self.assertNotIn('"pid":', text)
        self.assertNotIn('time.time_ns()', text)
        self.assertNotIn('lscpu >', text)
        self.assertNotIn('model-setup-manifest.json', text)
        self.assertNotIn('checkout-head.txt', text)
        self.assertNotIn('embed-full-', text)
        self.assertNotIn('embed-pilot-', text)
        self.assertNotIn('--dependency', text)
        self.assertIn('mkdir "$GEO_T5_OUT"', text)
        self.assertNotIn('mkdir -p "$GEO_T5_OUT"', text)
        self.assertIn('umask 077', text)
        self.assertLess(text.index('"$GEO_T5_OUT" preflight'), text.index('GEO_T5_GPU_UUID=$('))
        self.assertLess(text.index('"$GEO_T5_OUT" preflight'), text.index('record_event server_launch'))
        self.assertIn('summary.get("status") != "passed" or memory.get("status") != "passed"', text)
        self.assertLess(text.index('record_event health_passed'), text.index('TASK5 FULL VLM COMPLETE'))
        self.assertIn('for _ in {1..10}', text)
        self.assertIn('for _ in {1..15}', text)

    def test_completion_gate_rejects_unclean_and_never_overwrites(self):
        source = python_blocks(WRAPPER.read_text())["COMPLETE_PY"]
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            (out / "summary.json").write_text('{"status":"failed"}')
            (out / "memory-summary.json").write_text('{"status":"passed"}')
            with patch("sys.argv", ["complete", temp, "1"]), self.assertRaises(RuntimeError):
                exec(compile(source, "completion", "exec"), {})
            self.assertFalse((out / "completed.txt").exists())
            (out / "summary.json").write_text('{"status":"passed"}')
            with patch("sys.argv", ["complete", temp, "1"]):
                exec(compile(source, "completion", "exec"), {})
            self.assertEqual((out / "completed.txt").read_text(), "TASK5 FULL VLM COMPLETE\n")
            with patch("sys.argv", ["complete", temp, "1"]), self.assertRaises(FileExistsError):
                exec(compile(source, "completion", "exec"), {})


class MonitorTests(unittest.TestCase):
    def test_tree_rss_counts_each_pid_once_and_omits_identifiers(self):
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp)
            for pid, rss, children in ((1234, 10, "4567 4567"), (4567, 20, "1234 9999")):
                folder = proc / str(pid)
                (folder / "task" / str(pid)).mkdir(parents=True)
                (folder / "status").write_text("Name:\tprivate-server-name\nVmRSS:\t%d kB\n" % rss)
                (folder / "task" / str(pid) / "children").write_text(children)
            result = monitor.server_memory(1234, proc)
            self.assertEqual(result, {"server_tree_rss_sum_bytes": 30 * 1024, "server_process_count": 2})
            self.assertNotIn("1234", json.dumps(result))
            self.assertNotIn("private", json.dumps(result))
            self.assertEqual(monitor.server_memory(8888, proc)["server_process_count"], 0)

    def test_gpu_uuid_selects_physical_device_without_writing_uuid(self):
        calls = []
        def runner(command, **kwargs):
            calls.append(command)
            return types.SimpleNamespace(returncode=0, stdout="GPU-private-allocated, 40000, 46068, 99, N/A\n")
        result = monitor.gpu_sample("GPU-private-allocated", runner)
        self.assertEqual(calls[0][1:3], ["-i", "GPU-private-allocated"])
        self.assertEqual(result["memory_used_mib"], 40000)
        self.assertIsNone(result["utilization_memory_percent"])
        self.assertNotIn("private", json.dumps(result))
        self.assertNotIn("uuid", json.dumps(result))
        with self.assertRaises(ValueError):
            monitor.gpu_sample("GPU-wrong-device", runner)

    def test_bad_gpu_telemetry_fails_closed(self):
        for stdout in ("", "GPU-x, 1, 2, 3, 4\nGPU-x, 1, 2, 3, 4\n",
                       "GPU-x, nan, 46068, 0, 0", "GPU-x, 2, 1, 0, 0",
                       "GPU-x, 1, 2, 101, 0"):
            with self.subTest(stdout=stdout), self.assertRaises(ValueError):
                monitor.gpu_sample("GPU-x", lambda *a, **k: types.SimpleNamespace(returncode=0, stdout=stdout))
        with self.assertRaises(RuntimeError):
            monitor.gpu_sample("GPU-x", lambda *a, **k: types.SimpleNamespace(returncode=1, stdout="private message"))

    def test_relative_sample_errors_are_redacted(self):
        clock = iter([5_000_000_000, 5_250_000_000])
        def fail(*args, **kwargs):
            raise subprocess.TimeoutExpired(["nvidia-smi", "GPU-private"], 5)
        with tempfile.TemporaryDirectory() as temp:
            record = monitor.sample(1234, "GPU-private", 4_000_000_000,
                                    Path(temp), fail, lambda: next(clock))
        self.assertEqual(record["sample_start_s"], 1)
        self.assertEqual(record["sample_end_s"], 1.25)
        self.assertEqual(record["gpu_error_class"], "TimeoutExpired")
        self.assertNotIn("private", json.dumps(record))
        self.assertNotIn("1234", json.dumps(record))
        self.assertNotIn("unix", json.dumps(record))
        self.assertNotIn("monotonic", json.dumps(record))
        with self.assertRaises(ValueError):
            monitor.relative_s(10, lambda: 9)

    def test_full_interval_join_marks_boundary_samples_unaligned(self):
        groups = [group(4, 5), group(5.5, 7, "warmup"), group(7, 9.9)]
        samples = [sample(1.1, 2, 30000), sample(3, 4), sample(4.1, 4.9, 39000),
                   sample(4.9, 5.6, 45000), sample(5.6, 6, 41000),
                   sample(7.1, 7.5, 42000), sample(9.9, 10, 44000)]
        result = monitor.summarize_records(samples, groups, event_rows())
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["all_samples"]["max_sampled_gpu_device_memory_used_mib"], 45000)
        self.assertEqual(result["server_startup"]["max_sampled_gpu_device_memory_used_mib"], 30000)
        self.assertEqual(result["group_phase_sample_counts"], {"warmup": 1, "measured": 2})
        self.assertEqual(result["samples_unaligned_to_groups"], 4)
        measured = next(cell for cell in result["cells"] if cell["phase"] == "measured")
        self.assertEqual(measured["max_sampled_gpu_device_memory_used_mib"], 42000)
        self.assertEqual(measured["groups"], 2)
        self.assertEqual(measured["groups_with_contained_samples"], 2)
        self.assertTrue(any("shared pages" in value for value in result["limits"]))
        self.assertTrue(any("Allocated GPU" in value for value in result["limits"]))

    def test_unsampled_cells_are_null_not_zero_and_errors_fail(self):
        result = monitor.summarize_records([sample(4.1, 4.9)],
                    [group(4, 5), group(6, 6.1, condition_id=2)], event_rows())
        self.assertEqual(result["status"], "passed")
        cell = next(cell for cell in result["cells"] if cell["condition_id"] == 2)
        self.assertEqual(cell["groups_with_contained_samples"], 0)
        self.assertIsNone(cell["max_sampled_gpu_device_memory_used_mib"])
        self.assertIsNone(cell["max_sampled_server_tree_rss_sum_bytes"])
        error = sample(6, 6.1)
        del error["gpu"]
        error["gpu_error_class"] = "RuntimeError"
        result = monitor.summarize_records([sample(4.1, 4.9), error], [group(4, 5)], event_rows())
        self.assertEqual(result["status"], "incomplete")

    def test_reject_overlapping_or_out_of_window_groups(self):
        for groups in ([group(4, 6), group(5, 7)], [group(3, 5)], [group(9, 11)]):
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                monitor.summarize_records([], groups, event_rows())
        with self.assertRaises(ValueError):
            monitor.summarize_records([], [], event_rows() + [event_rows()[0]])

    def test_incremental_monitor_and_summary_preserve_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            def collect(*args):
                (out / "monitor.stop").touch()
                return sample(4.1, 4.9)
            with patch.object(monitor, "sample", side_effect=collect), patch.object(monitor.time, "sleep"):
                monitor.monitor(out, 1234, "GPU-private", 1)
            self.assertEqual(len(monitor.read_jsonl(out / "memory-samples.jsonl")), 1)
            self.assertEqual(json.loads((out / "memory-monitor-finished.json").read_text())["status"], "stopped_cleanly")
            (out / "events.jsonl").write_text("".join(json.dumps(row) + "\n" for row in event_rows()))
            (out / "groups.jsonl").write_text(json.dumps(group(4, 5)) + "\n")
            result = monitor.summarize(out)
            self.assertEqual(result["status"], "passed")
            startup = json.loads((out / "startup.json").read_text())
            self.assertEqual(startup["server_ready_wall_s"], 2)
            self.assertEqual(startup["model_environment_validation_wall_s"], .1)
            with self.assertRaises(FileExistsError):
                monitor.monitor(out, 1234, "GPU-private", 1)
            with self.assertRaises(FileExistsError):
                monitor.summarize(out)
            self.assertEqual(len(monitor.read_jsonl(out / "memory-samples.jsonl")), 1)

    def test_events_relative_only_and_unknown_names_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            monitor.event(out, 5_000_000_000, "server_launch", lambda: 7_000_000_000)
            self.assertEqual(monitor.read_jsonl(out / "events.jsonl"),
                             [{"event": "server_launch", "relative_s": 2}])
            with self.assertRaises(ValueError):
                monitor.event(out, 1, "private-host")


if __name__ == "__main__":
    unittest.main()
