"""Task 2 request parity and client failure handling; no model or network needed."""
import base64
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

try:
    from PIL import Image
except ImportError:
    raise unittest.SkipTest("Task 2 image request tests require Pillow")

from geocache.contracts import Query
from geocache.vlm.client import PROMPT, VisionClient, parse_coordinates, task2_image_url
from scripts.pace.task2 import benchmark


def envelope(finish="stop", content='{"latitude":10,"longitude":20}'):
    return {"choices": [{"finish_reason": finish, "message": {"content": content}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 10}}


def response(body=None):
    return io.BytesIO(json.dumps(envelope() if body is None else body).encode())


class Task2ClientTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "private-location.jpg"
        image = Image.new("RGB", (1600, 800), "red")
        image.paste("blue", (800, 0, 1600, 800))
        exif = Image.Exif()
        exif[274] = 6  # Orientation: rotate 90 degrees clockwise before resizing.
        exif[270] = "private-location-description"
        image.save(self.path, quality=95, exif=exif)
        self.query = Query(self.path.name, "private-photographer", str(self.path))

    def client(self, transport, **kwargs):
        return VisionClient("http://localhost:9999/v1", benchmark.MODEL,
                            transport=transport, profile="task2", **kwargs)

    def baseline(self, transport):
        with patch.object(benchmark, "urlopen", transport):
            # Absolute path bypasses benchmark's data-directory prefix without chdir.
            return benchmark.predict(("im2gps3k", str(self.path), "private-photographer", (10, 20)),
                                     "http://localhost:9999/v1/chat/completions")

    def test_entire_payload_matches_original_benchmark(self):
        requests = []
        def transport(request, timeout):
            requests.append((json.loads(request.data), request.full_url, request.get_method(), timeout,
                             request.get_header("Content-type")))
            return response()
        baseline = self.baseline(transport)
        actual = self.client(transport).predict(self.query)
        self.assertEqual(baseline["status"], "ok")
        self.assertEqual(actual.gps, (10, 20))
        self.assertEqual(requests[0], requests[1])
        payload = requests[1][0]
        self.assertNotIn("private-location", json.dumps(payload))
        self.assertNotIn("private-photographer", json.dumps(payload))
        self.assertEqual(actual.finish_reason, "stop")

    def test_preprocessing_rotates_resizes_and_removes_metadata(self):
        url = task2_image_url(self.path)
        self.assertEqual(url, benchmark.image_url(self.path))
        image_bytes = base64.b64decode(url.split(",", 1)[1])
        self.assertNotIn(b"private-location-description", image_bytes)
        with Image.open(io.BytesIO(image_bytes)) as image:
            self.assertEqual(image.format, "JPEG")
            self.assertEqual(image.mode, "RGB")
            self.assertEqual(image.size, (512, 1024))
            self.assertEqual(len(image.getexif()), 0)
            upper, lower = image.getpixel((256, 128)), image.getpixel((256, 896))
            self.assertGreater(upper[0], 200)
            self.assertLess(upper[2], 20)
            self.assertGreater(lower[2], 200)
            self.assertLess(lower[0], 20)

    def test_small_rgba_and_grayscale_png_match_without_upscaling(self):
        for mode, color in (("RGBA", (10, 20, 30, 128)), ("L", 120)):
            with self.subTest(mode=mode):
                path = self.path.with_name(mode + ".png")
                Image.new(mode, (40, 20), color).save(path)
                url = task2_image_url(path)
                self.assertEqual(url, benchmark.image_url(path))
                with Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))) as image:
                    self.assertEqual(image.size, (40, 20))
                    self.assertEqual(image.mode, "RGB")
                    self.assertEqual(image.format, "JPEG")

    def test_http_retry_statuses_and_delay_match_original_benchmark(self):
        for code in (429, 500, 502, 503, 504, 400, 401, 404, 501, 505):
            with self.subTest(code=code):
                def transport_factory():
                    count = [0]
                    def transport(*args, **kwargs):
                        count[0] += 1
                        if count[0] == 1:
                            raise HTTPError("http://localhost", code, "fixture", {}, io.BytesIO(b"fixture"))
                        return response()
                    return transport
                with patch.object(benchmark.time, "sleep") as baseline_sleep:
                    baseline = self.baseline(transport_factory())
                with patch("geocache.vlm.client.sleep") as client_sleep:
                    actual = self.client(transport_factory()).predict(self.query)
                self.assertEqual(actual.attempts, baseline["attempts"])
                self.assertEqual(actual.gps is not None, baseline["status"] == "ok")
                self.assertEqual(client_sleep.call_args_list, baseline_sleep.call_args_list)
                if actual.attempts == 2:
                    client_sleep.assert_called_once_with(0.5)
                    self.assertIsNone(actual.prompt_tokens)
                    self.assertIsNone(actual.completion_tokens)

    def test_network_failures_retry_once_and_stop_after_second_failure(self):
        for error in (URLError("fixture"), TimeoutError("fixture"), ConnectionResetError("fixture")):
            with self.subTest(error=type(error).__name__):
                calls = []
                def transport(*args, **kwargs):
                    calls.append(1)
                    raise error
                with patch("geocache.vlm.client.sleep") as paused:
                    result = self.client(transport).predict(self.query)
                self.assertEqual(len(calls), 2)
                self.assertEqual(result.attempts, 2)
                self.assertIsNone(result.gps)
                self.assertIsNotNone(result.error)
                paused.assert_called_once_with(0.5)

    def test_incomplete_response_remains_failure_and_records_finish_reason(self):
        baseline = self.baseline(lambda *a, **k: response(envelope(finish="length")))
        result = self.client(lambda *a, **k: response(envelope(finish="length"))).predict(self.query)
        self.assertEqual(baseline["status"], "ok")  # Deliberately document the outcome boundary.
        self.assertIsNone(result.gps)
        self.assertEqual(result.error, "ValueError")
        self.assertEqual(result.finish_reason, "length")
        self.assertEqual(result.prompt_tokens, 100)
        self.assertEqual(result.as_dict()["finish_reason"], "length")

    def test_corrupt_image_fails_before_transport(self):
        self.path.write_bytes(b"not a real image")
        with patch("geocache.vlm.client.urlopen") as transport:
            result = self.client(transport).predict(self.query)
        transport.assert_not_called()
        self.assertEqual(result.attempts, 0)
        self.assertIsNone(result.gps)
        self.assertIsNotNone(result.error)

    def test_profile_rejects_request_drift_and_reports_resolved_settings(self):
        for kwargs in ({"retries": 0}, {"retries": 2}, {"retries": True},
                       {"max_tokens": 128}, {"max_tokens": 96.0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.client(lambda *a, **k: response(), **kwargs)
        with self.assertRaises(ValueError):
            VisionClient("http://localhost/v1", "fixture", profile="unknown")
        client = self.client(lambda *a, **k: response(), api_key="secret-api-key")
        settings = client.request_settings()
        self.assertEqual(settings["max_tokens"], 96)
        self.assertEqual(settings["max_attempts"], 2)
        self.assertEqual(settings["seed"], 20261114)
        self.assertEqual(settings["required_finish_reason"], "stop")
        self.assertNotIn("secret-api-key", json.dumps(settings))
        settings["structured_outputs"]["json"]["required"].append("mutated")
        self.assertEqual(client.request_settings()["structured_outputs"]["json"], benchmark.SCHEMA)


class GenericAndEnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "fixture.jpg"
        self.path.write_bytes(b"original generic client fixture bytes")
        self.query = Query(self.path.name, "fixture-author", str(self.path))

    def test_generic_default_request_is_unchanged(self):
        requests = []
        def transport(request, timeout):
            requests.append(json.loads(request.data))
            return response()
        client = VisionClient("http://localhost/v1", "fixture", transport=transport)
        self.assertEqual(client.predict(self.query).gps, (10, 20))
        self.assertEqual(client.retries, 0)
        expected_url = "data:image/jpeg;base64," + base64.b64encode(self.path.read_bytes()).decode("ascii")
        self.assertEqual(requests, [{"model": "fixture", "temperature": 0, "max_tokens": 128,
                                    "messages": [{"role": "user", "content": [
                                        {"type": "text", "text": PROMPT},
                                        {"type": "image_url", "image_url": {"url": expected_url}}]}]}])

    def test_existing_positional_arguments_and_retry_behavior_are_preserved(self):
        calls = []
        def transport(request, timeout):
            calls.append((json.loads(request.data), timeout, request.get_header("Authorization")))
            if len(calls) < 3:
                raise HTTPError("http://localhost", 501, "fixture", {}, None)
            return response()
        client = VisionClient("http://localhost/v1", "fixture", "key", 7, 2, 17, transport)
        with patch("geocache.vlm.client.sleep") as paused:
            result = client.predict(self.query)
        self.assertEqual(result.gps, (10, 20))
        self.assertEqual(result.attempts, 3)
        self.assertEqual([c.args[0] for c in paused.call_args_list], [1, 2])
        self.assertEqual(calls[-1][0]["max_tokens"], 17)
        self.assertEqual(calls[-1][1:], (7, "Bearer key"))

    def test_generic_client_import_does_not_require_pillow(self):
        code = """
import builtins
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name == 'PIL' or name.startswith('PIL.'):
        raise AssertionError('generic client imported Pillow')
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
from geocache.vlm.client import VisionClient
client = VisionClient('http://localhost/v1', 'fixture')
assert client.profile == 'generic'
"""
        result = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_malformed_envelopes_are_explicit_failures(self):
        malformed = [None, [], "string", 1, {}, {"choices": None}, {"choices": {}},
                     {"choices": []}, {"choices": [None]}, {"choices": [[]]},
                     {"choices": [{"message": None}]}, {"choices": [{"message": []}]},
                     {"choices": [{"message": {}}]},
                     {"choices": [{"message": {"content": []}}]},
                     {"choices": [{"message": {"content": None}}]}]
        for usage in ([], "bad", 1, False, {"prompt_tokens": -1}, {"prompt_tokens": True},
                      {"completion_tokens": "10"}):
            body = envelope()
            body["usage"] = usage
            malformed.append(body)
        for finish in ([], {}, 1, False):
            malformed.append(envelope(finish=finish))
        for body in malformed:
            with self.subTest(body=body):
                calls = []
                def transport(*args, **kwargs):
                    calls.append(1)
                    return io.BytesIO(json.dumps(body).encode())
                result = VisionClient("http://localhost/v1", "fixture", retries=2,
                                      transport=transport).predict(self.query)
                self.assertEqual(len(calls), 1)
                self.assertEqual(result.attempts, 1)
                self.assertIsNone(result.gps)
                self.assertEqual(result.error, "ValueError")

    def test_missing_or_null_usage_is_allowed_but_unknown(self):
        body = envelope()
        body.pop("usage")
        result = VisionClient("http://localhost/v1", "fixture",
                              transport=lambda *a, **k: response(body)).predict(self.query)
        self.assertEqual(result.gps, (10, 20))
        self.assertIsNone(result.prompt_tokens)
        body["usage"] = None
        result = VisionClient("http://localhost/v1", "fixture",
                              transport=lambda *a, **k: response(body)).predict(self.query)
        self.assertEqual(result.gps, (10, 20))
        self.assertIsNone(result.completion_tokens)

    def test_nontext_coordinate_input_is_value_error(self):
        for value in (None, [], {}, 1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_coordinates(value)

    def test_unexpected_transport_bug_is_not_silenced(self):
        def transport(*args, **kwargs):
            raise AttributeError("fixture programming bug")
        with self.assertRaises(AttributeError):
            VisionClient("http://localhost/v1", "fixture", transport=transport).predict(self.query)


if __name__ == "__main__":
    unittest.main()
