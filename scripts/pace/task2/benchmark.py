"""Run the always-VLM baseline on a checked GeoCache query manifest."""

from argparse import ArgumentParser
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from io import BytesIO
import json
from pathlib import Path
import random
import socket
from statistics import mean, median, quantiles
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image, ImageOps

from geocache.contracts import coordinates, km
from geocache.vlm.client import parse_coordinates

MODEL = "Qwen/Qwen3-VL-8B-Instruct"
REVISION = "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b"
PROMPT = (
    "Estimate the location where this photograph was taken. Give your best guess even if "
    "uncertain. Return one JSON object with numeric keys latitude and longitude in decimal "
    "degrees. Do not include explanations or extra keys."
)
SCHEMA = {
    "type": "object",
    "properties": {"latitude": {"type": "number"}, "longitude": {"type": "number"}},
    "required": ["latitude", "longitude"],
    "additionalProperties": False,
}
DATASETS = {"im2gps3k": 2997, "yfcc4k": 4536}
DISTANCES = (1, 25, 100, 200, 750, 1500, 2500)


def manifest(mode):
    queries = []
    verified = json.loads(Path("data/verified.json").read_text())
    for dataset, expected in DATASETS.items():
        column = "AUTHOR" if dataset == "im2gps3k" else "3"
        assert verified[dataset] == expected
        with Path(f"data/{dataset}_places365.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if len(rows) != expected or len({r["IMG_ID"] for r in rows}) != expected:
            raise ValueError(f"Invalid manifest: {dataset}")
        if mode == "smoke":
            rows = random.Random(20261114).sample(rows, 12)
        for row in rows:
            truth = coordinates(float(row["LAT"]), float(row["LON"]))
            queries.append((dataset, row["IMG_ID"], row[column], truth))
    return queries


def image_url(path):
    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
    image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    with BytesIO() as encoded:
        image.save(encoded, format="JPEG", quality=90)
        return "data:image/jpeg;base64," + base64.b64encode(encoded.getvalue()).decode("ascii")


def predict(query, url):
    dataset, query_id, photographer, truth = query
    started = time.perf_counter()
    row = {"dataset": dataset, "query_id": query_id, "photographer": photographer,
           "model": MODEL, "truth": truth, "prediction": None, "error_km": None,
           "status": None, "raw_response": None, "api_s": None, "attempts": 0,
           "prompt_tokens": None, "completion_tokens": None}
    path = Path("data", dataset, query_id)
    try:
        picture = image_url(path)
    except OSError as exc:
        row.update(status="image_error", detail=str(exc), request_total_s=time.perf_counter() - started)
        return row
    request = Request(url, headers={"Content-Type": "application/json"}, data=json.dumps({
        "model": MODEL, "temperature": 0, "max_tokens": 96, "seed": 20261114,
        "structured_outputs": {"json": SCHEMA},
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": picture}},
            {"type": "text", "text": PROMPT},
        ]}],
    }).encode())
    api_started = time.perf_counter()
    response = None
    for attempt in (1, 2):
        row["attempts"] = attempt
        try:
            with urlopen(request, timeout=120) as f:
                response = json.load(f)
            break
        except HTTPError as exc:
            row.update(status=f"http_{exc.code}", detail=exc.read(900).decode("utf-8", "replace"))
            if exc.code not in (429, 500, 502, 503, 504):
                break
        except (URLError, socket.timeout, ConnectionError) as exc:
            row.update(status="transport_error", detail=str(exc))
        except ValueError as exc:
            row.update(status="invalid_api_response", detail=str(exc))
            break
        if attempt == 1:
            time.sleep(0.5)
    row["api_s"] = time.perf_counter() - api_started
    if response is not None:
        row.pop("detail", None)
        try:
            choice = response["choices"][0]
            usage = response.get("usage") or {}
            row["prompt_tokens"] = usage.get("prompt_tokens")
            row["completion_tokens"] = usage.get("completion_tokens")
            text = choice["message"]["content"]
            row["raw_response"] = text
            row["finish_reason"] = choice.get("finish_reason")
            answer = parse_coordinates(text)
            if answer is None:
                row["status"] = "abstained"
            else:
                row.update(status="ok", prediction=answer, error_km=km(answer, truth))
        except (ValueError, AttributeError, TypeError, KeyError, IndexError) as exc:
            row.update(status="invalid_coordinates", detail=str(exc))
    row["request_total_s"] = time.perf_counter() - started
    return row


