"""Configurable vLLM-compatible vision client; no model choice is silently made.

Only the image and a fixed prompt go to the model. Retrieval coordinates, filenames,
photographer IDs and ground truth are not included. Invalid output is an explicit
failure, never (0, 0) or a silently substituted retrieval prediction.
"""
from dataclasses import asdict, dataclass
import base64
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

    def as_dict(self):
        return asdict(self)


def parse_coordinates(text):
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


class VisionClient:
    def __init__(self, base_url, model, api_key=None, timeout=120, retries=0,
                 max_tokens=128, transport=None):
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("provide an HTTP(S) vLLM-compatible base URL without embedded credentials")
        if not model or not math.isfinite(timeout) or timeout <= 0 or retries not in range(4) or max_tokens < 1:
            raise ValueError("model, positive timeout/max_tokens, and retries 0..3 required")
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model, self.api_key, self.timeout = model, api_key, timeout
        self.retries, self.max_tokens, self.transport = retries, max_tokens, transport or urlopen

    def predict(self, query):
        start, attempts = perf_counter(), 0
        prompt_tokens = completion_tokens = None
        try:
            mime = mimetypes.guess_type(query.image_path)[0]
            if mime not in {"image/jpeg", "image/png", "image/webp"}:
                raise ValueError("supported image formats: JPEG, PNG, WebP")
            encoded = base64.b64encode(Path(query.image_path).read_bytes()).decode("ascii")
            payload = {"model": self.model, "temperature": 0, "max_tokens": self.max_tokens,
                       "messages": [{"role": "user", "content": [
                           {"type": "text", "text": PROMPT},
                           {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}}]}]}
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
                except (HTTPError, URLError, TimeoutError, socket.timeout) as exc:
                    retryable = not isinstance(exc, HTTPError) or exc.code == 429 or 500 <= exc.code < 600
                    if attempt == self.retries or not retryable:
                        raise
                    sleep(min(2 ** attempt, 4))
            # After any failed attempt, total billed tokens are unknown even if retry succeeds.
            usage = body.get("usage") or {}
            if attempts == 1:
                for key in ("prompt_tokens", "completion_tokens"):
                    if key in usage and (type(usage[key]) is not int or usage[key] < 0):
                        raise ValueError("invalid token usage")
                prompt_tokens, completion_tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
            choice = body["choices"][0]
            if choice.get("finish_reason") != "stop":
                raise ValueError("incomplete or filtered model response")
            gps = parse_coordinates(choice["message"]["content"])
            return VLMResult(gps, self.model, perf_counter() - start, attempts,
                             prompt_tokens, completion_tokens, "abstained" if gps is None else None)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            # Error class/code suffices for diagnosis; do not persist server bodies or credentials.
            code = f"HTTP_{exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
            return VLMResult(None, self.model, perf_counter() - start, attempts,
                             prompt_tokens, completion_tokens, code)
