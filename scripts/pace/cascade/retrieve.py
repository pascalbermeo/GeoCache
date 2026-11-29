"""Stage 1 of the end-to-end cascade: embed, exact GPU search, filter and route every photo.

Every photo is embedded live with G3 (sequential decode, no loader workers), searched
against the full FP32 MP16-Pro index on one A40 with the audited Task 5 GPU kernel,
filtered (own photo and same-photographer photos removed) and scored by top-10
agreement. The exploratory router sends a photo to retrieval when agreement >= 1 and
to the VLM otherwise. Ground truth is never read here.

The process exits after writing its records, so stage 2 (vlm_passes.py) gets the GPU.
Run from the repository root's parent with PYTHONPATH set; see README.md.
"""
import argparse
import ast
from dataclasses import asdict
from datetime import datetime, timezone
import gc
from importlib.metadata import version
import json
from pathlib import Path
import struct
import sys
from time import perf_counter

import numpy as np

from geocache.contracts import RetrievalSpec, fingerprint, sha256_file, write_json
from geocache.index.results import Metadata, load_queries
from geocache.router.signals import trust_signals

REPO = Path(__file__).resolve().parents[3]
GPU_SOURCE = REPO / "scripts/pace/task5/task5_gpu_measure.py"
G3_SEARCH = REPO / "geocache/index/g3_search.py"
# Pinned to the audited Task 5 GPU addendum sources (gpu-addendum-source-provenance.json).
GPU_SOURCE_SHA = "58c4aa3f4ed3a42e9cedfe209b0efbd52623facc3342ab0761db5a3a1df6a0f7"
G3_SEARCH_SHA = "595caada21d5b7b4e6d0cea7b59f8ab232713b1d80a84880a918720f5d7124d2"
# Only these pure kernel/loader definitions are compiled from the pinned GPU source.
GPU_NAMES = frozenset({"HEADER", "GPU_CHUNK_ROWS", "STAGE_ROWS", "GPU_WORKSPACE_HEADROOM_BYTES",
                       "sync", "gpu_memory", "order_by", "chunk_topk", "GpuExactIP",
                       "gpu_self_test", "read_header", "load_to_device", "validate_device_index"})
INDEX_SHA = "e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861"
METADATA_SHA = "9c53a91992f7d2d25dd079d36e0317d310b51cb475b52e77ad842c30090ea3cb"
CHECKPOINT_SHA = "c5bfddfd1c2c77e67fb4da985a2409bdc8dcf05a0e859e6aeeddc5f88ead05ab"
INDEX_ROWS, DIMENSION, INDEX_BYTES = 4122119, 2304, 37989448749
PACKAGES = {"numpy": "1.26.4", "faiss-cpu": "1.13.0", "torch": "2.1.1+cu121",
            "transformers": "4.42.0", "pandas": "2.3.3", "Pillow": "11.3.0"}
DATASETS = {
    "im2gps3k": {"count": 2997, "author_column": "AUTHOR", "depth": 20,
                 "query_sha256": "0f243d1e23cbb4ab8f0a83fa045ebae642dac2458fb94a1540db6f5f5588031d",
                 "reference": "im2gps3k-features.json"},
    "yfcc4k": {"count": 4536, "author_column": "3", "depth": 220,
               "query_sha256": "7de78c5d013d99eefa2a970707942166d08f96b4f9da403b8c3c5cab33228d32",
               "reference": "yfcc4k_photographer_removed-features.json"},
}
MODES = {"throughput": 64, "serial": 1}  # retrieval batch size per mode
WARMUP_BATCHES = 2
TORCH_THREADS = 4  # the measured sequential-embedding configuration
ROUTER = {
    "name": "agreement_at_least_1", "score": "agreement", "threshold": 1.0,
    "agreement_k": 10, "radius_km": 25.0,
    "selection": ("Exploratory: chosen after inspecting the Task 4 agreement table. Cross-fit on "
                  "the frozen Im2GPS3k photographer halves chose 1 on both halves; YFCC4k uses "
                  "the same value unchanged."),
    "risk_bound": None,
}
ROUTER_ID = fingerprint(ROUTER)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def route(agreement):
    """Exploratory rule: trust retrieval when at least one of neighbours 2-10 agrees."""
    return "retrieval" if agreement is not None and agreement >= ROUTER["threshold"] else "vlm"


