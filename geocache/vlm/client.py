"""Configurable vLLM-compatible vision client; no model choice is silently made.

Only the image and a fixed prompt go to the model. Retrieval coordinates, filenames,
photographer IDs and ground truth are not included. Invalid output is an explicit
failure, never (0, 0) or a silently substituted retrieval prediction.

The optional task2 profile reproduces the Task 2 image preparation and request.
Response handling remains stricter: incomplete responses fail, and token totals
after a retry remain unknown. The historical benchmark is left unchanged.
"""
from dataclasses import asdict, dataclass
import base64
from copy import deepcopy
from io import BytesIO
import json
import math
import mimetypes
from pathlib import Path
import socket
from time import perf_counter, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from geocache.contracts import coordinates

PROMPT = ('Estimate where this photo was taken. Return only one JSON object with numeric '
          '"latitude" and "longitude" in decimal degrees. If you cannot make a guess, '
          'return {"abstain": true}. Do not include explanations or other coordinates.')
TASK2_PROMPT = (
    "Estimate the location where this photograph was taken. Give your best guess even if "
    "uncertain. Return one JSON object with numeric keys latitude and longitude in decimal "
    "degrees. Do not include explanations or extra keys."
)
TASK2_SCHEMA = {
    "type": "object",
    "properties": {"latitude": {"type": "number"}, "longitude": {"type": "number"}},
    "required": ["latitude", "longitude"],
    "additionalProperties": False,
}
TASK2_RETRY_HTTP = (429, 500, 502, 503, 504)


@dataclass
class VLMResult:
    gps: object
    model: str
    elapsed_s: float
    attempts: int
    prompt_tokens: object = None
    completion_tokens: object = None
    error: object = None
    provenance: str = "live"
    finish_reason: object = None

    def as_dict(self):
        return asdict(self)


def parse_coordinates(text):
    if not isinstance(text, str):
        raise ValueError("coordinate response must be text")
    text = text.strip()
    if text.startswith("```json\n") and text.endswith("```"):
        text = text[8:-3].strip()
    elif text.startswith("```\n") and text.endswith("```"):
        text = text[4:-3].strip()
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON coordinate key")
            result[key] = value
        return result
    value = json.loads(text, object_pairs_hook=unique_object)
    if not isinstance(value, dict):
        raise ValueError("expected one JSON coordinate object")
    if set(value) == {"abstain"} and value["abstain"] is True:
        return None
    if set(value) != {"latitude", "longitude"}:
        raise ValueError("expected exactly latitude and longitude")
    if any(type(value[k]) not in {int, float} for k in value):
        raise ValueError("coordinates must be JSON numbers")
    return coordinates(value["latitude"], value["longitude"])


def task2_image_url(path):
    """Match scripts/pace/task2/benchmark.py:image_url; Pillow is profile-only."""
    from PIL import Image, ImageOps

    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
    image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    with BytesIO() as encoded:
        image.save(encoded, format="JPEG", quality=90)
        return "data:image/jpeg;base64," + base64.b64encode(encoded.getvalue()).decode("ascii")


