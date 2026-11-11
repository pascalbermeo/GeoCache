"""Behavioral tests for the additive draft; fixtures are synthetic, not benchmarks."""
import base64
import csv
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("draft tests need numpy; original cutoff suite remains standard-library only")

from analysis.framework_draft import summary
from geocache.contracts import Candidate, Query, RetrievalSpec, coordinates, km, write_json
from geocache.index.results import Metadata
from geocache.pipeline import GeoCache
from geocache.router.calibration import binomial_upper, calibrate, check_policy, photographer_folds, policy_for
from geocache.router.scoring import ScoreModel
from geocache.router.signals import GEVTail, trust_signals
from geocache.telemetry.records import CostRates
from geocache.vlm.client import VLMResult, VisionClient, parse_coordinates


SPEC = RetrievalSpec("synthetic-index", "photographer", 3, 3)


def metadata():
    return Metadata(["10", "20", "30", "40", "50"], ["other", "query-author", "a", "b", "c"],
                    [[80, 100], [70, 90], [0, 0], [0.01, 0], [0.02, 0]])


class RetrievalTests(unittest.TestCase):
    def test_coordinate_bounds_and_antimeridian(self):
        for point in [(91, 0), (0, 181), (float("nan"), 0), (True, 0)]:
            with self.assertRaises(ValueError):
                coordinates(*point)
        self.assertLess(km((0, 179.9), (0, -179.9)), 23)

    def test_filter_removes_own_and_photographer_before_lookup(self):
        kept, stats = metadata().candidates([3, 2.9, 2.8, 2.7, 2.6], np.arange(5), Query("10.jpg", "query-author"), SPEC)
        self.assertEqual([c.row for c in kept], [2, 3, 4])
        self.assertEqual(stats["excluded"], 2)
        self.assertTrue(stats["complete"])

    def test_faiss_missing_neighbor_never_indexes_last_row(self):
        kept, stats = metadata().candidates([2.8, -float("inf")], np.array([2, -1]), Query("1.jpg", "q"), SPEC)
        self.assertEqual([c.row for c in kept], [2])
        self.assertFalse(stats["complete"])

    def test_invalid_arrays_rejected(self):
        for scores, rows in [([2.0, 2.0], [2, 2]), ([2.0], [5]), ([2.0], [-2]),
                             ([2.0, 2.5], [2, 3]), ([float("nan")], [2])]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                metadata().candidates(scores, np.array(rows), Query("1.jpg", "q"), SPEC)

    def test_similarity_ratio_is_converted_to_distance(self):
        candidates = [Candidate(i, s, 0, i * 0.01, str(i), "a") for i, s in enumerate([2.9, 2.5, 2.0])]
        signals = trust_signals(candidates, SPEC)
        self.assertAlmostEqual(signals["distance_margin"], 1 - np.sqrt(0.2))
        self.assertEqual(signals["agreement"], 2)
        self.assertIsNone(signals["gev_cdf"])

    def test_tied_exact_matches_are_ambiguous(self):
        candidates = [Candidate(i, 3, 0, 0, str(i), "a") for i in range(3)]
        self.assertEqual(trust_signals(candidates, SPEC)["distance_margin"], 0)

    def test_out_of_norm_scores_and_incomplete_signals_rejected(self):
        candidates = [Candidate(i, 4, 0, 0, str(i), "a") for i in range(3)]
        for values in (candidates, candidates[:1]):
            with self.assertRaises(ValueError):
                trust_signals(values, SPEC)