def gpu_helper_nodes(path=GPU_SOURCE):
    """Top-level definitions/assignments from the pinned source that make up the kernel."""
    tree = ast.parse(Path(path).read_text())
    nodes, found = [], set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in GPU_NAMES:
            nodes.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign):
            names = {n.id for target in node.targets for n in ast.walk(target) if isinstance(n, ast.Name)}
            if names and names <= GPU_NAMES:
                nodes.append(node)
                found |= names
    require(found == GPU_NAMES, "Pinned GPU source lacks: " + ", ".join(sorted(GPU_NAMES - found)))
    return nodes


def load_gpu_helpers(path=GPU_SOURCE):
    """Compile only the audited kernel; never runs the measurement module's import-time code."""
    require(sha256_file(path) == GPU_SOURCE_SHA, "GPU kernel source differs from the audited copy")
    import torch
    namespace = {"np": np, "torch": torch, "Path": Path, "gc": gc, "struct": struct,
                 "__name__": "pinned_task5_gpu_kernel"}
    module = ast.Module(body=gpu_helper_nodes(path), type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), str(path), "exec"), namespace)
    return {name: namespace[name] for name in GPU_NAMES}


def load_reference(path, dataset, queries):
    """Saved Task 4 prepare features; used only to reconcile the live run afterwards."""
    data = json.loads(Path(path).read_text())
    artifact_id = data.pop("artifact_id")
    require(fingerprint(data) == artifact_id, "Reference feature artifact fingerprint differs")
    require(data["dataset"] == dataset, "Reference features are for another dataset")
    spec = RetrievalSpec(**data["spec"])
    require((spec.filter_policy, spec.top_k, spec.agreement_k, spec.radius_km, spec.norm_squared)
            == ("photographer", 20, ROUTER["agreement_k"], ROUTER["radius_km"], 3.0),
            "Reference retrieval specification differs from the cascade settings")
    require([r["query_id"] for r in data["records"]] == [q.query_id for q in queries],
            "Reference record order differs from the query manifest")
    return data["records"], spec, artifact_id


def sequential_embedder(model, embed_batch, torch):
    """Main-process decode and processor, then one GPU forward pass (Task 5 sequential path)."""
    from PIL import Image

    def embed(paths):
        torch.cuda.synchronize()
        start = perf_counter()
        pixels, decode, processor = [], 0.0, 0.0
        for path in paths:
            before = perf_counter()
            with Image.open(path) as image:
                image.load()
                rgb = image if image.mode == "RGB" else image.convert("RGB")
                decode += perf_counter() - before
                try:
                    before = perf_counter()
                    pixels.append(model.vision_processor(images=rgb, return_tensors="pt")
                                  ["pixel_values"].reshape(3, 224, 224))
                    processor += perf_counter() - before
                finally:
                    if rgb is not image:
                        rgb.close()
        before = perf_counter()
        cpu = torch.stack(pixels)
        processor += perf_counter() - before
        prepared = perf_counter()
        gpu = cpu.to("cuda")
        torch.cuda.synchronize()
        transferred = perf_counter()
        with torch.no_grad():
            output = embed_batch(model, gpu)
        torch.cuda.synchronize()
        embedded = perf_counter()
        vectors = output.cpu().numpy().astype(np.float32, copy=False)
        finished = perf_counter()
        return vectors, {"decode_rgb_s": decode, "processor_stack_s": processor,
                         "prepare_s": prepared - start, "host_to_device_s": transferred - prepared,
                         "model_s": embedded - transferred, "device_to_host_s": finished - embedded}
    return embed


