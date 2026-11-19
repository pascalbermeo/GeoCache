"""Full VLM timing fixtures; no network, vLLM, GPU or production image inference.

The tests exercise scientific pairing/provenance and failure preservation with
real small images, while the existing Task 2 client builds the actual payload.
"""
import ast
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from threading import Event, Lock
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

try:
    from PIL import Image
except ImportError:
    raise unittest.SkipTest("Full VLM client fixtures require Pillow")

from geocache.contracts import Query
from geocache.vlm.client import VisionClient


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/pace/task5/task5_vlm_full_client.py"


def load_helper():
    spec = importlib.util.spec_from_file_location("full_vlm_fixture", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def response(content='{"latitude":10,"longitude":20}', finish="stop", usage=True):
    body = {"choices": [{"finish_reason": finish, "message": {"content": content}}]}
    if usage:
        body["usage"] = {"prompt_tokens": 100, "completion_tokens": 10}
    return io.BytesIO(json.dumps(body).encode())


class RecordingTransport:
    def __init__(self, answer=None, delay=0):
        self.answer = answer or (lambda index: response())
        self.delay = delay
        self.lock = Lock()
        self.payloads = []
        self.active = 0
        self.peak = 0

    def __call__(self, request, timeout):
        with self.lock:
            index = len(self.payloads)
            self.payloads.append(json.loads(request.data))
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            if self.delay:
                time.sleep(self.delay)
            return self.answer(index)
        finally:
            with self.lock:
                self.active -= 1


class FullVLMTimingTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.out = self.root / "results/task5/vlm-full-fixture"
        self.out.mkdir(parents=True)
        self.helper = load_helper()

    def make_input_files(self, count=12):
        """Build immutable-order image/route records without using production data."""
        files = {}
        for dataset, workload in (("im2gps3k", "im2gps3k"),
                                  ("yfcc4k", "yfcc4k_photographer_removed")):
            photos = self.root / "data/task4-images-7147482" / dataset
            photos.mkdir(parents=True)
            names = ["query-{:03d}.png".format(index) for index in range(count)]
            for index, name in enumerate(names):
                Image.new("RGB", (8, 6), (index, 50, 120)).save(photos / name)
            manifest = self.root / "data/g3" / (dataset + "_places365.csv")
            manifest.parent.mkdir(parents=True, exist_ok=True)
            with manifest.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=["IMG_ID"])
                writer.writeheader()
                writer.writerows({"IMG_ID": name} for name in names)
            records = []
            for index, name in enumerate(names):
                accepted = index % 2 == 0
                records.append({"query_id": name, "dataset": dataset,
                    "photographer": "fixture-photographer-" + str(index),
                    "route": "retrieval" if accepted else "vlm",
                    "score": 9.0 if accepted else 1.0, "threshold": 7.0,
                    "run_id": "fixture-run", "spec_id": "fixture-spec",
                    "model_id": "fixture-model", "policy_id": "fixture-policy",
                    "vlm": {"gps": [10, 20], "error": None, "attempts": 1,
                            "finish_reason": "stop"}})
            path = self.root / "results/task4" / ("full-" + workload + "-fixture") / "results/evaluation/records.jsonl"
            path.parent.mkdir(parents=True)
            path.write_text("".join(json.dumps(row) + "\n" for row in records))
            files[dataset] = {"manifest": manifest, "records": path, "rows": records,
                              "names": names, "workload": workload, "photos": photos}
        self.inputs = files
        return files

    def json_lines(self, name):
        return [json.loads(line) for line in (self.out / name).read_text().splitlines()]

    def factory(self, transport):
        return lambda base: self.helper.TimedVisionClient(base, transport=transport)

    def fixture_sources(self, count=12):
        files = self.make_input_files(count)
        sources = {}
        receipt = {"manifests_sha256": {}, "archives_sha256": {}}
        for dataset, data in files.items():
            archive_sha = hashlib.sha256(dataset.encode()).hexdigest()
            sources[dataset] = {
                "workload": data["workload"], "count": len(data["names"]),
                "escalated_count": sum(row["route"] == "vlm" for row in data["rows"]),
                "records": str(data["records"].relative_to(self.root)),
                "records_sha256": sha(data["records"]),
                "manifest": str(data["manifest"].relative_to(self.root)),
                "manifest_sha256": sha(data["manifest"]), "archive_sha256": archive_sha,
            }
            receipt[dataset] = count
            receipt["manifests_sha256"][dataset] = sha(data["manifest"])
            receipt["archives_sha256"][dataset] = archive_sha
        (self.root / self.helper.IMAGES_RELATIVE / "verified.json").write_text(json.dumps(receipt))
        return sources

    def prepare(self, count=12, sample_count=8):
        sources = self.fixture_sources(count)
        with redirect_stdout(io.StringIO()):
            receipt = self.helper.preflight(self.root, self.out, sources=sources,
                                            sample_count=sample_count)
        self.selection = json.loads((self.out / "selection.json").read_text())
        return receipt

    def execute(self, transport, **kwargs):
        with redirect_stdout(io.StringIO()):
            return self.helper.run(self.root, self.out, "http://localhost:1/v1",
                                   factory=self.factory(transport),
                                   check_health=kwargs.pop("check_health", lambda base: True), **kwargs)

    def request_once(self, transport):
        if not hasattr(self, "selection"):
            self.prepare()
        item = self.selection["datasets"]["im2gps3k"]["images"][0]
        gate = Event()
        gate.set()
        return self.helper.one_request(self.root, "im2gps3k", item,
                                      "http://localhost:1/v1", gate, time.perf_counter(),
                                      time.monotonic_ns(), self.factory(transport))

    def test_python39_grammar_and_no_literal_private_settings(self):
        source = SCRIPT.read_text()
        ast.parse(source, feature_version=(3, 9))
        self.assertNotRegex(source, r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
        self.assertNotIn("/home/", source)
        self.assertNotIn("--mail-user=", source)

    def test_timed_client_preserves_task2_payload_and_strips_image_metadata(self):
        path = self.root / "not-for-model.jpg"
        exif = Image.Exif()
        exif[270] = "private-image-description"
        exif[274] = 6
        Image.new("RGB", (1600, 800), "red").save(path, exif=exif)
        query = Query(path.name, "not-for-model-photographer", str(path))
        transport = RecordingTransport()
        baseline = VisionClient("http://localhost:1/v1", self.helper.MODEL,
                                profile="task2", transport=transport)
        timing = self.helper.TimedVisionClient("http://localhost:1/v1", transport=transport)
        self.assertEqual(baseline.request_settings(), timing.request_settings())
        self.assertEqual(baseline.predict(query).gps, timing.predict(query).gps)
        self.assertEqual(transport.payloads[0], transport.payloads[1])
        text = json.dumps(transport.payloads[1])
        self.assertNotIn("not-for-model", text)
        self.assertNotIn("private-image-description", text)
        encoded = transport.payloads[1]["messages"][0]["content"][0]["image_url"]["url"]
        with Image.open(io.BytesIO(base64.b64decode(encoded.split(",", 1)[1]))) as image:
            self.assertEqual(image.size, (512, 1024))
            self.assertEqual(image.mode, "RGB")
            self.assertEqual(len(image.getexif()), 0)
        self.assertGreaterEqual(timing.payload_s, 0)

    def test_fixed_selection_matches_embedding_order_and_nested_routes(self):
        receipt = self.prepare()
        self.assertFalse(self.selection["selection_uses_truth_or_route"])
        self.assertEqual(len(receipt["condition_plan"]), 112)
        self.assertEqual(receipt["concurrency_caps"], [1, 2, 4, 8, 16, 32, 64])
        for dataset, data in self.selection["datasets"].items():
            names = self.inputs[dataset]["names"]
            expected = sorted(names, key=lambda name: (hashlib.sha256(
                ("20261118\n" + dataset + "\n" + name).encode()).hexdigest(), name))[:8]
            self.assertEqual([item["filename"] for item in data["images"]], expected)
            self.assertEqual(len(set(expected)), 8)
            self.assertEqual(data["sample_count"], 8)
            self.assertEqual(data["sample_escalated_count"],
                             sum(item["frozen_route"] == "vlm" for item in data["images"]))
            orders = []
            for repeat in range(4):
                baseline = self.helper.ordered_images(self.selection, dataset, "baseline", repeat)
                escalated = self.helper.ordered_images(self.selection, dataset, "escalated", repeat)
                self.assertEqual(escalated, [item for item in baseline if item["frozen_route"] == "vlm"])
                self.assertEqual(set(item["filename"] for item in baseline), set(expected))
                orders.append([item["filename"] for item in baseline])
            self.assertGreater(len(set(tuple(order) for order in orders)), 1)

    def test_full_study_plan_counts_and_per_repeat_concurrency_coverage(self):
        selection = {"datasets": {
            "im2gps3k": {"sample_count": 256, "sample_escalated_count": 212},
            "yfcc4k": {"sample_count": 256, "sample_escalated_count": 231},
        }}
        plan = self.helper.condition_plan(selection)
        self.assertEqual(len(plan), 112)
        self.assertEqual(sum(c["measured_requests_planned"] for c in plan), 26740)
        self.assertEqual(sum(c["warmup_requests_planned"] for c in plan), 4064)
        self.assertEqual(sum(c["measured_groups_planned"] for c in plan), 7600)
        orders = []
        for repeat in range(4):
            conditions = [c for c in plan if c["repeat"] == repeat]
            keys = [(c["dataset"], c["workload"], c["client_group_size"]) for c in conditions]
            self.assertEqual(len(set(keys)), 28)
            orders.append(tuple(keys))
        self.assertEqual(len(set(orders)), 4)
        for dataset in selection["datasets"]:
            conditions = [c for c in plan if c["dataset"] == dataset and c["client_group_size"] == 64]
            baseline = [c for c in conditions if c["workload"] == "baseline"]
            escalated = [c for c in conditions if c["workload"] == "escalated"]
            self.assertEqual(sum(c["measured_requests_planned"] // 64 for c in baseline), 16)
            self.assertEqual(sum(c["measured_requests_planned"] // 64 for c in escalated), 12)
            self.assertEqual(sum(c["measured_requests_planned"] % 64 != 0 for c in escalated), 4)

    def test_preflight_rejects_existing_outputs_before_any_write(self):
        sources = self.fixture_sources()
        for name in ("selection.json", "client-preflight.json") + self.helper.OUTPUTS:
            with self.subTest(name=name):
                path = self.out / name
                path.write_text("untouched")
                with self.assertRaises(FileExistsError):
                    self.helper.preflight(self.root, self.out, sources=sources, sample_count=8)
                self.assertEqual(path.read_text(), "untouched")
                self.assertEqual(list(self.out.iterdir()), [path])
                path.unlink()

    def test_frozen_digest_order_cutoff_and_counts_are_enforced(self):
        sources = self.fixture_sources()
        original = json.loads(json.dumps(self.inputs["im2gps3k"]["rows"]))
        path = self.inputs["im2gps3k"]["records"]
        mutations = [
            ("order", lambda rows: rows.reverse()),
            ("route", lambda rows: rows[0].update(route="vlm")),
            ("dataset", lambda rows: rows[0].update(dataset="yfcc4k")),
            ("nonfinite", lambda rows: rows[0].update(score=float("nan"))),
            ("boolean", lambda rows: rows[0].update(threshold=True)),
            ("duplicate", lambda rows: rows[1].update(query_id=rows[0]["query_id"])),
            ("route_count", lambda rows: rows[0].update(route="vlm", score=1.0)),
        ]
        for name, mutate in mutations:
            with self.subTest(name=name):
                rows = json.loads(json.dumps(original))
                mutate(rows)
                path.write_text("".join(json.dumps(row) + "\n" for row in rows))
                sources["im2gps3k"]["records_sha256"] = sha(path)
                with self.assertRaises(ValueError):
                    self.helper.preflight(self.root, self.out, sources=sources, sample_count=8)
                self.assertEqual(list(self.out.iterdir()), [])
        path.write_text("changed without updating receipt")
        with self.assertRaisesRegex(RuntimeError, "identity changed"):
            self.helper.preflight(self.root, self.out, sources=sources, sample_count=8)

    def test_frozen_receipt_and_no_escalation_fail_without_resampling(self):
        sources = self.fixture_sources()
        receipt_path = self.root / self.helper.IMAGES_RELATIVE / "verified.json"
        original = receipt_path.read_text()
        receipt = json.loads(original)
        receipt["archives_sha256"]["im2gps3k"] = "wrong"
        receipt_path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(RuntimeError, "receipt differs"):
            self.helper.preflight(self.root, self.out, sources=sources, sample_count=8)
        receipt_path.write_text(original)
        rows = self.inputs["im2gps3k"]["rows"]
        for row in rows:
            row.update(route="retrieval", score=9.0)
        path = self.inputs["im2gps3k"]["records"]
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        sources["im2gps3k"].update(records_sha256=sha(path), escalated_count=0)
        with self.assertRaisesRegex(ValueError, "without resampling"):
            self.helper.preflight(self.root, self.out, sources=sources, sample_count=8)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_full_mocked_sweep_preserves_pairing_counts_and_timing_boundaries(self):
        receipt = self.prepare()
        hashes = {str(path): sha(path) for data in self.inputs.values()
                  for path in (data["records"], data["manifest"])}
        transport = RecordingTransport()
        summary = self.execute(transport, origin_ns=time.monotonic_ns() - 2_000_000_000)
        requests, groups, conditions = [self.json_lines(name) for name in
                                       ("requests.jsonl", "groups.jsonl", "conditions.jsonl")]
        self.assertEqual(summary["status"], "passed")
        self.assertTrue(summary["measurement_complete"])
        self.assertEqual(len(conditions), 112)
        self.assertEqual(len(transport.payloads), len(requests))
        self.assertEqual(len(requests), receipt["measured_requests_planned"] + receipt["warmup_requests_planned"])
        self.assertEqual(Counter(row["phase"] for row in requests),
                         {"measured": receipt["measured_requests_planned"],
                          "warmup": receipt["warmup_requests_planned"]})
        expected_conditions = {(dataset, lane, cap, repeat) for dataset in self.inputs
                               for lane in ("baseline", "escalated")
                               for cap in (1, 2, 4, 8, 16, 32, 64) for repeat in range(4)}
        self.assertEqual({(c["dataset"], c["workload"], c["client_group_size"], c["repeat"])
                          for c in conditions}, expected_conditions)
        self.assertGreaterEqual(summary["run_start_s"], 2.0)
        for group in groups:
            rows = [row for row in requests if row["group_id"] == group["group_id"]]
            self.assertEqual(len(rows), group["request_count"])
            self.assertLessEqual(len(rows), group["client_group_size"])
            self.assertEqual(group["full_group"], len(rows) == group["client_group_size"])
            self.assertAlmostEqual(group["amortized_group_wall_s_per_request"], group["group_wall_s"] / len(rows))
            for row in rows:
                self.assertLessEqual(group["group_start_s"], row["worker_start_s"])
                self.assertLessEqual(row["worker_start_s"], row["worker_end_s"])
                self.assertLessEqual(row["worker_end_s"], group["group_end_s"])
                self.assertGreaterEqual(row["payload_prepare_s"], 0)
                self.assertGreaterEqual(row["client_remainder_s"], 0)
                self.assertTrue(row["clean_timing"])
        for condition in conditions:
            rows = [r for r in requests if r["condition_id"] == condition["condition_id"] and r["phase"] == "measured"]
            chosen = self.helper.ordered_images(self.selection, condition["dataset"],
                                               condition["workload"], condition["repeat"])
            self.assertEqual([r["filename"] for r in rows], [item["filename"] for item in chosen])
            n, cap = len(rows), condition["client_group_size"]
            self.assertEqual(condition["full_groups"], n // cap)
            self.assertEqual(condition["partial_groups"], int(n % cap != 0))
            self.assertEqual(condition["total_prompt_tokens"], 100 * n)
            self.assertEqual(condition["total_completion_tokens"], 10 * n)
            self.assertEqual(condition["valid_responses"], n)
            self.assertAlmostEqual(condition["requests_per_s_all_outcomes"], n / condition["sum_group_wall_s"])
        self.assertEqual(len(summary["paired_workloads"]), 14)
        for pair in summary["paired_workloads"]:
            self.assertTrue(pair["matched_workloads_complete"])
            self.assertFalse(pair["equal_vlm_cost_assumed"])
            self.assertEqual(pair["original_query_executions_planned"], 32)
            self.assertAlmostEqual(pair["baseline_group_wall_s_per_original_query"], pair["baseline_group_wall_s"] / 32)
        for path, before in hashes.items():
            self.assertEqual(sha(path), before)
        public_text = "\n".join(path.read_text() for path in self.out.iterdir())
        self.assertNotIn(str(self.root), public_text)
        self.assertNotIn("localhost", public_text)
        self.assertNotIn("fixture-photographer", public_text)
        self.assertNotIn("origin_ns", public_text)

    def test_full_and_tail_concurrency64_groups_have_distinct_counts(self):
        self.prepare(count=70, sample_count=70)
        items = self.selection["datasets"]["im2gps3k"]["images"]
        condition = {"condition_id": 0, "dataset": "im2gps3k", "workload": "baseline",
                     "repeat": 0, "client_group_size": 64}
        transport = RecordingTransport(delay=0.005)
        origin = time.monotonic_ns()
        rows, groups = [], []
        with ThreadPoolExecutor(max_workers=64) as pool:
            for index, block in enumerate((items[:64], items[64:])):
                batch_rows, group = self.helper.run_group(
                    self.root, block, "http://localhost:1/v1", pool, self.factory(transport),
                    condition, "measured", index * 64, index, origin)
                rows.extend(batch_rows)
                groups.append(group)
        result = self.helper.summarize(rows, groups)
        self.assertEqual([group["request_count"] for group in groups], [64, 6])
        self.assertEqual([group["full_group"] for group in groups], [True, False])
        self.assertEqual(result["full_groups"], 1)
        self.assertEqual(result["partial_groups"], 1)
        self.assertEqual(result["measured_requests"], 70)
        self.assertEqual(result["full_group_wall_p50_s"], groups[0]["group_wall_s"])
        self.assertGreater(transport.peak, 1)
        self.assertLessEqual(transport.peak, 64)

    def test_invalid_coordinates_and_finish_are_not_retried(self):
        self.prepare()
        for content, finish in (("not-json", "stop"),
                                ('{"latitude":91,"longitude":20}', "stop"),
                                ('{"latitude":10,"longitude":20}', "length")):
            with self.subTest(content=content, finish=finish):
                transport = RecordingTransport(lambda index: response(content, finish))
                row = self.request_once(transport)
                self.assertEqual(len(transport.payloads), 1)
                self.assertFalse(row["valid_response"])
                self.assertFalse(row["clean_timing"])
                self.assertEqual(row["result"]["attempts"], 1)

    def test_original_retry_allowance_records_unknown_tokens_and_sanitizes_errors(self):
        private = "private-service-host/private-body"
        def transient(index):
            if index == 0:
                raise HTTPError("http://" + private, 429, private, {}, io.BytesIO(private.encode()))
            return response()
        transport = RecordingTransport(transient)
        with patch("geocache.vlm.client.sleep"):
            row = self.request_once(transport)
        self.assertTrue(row["valid_response"])
        self.assertFalse(row["clean_timing"])
        self.assertEqual(row["result"]["attempts"], 2)
        self.assertIsNone(row["result"]["prompt_tokens"])
        self.assertIsNone(row["result"]["completion_tokens"])
        self.assertEqual(len(transport.payloads), 2)
        def denied(index):
            raise HTTPError("http://" + private, 401, private, {}, io.BytesIO(private.encode()))
        failure = self.request_once(RecordingTransport(denied))
        self.assertEqual(failure["result"]["error"], "HTTP_401")
        self.assertEqual(failure["result"]["attempts"], 1)
        self.assertNotIn(private, json.dumps(failure))

    def test_missing_token_counts_are_unknown_not_zero(self):
        row = self.request_once(RecordingTransport(lambda index: response(usage=False)))
        self.assertTrue(row["valid_response"])
        group = {"group_wall_s": 1.0, "full_group": True}
        summary = self.helper.summarize([row], [group])
        self.assertFalse(summary["all_token_counts_known"])
        self.assertIsNone(summary["total_prompt_tokens"])
        self.assertIsNone(summary["total_completion_tokens"])
        self.assertEqual(summary["valid_responses"], 1)

    def test_response_failure_keeps_complete_sweep_and_marks_failed(self):
        receipt = self.prepare()
        transport = RecordingTransport(lambda index: response("invalid") if index == 0 else response())
        with self.assertRaisesRegex(RuntimeError, "preserve partial records"):
            self.execute(transport)
        summary = json.loads((self.out / "summary.json").read_text())
        self.assertEqual(summary["status"], "failed")
        self.assertTrue(summary["measurement_complete"])
        self.assertEqual(summary["finished_conditions"], 112)
        self.assertEqual(summary["invalid_responses_including_warmup"], 1)
        self.assertEqual(summary["measured_requests"], receipt["measured_requests_planned"])
        self.assertEqual(len(transport.payloads), len(self.json_lines("requests.jsonl")))

    def test_health_failure_preserves_partial_raw_records_and_null_paired_costs(self):
        self.prepare()
        checks = []
        def health(base):
            checks.append(base)
            return len(checks) <= 4
        transport = RecordingTransport()
        with self.assertRaisesRegex(RuntimeError, "preserve partial records"):
            self.execute(transport, check_health=health)
        summary = json.loads((self.out / "summary.json").read_text())
        self.assertEqual(summary["status"], "failed")
        self.assertFalse(summary["measurement_complete"])
        self.assertEqual(summary["error"], "RuntimeError")
        self.assertEqual(len(self.json_lines("requests.jsonl")), 4)
        self.assertEqual(len(self.json_lines("groups.jsonl")), 4)
        self.assertEqual(summary["finished_conditions"], 0)
        self.assertEqual(summary["measured_requests"], 2)
        for pair in summary["paired_workloads"]:
            self.assertFalse(pair["matched_workloads_complete"])
            self.assertIsNone(pair["baseline_group_wall_s_per_original_query"])
            self.assertIsNone(pair["escalated_group_wall_s_per_original_query"])
        before = {path.name: path.read_bytes() for path in self.out.iterdir()}
        with self.assertRaises(FileExistsError):
            self.execute(transport)
        self.assertEqual({path.name: path.read_bytes() for path in self.out.iterdir()}, before)
        self.assertEqual(len(transport.payloads), 4)

    def test_run_rejects_preflight_selection_and_input_mutation_without_requests(self):
        self.prepare()
        candidates = [self.out / "selection.json", self.inputs["im2gps3k"]["records"],
                      self.inputs["yfcc4k"]["manifest"],
                      self.root / self.helper.IMAGES_RELATIVE / "verified.json"]
        selected = self.selection["datasets"]["im2gps3k"]["images"][0]["filename"]
        candidates.append(self.inputs["im2gps3k"]["photos"] / selected)
        transport = RecordingTransport()
        for path in candidates:
            with self.subTest(path=path.name):
                original = path.read_bytes()
                if path.name == "selection.json":
                    value = json.loads(original)
                    value["seed"] = 0
                    path.write_text(json.dumps(value))
                elif path.suffix == ".png":
                    path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
                else:
                    path.write_bytes(original + b"\n")
                with self.assertRaises(RuntimeError):
                    self.execute(transport)
                path.write_bytes(original)
                self.assertEqual(len(transport.payloads), 0)
                self.assertFalse(any((self.out / name).exists() for name in self.helper.OUTPUTS))

    def test_image_identity_cannot_traverse_outside_dataset_directory(self):
        for name in ("../outside.png", "nested/file.png", "", "/outside.png"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.helper.image_path(self.root, "im2gps3k", {"filename": name})


if __name__ == "__main__":
    unittest.main()
