"""FAISS HNSW / IVF-PQ experiments from an exact inner-product index.

Vectors are added in original row order, so metadata lookup remains valid. A
limit selects a PREFIX, not a representative sample; report it as such. Training
uses only sampled index vectors, never evaluation query embeddings or labels.
"""
import time
import numpy as np


def build(source, kind, limit=None, chunk_size=10000, seed=0, hnsw_m=32,
          ef_construction=100, nlist=256, pq_m=48, nbits=8, train_size=50000):
    import faiss
    if not isinstance(source, faiss.IndexFlatIP):
        raise ValueError("source must be an exact IndexFlatIP, not reconstructed lossy vectors")
    n = source.ntotal if limit is None else limit
    if not 0 < n <= source.ntotal or chunk_size < 1:
        raise ValueError("invalid index prefix limit or chunk size")
    start = time.perf_counter()
    train_s = 0.0
    if kind == "exact":
        index = faiss.IndexFlatIP(source.d)
    elif kind == "hnsw":
        if hnsw_m < 2 or ef_construction < 1:
            raise ValueError("HNSW M >= 2 and positive efConstruction required")
        index = faiss.IndexHNSWFlat(source.d, hnsw_m, faiss.METRIC_INNER_PRODUCT)
        index.hnsw.efConstruction = ef_construction
        index.hnsw.rng = faiss.RandomGenerator(seed)
    elif kind == "ivfpq":
        if not 1 <= nbits <= 8 or pq_m < 1 or source.d % pq_m or not 1 <= nlist <= n:
            raise ValueError("invalid IVF/PQ settings; pq_m must divide dimensions")
        training_n = min(n, train_size)
        if training_n < max(nlist, 2 ** nbits):
            raise ValueError("too few index training vectors for IVF/PQ codebooks")
        index = faiss.IndexIVFPQ(faiss.IndexFlatIP(source.d), source.d, nlist, pq_m,
                                nbits, faiss.METRIC_INNER_PRODUCT)
        index.cp.seed = seed
        index.pq.cp.seed = seed
        ids = np.sort(np.random.default_rng(seed).choice(n, training_n, replace=False)).astype(np.int64)
        training = source.reconstruct_batch(ids)
        train_start = time.perf_counter()
        index.train(training)
        train_s = time.perf_counter() - train_start
        del training
    else:
        raise ValueError("kind must be exact, hnsw or ivfpq")
    for first in range(0, n, chunk_size):
        index.add(source.reconstruct_n(first, min(chunk_size, n - first)))
    return index, {"build_s": time.perf_counter() - start, "train_s": train_s,
                   "vectors": n, "dimensions": source.d, "selection": "full" if n == source.ntotal else "prefix",
                   "seed": seed, "kind": kind}


def recall_at_k(actual, expected):
    actual, expected = np.asarray(actual), np.asarray(expected)
    if actual.ndim != 2 or actual.shape != expected.shape or not actual.size or np.any(expected < 0):
        raise ValueError("matching nonempty result matrices with complete exact neighbors required")
    return sum(len(set(a[a >= 0]) & set(b)) for a, b in zip(actual, expected)) / expected.size


def measure(index, queries, k, single_queries=20, repeats=3):
    queries = np.ascontiguousarray(queries, dtype=np.float32)
    if queries.ndim != 2 or not len(queries) or queries.shape[1] != index.d or not np.isfinite(queries).all():
        raise ValueError("finite query matrix with matching dimensions required")
    if not 1 <= k <= index.ntotal or repeats < 1 or single_queries < 1:
        raise ValueError("invalid k/repeat/single-query sample")
    index.search(queries[:1], k)  # explicit warm-up, excluded from timing
    elapsed = []
    for _ in range(repeats):
        start = time.perf_counter()
        _, rows = index.search(queries, k)
        elapsed.append(time.perf_counter() - start)
    singles = []
    for query in queries[:single_queries]:
        start = time.perf_counter()
        index.search(query.reshape(1, -1), k)
        singles.append(time.perf_counter() - start)
    return rows, {"batch_median_s": float(np.median(elapsed)),
                  "batch_amortized_s_per_query": float(np.median(elapsed) / len(queries)),
                  "single_p50_s": float(np.percentile(singles, 50)),
                  "single_p95_s": float(np.percentile(singles, 95)),
                  "single_query_count": len(singles), "repeats": repeats}