def metrics(rows):
    counts = Counter(r["status"] for r in rows)
    latencies = [r["api_s"] for r in rows if r["api_s"] is not None]
    valid = [r["error_km"] for r in rows if r["error_km"] is not None]
    result = {
        "n": len(rows), "valid_coordinates": counts["ok"], "status_counts": dict(counts),
        "coordinate_rate": counts["ok"] / len(rows),
        "accuracy_within_km": {str(d): sum(e <= d for e in valid) / len(rows) for d in DISTANCES},
        "median_valid_error_km": median(valid) if valid else None,
    }
    if latencies:
        result["request_latency_s"] = {
            "mean": mean(latencies), "p50": median(latencies),
            "p95": quantiles(latencies, n=100, method="inclusive")[94] if len(latencies) > 1 else latencies[0],
        }
    return result


def write_summary(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def run(url, mode, workers):
    tasks = manifest(mode)
    out = Path("results")
    out.mkdir(exist_ok=True)
    report = {"model": MODEL, "model_revision": REVISION, "mode": mode,
              "prompt": PROMPT, "concurrency": workers, "resize_long_side": 1024,
              "max_output_tokens": 96, "temperature": 0,
              "datasets": {}, "timing": {}}
    rows = []
    start = time.perf_counter()
    with (out / f"{mode}-predictions.jsonl").open("x", encoding="utf-8") as stream:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for dataset in DATASETS:
                group = [t for t in tasks if t[0] == dataset]
                group_rows = []
                started = time.perf_counter()
                for row in pool.map(lambda task: predict(task, url), group):
                    stream.write(json.dumps(row, allow_nan=False) + "\n")
                    stream.flush()
                    group_rows.append(row)
                    if len(group_rows) % 100 == 0:
                        print(f"{dataset}: {len(group_rows)}/{len(group)}", flush=True)
                wall = time.perf_counter() - started
                result = metrics(group_rows)
                result.update(batch_wall_s=wall, allocated_gpu_seconds_per_photo=wall / len(group_rows),
                              photos_per_second=len(group_rows) / wall)
                report["datasets"][dataset] = result
                rows.extend(group_rows)
                print(f"{dataset}: {result['valid_coordinates']}/{len(group_rows)} valid coordinates, {wall:.1f} s", flush=True)
    if len(rows) != len(tasks) or len({(r["dataset"], r["query_id"]) for r in rows}) != len(tasks):
        raise RuntimeError("Prediction file has missing or duplicate queries")
    wall = time.perf_counter() - start
    report["combined"] = metrics(rows)
    report["timing"].update(batch_wall_s=wall, allocated_gpu_count=1,
                            allocated_gpu_seconds_per_photo=wall / len(tasks),
                            photos_per_second=len(tasks) / wall,
                            meaning="one GPU allocated during workload; includes request, image preparation and recording; excludes model startup and smoke")
    if mode == "smoke":
        report["smoke_passed"] = (
            report["combined"]["valid_coordinates"] >= 22
            and all(item["valid_coordinates"] >= 10 for item in report["datasets"].values())
        )
    write_summary(out / f"{mode}-summary.json", report)
    if mode == "smoke" and not report["smoke_passed"]:
        raise SystemExit("Invalid coordinate rate in smoke test; full benchmark not started.")


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("mode", choices=("smoke", "full"))
    p.add_argument("--url", required=True)
    p.add_argument("--workers", type=int, default=12)
    args = p.parse_args()
    if args.workers < 1:
        p.error("--workers must be positive")
    run(args.url, args.mode, args.workers)