class CalibrationTests(unittest.TestCase):
    def test_binomial_closed_form_and_empty_risk(self):
        self.assertAlmostEqual(binomial_upper(0, 100, .05), 1 - .05 ** .01)
        self.assertEqual(binomial_upper(2, 2, .05), 1)
        self.assertIsNone(binomial_upper(0, 0, .05))

    def test_binomial_matches_independent_beta_quantile(self):
        try:
            from scipy.stats import beta
        except ImportError:
            self.skipTest("optional scipy oracle")
        for n, errors in [(2, 1), (10, 3), (100, 50), (1500, 134)]:
            self.assertAlmostEqual(binomial_upper(errors, n, .0025), beta.ppf(.9975, errors + 1, n - errors), places=10)

    def test_nonmonotone_accepted_risk_does_not_stop_search(self):
        result = calibrate([1] + [0] * 199, [True] + [False] * 199, [0, 1], .1, .05)
        self.assertEqual(result["threshold"], 0)

    def test_small_samples_do_not_claim_zero_risk(self):
        result = calibrate([2] * 3, [False] * 3, [0, 1, 2], .1, .05)
        self.assertIsNone(result["threshold"])
        self.assertGreater(result["grid"][0]["upper_bound_iid"], .1)
        self.assertFalse(result["guarantee_established"])

    def test_ties_included_as_a_group_and_missing_scores_escalate(self):
        result = calibrate([None, 1, 1], [False, True, False], [0, 1, 2], .9, .5)
        self.assertEqual(result["grid"][1]["accepted"], 2)
        self.assertIsNone(result["grid"][2]["empirical_risk"])

    def test_split_is_reproducible_and_disjoint(self):
        queries = [Query(f"{i}.jpg", f"p{i // 3}") for i in range(30)]
        first = photographer_folds(queries, "seed")
        self.assertEqual(first, photographer_folds(queries[::-1], "seed"))
        for group in {q.photographer for q in queries}:
            self.assertEqual(len({first[q.query_id] for q in queries if q.photographer == group}), 1)
        self.assertEqual(set(first.values()), {0, 1})

    def test_leakage_guards_and_spec_identity(self):
        model = ScoreModel.agreement(SPEC)
        tune = [Query(f"{i}.jpg", f"p{i}") for i in range(100)]
        policy = policy_for(model, SPEC, tune, [2] * 100, [False] * 100, .1, .05, 25, "synthetic")
        for queries in ([tune[0]], [Query("different.jpg", "p0")]):
            with self.assertRaises(ValueError):
                check_policy(policy, model, SPEC, queries)
        with self.assertRaises(ValueError):
            check_policy(policy, model, RetrievalSpec("other", "photographer", 3, 3), [Query("new.jpg", "new")])
        check_policy(policy, model, SPEC, [Query("new.jpg", "new")])

    def test_development_photographer_cannot_calibrate(self):
        model = ScoreModel.agreement(SPEC)
        model.payload["development_groups"] = ["dev"]
        with self.assertRaises(ValueError):
            policy_for(model, SPEC, [Query("test.jpg", "dev")], [2], [False], .1, .05, 25, "test")


class ScoringTests(unittest.TestCase):
    def test_learned_score_orders_separable_development_cases(self):
        signals = [{"top1_similarity": 2.8 if good else 1.5,
                    "distance_margin": .8 if good else .1, "agreement": 2 if good else 0}
                   for good in [False, True] * 50]
        model = ScoreModel.fit(signals, [False, True] * 50, SPEC,
                                [str(i) for i in range(100)], [f"p{i}" for i in range(100)])
        clone = ScoreModel(json.loads(json.dumps(model.payload)))
        self.assertLess(clone.score(signals[0]), .2)
        self.assertGreater(clone.score(signals[1]), .8)
        self.assertEqual(model.identity, clone.identity)

    def test_single_class_training_rejected(self):
        with self.assertRaises(ValueError):
            ScoreModel.fit([{"top1_similarity": 2, "distance_margin": .5, "agreement": 2}] * 2,
                           [True] * 2, SPEC, ["a", "b"], ["p", "q"])

    def test_gev_fit_is_finite_and_small_fit_rejected(self):
        try:
            import scipy
        except ImportError:
            self.skipTest("optional scipy")
        with self.assertRaises(ValueError):
            GEVTail.fit([1] * 10)
        values = np.random.default_rng(3).gumbel(1.7, .1, 150)
        gev = GEVTail.fit(values)
        self.assertTrue(0 <= gev.cdf(1.5) < gev.cdf(2.0) <= 1)


class FakeSearch:
    def __init__(self, rows=(2, 3, 4)):
        self.rows = rows

    def search(self, query):
        return np.linspace(2.8, 2.6, len(self.rows)), np.array(self.rows), {"embed_s": None, "search_s": None, "retrieval_mode": "saved_arrays"}


class FakeVLM:
    def __init__(self, gps=(10, 20)):
        self.calls = 0
        self.gps = gps

    def predict(self, query):
        self.calls += 1
        return VLMResult(self.gps, "synthetic", .5, 1, error=None if self.gps else "synthetic_failure", provenance="synthetic")


