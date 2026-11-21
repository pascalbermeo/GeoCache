"""Task 5 addendum: exact G3 search on one A40 and pipelined embedding timing.

The search phase loads the full FP32 IndexFlatIP payload onto the GPU and reruns the
Task 5 exact search, exclusion and frozen-router measurement (CPU job CPU_EXACT_REFERENCE's module,
imported unchanged) with GPU matrix products. Results are reconciled against job CPU_EXACT_REFERENCE
and the frozen Task 4 records. The embedding phase re-times G3 on the same 512-image
samples with background decode workers; vectors must match job EMBED_REFERENCE's FP32 arrays.
No VLM, recalibration or geolocation-accuracy claim.
"""
import csv
import gc
import hashlib
import importlib.util
from importlib.metadata import version
import json
import os
from pathlib import Path
import struct
import sys
import time
import threading
from datetime import datetime, timezone

import numpy as np
import torch
from PIL import Image
from task5_gpu_eligibility import validate_matched_vlm

# Private evidence locations are explicit local inputs; no operational run IDs are published.
EMBED_REL = os.environ["GEO_TASK5_EMBED_RESULTS_REL"]
EXACT_REL = os.environ["GEO_TASK5_EXACT_RESULTS_REL"]
ASSETS_REL = os.environ["GEO_TASK5_ASSETS_RESULTS_REL"]
IMAGES_REL = os.environ["GEO_TASK5_IMAGES_REL"]
EXACT_MODULE_SHA = "7037345db07b036466ca4e70246f489406d39fe6afe4eb50dfebfe91a76b7ee4"
G3_SNAPSHOT_SHA = "595caada21d5b7b4e6d0cea7b59f8ab232713b1d80a84880a918720f5d7124d2"
PACKAGES = {"numpy": "1.26.4", "faiss-cpu": "1.13.0", "torch": "2.1.1+cu121",
            "transformers": "4.42.0", "pandas": "2.3.3", "Pillow": "11.3.0"}
# FAISS IndexFlatIP serialization: fourcc, d, ntotal, two dummies, is_trained, metric, float count.
HEADER = struct.Struct("<4siqqqBiQ")
GPU_CHUNK_ROWS, STAGE_ROWS = 524288, 32768
# Threshold ties are recovered from every valid row, not a finite candidate margin.
GPU_WORKSPACE_HEADROOM_BYTES = 4 * 1024**3
SANITY_QUERIES, SANITY_MIN_TOP1 = 64, 60
EMBED_WORKERS = int(os.environ.get("GEO_EMBED_WORKERS", "3"))
EMBED_PREFETCH, LOADER_TIMEOUT_S = 2, 300
SCOPES = (("first256", 256), ("all512", 512))
DATASETS = ("im2gps3k", "yfcc4k")


