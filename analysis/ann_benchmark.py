"""Compare a draft ANN index with exact search on the SAME vector prefix.

python -m analysis.ann_benchmark --help
Requires the existing FAISS/numpy environment, no photos or GPU. Outputs are
exclusive: a new ANN index and a JSON report. No index or result is overwritten.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import platform
import resource
import sys

from geocache.contracts import sha256_file, write_json
from geocache.index.ann import build, measure, recall_at_k


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("index", "queries", "out-index", "out"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--kind", choices=["hnsw", "ivfpq"], required=True)
    p.add_argument("--limit", type=int)
    p.add_argument("--query-limit", type=int)
    p.add_argument("--k", type=int, default=20)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--hnsw-m", type=int, default=32)
    p.add_argument("--ef-construction", type=int, default=100)
    p.add_argument("--nlist", type=int, default=256)
    p.add_argument("--pq-m", type=int, default=48)
    p.add_argument("--nbits", type=int, default=8)
    p.add_argument("--train-size", type=int, default=50000)
    p.add_argument("--search-values", type=int, nargs="+", required=True,
                   help="efSearch for HNSW, nprobe for IVF-PQ")
    p.add_argument("--single-queries", type=int, default=20)
    p.add_argument("--repeats", type=int, default=3)
    args = p.parse_args()
    outputs = [Path(args.out_index), Path(args.out)]
    if outputs[0].resolve() == outputs[1].resolve() or any(path.exists() for path in outputs):
        raise ValueError("two distinct, unused output paths required")
    if args.threads < 1 or any(v < 1 for v in args.search_values) or (args.query_limit is not None and args.query_limit < 1):
        raise ValueError("threads, search settings and query limit must be positive")
    if args.kind == "ivfpq" and max(args.search_values) > args.nlist:
        raise ValueError("nprobe cannot exceed nlist")
    import faiss
    import numpy as np
    faiss.omp_set_num_threads(args.threads)
    source = faiss.read_index(args.index)
    if not isinstance(source, faiss.IndexFlatIP):
        raise ValueError("source must be IndexFlatIP")
    queries = np.load(args.queries, mmap_mode="r", allow_pickle=False)[:args.query_limit]
    if args.limit is not None and args.limit < source.ntotal:
        exact, _ = build(source, "exact", limit=args.limit)
    else:
        exact = source
    exact_rows, exact_timing = measure(exact, queries, args.k, args.single_queries, args.repeats)
    ann, build_report = build(source, args.kind, args.limit, seed=args.seed,
                              hnsw_m=args.hnsw_m, ef_construction=args.ef_construction,
                              nlist=args.nlist, pq_m=args.pq_m, nbits=args.nbits, train_size=args.train_size)
    sweep = []
    for value in args.search_values:
        if args.kind == "hnsw":
            ann.hnsw.efSearch = value
        else:
            ann.nprobe = value
        rows, timing = measure(ann, queries, args.k, args.single_queries, args.repeats)
        sweep.append({"search_value": value, "recall_at_k": recall_at_k(rows, exact_rows), **timing})
    # Keep serialized size separate from peak RSS. RSS includes the source index,
    # training sample, queries and benchmark baseline, not just the ANN index.
    with open(args.out_index, "xb"):
        pass
    faiss.write_index(ann, args.out_index)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_bytes = int(rss if sys.platform == "darwin" else rss * 1024)
    report = {"created_utc": datetime.now(timezone.utc).isoformat(), "settings": vars(args),
              "build": build_report, "exact_timing": exact_timing, "sweep": sweep,
              "index_serialized_bytes": Path(args.out_index).stat().st_size,
              "exact_vector_bytes": exact.ntotal * exact.d * 4,
              "process_peak_rss_bytes": peak_bytes,
              "memory_note": "serialized bytes are an index storage proxy; process RSS includes exact/source indexes and training, not isolated ANN memory",
              "query_sha256": sha256_file(args.queries), "query_count": len(queries),
              "faiss": faiss.__version__, "numpy": np.__version__, "platform": platform.platform(),
              "recall_note": "set overlap against exact neighbors on the same corpus; ties at k may lower overlap; no geolocation or routing guarantee"}
    write_json(args.out, report)


if __name__ == "__main__":
    main()