def run_batches(queries, batch_size, embed, search, exclude, metadata, spec, depth, first=0, count=None):
    """Yield (batch timing, per-query records, arrays) in manifest order; no labels used."""
    count = len(queries) - first if count is None else count
    for start in range(first, first + count, batch_size):
        positions = list(range(start, min(start + batch_size, first + count)))
        batch = [queries[i] for i in positions]
        t0 = perf_counter()
        vectors, embed_times = embed([q.image_path for q in batch])
        t1 = perf_counter()
        deep_scores, deep_rows = search(vectors, depth)
        t2 = perf_counter()
        require(deep_rows.shape == (len(batch), depth) and not np.any(deep_rows < 0)
                and not np.any(deep_rows >= len(metadata)) and np.isfinite(deep_scores).all(),
                "Invalid exact neighbours")
        ids = np.asarray([q.photo_id for q in batch], dtype=object)
        authors = np.asarray([q.photographer for q in batch], dtype=object)
        variants, own, same = exclude(deep_scores, deep_rows, ids, authors,
                                      metadata.photo_ids, metadata.photographers)
        scores, rows = variants["same photographer removed"]
        t3 = perf_counter()
        records = []
        for local, (position, query) in enumerate(zip(positions, batch)):
            candidates, filtering = metadata.candidates(scores[local], rows[local], query, spec)
            signals = trust_signals(candidates, spec) if filtering["complete"] else None
            agreement = None if signals is None else signals["agreement"]
            records.append({"manifest_row": position, "query_id": query.query_id,
                            "photographer": query.photographer, "route": route(agreement),
                            "agreement": agreement, "signals": signals, "filtering": filtering,
                            "retrieval": list(candidates[0].gps) if candidates else None,
                            "deep_exclusions": int((own[local] | same[local]).sum())})
        t4 = perf_counter()
        timing = {"first_row": start, "count": len(batch), **embed_times,
                  "embed_stage_s": t1 - t0, "search_s": t2 - t1, "exclusion_s": t3 - t2,
                  "lookup_signals_route_s": t4 - t3, "batch_wall_s": t4 - t0}
        yield timing, records, {"vectors": vectors, "scores": scores, "rows": rows}


def reconcile(records, reference):
    """Compare live routing inputs with the saved Task 4 features; differences are reported."""
    counts = {"agreement": 0, "retrieval_coordinates": 0, "route": 0}
    mismatches = []
    for live, saved in zip(records, reference):
        require(live["query_id"] == saved["query_id"], "Reconciliation order differs")
        old_agreement = None if saved["features"] is None else saved["features"]["agreement"]
        reasons = []
        if live["agreement"] != old_agreement:
            reasons.append("agreement")
        if live["retrieval"] != saved["retrieval"]:
            reasons.append("retrieval_coordinates")
        if live["route"] != route(old_agreement):
            reasons.append("route")
        for reason in reasons:
            counts[reason] += 1
        if reasons:
            mismatches.append({"manifest_row": live["manifest_row"], "query_id": live["query_id"],
                               "reasons": reasons, "live_agreement": live["agreement"],
                               "saved_agreement": old_agreement})
    return {"queries": len(records), "mismatch_counts": counts, "mismatch_queries": len(mismatches),
            "routes_equal": counts["route"] == 0, "mismatches": mismatches,
            "reference_routes_retrieval": sum(route(None if r["features"] is None else r["features"]["agreement"]) == "retrieval"
                                              for r in reference),
            "note": "Saved features came from saved Task 3 arrays; live embedding/search may move near-ties."}


def check_packages():
    require(sys.version_info[:2] == (3, 9), "Use the verified Python 3.9 G3 environment")
    for name, expected in PACKAGES.items():
        require(version(name) == expected, "Package differs from the audited GPU run: " + name)