class PipelineTests(unittest.TestCase):
    def pipeline(self, threshold, rows=(2, 3, 4), gps=(10, 20)):
        model, vlm = ScoreModel.agreement(SPEC), FakeVLM(gps)
        return GeoCache(FakeSearch(rows), metadata(), SPEC, model,
                        {"threshold": threshold, "spec_id": SPEC.identity, "model_id": model.identity}, vlm), vlm

    def test_accepted_query_does_not_invoke_vlm(self):
        pipeline, vlm = self.pipeline(2)
        result = pipeline.predict(Query("new.jpg", "new"))
        self.assertEqual(result["route"], "retrieval")
        self.assertEqual(result["answer"], (0, 0))
        self.assertEqual(vlm.calls, 0)
        self.assertIsNone(result["total_s"])

    def test_below_cutoff_invokes_vlm_once(self):
        pipeline, vlm = self.pipeline(3)
        result = pipeline.predict(Query("new.jpg", "new"))
        self.assertEqual(result["route"], "vlm")
        self.assertEqual(result["answer"], (10, 20))
        self.assertEqual(vlm.calls, 1)

    def test_insufficient_neighbors_fail_closed(self):
        pipeline, vlm = self.pipeline(0, rows=(2,))
        result = pipeline.predict(Query("new.jpg", "new"))
        self.assertEqual(result["reason"], "insufficient_candidates")
        self.assertEqual(vlm.calls, 1)

    def test_vlm_failure_is_unresolved_without_retrieval_substitution(self):
        pipeline, vlm = self.pipeline(None, gps=None)
        result = pipeline.predict(Query("new.jpg", "new"))
        self.assertEqual(result["route"], "unresolved")
        self.assertIsNone(result["answer"])
        self.assertEqual(vlm.calls, 1)


class VLMTests(unittest.TestCase):
    def test_parser_and_abstention(self):
        self.assertEqual(parse_coordinates('```json\n{"latitude": 10, "longitude": 20}\n```'), (10, 20))
        self.assertIsNone(parse_coordinates('{"abstain":true}'))

    def test_malformed_or_ambiguous_coordinates_rejected(self):
        for value in ['[10,20]', '{"latitude":100,"longitude":0}', '{"latitude":true,"longitude":0}',
                      '{"latitude":"10","longitude":20}', '{"latitude":NaN,"longitude":0}',
                      'Here: {"latitude":0,"longitude":0}', '{"latitude":0,"longitude":0,"other":1}',
                      '{"abstain":1}', '{"latitude":0,"latitude":1,"longitude":0}']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_coordinates(value)

    def client_call(self, transport, retries=0):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "secret_name.jpg"
            path.write_bytes(b"synthetic image transport fixture")
            client = VisionClient("http://localhost:9999/v1", "synthetic-model", retries=retries, transport=transport)
            with patch("geocache.vlm.client.sleep"):
                return client.predict(Query(path.name, "private-author", str(path)))

    @staticmethod
    def response(text='{"latitude":10,"longitude":20}', finish="stop"):
        return io.BytesIO(json.dumps({"choices": [{"finish_reason": finish, "message": {"content": text}}],
                                      "usage": {"prompt_tokens": 100, "completion_tokens": 10}}).encode())

    def test_transport_payload_omits_query_metadata(self):
        def transport(request, timeout):
            text = request.data.decode()
            self.assertNotIn("secret_name", text)
            self.assertNotIn("private-author", text)
            self.assertIn("data:image/jpeg;base64", text)
            return self.response()
        result = self.client_call(transport)
        self.assertEqual(result.gps, (10, 20))
        self.assertEqual(result.prompt_tokens, 100)

    def test_retry_makes_token_total_unknown(self):
        count = [0]
        def transport(*args, **kwargs):
            count[0] += 1
            if count[0] == 1:
                raise URLError("temporary")
            return self.response()
        result = self.client_call(transport, retries=1)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(result.gps, (10, 20))
        self.assertIsNone(result.prompt_tokens)

    def test_incomplete_output_is_failure_but_usage_is_retained(self):
        result = self.client_call(lambda *a, **k: self.response(finish="length"))
        self.assertIsNone(result.gps)
        self.assertEqual(result.prompt_tokens, 100)
        self.assertIsNotNone(result.error)

    def test_http_400_is_not_retried(self):
        def transport(*a, **k):
            raise HTTPError("http://example", 400, "bad", {}, None)
        result = self.client_call(transport, retries=2)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.error, "HTTP_400")


