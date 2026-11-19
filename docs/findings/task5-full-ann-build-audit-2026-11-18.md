# Task 5 full ANN construction and reload audit

HNSW job 7164448 and IVF-PQ job 7164449 passed the scoped evidence audit for
construction over all **4,122,119 vectors of dimension 2,304**, saving their
indexes and validating them after a fresh-process reload. Both saved indexes
remain on PACE for reuse. This stage establishes build/storage/load measurements;
full-query recall, serving latency and geolocation accuracy are not measured here.

The private archive SHA256 is
`3eb8dd298b179034bae08595b89aac3839227256e67993361830b37d8efe0972`
(858,671 bytes). All 39 payload hashes match; the 40th member is the collection
manifest. Archive paths/member types, submitted helper/wrapper hashes, source
receipts, deterministic training IDs, array contents and timing aggregates were
checked. Raw logs, personal quota, account/system identifiers and the archive
are not published. Large index payloads are excluded, so their execution-time
checksum/reload checks are supported by source and receipts, not repeated locally.

## Configuration and workload

Both jobs used Python 3.9.23, FAISS 1.13.0, NumPy 1.26.4, an Intel Xeon Gold 6226
CPU, 16 allocated CPU cores/FAISS threads, and one requested BLAS thread. FAISS
reports AVX512 optimization and distance-compute BLAS threshold 20. No GPU was
allocated. The exact source is the existing IndexFlatIP with SHA256
`e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861`.
The executed helper/wrapper match the published full-build implementation and
use pinned project source commit `e491aaf5a466e613f0843c33d5b276bd1029dbb8`.

| Index | Construction settings |
|---|---|
| HNSWFlat | M=32, efConstruction=100, seed=20261118 |
| IVF-PQ | nlist=4096, m=96, 8 bits, seed=20261118; 262,144 source rows passed to training |

Each build adds 413 contiguous chunks in original source order: 412 × 10,000
rows and one 2,119-row tail. Raw reconstruction/addition records and summary
totals reconcile. IVF training IDs are sorted, unique, in range and reproduce
the recorded seed-based selection. The training array is 2.25 GiB; its vectors
are reconstructed from the corpus, not the evaluation queries.

Recorded coarse clustering uses 10 iterations, one redo and spherical centroids;
PQ clustering uses 25 iterations, one redo and non-spherical centroids. Both
record min/max points per centroid 39/256. FAISS can internally subsample
clustering stages, so 262,144 is the count supplied to `train`, not a claim that
every clustering stage uses all supplied rows. Parallel HNSW construction is
not claimed to be bitwise reproducible from the seed alone.

## Wall-time boundaries

| Measurement, seconds | HNSW | IVF-PQ |
|---|---:|---:|
| Slurm job elapsed | 1,545 | 1,331 |
| Build process after imports | 1,398.158 | 1,319.724 |
| Construction window | 1,108.747 | 1,184.100 |
| Training only | Not applicable | 388.348 |
| Sum of index additions | 1,087.141 | 774.740 |
| Sum of chunk reconstruction | 14.208 | 13.658 |
| Source index load | 17.563 | 16.529 |
| Saved ANN write | 34.178 | 0.504 |
| Fresh-process ANN load | 18.791 | 0.431 |

These rows overlap and must not be summed as independent costs. The construction
window includes initialization, training/sample work where applicable, chunk
reconstruction, validation, addition and record-writing overhead. It excludes
the earlier exact-source hash/load and later serialization validation/write/hash.
The build-process total includes those additional stages but excludes imports.
The Slurm elapsed time also covers the separate reload process and wrapper work.

Integrity scans are material overhead: source hashing took 117.918/116.764 s,
saved-index hashing during the build took 118.827/1.419 s, and hashing in the
reload process took 118.626/1.417 s (HNSW/IVF-PQ). Hash scans precede loads, so
the reported load times describe **warmed filesystem state**, not cold storage.
Later cost analysis must state which startup/integrity stages are amortized.

## Storage and memory scopes

