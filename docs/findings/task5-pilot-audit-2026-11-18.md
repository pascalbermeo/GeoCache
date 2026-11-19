# Task 5 pilot evidence audit — November 18, 2026

The uploaded evidence archive passes the scoped audit below. All four recorded
jobs completed with exit code 0:0. No earlier job needs rerunning to recover these
receipts. This verifies saved pilot evidence; it does not complete Task 5.

## Evidence identity and scope

- Archive: `task5-pilots-7159137-7159594.tar.gz`, 1,264,859 bytes.
- SHA256: `b8353c55c6a6ffcefe9ac215680b1384072fd2120e408c92387ec042d34dcb47`.
  Matches the separately supplied checksum file.
- 111 regular archive members; all 110 manifest-listed payload hashes and sizes
  match. Total uncompressed content: 2,360,798 bytes.
- Includes setup 7158725, asset staging 7158886, embedding 7159137 and ANN 7159594.
  The upload is available in Pascal's ChatGPT files; GitHub holds this summary and
  the [machine-readable audit](../../results/task5/pilot-audit-2026-11-18.json).
- PACE checkout in all job receipts and collection: `e491aaf5a466e613f0843c33d5b276bd1029dbb8`.
  The archived GeoCache ANN and G3 search source snapshots match that GitHub commit
  byte-for-byte. The actual ANN submitted script differs from the published pilot
  only by Pascal's BEGIN/END/FAIL mail directives.
- Repository review: branch `pascal/task4-ai-log-2026-11-17` at
  `31497096425b626baf67cc380e6c23b751bbe67e`. Refreshed branches/recent main commits
  showed main still at `816f7dcca171b6f2043a965a95cc70d272e59c54`, whose latest
  commit is November 17. No new Task 5 work was found in those refreshed records;
  this does not establish whether Jay has unpublished work.

No archived code was executed. NumPy 2.3.5 was used locally to inspect saved arrays
and recompute arithmetic, not to regenerate embeddings or run FAISS benchmarks.

## What was independently checked

| Evidence | Result |
|---|---|
| 42 ANN/exact NPZ files | Valid shapes/types, finite scores, 2,688 query-result rows, 53,760 valid unique neighbor slots |
| 30 ANN recall computations | Exactly match the reported per-repeat recall |
| 14 search conditions, including 4 exact conditions | All 1,512 batch timing records reproduce sums, p50/p95 and amortized times |
| Search repeat and batch consistency | No missing slots; all 12 exact files have identical IDs; all 28 repeated-score comparisons and 21 batch-shape ID comparisons agree |
| Saved embedding and copied ANN queries | Identical finite float32 (64,2304); three unit blocks, maximum norm error 1.1920928955078125e-7 |
| Query identity receipts | Same 64 distinct filenames and manifest rows 0–63; matching manifest-hash receipts |
| Embedding timing | Six conditions and 216 batch records reproduce timing and component sums; 384 image executions reuse 64 unique images |
| Provenance | 15 included hash references and 10 G3 Python-source members match |
| Asset/setup records | Ten staged assets totaling 41,468,972,683 bytes; source/checkpoint identity and package records agree |

The 10k ANN recall/timing values reported in the [operational guide](../../scripts/pace/task5/README.md)
are confirmed. HNSW efSearch128 gives 99.84375% recall@20; IVF-PQ nprobe32 gives
63.125%. These compare neighbor sets on the same 10,000-vector prefix, not
geolocation accuracy. Searching all IVF lists does not remove PQ compression loss.

G3 constructor/checkpoint/transfer time is 16.5067 s in `model-load.json`; the
recorded boundary excludes earlier imports and validation. Build train_s remains
a subset of build_s. Hashing preceded index loads, so load times are not cold-cache
measurements.

## Allocation and storage observations

These quantities come from archived `sacct` and `pace-quota`, not a live query
by the assistant. CPU-core-hours are allocated CPUs multiplied by elapsed hours.

| Job | Stage | Elapsed s | Allocated CPU-core-hours | Allocated A40-hours |
|---|---|---:|---:|---:|
| 7158725 | G3 environment setup | 421 | 0.467778 | 0 |
| 7158886 | Asset staging | 524 | 0.582222 | 0 |
| 7159137 | Embedding pilot | 174 | 0.193333 | 0.048333 |
| 7159594 | ANN pilot | 95 | 0.105556 | 0 |

All parent, batch and extern entries are COMPLETED / 0:0. These resource units
must not be summed into a single cost or interpreted as active CPU/GPU execution.
No dollar rates, production cost estimate, cost savings or h* are established.

Personal storage usage/quota is withheld from this public snapshot; it does not enter the scientific measurements. The ANN node
was AMD EPYC 7513, with four allocated CPUs, FAISS OpenMP threads=4 and BLAS
threads requested=1. Device/runtime/package details are retained in the archive.
Source-inclusive ANN process peaks (about 35.7 GiB) are not standalone ANN memory.

## Limits and next measurement

The archive intentionally excludes the source index, saved ANN indexes, model
weights, images and Task 4 image-verification receipt. Their receipt hashes agree
where available; excluded payloads were not independently rehashed or reloaded.
The recorded saved-index roundtrip passed on PACE. Only reference embeddings were
saved, so cross-batch embedding tensor differences cannot be recomputed from this
archive alone. Keep large payloads on PACE.

Next, `scripts/pace/task5/task5_ann_scale.sbatch` measures a 200,000-vector prefix:
build growth beyond 10k, an exploratory batch 1–64 curve, and ANN serving memory
in a fresh process without the full exact source. It reuses the 64 saved queries
and requests four CPUs, 64 GB and a one-hour cap. This is not a runtime forecast.

HNSW M32/efConstruction100 is held fixed; IVF-PQ changes from nlist32/train10k to
nlist256/train50k, retaining m96 and 8-bit codes. IVF differences therefore reflect
both corpus and configuration changes, not isolated size scaling. Batch64 has only
three timed observations; report them as descriptive, not a final tail-latency
estimate. Full-build training/runtime remain unverified. Do not extrapolate prefix
timings or assume 128 GB is sufficient without reviewing allocation growth and
transient copies. A full-corpus helper must reuse the source as its exact baseline.

Full 4,122,119-vector ANN comparisons, broader query samples, embedding/routing/VLM
batch measurements, explicit cost rates or allocation basis, setup/build
amortization and h* remain outstanding. Task 2–4 results and calibration policies
are unchanged; any future ANN-based geolocation claim requires appropriate
calibration/evaluation.
