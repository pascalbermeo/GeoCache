"""End-to-end cascade stage checks with synthetic indexes, fake VLM clients and file fixtures."""
import csv
import importlib.util
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

import numpy as np

from geocache.contracts import Query, RetrievalSpec, fingerprint, km, sha256_file
from geocache.index.results import Metadata
from geocache.router.signals import trust_signals
from geocache.vlm.client import VLMResult
from scripts.pace.cascade import evaluate, retrieve, vlm_passes
from scripts.pace.task5 import task5_exact_full as exact

REPO = Path(__file__).resolve().parents[1]
SBATCH = REPO / "scripts/pace/cascade/cascade.sbatch"
HAS_TORCH = importlib.util.find_spec("torch") is not None


def unit(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


class PinTests(unittest.TestCase):
    def test_sources_match_audited_hashes(self):
        self.assertEqual(sha256_file(retrieve.GPU_SOURCE), retrieve.GPU_SOURCE_SHA)
        self.assertEqual(sha256_file(retrieve.G3_SEARCH), retrieve.G3_SEARCH_SHA)
        provenance = json.loads((REPO / "scripts/pace/task5/gpu-addendum-source-provenance.json").read_text())
        self.assertIn(retrieve.GPU_SOURCE_SHA, json.dumps(provenance))

    def test_only_kernel_definitions_are_extracted(self):
        nodes = retrieve.gpu_helper_nodes()
        names = set()
        for node in nodes:
            if hasattr(node, "name"):
                names.add(node.name)
            else:
                names |= {n.id for t in node.targets for n in __import__("ast").walk(t) if hasattr(n, "id")}
        self.assertEqual(names, set(retrieve.GPU_NAMES))
        source = "\n".join(__import__("ast").unparse(node) for node in nodes)
        self.assertNotIn("os.environ", source)  # import-time measurement inputs stay out

    def test_constants_match_audited_task5_and_checksums(self):
        self.assertEqual((retrieve.INDEX_SHA, retrieve.METADATA_SHA, retrieve.INDEX_ROWS,
                          retrieve.DIMENSION, retrieve.INDEX_BYTES),
                         (exact.INDEX_SHA, exact.METADATA_SHA, exact.INDEX_ROWS, exact.DIMENSION, exact.INDEX_BYTES))
        for name, config in retrieve.DATASETS.items():
            for key in ("count", "depth", "author_column", "query_sha256"):
                self.assertEqual(config[key], exact.CONFIG[name][key], name + ":" + key)
        sums = dict(line.split()[::-1] for line in (REPO / "scripts/pace/checksums.sha256").read_text().splitlines())
        self.assertEqual(sums["g3/g3.pth"], retrieve.CHECKPOINT_SHA)
        self.assertEqual(sums["g3/g3.index"], retrieve.INDEX_SHA)

    def test_router_rule(self):
        self.assertEqual([retrieve.route(a) for a in (None, 0.0, 1.0, 2.0, 9.0)],
                         ["vlm", "vlm", "retrieval", "retrieval", "retrieval"])
        self.assertEqual(retrieve.ROUTER["threshold"], 1.0)
        self.assertIsNone(retrieve.ROUTER["risk_bound"])


class RetrievalStageTests(unittest.TestCase):
    """Synthetic 60-row index: rows 0-29 in one 1 km cluster, rows 30-59 far apart."""

    def setUp(self):
        random = np.random.RandomState(7)
        self.x = unit(random.randn(60, 12)).astype(np.float32)
        ids = ["%d" % (1000 + i) for i in range(60)]
        ids[50] = "777"  # query q1's own photo
        authors = ["u%d" % i for i in range(60)]
        for row in range(30, 35):
            authors[row] = "alice"  # query q0's photographer
        gps = [(48.85 + 0.001 * i, 2.35) for i in range(30)] + [(0.0, -170 + 10 * i) for i in range(30)]
        self.metadata = Metadata(ids, authors, gps)
        self.spec = RetrievalSpec("synthetic-index")
        targets = {"q0": self.x[30], "q1": self.x[50],
                   "q2": self.x[0] + 0.9 * self.x[1], "q3": self.x[45], "q4": self.x[5] + 0.8 * self.x[45]}
        self.vectors = {name: unit(v).astype(np.float32) for name, v in targets.items()}
        self.queries = [Query("1_a.jpg", "alice", "q0"), Query("777_b.jpg", "bob", "q1"),
                        Query("3_c.jpg", "carol", "q2"), Query("4_d.jpg", "dan", "q3"),
                        Query("5_e.jpg", "erin", "q4")]
        self.exclude = exact.load_historical(retrieve.G3_SEARCH)["exclude"]

    def embed(self, paths):
        return np.stack([self.vectors[p] for p in paths]), {"model_s": 0.0}

    def search(self, vectors, depth):
        scores = vectors @ self.x.T
        rows = np.stack([sorted(range(60), key=lambda r: (-float(s[r]), r))[:depth] for s in scores])
        return np.take_along_axis(scores, rows, axis=1), rows

    def run_stage(self, batch_size):
        out = []
        for timing, records, arrays in retrieve.run_batches(self.queries, batch_size, self.embed, self.search,
                                                             self.exclude, self.metadata, self.spec, 30):
            self.assertEqual(timing["count"], len(records))
            self.assertEqual(arrays["rows"].shape, (len(records), 20))
            out.extend(records)
        return out

    def expected(self, query):
        scores, rows = self.search(self.vectors[query.image_path][None], 60)
        kept = [r for r in rows[0] if self.metadata.photographers[r] != query.photographer
                and self.metadata.photo_ids[r] != query.photo_id][:20]
        first = self.metadata.gps[kept[0]]
        return sum(km(first, self.metadata.gps[r]) <= 25 for r in kept[1:10]), list(map(float, first))

    def test_records_routes_and_exclusions(self):
        records = self.run_stage(2)
        self.assertEqual([r["query_id"] for r in records], [q.query_id for q in self.queries])
        for record, query in zip(records, self.queries):
            agreement, first = self.expected(query)
            self.assertEqual(record["agreement"], float(agreement))
            self.assertEqual(record["retrieval"], first)
            self.assertEqual(record["route"], retrieve.route(record["agreement"]))
        self.assertGreaterEqual(records[0]["deep_exclusions"], 1)
        self.assertNotEqual(records[0]["retrieval"], list(self.metadata.gps[30]))  # alice's photo removed
        self.assertNotEqual(records[1]["retrieval"], list(self.metadata.gps[50]))  # own photo removed
        self.assertEqual(records[2]["route"], "retrieval")  # two cluster rows lead
        self.assertEqual(records[3]["route"], "vlm")        # isolated far row leads

    def test_fixture_has_no_near_ties(self):
        # An exact tie (q4 was once x5 + x45) lets BLAS rounding pick either row, so the
        # batch-size test passed with Apple Accelerate and failed with OpenBLAS on PACE.
        for name, vector in self.vectors.items():
            scores = np.sort(self.x.astype(np.float64) @ vector.astype(np.float64))[::-1][:31]
            self.assertGreater(float(np.min(-np.diff(scores))), 1e-5, name)

    def test_batch_size_does_not_change_routes(self):
        # float32 products vary slightly with batch shape (as in Task 5), so scores use a tolerance.
        one, many = self.run_stage(1), self.run_stage(64)
        for a, b in zip(one, many):
            self.assertEqual({k: v for k, v in a.items() if k != "signals"},
                             {k: v for k, v in b.items() if k != "signals"})
            for key in ("top1_similarity", "distance_margin"):
                self.assertTrue(math.isclose(a["signals"][key], b["signals"][key], abs_tol=1e-5))

    def test_reconcile_reports_changed_routes(self):
        records = self.run_stage(64)
        reference = [{"query_id": r["query_id"], "features": {"agreement": r["agreement"]},
                      "retrieval": r["retrieval"]} for r in records]
        result = retrieve.reconcile(records, reference)
        self.assertTrue(result["routes_equal"])
        self.assertEqual(result["mismatch_queries"], 0)
        reference[3]["features"]["agreement"] = 2.0
        result = retrieve.reconcile(records, reference)
        self.assertEqual(result["mismatch_counts"], {"agreement": 1, "retrieval_coordinates": 0, "route": 1})

    def test_reference_artifact_is_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            body = {"dataset": "im2gps3k", "spec": {"index_id": "x", "filter_policy": "photographer",
                    "top_k": 20, "agreement_k": 10, "radius_km": 25.0, "norm_squared": 3.0},
                    "records": [{"query_id": q.query_id} for q in self.queries]}
            path = Path(folder) / "features.json"
            path.write_text(json.dumps({**body, "artifact_id": fingerprint(body)}))
            _, spec, _ = retrieve.load_reference(path, "im2gps3k", self.queries)
            self.assertEqual(spec.top_k, 20)
            path.write_text(json.dumps({**body, "artifact_id": "0" * 64}))
            with self.assertRaises(RuntimeError):
                retrieve.load_reference(path, "im2gps3k", self.queries)

    @unittest.skipUnless(HAS_TORCH, "the GPU kernel needs torch (run in the G3 environment)")
    def test_pinned_kernel_matches_brute_force_on_cpu(self):
        import torch
        helpers = retrieve.load_gpu_helpers()
        chunks, valid = [], []
        for first in range(0, 60, 16):
            padded = np.zeros((16, 12), dtype=np.float32)
            n = min(16, 60 - first)
            padded[:n] = self.x[first:first + n]
            chunks.append(torch.from_numpy(padded))
            valid.append(n)
        index = helpers["GpuExactIP"](chunks, valid, 12)
        queries = np.stack(list(self.vectors.values()))
        scores, rows = index.search(queries, 30)
        expected_scores, expected_rows = self.search(queries, 30)
        self.assertTrue(np.array_equal(rows, expected_rows))
        self.assertTrue(np.allclose(scores, expected_scores, atol=1e-6))


class FakeClient:
    def __init__(self, fail=()):
        self.fail = set(fail)

    def predict(self, query):
        if query.query_id in self.fail:
            return VLMResult(None, vlm_passes.MODEL, 0.01, 1, error="ValueError", finish_reason="stop")
        return VLMResult((10.0, 20.0), vlm_passes.MODEL, 0.01, 1, 100, 10, finish_reason="stop")


def write_stage_one(folder, dataset, routes):
    folder.mkdir(parents=True)
    records = [{"manifest_row": i, "query_id": "%d.jpg" % (100 + i), "photographer": "p%d" % i,
                "route": route, "agreement": 0.0 if route == "vlm" else 3.0,
                "retrieval": [10.0 + i, 20.0], "filtering": {"complete": True}} for i, route in enumerate(routes)]
    (folder / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
    vlm = [r["query_id"] for r in records if r["route"] == "vlm"]
    (folder / "escalations.json").write_text(json.dumps({"dataset": dataset, "router_id": retrieve.ROUTER_ID,
                                                         "count": len(vlm), "query_ids": vlm}))
    (folder / "summary.json").write_text(json.dumps({
        "status": "passed", "dataset": dataset, "mode": "throughput", "router": retrieve.ROUTER,
        "setup_s": {"index_device_load_s": 30.0, "metadata_load_s": 10.0, "model_load_s": 5.0,
                    "warmup_s": 5.0, "index_hash_s": 60.0},
        "processing": {"loop_wall_s": 20.0}, "reconciliation": {"mismatch_queries": 0}}))
    return records


class VLMStageTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.routes = ["vlm", "retrieval", "vlm", "vlm", "retrieval", "vlm", "retrieval"]
        self.records = write_stage_one(self.root / "retrieval", "yfcc4k", self.routes)
        (self.root / "images/yfcc4k").mkdir(parents=True)
        for r in self.records:
            (self.root / "images/yfcc4k" / r["query_id"]).write_bytes(b"")
        self.modes = {"throughput": {"concurrency": 3, "warmup_requests": 2,
                                     "plan": vlm_passes.MODES["throughput"]["plan"]}}

    def run_passes(self, client=None, health=lambda url: True):
        items, router_id = vlm_passes.load_routes(self.root / "retrieval", self.root / "images", "yfcc4k")
        client = client or FakeClient()
        return vlm_passes.run(items, router_id, "throughput", "http://unused.test/v1", self.root / "vlm",
                              factory=lambda url: client, health=health, modes=self.modes)

    def test_abba_passes_cover_routed_and_all_photos(self):
        summary = self.run_passes()
        self.assertEqual(summary["status"], "passed")
        self.assertTrue(summary["all_valid"])
        self.assertEqual([p["pass"] for p in summary["passes"]],
                         ["cascade-0", "baseline-0", "baseline-1", "cascade-1"])
        counts = {p["pass"]: p["requests"] for p in summary["passes"]}
        self.assertEqual(counts, {"cascade-0": 4, "baseline-0": 7, "baseline-1": 7, "cascade-1": 4})
        rows = [json.loads(line) for line in (self.root / "vlm/requests.jsonl").read_text().splitlines()]
        order = lambda name: [r["manifest_row"] for r in rows if r["pass"] == name]
        self.assertEqual(order("baseline-0"), list(range(7)))
        self.assertEqual(order("baseline-1"), list(range(7))[::-1])
        self.assertEqual(order("cascade-0"), [0, 2, 3, 5])
        self.assertEqual(len(order("warmup")), 2)
        self.assertEqual(summary["passes"][0]["prompt_tokens"], 400)

    def test_invalid_answers_are_counted_not_hidden(self):
        summary = self.run_passes(FakeClient(fail={"100.jpg"}))
        self.assertFalse(summary["all_valid"])
        self.assertEqual(summary["passes"][0]["invalid"], 1)

    def test_failed_health_check_stops_and_keeps_partial_records(self):
        with self.assertRaises(RuntimeError):
            self.run_passes(health=lambda url: False)
        summary = json.loads((self.root / "vlm/summary.json").read_text())
        self.assertEqual(summary["status"], "incomplete")

    def test_escalation_list_must_match_routes(self):
        path = self.root / "retrieval/escalations.json"
        value = json.loads(path.read_text())
        value["query_ids"] = value["query_ids"][1:]
        path.write_text(json.dumps(value))
        with self.assertRaises(RuntimeError):
            vlm_passes.load_routes(self.root / "retrieval", self.root / "images", "yfcc4k")


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        routes = ["vlm", "retrieval", "vlm", "retrieval"]
        records = write_stage_one(self.root / "retrieval", "im2gps3k", routes)
        # Truth: photo 1 matches its retrieval answer; photo 3's retrieval is far off.
        truth = [(10.0, 20.0), (11.0, 20.0), (50.0, 50.0), (-40.0, 20.0)]
        with (self.root / "im2gps3k_places365.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["IMG_ID", "AUTHOR", "LAT", "LON"])
            for r, (lat, lon) in zip(records, truth):
                writer.writerow([r["query_id"], r["photographer"], lat, lon])
        vlm = self.root / "vlm"
        vlm.mkdir()
        rows, passes = [], []
        for name, wall in (("cascade-0", 8.0), ("baseline-0", 20.0), ("baseline-1", 22.0), ("cascade-1", 10.0)):
            chosen = [r for r in records if name.startswith("baseline") or r["route"] == "vlm"]
            for r in chosen:  # the VLM always answers (10, 20): right only for photo 0
                rows.append({"pass": name, "query_id": r["query_id"], "result": {"gps": [10.0, 20.0]}})
            passes.append({"pass": name, "pass_wall_s": wall, "invalid": 0,
                           "prompt_tokens": 100 * len(chosen), "completion_tokens": 10 * len(chosen)})
        (vlm / "requests.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        (vlm / "summary.json").write_text(json.dumps({"status": "passed", "mode": "throughput", "passes": passes}))
        events = [("vlm_server_startup", "start", 100.0), ("vlm_server_startup", "end", 400.0)]
        (self.root / "stages.jsonl").write_text("".join(
            json.dumps({"stage": s, "event": e, "unix_s": t}) + "\n" for s, e, t in events))

    def test_accuracy_and_measured_savings(self):
        report = evaluate.evaluate(self.root / "retrieval", self.root / "vlm", self.root / "im2gps3k_places365.csv",
                                   "im2gps3k", self.root / "stages.jsonl")
        at25 = {m: report["accuracy"][m]["25"]["correct"] for m in ("retrieval", "vlm", "geocache", "oracle")}
        self.assertEqual(at25, {"retrieval": 2, "vlm": 1, "geocache": 2, "oracle": 2})
        self.assertEqual(report["routes"]["retrieval_answers_wrong_25km"], 1)
        self.assertEqual(report["answer_stability"]["cascade_vs_baseline_same_answer"], 2)
        steady, session = report["cost"]["steady_state"], report["cost"]["one_session"]
        self.assertAlmostEqual(steady["cascade_s"], 20.0 + 9.0)
        self.assertAlmostEqual(steady["baseline_s"], 21.0)
        self.assertAlmostEqual(session["cascade_s"], 50.0 + 20.0 + 300.0 + 9.0)
        self.assertAlmostEqual(session["baseline_s"], 300.0 + 21.0)
        self.assertAlmostEqual(steady["saving"], 1 - 29.0 / 21.0)
        self.assertIn("| geocache |", evaluate.markdown(report))

    def test_pilot_limit_scores_only_the_processed_prefix(self):
        summary_path = self.root / "retrieval/summary.json"
        summary = json.loads(summary_path.read_text())
        records = [json.loads(line) for line in (self.root / "retrieval/records.jsonl").read_text().splitlines()]
        summary["limit"] = 3
        summary_path.write_text(json.dumps(summary))
        (self.root / "retrieval/records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records[:3]))
        rows = [json.loads(line) for line in (self.root / "vlm/requests.jsonl").read_text().splitlines()]
        keep = {r["query_id"] for r in records[:3]}
        (self.root / "vlm/requests.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows if r["query_id"] in keep))
        report = evaluate.evaluate(self.root / "retrieval", self.root / "vlm", self.root / "im2gps3k_places365.csv",
                                   "im2gps3k", self.root / "stages.jsonl")
        self.assertEqual(report["photos"], 3)
        self.assertIsNone(report["offline_expectation_25km"])
        self.assertIn("Pilot of the first 3 photos", evaluate.markdown(report))

    def test_mode_mismatch_is_an_error(self):
        path = self.root / "vlm/summary.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "mode": "serial"}))
        with self.assertRaises(RuntimeError):
            evaluate.evaluate(self.root / "retrieval", self.root / "vlm", self.root / "im2gps3k_places365.csv",
                              "im2gps3k", self.root / "stages.jsonl")

    def test_missing_server_stage_is_an_error(self):
        (self.root / "stages.jsonl").write_text("")
        with self.assertRaises(RuntimeError):
            evaluate.evaluate(self.root / "retrieval", self.root / "vlm", self.root / "im2gps3k_places365.csv",
                              "im2gps3k", self.root / "stages.jsonl")


class JobScriptTests(unittest.TestCase):
    def test_no_private_values_and_valid_bash(self):
        text = SBATCH.read_text()
        self.assertIsNone(re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text))  # no email address
        self.assertNotIn("--account", text)
        self.assertNotIn("--mail-user", text)
        self.assertNotIn("/home/", text)
        if shutil.which("bash"):
            subprocess.run(["bash", "-n", str(SBATCH)], check=True)

    def test_server_settings_match_task5_timing_study(self):
        text = SBATCH.read_text()
        task5 = (REPO / "scripts/pace/task5/task5_vlm_full.sbatch").read_text()
        for flag in ("--max-num-seqs 12", "--max-num-batched-tokens 8192", "--gpu-memory-utilization 0.86",
                     "--no-enable-prefix-caching", "--mm-processor-cache-gb 0", "--enforce-eager",
                     "--max-model-len 4096", "--dtype bfloat16"):
            self.assertIn(flag, text)
            self.assertIn(flag, task5)


if __name__ == "__main__":
    unittest.main()