def timed_hash(path, expected, label):
    before = perf_counter()
    require(sha256_file(path) == expected, "Checksum differs: " + label)
    return perf_counter() - before


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="PACE project root (data/, env/, g3-code/, hf/)")
    parser.add_argument("--dataset", choices=tuple(DATASETS), required=True)
    parser.add_argument("--mode", choices=tuple(MODES), required=True)
    parser.add_argument("--images", required=True, help="staged image folder with verified.json")
    parser.add_argument("--reference-dir", required=True, help="Task 4 prepare folder, for reconciliation")
    parser.add_argument("--out", required=True)
    parser.add_argument("--limit", type=int, default=None,
                        help="pilot: process only the first N manifest photos")
    args = parser.parse_args(argv)
    require(args.limit is None or args.limit > 0, "limit must be positive")
    started_utc, started = datetime.now(timezone.utc).isoformat(), perf_counter()
    root, images, out = Path(args.root).resolve(), Path(args.images).resolve(), Path(args.out)
    out.mkdir()
    config, batch_size = DATASETS[args.dataset], MODES[args.mode]

    check_packages()
    require(sha256_file(G3_SEARCH) == G3_SEARCH_SHA, "G3 search/exclusion source differs from the audited copy")
    query_csv = images / (args.dataset + "_places365.csv")
    require(sha256_file(query_csv) == config["query_sha256"], "Query manifest differs")
    receipt = json.loads((images / "verified.json").read_text())
    require(receipt[args.dataset] == config["count"] and
            receipt["manifests_sha256"][args.dataset] == config["query_sha256"],
            "Staged image receipt differs from the query manifest")
    queries, _ = load_queries(query_csv, config["author_column"], images / args.dataset)
    require(len(queries) == config["count"] and all(Path(q.image_path).is_file() for q in queries),
            "Missing staged photos")
    reference_path = Path(args.reference_dir) / config["reference"]
    reference, spec, reference_id = load_reference(reference_path, args.dataset, queries)

    import torch
    require(torch.cuda.is_available() and torch.cuda.device_count() == 1
            and "A40" in torch.cuda.get_device_name(0), "Expected one visible A40")
    torch.backends.cuda.matmul.allow_tf32 = False  # as audited: FP32 search products
    torch.backends.cudnn.allow_tf32 = True
    torch.set_num_threads(TORCH_THREADS)
    device = torch.device("cuda")
    from geocache.index import g3_search as g3

    setup = {}
    helpers = load_gpu_helpers()
    before = perf_counter()
    self_test = helpers["gpu_self_test"](device)
    setup["gpu_self_test_s"] = perf_counter() - before
    index_path = root / "data/g3/g3.index"
    metadata_path = root / "data/mp16pro/metadata/MP16_Pro_filtered.csv"
    checkpoint = root / "data/g3/g3.pth"
    setup["metadata_hash_s"] = timed_hash(metadata_path, METADATA_SHA, "metadata")
    setup["index_hash_s"] = timed_hash(index_path, INDEX_SHA, "index")
    setup["checkpoint_hash_s"] = timed_hash(checkpoint, CHECKPOINT_SHA, "checkpoint")
    header = helpers["read_header"](index_path, INDEX_ROWS, DIMENSION, INDEX_BYTES)
    torch.cuda.reset_peak_memory_stats()
    before = perf_counter()
    chunks, valid_rows = helpers["load_to_device"](index_path, INDEX_ROWS, DIMENSION, device)
    setup["index_device_load_s"] = perf_counter() - before
    finite, norm_error = helpers["validate_device_index"](chunks, valid_rows, spec.norm_squared)
    require(finite and norm_error < 1e-3, "Device index failed finite/norm validation")
    index = helpers["GpuExactIP"](chunks, valid_rows, DIMENSION)
    memory = {"after_index": helpers["gpu_memory"]()}
    before = perf_counter()
    metadata = Metadata.from_csv(metadata_path)
    setup["metadata_load_s"] = perf_counter() - before
    require(len(metadata) == INDEX_ROWS, "Metadata rows differ from the index")
    depth = g3.exclusion_depth([q.photo_id for q in queries], [q.photographer for q in queries],
                               metadata.photo_ids, metadata.photographers)
    require(depth == config["depth"], "Dataset-wide exclusion depth differs")
    if args.limit is not None:  # depth above stays dataset-wide, as in every full run
        queries, reference = queries[:args.limit], reference[:args.limit]
    before = perf_counter()
    model = g3.load_model(str(root / "g3-code"), str(checkpoint), "cuda")
    setup["model_load_s"] = perf_counter() - before
    memory["after_model"] = helpers["gpu_memory"]()
    used = memory["after_model"]["device_total_bytes"] - memory["after_model"]["device_free_bytes"]
    print("GPU memory with index and G3 model resident: %.2f of %.2f GiB" % (
        used / 2**30, memory["after_model"]["device_total_bytes"] / 2**30), flush=True)
    embed = sequential_embedder(model, g3.embed_batch, torch)
    batches = lambda first=0, count=None: run_batches(
        queries, batch_size, embed, index.search, g3.exclude, metadata, spec, depth, first, count)

    warmups = []
    before = perf_counter()
    for _ in range(WARMUP_BATCHES):  # same first batch each time; outputs discarded
        warmups.extend(timing for timing, _, _ in batches(0, batch_size))
    setup["warmup_s"] = perf_counter() - before

    records, arrays, phase_sums = [], {"vectors": [], "scores": [], "rows": []}, {}
    loop_start = perf_counter()
    with (out / "records.jsonl").open("x") as record_stream, (out / "batches.jsonl").open("x") as batch_stream:
        for number, (timing, batch_records, batch_arrays) in enumerate(batches()):
            batch_stream.write(json.dumps({"batch": number, **timing}, allow_nan=False) + "\n")
            for record in batch_records:
                record_stream.write(json.dumps(record, allow_nan=False) + "\n")
            records.extend(batch_records)
            for key in arrays:
                arrays[key].append(batch_arrays[key])
            for key, value in timing.items():
                if isinstance(value, float):
                    phase_sums[key] = phase_sums.get(key, 0.0) + value
    loop_wall = perf_counter() - loop_start
    memory["peak"] = helpers["gpu_memory"]()
    print("Retrieval loop: %.1f s for %d photos (%.1f ms each); peak Torch allocation %.2f GiB" % (
        loop_wall, len(records), 1000 * loop_wall / len(records),
        memory["peak"]["torch_peak_allocated_bytes"] / 2**30), flush=True)
    require([r["query_id"] for r in records] == [q.query_id for q in queries], "Incomplete retrieval stage")

    with (out / "live-arrays.npz").open("xb") as stream:
        np.savez_compressed(stream, **{k: np.concatenate(v) for k, v in arrays.items()})
    escalated = [r["query_id"] for r in records if r["route"] == "vlm"]
    write_json(out / "escalations.json", {"dataset": args.dataset, "router_id": ROUTER_ID,
                                         "count": len(escalated), "query_ids": escalated})
    reconciliation = reconcile(records, reference)
    write_json(out / "reconciliation.json", reconciliation)
    n = len(records)
    summary = {
        "status": "passed", "dataset": args.dataset, "mode": args.mode, "batch_size": batch_size,
        "queries": n, "limit": args.limit, "router": ROUTER, "router_id": ROUTER_ID, "spec": asdict(spec),
        "search_depth": depth, "started_utc": started_utc,
        "routes": {"retrieval": n - len(escalated), "vlm": len(escalated)},
        "coverage": (n - len(escalated)) / n,
        "incomplete_candidate_lists": sum(not r["filtering"]["complete"] for r in records),
        "setup_s": setup, "warmup_batches": warmups,
        "processing": {"loop_wall_s": loop_wall, "phase_sums_s": phase_sums,
                       "loop_wall_s_per_query": loop_wall / n,
                       "scope": "First batch start to last record write; excludes setup and warmups"},
        "process_wall_s_before_summary": perf_counter() - started,
        "gpu_memory": memory, "index_header": header, "index_norm_squared_max_abs_deviation": norm_error,
        "gpu_self_test": self_test,
        "reconciliation": {k: v for k, v in reconciliation.items() if k != "mismatches"},
        "inputs": {"index_sha256": INDEX_SHA, "metadata_sha256": METADATA_SHA,
                   "checkpoint_sha256": CHECKPOINT_SHA, "query_manifest_sha256": config["query_sha256"],
                   "gpu_kernel_source_sha256": GPU_SOURCE_SHA, "g3_search_source_sha256": G3_SEARCH_SHA,
                   "reference_artifact_id": reference_id,
                   "reference_features_sha256": sha256_file(reference_path)},
        "runtime": {"python": sys.version.split()[0], "packages": PACKAGES,
                    "gpu": torch.cuda.get_device_name(0), "torch_threads": TORCH_THREADS,
                    "matmul_tf32": False, "cudnn_tf32": True},
        "scope": "Live G3 embedding and exact FP32 GPU search for every photo; no labels read.",
    }
    write_json(out / "summary.json", summary)
    print("CASCADE RETRIEVAL COMPLETE:", args.dataset, args.mode, "queries", n,
          "retrieval", n - len(escalated), "vlm", len(escalated),
          "route mismatches vs saved features", reconciliation["mismatch_counts"]["route"], flush=True)
    return summary


if __name__ == "__main__":
    main()