| Measurement | HNSW | IVF-PQ |
|---|---:|---:|
| Serialized index bytes | 39,111,161,782 | 468,841,356 |
| Serialized size | 36.425 GiB | 447.122 MiB |
| Fresh-process RSS after load, before queries | 36.469 GiB | 488.238 MiB |
| Build-process lifetime peak RSS | 80.266 GiB | 38.862 GiB |
| Slurm batch MaxRSS | 108.605 GiB | 39.280 GiB |
| Requested host RAM | 192 GiB | 64 GiB |

The loaded-process RSS includes the index, Python/FAISS libraries and allocator
state. It was measured before the tiny serialization-check queries, with no
full exact source or metadata loaded into that fresh process. It is a load-memory
baseline, not the peak of a real-query serving sweep. Construction memory includes
the exact source, ANN and temporary buffers. HNSW necessarily stores its target
vectors plus graph; bounded reconstruction avoids another full NumPy source copy.

Python lifetime peak and Slurm batch MaxRSS have different accounting scopes;
their difference is retained without inventing a cause or treating either as
isolated serving memory. `/proc` current RSS and `getrusage` high-water snapshots
are distinct, non-atomic counters and can differ slightly even at one boundary.
These single executions fit their requested allocations; they do not prove a
minimum safe allocation or a universal runtime bound.

Saved HNSW checksum:
`074473b49de83ffcbe17e8d2bf8567e4929a5735fc3d0d8a0b92da54fd1777aa`.
Saved IVF-PQ checksum:
`c4becd449381b201f1904a8a09204225d24f5355ace5e506948b464882b22b26`.
Build, reload, completion and collection receipts agree on these identities.
Collection only stat-checked index type/size. The next serving job must rehash
each saved index before use; this archive does not back up the large index bytes.

## Serialization, allocation and remaining measurements

Both reload receipts report identical neighbor IDs and scores, with zero maximum
score difference, for the same 16 corpus vectors and k=20. The saved reference
arrays have the expected shapes/dtypes, finite scores and valid unique neighbor
IDs. HNSW used efSearch=128 and IVF-PQ nprobe=32 for this serialization check only.
It is not exact-ground-truth recall, a serving benchmark or geolocation evaluation.

HNSW allocated 24,720 CPU-core seconds and IVF-PQ 21,296 CPU-core seconds;
Slurm reported total CPU times of 15,916 and 3,991 seconds respectively, at the
recorded whole-second precision. Job and batch accounting describe the same work
and are not added together. The IVF-PQ extern step lasted one second longer;
it is not an additional benchmark execution. Allocated core-time, reported CPU
execution time and elapsed time remain distinct. No monetary rate or saving is
inferred, and no CPU/GPU time is combined into an unspecified cost.

The next stage uses these saved indexes and the full exact-reference outputs for
ANN recall/latency sweeps at batches 1–64. Exact-search job 7164446 and matched VLM
job 7163423 were last reported still running; their results have not been audited
in this report. Task 5 still needs those audits, ANN serving measurements and an
explicit cost/allocation basis with startup/build amortization and break-even h*.
New retrieval settings need appropriate calibration/evaluation before new
GeoCache accuracy claims. Frozen Tasks 2–4 remain unchanged; Task 6 is excluded.

Machine-readable measurements and audit checks:
[ann-builds-7164448-7164449-audit.json](../../results/task5/ann-builds-7164448-7164449-audit.json).
After independently checking the archive against its SHA256 sidecar and safely
extracting regular files outside the repository, reproduce the scientific export
with NumPy and a new output filename:

```bash
python -m analysis.task5_audit_ann_builds <PRIVATE_EXTRACTED_ROOT> --output <NEW_JSON>
```

The helper checks the 39 extracted payload hashes; the outer archive checksum
was checked separately. Its output exactly reproduced the committed JSON.
All 15 audit tests passed locally: seven portable guards and eight checks using
the private bundle, including deliberately corrupted evidence. Private-bundle
tests skip when that optional local evidence is unavailable. Independent review
recomputed the measurements and checked the findings, with no blocker. Local
audit runtime was Python 3.12.14 / NumPy 2.3.5; the PACE environment was unchanged.

The audit does not execute uploaded code, rebuild indexes or run inference.
Raw evidence is preserved privately. AI assistance is recorded in
[Round 22](../ai-log/pascal-bermeo/task5-full-measurements-2026-11-18/interactions.md).