class VisionClient:
    def __init__(self, base_url, model, api_key=None, timeout=120, retries=None,
                 max_tokens=None, transport=None, profile="generic"):
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("provide an HTTP(S) vLLM-compatible base URL without embedded credentials")
        if profile not in {"generic", "task2"}:
            raise ValueError("VLM request profile must be generic or task2")
        retries = (1 if profile == "task2" else 0) if retries is None else retries
        max_tokens = (96 if profile == "task2" else 128) if max_tokens is None else max_tokens
        if not model or not math.isfinite(timeout) or timeout <= 0 or retries not in range(4) or max_tokens < 1:
            raise ValueError("model, positive timeout/max_tokens, and retries 0..3 required")
        if profile == "task2" and (type(retries) is not int or type(max_tokens) is not int
                                   or retries != 1 or max_tokens != 96):
            raise ValueError("task2 profile requires retries=1 and max_tokens=96")
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model, self.api_key, self.timeout = model, api_key, timeout
        self.retries, self.max_tokens, self.transport = retries, max_tokens, transport or urlopen
        self.profile = profile

    def request_settings(self):
        """Serializable request provenance, excluding credentials and image data."""
        task2 = self.profile == "task2"
        return {
            "profile": self.profile, "model": self.model, "temperature": 0,
            "max_tokens": self.max_tokens, "seed": 20261114 if task2 else None,
            "prompt": TASK2_PROMPT if task2 else PROMPT,
            "structured_outputs": {"json": deepcopy(TASK2_SCHEMA)} if task2 else None,
            "content_order": ["image_url", "text"] if task2 else ["text", "image_url"],
            "image_preprocessing": ({"exif_transpose": True, "mode": "RGB", "resize_long_side": 1024,
                                     "resample": "LANCZOS", "format": "JPEG", "quality": 90,
                                     "copy_metadata": False} if task2 else {"original_bytes": True}),
            "timeout_s": self.timeout, "max_attempts": self.retries + 1,
            "retryable_http_statuses": list(TASK2_RETRY_HTTP) if task2 else [429] + list(range(500, 600)),
            "retry_delays_s": [0.5] if task2 else [min(2 ** i, 4) for i in range(self.retries)],
            "required_finish_reason": "stop", "retry_token_usage": "unknown",
        }

    def _payload(self, image_path):
        if self.profile == "task2":
            return {"model": self.model, "temperature": 0, "max_tokens": self.max_tokens,
                    "seed": 20261114, "structured_outputs": {"json": deepcopy(TASK2_SCHEMA)},
                    "messages": [{"role": "user", "content": [
                        {"type": "image_url", "image_url": {"url": task2_image_url(image_path)}},
                        {"type": "text", "text": TASK2_PROMPT},
                    ]}]}
        mime = mimetypes.guess_type(image_path)[0]
        if mime not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValueError("supported image formats: JPEG, PNG, WebP")
        encoded = base64.b64encode(Path(image_path).read_bytes()).decode("ascii")
        return {"model": self.model, "temperature": 0, "max_tokens": self.max_tokens,
                "messages": [{"role": "user", "content": [
                    {"type": "text", "text": PROMPT},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}}]}]}

    def predict(self, query):
        start, attempts = perf_counter(), 0
        prompt_tokens = completion_tokens = None
        finish_reason = None
        try:
            payload = self._payload(query.image_path)
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            request = Request(self.url, data=json.dumps(payload).encode(), headers=headers, method="POST")
            for attempt in range(self.retries + 1):
                attempts += 1
                try:
                    with self.transport(request, timeout=self.timeout) as response:
                        body = json.loads(response.read())
                    break
                except (HTTPError, URLError, TimeoutError, socket.timeout, ConnectionError) as exc:
                    if isinstance(exc, ConnectionError) and self.profile != "task2":
                        raise
                    retryable = not isinstance(exc, HTTPError) or (
                        exc.code in TASK2_RETRY_HTTP if self.profile == "task2"
                        else exc.code == 429 or 500 <= exc.code < 600)
                    if attempt == self.retries or not retryable:
                        raise
                    sleep(0.5 if self.profile == "task2" else min(2 ** attempt, 4))
            if not isinstance(body, dict):
                raise ValueError("API response must be an object")
            usage = body.get("usage")
            if usage is None:
                usage = {}
            if not isinstance(usage, dict):
                raise ValueError("usage must be an object")
            choices = body.get("choices")
            if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                raise ValueError("expected a nonempty choices list of objects")
            choice = choices[0]
            message = choice.get("message")
            if not isinstance(message, dict) or not isinstance(message.get("content"), str):
                raise ValueError("expected message object with text content")
            finish_reason = choice.get("finish_reason")
            if finish_reason is not None and not isinstance(finish_reason, str):
                finish_reason = None
                raise ValueError("finish reason must be text")
            for key in ("prompt_tokens", "completion_tokens"):
                if key in usage and (type(usage[key]) is not int or usage[key] < 0):
                    raise ValueError("invalid token usage")
            # After any failed attempt, total billed tokens are unknown even if retry succeeds.
            if attempts == 1:
                prompt_tokens, completion_tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
            if finish_reason != "stop":
                raise ValueError("incomplete or filtered model response")
            gps = parse_coordinates(message["content"])
            return VLMResult(gps, self.model, perf_counter() - start, attempts,
                             prompt_tokens, completion_tokens, "abstained" if gps is None else None,
                             finish_reason=finish_reason)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            # Error class/code suffices for diagnosis; do not persist server bodies or credentials.
            code = f"HTTP_{exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
            return VLMResult(None, self.model, perf_counter() - start, attempts,
                             prompt_tokens, completion_tokens, code, finish_reason=finish_reason)