def sha256_file(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def append_json(path, value):
    with Path(path).open("a") as stream:
        stream.write(json.dumps(value, allow_nan=False) + "\n")


def json_lines(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def sync(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def gpu_memory():
    free, total = torch.cuda.mem_get_info()
    return {"torch_allocated_bytes": torch.cuda.memory_allocated(),
            "torch_reserved_bytes": torch.cuda.memory_reserved(),
            "torch_peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "torch_peak_reserved_bytes": torch.cuda.max_memory_reserved(),
            "device_free_bytes": free, "device_total_bytes": total}


class MemorySampler:
    """One-second CPU/GPU memory snapshots; sampled peaks are lower bounds."""

    def __init__(self, out, ex):
        self.out, self.ex = out, ex
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.phase, self.samples, self.failures, self.maxima = "startup", 0, 0, {}
        self.started = time.perf_counter()

    def run(self):
        torch.cuda.set_device(0)
        while True:
            try:
                values = {**gpu_memory(), **self.ex.memory()}
                values["parent_process_rss_bytes"] = values.pop("rss_bytes")
                values["device_used_bytes"] = values["device_total_bytes"] - values["device_free_bytes"]
                append_json(self.out / "sampled-memory.jsonl", {
                    "elapsed_s": time.perf_counter() - self.started, "phase": self.phase, **values})
                self.samples += 1
                for key in ("device_used_bytes", "torch_allocated_bytes", "torch_reserved_bytes", "parent_process_rss_bytes"):
                    self.maxima[key] = max(self.maxima.get(key, 0), values[key])
            except Exception as error:
                self.failures += 1
                append_json(self.out / "sampled-memory-errors.jsonl", {"phase": self.phase,
                    "elapsed_s": time.perf_counter() - self.started, "error_class": type(error).__name__})
            if self.stop_event.wait(1.0):
                break

    def start(self):
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.thread.join(timeout=10)
        summary = {"successful_samples": self.samples, "failed_samples": self.failures,
            "sampler_stopped": not self.thread.is_alive(), "interval_s": 1.0,
            "sampled_max_bytes": self.maxima,
            "scope": "CPU RSS of main process; whole visible CUDA device usage; Torch allocator counters. Sampled peaks are lower bounds. Worker RSS is not measured by these main-process samples; Slurm batch MaxRSS is retained separately with its scheduler scope. No active-GPU-time inference."}
        write_json(self.out / "sampled-memory-summary.json", summary)
        return summary


def load_exact_module(root, out):
    exact_dir = root / EXACT_REL
    module_path = out / "task5_exact_full_module.py"
    actual = sha256_file(module_path)
    if actual != read_json(exact_dir / "inputs.json")["measurement_source_sha256"]:
        raise RuntimeError("Copied exact module differs from the job CPU_EXACT_REFERENCE inputs.json receipt")
    if actual != EXACT_MODULE_SHA:
        raise RuntimeError("Job CPU_EXACT_REFERENCE measurement module differs from the reviewed repository copy")
    spec = importlib.util.spec_from_file_location("task5_exact_full", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if (module.INDEX_ROWS, module.DIMENSION, module.EMBED_REL) != (
            4122119, 2304, EMBED_REL):
        raise RuntimeError("Unexpected exact-module constants")
    completion = read_json(exact_dir / "completion.json")
    if completion.get("measurement_complete") is not True:
        raise RuntimeError("Job CPU_EXACT_REFERENCE did not record a complete measurement")
    return module, exact_dir


# ----------------------------------------------------------------------------- search

def order_by(scores, rows, descending_rows):
    """Stable sort by descending score, with rows ascending or descending inside exact ties."""
    rows, order = torch.sort(rows, dim=1, descending=descending_rows, stable=True)
    scores = torch.gather(scores, 1, order)
    scores, order = torch.sort(scores, dim=1, descending=True, stable=True)
    return scores, torch.gather(rows, 1, order)


def chunk_topk(scores, k, offset):
    """Select descending scores / smallest rows, including all cutoff ties.

    topk is used only to obtain the kth score and strict winners. All rows equal
    to that score participate in a separate smallest-row selection, so arbitrary
    topk membership cannot discard the preferred boundary rows.
    """
    count = scores.shape[1]
    take = min(k, count)
    values, rows = torch.topk(scores, take, dim=1, largest=True, sorted=False)
    threshold = values.min(dim=1, keepdim=True).values
    strict = values > threshold
    row_ids = torch.arange(count, device=scores.device, dtype=torch.int64).unsqueeze(0)
    boundary_rows = torch.where(scores == threshold, row_ids, count)
    ties = torch.topk(boundary_rows, take, dim=1, largest=False, sorted=False).values
    del boundary_rows
    tie_scores = torch.where(ties < count, threshold, float("-inf"))
    values = torch.cat((torch.where(strict, values, float("-inf")), tie_scores), dim=1)
    rows = torch.cat((rows, ties), dim=1) + offset
    values, rows = order_by(values, rows, descending_rows=False)
    return values[:, :take], rows[:, :take]


class GpuExactIP:
    """Exhaustive FP32 inner-product search, with deterministic exact-score ties.

    Equal-shaped GEMMs reduce chunk-shape variation. CPU/GPU and batch-shape
    rounding can still differ, so empirical reconciliation remains necessary.
    """

    def __init__(self, chunks, valid_rows, dimension):
        if (not chunks or len({tuple(chunk.shape) for chunk in chunks}) != 1
                or len(valid_rows) != len(chunks)
                or any(not 0 < n <= chunk.shape[0] for n, chunk in zip(valid_rows, chunks))
                or any(chunk.shape[1] != dimension for chunk in chunks)):
            raise ValueError("Invalid equal-shape device chunks")
        self.chunks, self.valid_rows, self.d = chunks, valid_rows, dimension
        self.ntotal = sum(valid_rows)
        self.device = chunks[0].device

    def search(self, vectors, k):
        queries = np.ascontiguousarray(vectors, dtype=np.float32)
        if (queries.ndim != 2 or queries.shape[1] != self.d or not len(queries)
                or not np.isfinite(queries).all() or not 0 < k <= self.ntotal):
            raise ValueError("Invalid query shape or search depth")
        q = torch.from_numpy(queries).to(self.device)
        best_scores = best_rows = None
        offset = 0
        for chunk, valid in zip(self.chunks, self.valid_rows):
            scores = torch.mm(q, chunk.t())
            values, rows = chunk_topk(scores[:, :valid], k, offset)
            del scores
            if best_scores is not None:
                values = torch.cat((best_scores, values), dim=1)
                rows = torch.cat((best_rows, rows), dim=1)
                # No unstable pruning before the complete candidate tie order.
                values, rows = order_by(values, rows, descending_rows=False)
                values, rows = values[:, :k], rows[:, :k]
            best_scores, best_rows = values, rows
            offset += valid
        best_scores, best_rows = order_by(best_scores, best_rows, descending_rows=True)
        return best_scores.cpu().numpy(), best_rows.cpu().numpy()


def gpu_self_test(device):
    """Small correctness checks inside the allocated run, before corpus loading."""
    import faiss
    random = np.random.RandomState(20261120)
    cases = {"all_equal": np.zeros((640, 8), dtype=np.float32),
             "mixed_integer_ties": random.randint(-2, 3, size=(640, 8)).astype(np.float32),
             "negative_padding": np.ones((640, 8), dtype=np.float32)}
    checks = []
    for label, matrix in cases.items():
        cpu_index = faiss.IndexFlatIP(8)
        cpu_index.add(matrix)
        chunks, valid_rows = [], []
        for first in range(0, len(matrix), 256):
            n = min(256, len(matrix) - first)
            padded = np.zeros((256, 8), dtype=np.float32)
            padded[:n] = matrix[first:first + n]
            chunks.append(torch.from_numpy(padded).to(device))
            valid_rows.append(n)
        index = GpuExactIP(chunks, valid_rows, 8)
        for size in (1, 2, 64):
            queries = np.tile(np.eye(8, dtype=np.float32), (8, 1))[:size]
            if label == "negative_padding":
                queries *= -1
            raw = queries @ matrix.T
            for depth in (20, 220):
                expected_rows = []
                for scores in raw:
                    kept = sorted(range(len(scores)), key=lambda row: (-float(scores[row]), row))[:depth]
                    expected_rows.append(sorted(kept, key=lambda row: (-float(scores[row]), -row)))
                expected_rows = np.asarray(expected_rows, dtype=np.int64)
                expected_scores = np.take_along_axis(raw, expected_rows, axis=1)
                scores, rows = index.search(queries, depth)
                cpu_scores, cpu_rows = cpu_index.search(queries, depth)
                if not (np.array_equal(rows, expected_rows) and np.array_equal(scores, expected_scores)):
                    raise RuntimeError("GPU exact tie/padding self-test failed: " + label)
                checks.append({"case": label, "batch_size": size, "depth": depth, "passed": True,
                    "cpu_faiss_same_tie_order": bool(np.array_equal(cpu_rows, expected_rows)),
                    "cpu_faiss_same_scores": bool(np.array_equal(cpu_scores, expected_scores))})
        del index, chunks, cpu_index
    gc.collect()
    torch.cuda.empty_cache()
    return {"status": "passed", "checks": checks,
            "scope": "Synthetic exactly representable scores; deterministic tie membership/order, multi-chunk merging and padding. Not a performance pilot or full floating-point equivalence proof."}


def read_header(path, rows, dimension, expected_bytes):
    with Path(path).open("rb") as stream:
        raw = stream.read(HEADER.size)
    fourcc, d, ntotal, _, _, trained, metric, floats = HEADER.unpack(raw)
    size = Path(path).stat().st_size
    if (fourcc != b"IxFI" or d != dimension or ntotal != rows or trained != 1 or metric != 0
            or floats != rows * dimension or size != expected_bytes or size != HEADER.size + 4 * floats):
        raise ValueError("Unexpected IndexFlatIP serialization header")
    return {"fourcc": fourcc.decode(), "dimension": d, "ntotal": ntotal, "is_trained": True,
            "metric_type": metric, "float_count": floats, "payload_offset_bytes": HEADER.size}


def load_to_device(path, rows, dimension, device):
    padded_bytes = ((rows + GPU_CHUNK_ROWS - 1) // GPU_CHUNK_ROWS) * GPU_CHUNK_ROWS * dimension * 4
    free, _ = torch.cuda.mem_get_info()
    if free < padded_bytes + GPU_WORKSPACE_HEADROOM_BYTES:
        raise RuntimeError("Insufficient free VRAM for padded corpus plus 4 GiB workspace headroom")
    stage = torch.empty((STAGE_ROWS, dimension), dtype=torch.float32, pin_memory=device.type == "cuda")
    view = stage.numpy()
    chunks, valid_rows = [], []
    with Path(path).open("rb", buffering=0) as stream:
        stream.seek(HEADER.size)
        for first in range(0, rows, GPU_CHUNK_ROWS):
            count = min(GPU_CHUNK_ROWS, rows - first)
            chunk = torch.empty((GPU_CHUNK_ROWS, dimension), dtype=torch.float32, device=device)
            chunk[count:].zero_()
            for start in range(0, count, STAGE_ROWS):
                n = min(STAGE_ROWS, count - start)
                buffer = memoryview(view[:n]).cast("B")
                filled = 0
                while filled < len(buffer):
                    got = stream.readinto(buffer[filled:])
                    if not got:
                        raise EOFError("Index payload ended early")
                    filled += got
                chunk[start:start + n].copy_(stage[:n])
            chunks.append(chunk)
            valid_rows.append(count)
        if stream.read(1):
            raise ValueError("Unexpected bytes after the index payload")
    sync(device)
    return chunks, valid_rows


def validate_device_index(chunks, valid_rows, norm_squared):
    finite, worst = True, 0.0
    for chunk, valid in zip(chunks, valid_rows):
        for start in range(0, valid, STAGE_ROWS):
            part = chunk[start:min(start + STAGE_ROWS, valid)]
            finite = finite and bool(torch.isfinite(part).all())
            norms = torch.einsum("ij,ij->i", part, part)
            worst = max(worst, float((norms - norm_squared).abs().max()))
    return finite, worst


def load_cpu_references(ex, exact_dir, datasets):
    references = {}
    for name, data in datasets.items():
        folder = exact_dir / name
        meta = read_json(folder / "reference.json")
        path = folder / "full-reference.npz"
        if sha256_file(path) != meta["files"]["full-reference.npz"]["sha256"]:
            raise RuntimeError("Job CPU_EXACT_REFERENCE full reference hash differs: " + name)
        if meta["query_ids"] != [q.query_id for q in data["queries"]] or meta["depth"] != data["depth"]:
            raise RuntimeError("Job CPU_EXACT_REFERENCE reference order or depth differs: " + name)
        with np.load(path, allow_pickle=False) as arrays:
            arrays = {key: arrays[key] for key in ("deep_scores", "deep_rows", "scores", "rows")}
        records = json_lines(folder / "fresh-records.jsonl")
        if [r["query_id"] for r in records] != meta["query_ids"]:
            raise RuntimeError("Job CPU_EXACT_REFERENCE fresh-record order differs: " + name)
        references[name] = {**arrays, "records": records, "reference_sha256": sha256_file(path),
                            "records_sha256": sha256_file(folder / "fresh-records.jsonl")}
    return references


def sanity_check(index, data, reference):
    vectors = np.asarray(data["vectors"][:SANITY_QUERIES])
    scores, rows = index.search(vectors, data["depth"])
    agree = int(np.sum(rows[:, 0] == reference["deep_rows"][:SANITY_QUERIES, 0]))
    result = {"queries": SANITY_QUERIES, "top1_row_agreement": agree,
              "top1_score_max_abs_difference": float(np.max(np.abs(scores[:, 0] - reference["deep_scores"][:SANITY_QUERIES, 0])))}
    if agree < SANITY_MIN_TOP1:
        raise RuntimeError("GPU top-1 rows disagree with CPU exact; index payload may be misread: " + json.dumps(result))
    return result


def compare_cpu(ex, gpu_folder, reference):
    with np.load(gpu_folder / "full-reference.npz", allow_pickle=False) as arrays:
        gpu = {key: arrays[key] for key in ("deep_scores", "deep_rows", "scores", "rows")}
    records = json_lines(gpu_folder / "fresh-records.jsonl")
    for key in gpu:
        if gpu[key].shape != reference[key].shape:
            raise RuntimeError("GPU/CPU reference shapes differ: " + key)
    counts = {key: 0 for key in ("deep_order", "deep_set", "top20_order", "top20_set",
                                 "agreement_score", "route", "retrieval_coordinates")}
    mismatches = []
    for i, (fresh, cpu) in enumerate(zip(records, reference["records"])):
        if fresh["query_id"] != cpu["query_id"]:
            raise RuntimeError("GPU/CPU record order differs")
        reasons = []
        if not np.array_equal(gpu["deep_rows"][i], reference["deep_rows"][i]):
            reasons.append("deep_order")
        if set(gpu["deep_rows"][i].tolist()) != set(reference["deep_rows"][i].tolist()):
            reasons.append("deep_set")
        if not np.array_equal(gpu["rows"][i], reference["rows"][i]):
            reasons.append("top20_order")
        if set(gpu["rows"][i].tolist()) != set(reference["rows"][i].tolist()):
            reasons.append("top20_set")
        for key, label in (("score", "agreement_score"), ("route", "route"), ("retrieval", "retrieval_coordinates")):
            if fresh[key] != cpu[key]:
                reasons.append(label)
        for reason in reasons:
            counts[reason] += 1
        if reasons:
            mismatches.append({"manifest_row": fresh["manifest_row"], "query_id": fresh["query_id"],
                "reasons": reasons, "gpu_route": fresh["route"], "cpu_route": cpu["route"],
                "gpu_score": fresh["score"], "cpu_score": cpu["score"],
                "deep_score_max_abs_difference": float(np.max(np.abs(gpu["deep_scores"][i] - reference["deep_scores"][i]))),
                "cpu_adjacent_near_ties": int(np.sum(np.abs(np.diff(reference["deep_scores"][i])) <= ex.ATOL))})
    return {"queries": len(records), "mismatch_counts": counts, "mismatch_queries": len(mismatches),
            "routes_retrieval_gpu": sum(r["route"] == "retrieval" for r in records),
            "routes_retrieval_cpu": sum(r["route"] == "retrieval" for r in reference["records"]),
            "deep_score_max_abs_difference": float(np.max(np.abs(gpu["deep_scores"] - reference["deep_scores"]))),
            "routing_equivalent": counts["route"] == 0 and counts["retrieval_coordinates"] == 0 and counts["agreement_score"] == 0,
            "mismatches": mismatches,
            "note": "Reference batch 64 on both sides. Ordered IDs are strict; near-tie reorderings are reported, not waived."}


def grouped(path, offset_key, fields, skip_first=False):
    groups = {}
    for record in json_lines(path):
        groups.setdefault(int(record["batch_size"]), []).append(record)
    result = {}
    for size, records in sorted(groups.items()):
        result[size] = {}
        for scope, limit in SCOPES:
            chosen = [r for r in records if r[offset_key] < limit and not (skip_first and r[offset_key] == 0)]
            n = sum(int(r["count"]) for r in chosen)
            result[size][scope] = ({"queries": n, **{key: sum(float(r[key]) for r in chosen) / n for key in fields}}
                                   if n else None)
    return result


def search_phase(root, out, ex, exact_dir, device):
    folder = out / "gpu-search"
    folder.mkdir()
    started = time.perf_counter()
    datasets = ex.prepare_inputs(root, folder)
    ex.verify_hash(out / "g3_search_snapshot.py", G3_SNAPSHOT_SHA, "historical exclusion source")
    historical = ex.load_historical(out / "g3_search_snapshot.py")
    references = load_cpu_references(ex, exact_dir, datasets)
    index_path = root / "data/g3/g3.index"
    header = read_header(index_path, ex.INDEX_ROWS, ex.DIMENSION, ex.INDEX_BYTES)
    metadata_path = root / "data/mp16pro/metadata/MP16_Pro_filtered.csv"
    before = time.perf_counter()
    ex.verify_hash(metadata_path, ex.METADATA_SHA, "full index metadata")
    metadata_hash_s = time.perf_counter() - before
    before = time.perf_counter()
    ex.verify_hash(index_path, ex.INDEX_SHA, "full exact index")
    index_hash_s = time.perf_counter() - before
    torch.cuda.reset_peak_memory_stats()
    before = time.perf_counter()
    chunks, valid_rows = load_to_device(index_path, ex.INDEX_ROWS, ex.DIMENSION, device)
    load_s = time.perf_counter() - before
    norm_squared = float(datasets["im2gps3k"]["spec"].norm_squared)
    finite, worst = validate_device_index(chunks, valid_rows, norm_squared)
    if not finite:
        raise RuntimeError("Non-finite values in the device index")
    index = GpuExactIP(chunks, valid_rows, ex.DIMENSION)
    write_json(folder / "index-load.json", {"sha256": ex.INDEX_SHA, "header": header,
        "index_hash_wall_s": index_hash_s, "device_load_wall_s": load_s, "dtype": "float32",
        "chunk_rows": GPU_CHUNK_ROWS, "chunks": len(chunks), "valid_rows": valid_rows,
        "padded_rows": len(chunks) * GPU_CHUNK_ROWS - sum(valid_rows),
        "tie_policy": "All cutoff ties recovered; smallest rows selected, descending-row presentation",
        "workspace_headroom_bytes": GPU_WORKSPACE_HEADROOM_BYTES,
        "payload_bytes": 4 * header["float_count"],
        "norm_squared_expected": norm_squared, "norm_squared_max_abs_deviation": worst,
        "gpu_memory_after_load": gpu_memory(), "host_memory": ex.memory(),
        "load_cache_state": "Full index hash scan precedes the device load; not a cold-storage load"})
    before = time.perf_counter()
    metadata = ex.Metadata.from_csv(metadata_path)
    metadata_load_s = time.perf_counter() - before
    if len(metadata) != ex.INDEX_ROWS:
        raise RuntimeError("Metadata count differs from the exact corpus")
    for name, data in datasets.items():
        depth = historical["exclusion_depth"](
            [q.photo_id for q in data["queries"]], [q.photographer for q in data["queries"]],
            metadata.photo_ids, metadata.photographers)
        if depth != data["depth"]:
            raise RuntimeError("Historical dataset-wide search depth differs: " + name)
    write_json(folder / "metadata-load.json", {"sha256": ex.METADATA_SHA, "rows": len(metadata),
        "hash_wall_s": metadata_hash_s, "load_wall_s": metadata_load_s, "memory": ex.memory()})
    sanity = sanity_check(index, datasets["im2gps3k"], references["im2gps3k"])
    write_json(folder / "sanity.json", sanity)
    write_json(folder / "study-manifest.json", {"seed": ex.SEED, "timing_sample_count_per_dataset": ex.SAMPLE_COUNT,
        "condition_plan": ex.condition_plan(), "batch_sizes": list(ex.BATCH_SIZES),
        "repeats_by_batch_size": ex.REPEATS, "warmup_batches_per_condition": ex.WARMUPS,
        "reference_batch_size": ex.REFERENCE_BATCH, "atol": ex.ATOL, "rtol": ex.RTOL,
        "search": "torch.mm FP32 (TF32 disabled) over equal-shape device chunks; all cutoff ties recovered; "
                  "exact ties keep the smallest rows and list them by descending row; actual CPU FAISS outputs reconciled separately",
        "design_source": "Unchanged job CPU_EXACT_REFERENCE measurement module; only index.search is replaced"})
    measured = ex.run_measurements(index, metadata, datasets, historical, folder)
    eligibility = validate_matched_vlm(root, folder, datasets, ex)
    write_json(folder / "matched-vlm-eligibility.json", eligibility)
    reconciliation = {name: compare_cpu(ex, folder / name, references[name]) for name in datasets}
    write_json(folder / "cpu-exact-reconciliation.json", reconciliation)
    timing = {}
    for name in datasets:
        timing[name] = {
            "gpu": grouped(folder / name / "batches.jsonl", "sample_offset", ("batch_wall_s", "search_s")),
            "cpu_exact_reference": grouped(exact_dir / name / "batches.jsonl", "sample_offset", ("batch_wall_s", "search_s"))}
    write_json(folder / "timing-summary.json", {"datasets": timing,
        "units": "seconds per query: summed batch wall or search phase divided by measured queries",
        "downstream": "batch_wall_s minus search_s: exclusion, metadata, signals, scoring, routing and instrumentation"})
    peak = gpu_memory()
    del index, chunks, metadata
    gc.collect()
    torch.cuda.empty_cache()
    return {"wall_s": time.perf_counter() - started, "sanity": sanity, "gpu_memory_peak": peak,
            "frozen_task4_reconciliation": measured["reconciliation"],
            "frozen_coverage_applicable": measured["frozen_coverage_applicable"],
            "repeated_shape_consistent": measured["repeated_shape_consistent"],
            "cpu_exact_reconciliation": {name: {k: v for k, v in result.items() if k != "mismatches"}
                                         for name, result in reconciliation.items()},
            "matched_vlm_eligibility": eligibility,
            "timing": timing}


# -------------------------------------------------------------------------- embedding

class TimingImages(torch.utils.data.Dataset):
    """Identical decode/processor steps to the job EMBED_REFERENCE measurement, run in loader workers."""

    def __init__(self, paths, processor):
        self.paths, self.processor = [str(path) for path in paths], processor

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        with Image.open(self.paths[index]) as image:
            image.load()
            rgb = image if image.mode == "RGB" else image.convert("RGB")
            try:
                return self.processor(images=rgb, return_tensors="pt")["pixel_values"].reshape(3, 224, 224)
            finally:
                if rgb is not image:
                    rgb.close()


def worker_init(_):
    torch.set_num_threads(1)


def make_loader(dataset, size, device):
    workers = EMBED_WORKERS
    return torch.utils.data.DataLoader(dataset, batch_size=size, shuffle=False, drop_last=False,
        num_workers=workers, pin_memory=device.type == "cuda",
        multiprocessing_context="spawn" if workers else None,
        prefetch_factor=EMBED_PREFETCH if workers else None, persistent_workers=False,
        timeout=LOADER_TIMEOUT_S if workers else 0, worker_init_fn=worker_init if workers else None)


def pipelined_pass(model, embed_batch, dataset, size, device):
    """Fixed order; iterator launch timed separately, readiness/fill remain in first wait."""
    created = time.perf_counter()
    iterator = iter(make_loader(dataset, size, device))
    ready = time.perf_counter()
    sync(device)
    batches, outputs, offset = [], [], 0
    start = time.perf_counter()
    while True:
        before = time.perf_counter()
        try:
            cpu = next(iterator)
        except StopIteration:
            break
        received = time.perf_counter()
        gpu = cpu.to(device, non_blocking=True)
        sync(device)
        transferred = time.perf_counter()
        with torch.no_grad():
            output = embed_batch(model, gpu)
        sync(device)
        embedded = time.perf_counter()
        vectors = output.cpu().numpy().astype(np.float32, copy=False)
        finished = time.perf_counter()
        batches.append({"sample_offset": offset, "count": int(len(vectors)),
                        "wait_for_loader_s": received - before, "host_to_device_s": transferred - received,
                        "model_s": embedded - transferred, "device_to_host_s": finished - embedded,
                        "batch_wall_s": finished - before})
        outputs.append(vectors)
        offset += len(vectors)
    pass_wall = time.perf_counter() - start
    del iterator
    return np.concatenate(outputs), batches, {"worker_startup_s": ready - created,
        "worker_startup_scope": "Iterator construction/launch only; remaining spawn/readiness is in the first loader wait",
        "pass_wall_s": pass_wall}


def embed_condition_plan():
    """Same rotation/reversal design as job EMBED_REFERENCE's embedding sweep."""
    sizes = (1, 2, 4, 8, 16, 32, 64)
    repeats = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
    plan = []
    for repeat in range(max(repeats.values())):
        active = [size for size in sizes if repeat < repeats[size]]
        if repeat % 2:
            active.reverse()
        shift = repeat % len(active)
        active = active[shift:] + active[:shift]
        for size in active:
            names = list(DATASETS)
            if (repeat + sizes.index(size)) % 2:
                names.reverse()
            for name in names:
                plan.append({"condition": len(plan), "dataset": name, "repeat": repeat, "batch_size": size})
    return plan


def check_vectors(actual, expected, ex):
    same_shape = actual.shape == expected.shape
    finite = bool(np.isfinite(actual).all())
    return {"max_abs_difference": float(np.max(np.abs(actual - expected))) if same_shape else None,
            "shape_matches": same_shape, "finite": finite,
            "consistent": bool(same_shape and actual.dtype == np.float32 and finite
                               and np.allclose(actual, expected, atol=ex.ATOL, rtol=ex.RTOL))}


def embedding_preflight(root, out, ex):
    embed = root / ex.EMBED_REL
    provenance = read_json(embed / "provenance.json")
    g3_sources = {str(path.relative_to(root / "g3-code")): sha256_file(path)
                  for path in sorted((root / "g3-code").rglob("*.py"))}
    if g3_sources != provenance["g3_python_sources"]:
        raise RuntimeError("G3 Python source tree differs from job EMBED_REFERENCE")
    expected = dict(line.split(maxsplit=1)[::-1]
                    for line in (out / "expected-checksums.sha256").read_text().splitlines() if line.strip())
    checkpoint = sha256_file(root / "data/g3/g3.pth")
    if checkpoint != expected["g3/g3.pth"] or checkpoint != provenance["checkpoint_sha256"]:
        raise RuntimeError("G3 checkpoint differs from the pinned checksum")
    if sha256_file(out / "g3_search_snapshot.py") != provenance["files"]["embedding_source"]["sha256"]:
        raise RuntimeError("Embedding source differs from job EMBED_REFERENCE")
    completion = read_json(root / ASSETS_REL / "completion.json")
    clip_ref = root / "hf/hub/models--openai--clip-vit-large-patch14/refs/main"
    if clip_ref.read_text().strip() != completion["clip_revision"]:
        raise RuntimeError("CLIP cache reference differs from the staged revision")
    cache_started = time.perf_counter()
    clip_assets = [record for record in json_lines(root / ASSETS_REL / "verified-files.jsonl")
                   if record["repo"] == "openai/clip-vit-large-patch14"]
    if not clip_assets or not any(record["filename"] == "model.safetensors" for record in clip_assets):
        raise RuntimeError("Staged CLIP weight receipt is missing")
    for record in clip_assets:
        path = ex.checked(root, record["path"])
        if (record["revision"] != completion["clip_revision"] or path.stat().st_size != record["bytes"]
                or sha256_file(path) != record["sha256"]):
            raise RuntimeError("Offline CLIP asset differs from the staging receipt")
    write_json(out / "embedding" / "cache-validation.json", {"clip_revision": completion["clip_revision"],
        "files_checked": len(clip_assets), "bytes_hashed": sum(record["bytes"] for record in clip_assets),
        "wall_s": time.perf_counter() - cache_started, "all_sha256_match": True})
    samples = {}
    for name in DATASETS:
        selection_path = embed / name / "selection.json"
        if sha256_file(selection_path) != ex.CONFIG[name]["selection_sha256"]:
            raise RuntimeError("Embedding selection receipt differs: " + name)
        selection = read_json(selection_path)
        rows = selection["timing_rows"]
        paths = []
        for row in rows:
            record = selection["images"][row]
            path = root / IMAGES_REL / name / record["filename"]
            if record["manifest_row"] != row or sha256_file(path) != record["sha256"]:
                raise RuntimeError("Timing image identity differs: " + name)
            paths.append(path)
        array = embed / name / ("E_g3_" + name + ".npy")
        if sha256_file(array) != ex.CONFIG[name]["array_sha256"]:
            raise RuntimeError("Saved embedding array differs: " + name)
        vectors = np.load(array, mmap_mode="r", allow_pickle=False)
        samples[name] = {"rows": rows, "paths": paths, "reference": np.asarray(vectors[rows], dtype=np.float32)}
    return samples


def embedding_phase(root, out, ex, exact_dir, device):
    folder = out / "embedding"
    folder.mkdir()
    started = time.perf_counter()
    samples = embedding_preflight(root, out, ex)
    spec = importlib.util.spec_from_file_location("gpu_exact_g3", out / "g3_search_snapshot.py")
    g3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g3)
    torch.cuda.reset_peak_memory_stats()
    before = time.perf_counter()
    model = g3.load_model(str(root / "g3-code"), str(root / "data/g3/g3.pth"), "cuda")
    sync(device)
    if any(parameter.dtype != torch.float32 for parameter in model.parameters()):
        raise RuntimeError("Expected FP32 model parameters")
    write_json(folder / "model-load.json", {"wall_s": time.perf_counter() - before, "gpu_memory": gpu_memory()})
    datasets = {name: TimingImages(samples[name]["paths"], model.vision_processor) for name in DATASETS}
    plan = embed_condition_plan()
    write_json(folder / "study-manifest.json", {"condition_plan": plan, "loader_workers": EMBED_WORKERS,
        "prefetch_factor": EMBED_PREFETCH, "pin_memory": True, "worker_process_start_method": "spawn",
        "main_torch_threads": torch.get_num_threads(),
        "warmup": "One untimed pipelined pass over the first two batches per condition, new workers each pass",
        "measured": "One pipelined pass over all 512 sample images per condition; worker startup timed separately",
        "dtype": "float32", "matmul_tf32": False, "cudnn_tf32": True, "cudnn_benchmark": False})
    reports = []
    for condition in plan:
        name, size = condition["dataset"], condition["batch_size"]
        sample = samples[name]
        warm = torch.utils.data.Subset(datasets[name], list(range(2 * size)))
        vectors, _, warm_meta = pipelined_pass(model, g3.embed_batch, warm, size, device)
        warm_check = check_vectors(vectors, sample["reference"][:2 * size], ex)
        append_json(folder / "warmups.jsonl", {**condition, **warm_meta, **warm_check})
        if not warm_check["consistent"]:
            raise RuntimeError("Warmup embeddings differ from the saved FP32 arrays")
        torch.cuda.reset_peak_memory_stats()
        vectors, batches, meta = pipelined_pass(model, g3.embed_batch, datasets[name], size, device)
        for batch in batches:
            first = batch["sample_offset"]
            check = check_vectors(vectors[first:first + batch["count"]],
                                  sample["reference"][first:first + batch["count"]], ex)
            append_json(folder / "batches.jsonl", {**condition, **batch, **check})
            if not check["consistent"]:
                raise RuntimeError("Measured embeddings differ from the saved FP32 arrays")
        report = {**condition, **meta, "images": int(len(vectors)),
                  "amortized_batch_wall_s_per_image": sum(b["batch_wall_s"] for b in batches) / len(vectors),
                  "gpu_memory": gpu_memory()}
        append_json(folder / "conditions.jsonl", report)
        reports.append(report)
        print("EMBED CONDITION", condition["condition"], name, size,
              "%.4f s/image" % report["amortized_batch_wall_s_per_image"], flush=True)
    fields = ("batch_wall_s", "wait_for_loader_s", "host_to_device_s", "model_s", "device_to_host_s")
    timing = {}
    for name in DATASETS:
        records = [r for r in json_lines(folder / "batches.jsonl") if r["dataset"] == name]
        path = folder / ("batches-" + name + ".jsonl")
        for record in records:
            append_json(path, record)
        timing[name] = {"pipelined": grouped(path, "sample_offset", fields),
                        "pipelined_excluding_first_batch": grouped(path, "sample_offset", fields, skip_first=True),
                        "sequential_reference": grouped(root / ex.EMBED_REL / name / "batches.jsonl", "offset",
                                                      ("batch_wall_s", "prepare_s", "model_s"))}
    write_json(folder / "timing-summary.json", {"datasets": timing,
        "units": "seconds per image: summed batch wall or phase divided by measured images",
        "pipelined_scope": "Includes loader readiness and pipeline fill; excludes iterator-construction/launch time recorded as worker_startup_s"})
    del model
    gc.collect()
    torch.cuda.empty_cache()
    return {"wall_s": time.perf_counter() - started, "conditions": len(reports), "timing": timing}


# ------------------------------------------------------------------------------ summary

def write_cost_inputs(out, phases):
    search = phases.get("search", {}).get("timing", {})
    embedding = phases.get("embedding", {}).get("timing", {})
    eligibility = phases.get("search", {}).get("matched_vlm_eligibility", {})
    columns = ["dataset", "batch_size", "scope", "matched_vlm_eligible", "eligibility_reason",
               "cpu_exact_retrieval_s_per_query", "cpu_exact_search_s_per_query",
               "gpu_retrieval_s_per_query", "gpu_search_s_per_query", "gpu_downstream_s_per_query",
               "embedding_sequential_s_per_query", "embedding_pipelined_s_per_query",
               "embedding_pipelined_steady_s_per_query", "embedding_loader_wait_s_per_query",
               "embedding_model_s_per_query"]

    def value(tree, *keys):
        for key in keys:
            if not isinstance(tree, dict) or key not in tree or tree[key] is None:
                return ""
            tree = tree[key]
        return tree

    with (out / "cost-inputs.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for name in DATASETS:
            for size in (1, 2, 4, 8, 16, 32, 64):
                for scope, _ in SCOPES:
                    gpu_wall = value(search, name, "gpu", size, scope, "batch_wall_s")
                    gpu_search = value(search, name, "gpu", size, scope, "search_s")
                    cell = eligibility.get("datasets", {}).get(name, {}).get(str(size), {})
                    eligible = (scope == "first256" and cell.get("eligible") is True
                                and phases.get("embedding", {}).get("status") == "passed")
                    reason = ("all512 has no matched VLM workload" if scope != "first256" else
                              "embedding measurement incomplete" if phases.get("embedding", {}).get("status") != "passed" else
                              cell.get("reason", "measurement or membership evidence missing"))
                    writer.writerow([name, size, scope, eligible, reason,
                        value(search, name, "cpu_exact_reference", size, scope, "batch_wall_s"),
                        value(search, name, "cpu_exact_reference", size, scope, "search_s"),
                        gpu_wall, gpu_search,
                        gpu_wall - gpu_search if gpu_wall != "" and gpu_search != "" else "",
                        value(embedding, name, "sequential_reference", size, scope, "batch_wall_s"),
                        value(embedding, name, "pipelined", size, scope, "batch_wall_s"),
                        value(embedding, name, "pipelined_excluding_first_batch", size, scope, "batch_wall_s"),
                        value(embedding, name, "pipelined", size, scope, "wait_for_loader_s"),
                        value(embedding, name, "pipelined", size, scope, "model_s")])


def main(root, out):
    started = time.perf_counter()
    if sys.version_info[:2] != (3, 9) or Path(sys.prefix).resolve() != (root / "env").resolve():
        raise RuntimeError("Use the verified G3 Python 3.9 environment")
    packages = {name: version(name) for name in PACKAGES}
    if packages != PACKAGES:
        raise RuntimeError("Packages differ from the verified Task 5 environment: " + json.dumps(packages))
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1 or "A40" not in torch.cuda.get_device_name(0):
        raise RuntimeError("Expected exactly one visible A40")
    allocated_cpus = int(os.environ.get("SLURM_CPUS_PER_TASK", "0"))
    allocated_memory_mib = int(os.environ.get("SLURM_MEM_PER_NODE", "0"))
    if allocated_cpus != 4 or allocated_memory_mib < 64 * 1024:
        raise RuntimeError("Expected four allocated CPU cores and at least 64 GiB host memory")
    if EMBED_WORKERS != 3:
        raise RuntimeError("Expected three embedding loader workers for the reviewed four-core allocation")
    ex, exact_dir = load_exact_module(root, out)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = True
    torch.backends.cudnn.benchmark = False
    torch.set_float32_matmul_precision("highest")
    torch.set_num_threads(1)
    torch.manual_seed(ex.SEED)
    device = torch.device("cuda")
    torch.zeros(1, device=device).add_(1)
    sync(device)
    cpu_model = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                      if line.startswith("model name")), "unknown")
    runtime = {"python": sys.version.split()[0], "packages": packages, "torch_cuda_build": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0), "gpu_total_bytes": torch.cuda.get_device_properties(0).total_memory,
        "gpu_identity_scope": "CUDA-visible device ordinal 0; no host GPU ordinal or UUID claim",
        "cpu_model": cpu_model, "available_cpu_count": len(os.sched_getaffinity(0)),
        "allocated_cpu_cores": int(os.environ.get("SLURM_CPUS_PER_TASK", "0")),
        "allocated_host_memory_mib": int(os.environ.get("SLURM_MEM_PER_NODE", "0")),
        "matmul_tf32": False, "cudnn_tf32": True, "float32_matmul_precision": "highest",
        "main_torch_threads": torch.get_num_threads(), "embedding_loader_workers": EMBED_WORKERS,
        "exact_module_sha256": EXACT_MODULE_SHA, "measurement_source_sha256": sha256_file(__file__),
        "delivery_manifest_sha256": sha256_file(out / "package" / "package-manifest.json"),
        "source_hashes": {str(p.relative_to(out / "code")): sha256_file(p) for p in sorted((out / "code").rglob("*.py"))}}
    write_json(out / "runtime.json", runtime)
    write_json(out / "gpu-self-test.json", gpu_self_test(device))
    phases = {}
    sampler = MemorySampler(out, ex)
    sampler.start()
    try:
        for name, function in (("search", search_phase), ("embedding", embedding_phase)):
            sampler.phase = name
            try:
                phases[name] = {"status": "passed", **function(root, out, ex, exact_dir, device)}
                print("PHASE PASSED", name, flush=True)
            except Exception as error:
                phases[name] = {"status": "failed", "error_class": type(error).__name__, "message": str(error)}
                print("PHASE FAILED", name, type(error).__name__, error, flush=True)
            gc.collect()
            torch.cuda.empty_cache()
    finally:
        memory_sampling = sampler.stop()
    write_cost_inputs(out, phases)
    measurement_complete = (all(phase.get("status") == "passed" for phase in phases.values())
                            and memory_sampling["successful_samples"] > 0
                            and memory_sampling["sampler_stopped"])
    matched_cost_eligible = (measurement_complete
        and phases.get("search", {}).get("matched_vlm_eligibility", {}).get("eligible") is True)
    write_json(out / "summary.json", {"measurement_complete": measurement_complete,
        "matched_cost_eligible": matched_cost_eligible, "phases": phases, "runtime": runtime,
        "memory_sampling": memory_sampling,
        "main_wall_s": time.perf_counter() - started, "utc": datetime.now(timezone.utc).isoformat(),
        "limits": [
            "Addendum to Task 5; frozen Task 2-6 results are unchanged and remain the reported evaluation",
            "Exhaustive FP32 GPU search; CPU/GPU and batch-shape arithmetic may differ; reconciliation is empirical, not bitwise equivalence",
            "GPU versus fresh CPU and GPU versus frozen Task4 comparisons are separate; neither automatically transfers frozen accuracy",
            "Search timing includes query upload, top-k and result download; GPU index residency is not charged by the elastic cost model",
            "Embedding pipelining intends scheduling changes only; each measured vector is checked against saved FP32 outputs",
            "Pipelined embedding times include remaining worker readiness and pipeline fill; iterator construction/launch is recorded separately as worker_startup_s",
            "Separate stages, not a single end-to-end serving run or proof of combined model/index residency",
            "Saved VLM timings may be reused only for matched256 cells passing all per-image, per-size and per-repeat membership checks",
            "Allocated GPU time is not active GPU time; no PACE price or dollar saving is asserted"]})
    if not measurement_complete:
        raise SystemExit("Measurements or memory collection incomplete; see summary.json")
    print("TASK5 GPU EXACT ADDENDUM COMPLETE", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: task5_gpu_exact.py ROOT OUT")
    root, out = (Path(value).resolve() for value in sys.argv[1:3])
    try:
        main(root, out)
    except Exception as error:
        if out.is_dir() and not (out / "failure.json").exists():
            write_json(out / "failure.json", {"status": "failed", "type": type(error).__name__,
                "message": str(error), "utc": datetime.now(timezone.utc).isoformat(),
                "instruction": "Keep all outputs; inspect before retrying"})
        raise