class AccountingTests(unittest.TestCase):
    def test_unknown_cost_is_not_zero(self):
        result = VLMResult((0, 0), "synthetic", .5, 1)
        self.assertIsNone(CostRates().vlm(result))
        self.assertIsNone(CostRates(1, 2).retrieval({"embed_s": None, "search_s": None}))

    def test_token_and_time_costs(self):
        result = VLMResult((0, 0), "synthetic", 2, 1, 1000, 100)
        self.assertAlmostEqual(CostRates(input_usd_per_million=1, output_usd_per_million=2).vlm(result), .0012)
        self.assertEqual(CostRates(vlm_usd_per_s=3).vlm(result), 6)
        with self.assertRaises(ValueError):
            CostRates(vlm_usd_per_s=1, input_usd_per_million=1, output_usd_per_million=1)

    def test_always_retrieval_excludes_router_cost(self):
        times = {"embed_s": 2, "search_s": 3, "lookup_s": 1, "router_s": .5}
        rates = CostRates(cpu_usd_per_s=1, embedding_usd_per_s=2)
        self.assertEqual(rates.retrieval(times), 8.5)
        self.assertEqual(rates.retrieval(times, include_router=False), 8)

    def test_paired_savings_account_for_query_specific_vlm_cost(self):
        records = []
        for accepted, cost in [(True, 10), (False, 1)]:
            records.append({"route": "retrieval" if accepted else "vlm", "errors_km": dict.fromkeys(["retrieval", "vlm", "geocache", "oracle"], 0),
                            "vlm": {"gps": [0, 0]}, "latency_s": dict.fromkeys(["retrieval", "vlm", "geocache", "oracle"], 1),
                            "cost_usd": {"overhead": 2, "retrieval": 1.5, "vlm": cost,
                                         "geocache": 2 + (0 if accepted else cost), "oracle": 1.5 + cost}})
        report = summary(records, [25], 25)
        self.assertAlmostEqual(report["savings_fraction"], 1 - 5 / 11)
        self.assertAlmostEqual(report["h_star_constant_vlm_cost_reference"], 4 / 11)

    def test_output_files_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "result.json"
            write_json(path, {"first": 1})
            with self.assertRaises(FileExistsError):
                write_json(path, {"second": 2})
            self.assertEqual(json.loads(path.read_text()), {"first": 1})


class WorkflowTests(unittest.TestCase):
    def test_cli_fresh_arrays_crossfit_and_paired_http_evaluation(self):
        # A loopback fake server verifies real HTTP transport. It is NOT a VLM measurement.
        calls = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                calls.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                body = VLMTests.response('{"latitude":0,"longitude":0}').read()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                query_csv, meta = root / "queries.csv", root / "meta.csv"
                with query_csv.open("w") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(["IMG_ID", "AUTHOR", "LAT", "LON"])
                    for i in range(80):
                        writer.writerow([f"q{i}.png", f"p{i}", 0, 0])
                        (root / f"q{i}.png").write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
                with meta.open("w") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(["IMG_ID", "AUTHOR", "LAT", "LON"])
                    for i, (lat, lon) in enumerate([(0, 0), (.01, 0), (.02, 0), (30, 30), (40, 40), (50, 50)]):
                        writer.writerow([f"index_{i}.jpg", "db", lat, lon])
                np.save(root / "scores.npy", np.tile([2.8, 2.7, 2.6], (80, 1)))
                np.save(root / "rows.npy", np.array([[0, 1, 2] if i % 2 == 0 else [3, 4, 5] for i in range(80)]))
                def run(*args, ok=True):
                    command = [sys.executable, "-m", "analysis.framework_draft", *map(str, args)]
                    result = subprocess.run(command, text=True, capture_output=True)
                    if ok:
                        self.assertEqual(result.returncode, 0, result.stderr)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                    return result
                shared = ["--scores", root / "scores.npy", "--rows", root / "rows.npy", "--query-csv", query_csv,
                          "--metadata", meta, "--author-column", "AUTHOR", "--index-id", "synthetic"]
                run("bind", *shared, "--input-filter", "none", "--source-note", "synthetic fixture, original row order", "--out", root / "binding.json")
                run("prepare", *shared, "--binding", root / "binding.json", "--dataset", "synthetic",
                    "--top-k", 3, "--agreement-k", 3, "--out", root / "features.json")
                run("crossfit", "--features", root / "features.json", "--seed", "frozen", "--alpha", .3,
                    "--delta", .1, "--error-km", 25, "--out", root / "policy.json")
                run("evaluate", "--features", root / "features.json", "--policy", root / "policy.json",
                    "--photos", root, "--vlm-url", f"http://127.0.0.1:{server.server_port}/v1", "--vlm-model", "synthetic",
                    "--records", root / "records.jsonl", "--out", root / "summary.json")
                result = json.loads((root / "summary.json").read_text())
                self.assertEqual(result["accuracy"]["retrieval"]["25"], .5)
                self.assertEqual(result["accuracy"]["geocache"]["25"], 1)
                self.assertEqual(result["coverage"], .5)
                self.assertEqual(len(calls), 80)  # never twice for an escalated query
                self.assertIsNone(result["savings_fraction"])
                self.assertIsNone(result["latency_s"]["geocache"])
                self.assertEqual(len((root / "records.jsonl").read_text().splitlines()), 80)
                # Altering array values after binding is caught before any VLM request.
                np.save(root / "scores.npy", np.ones((80, 3)))
                run("prepare", *shared, "--binding", root / "binding.json", "--dataset", "synthetic",
                    "--top-k", 3, "--agreement-k", 3, "--out", root / "tampered.json", ok=False)
                self.assertEqual(len(calls), 80)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
