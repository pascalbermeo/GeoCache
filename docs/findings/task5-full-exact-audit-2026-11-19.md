# Task 5 full exact-search evidence and reconciliation

Job 7164446 completed its full-corpus exact references and component timing study.
It searched all **4,122,119 vectors of dimension 2,304** using the verified saved
query embeddings. The frozen-result agreement flag remains false: one Im2GPS3k
query changes from retrieval to VLM under the unchanged router; YFCC routes do
not change. The 512-query timing samples and nested 256-query VLM samples retain
their frozen routing membership. Completed measurements can be preserved and
used with these explicit scopes; no automatic search or GPU rerun is indicated.

The private archive SHA256 is
`79153cae0df291cdd6c24df248e91eea6fb6be76fca0b53fa5cf599d2ba687b5`
(32,465,408 bytes). All 189 payload hashes match; the 190th member is the
collection manifest. Raw logs, frozen comparison records and personal/account/
system identifiers remain private. The large index, metadata table, image/model
payloads and full E arrays are excluded from this archive.

## Configuration and measurement scope

Python 3.9.23, FAISS 1.13.0, NumPy 1.26.4, pandas 2.3.3; AMD EPYC 7513 CPU,
16 allocated CPU cores/FAISS threads and one requested BLAS thread. No GPU is
used. The original IndexFlatIP is loaded once with no second full source copy.
Index and metadata identity checks precede measurements. The executed helper
and pinned project source are preserved; source commit is
`e491aaf5a466e613f0843c33d5b276bd1029dbb8`.

Full references cover 2,997 Im2GPS3k and 4,536 YFCC queries at batch 64, in
118 batches including tails. Saved per-batch arrays reconstruct the full arrays.
Historical search depths are 20 and 220 respectively. YFCC's deeper search and
own-image/photographer exclusions are measured; unfiltered, own-removed and
photographer-removed results are preserved. Primary filtered results pass through
metadata lookup, trust signals, the agreement scorer and frozen cutoff routing.
There is no calibration fitting or new geolocation-accuracy evaluation.

The fixed seed-20261118 timing samples contain 512 unique images per dataset.
Batch sizes 1, 2, 4, 8, 16, 32 and 64 use the same repeat schedule as embedding:
three repeats at sizes 1–16, four at 32 and eight at 64. There are 54 conditions,
6,208 measured batches, 27,648 measured query executions and 108 warmup batches.
Repeated executions are not independent images. The job's eight-hour cap was an
allocation budget; actual elapsed time is 06:34:35.

## Exact search and downstream time

| Batch | Im2 search ms/query | Im2 total ms/query | YFCC search ms/query | YFCC total ms/query |
|---:|---:|---:|---:|---:|
| 1 | 2620.195 | 2622.351 | 2763.816 | 2765.637 |
| 2 | 1513.281 | 1514.616 | 1491.294 | 1492.134 |
| 4 | 835.330 | 836.807 | 843.251 | 843.753 |
| 8 | 463.994 | 464.990 | 465.050 | 465.451 |
| 16 | 228.342 | 228.543 | 231.541 | 231.866 |
| 32 | 281.372 | 282.045 | 283.281 | 283.602 |
| 64 | 232.475 | 232.684 | 232.302 | 232.671 |

Values are summed measured durations divided by query executions. Total includes
search, historical exclusion, metadata, signals, scoring, routing and remaining
instrumentation/output-assembly overhead inside the batch timer. Input slicing,
hashes, startup and writes are outside it. Batch 1 describes serial processing;
larger-batch amortization is not concurrent request latency. Batch 32 is slower
per query than batch 16 in this run; no universal optimum or cause is inferred.

## What differs from the frozen evidence

| Full-reference comparison | Im2GPS3k | YFCC |
|---|---:|---:|
| Queries with any recorded mismatch | 2,943 / 2,997 | 8 / 4,536 |
| Ordered top-20 IDs differ | 1,778 | 8 |
| Top-20 neighbor set differs | 332 | 0 |
| Neighbor scores outside recorded tolerance | 2,677 | 0 |
| Retrieval coordinate differs | 26 | 0 |
| Agreement score differs | 29 | 0 |
| Route differs | 1 | 0 |
| Frozen retrieval count | 574 | 391 |
| Fresh retrieval count | 573 | 391 |

Reasons overlap and are not additive. The single Im2GPS3k route change crosses
the unchanged agreement cutoff from score 7 to 6. Its top-20 set and retrieval
coordinate remain unchanged, but a neighbor crosses the top-10 boundary used
by the agreement scorer. The broad Im2GPS3k score drift is not explained by
this isolated ordering observation. Its maximum frozen score difference is
0.0137997, substantially larger than the approximately 1–2e-6 score differences
observed between fresh batch shapes. Historical embedding/runtime provenance is
insufficient here to establish the cause; no blanket floating-point explanation
or tolerance waiver is applied.

Five of the 26 changed Im2GPS3k retrieval coordinates belong to queries accepted
by retrieval in both versions. Preserved routing membership therefore does not
establish preserved retrieval coordinates or final geolocation accuracy. The
frozen Task 4 accuracy results remain separate from these fresh outputs.

YFCC's eight differences each reorder two near-tied neighbors; their top-20 sets,
top result, coordinates and routes are unchanged, with scores within the existing
tolerance. This is a description of these saved arrays, not a guarantee that
all neighbor-order changes are harmless.

The original full-dataset retrieval figures remain historical Task 4 results:
574/2997 (19.1525%) and 391/4536 (8.6199%). Fresh exact routing yields 573/2997
(19.1191%) and 391/4536. Neither percentage is a measured cost saving or a new
calibrated accuracy guarantee. Task 4 results, splits and policies are unchanged.

All recorded 512-query timing-sample route checks agree with frozen routing at
every batch size. The nested 256-query VLM samples likewise keep 44/256 Im2GPS3k
and 25/256 YFCC retrieval decisions, leaving the measured 212/231 escalated
subsets intact. Cost assembly can use these matched samples with explicit timing
and resource boundaries. It must not silently project them to unchanged full-
population coverage or to uncalibrated ANN routing.

`repeated_shape_consistent=true` means repeated deep-neighbor results at each
batch size matched that size's first run within the configured tolerance. First
per-size reference arrays are preserved; later repeats retain checks/diagnostics,
not every returned array. Thus the repeated flag is supported by executed source
and internally consistent receipts, not an independent re-execution of all searches.

## Memory, startup and allocation

Exact index hash scan took 31.441 s and load took 29.251 s. Metadata hash scan
took 0.797 s and load took 18.746 s. Hashing precedes loading, so these are warmed
filesystem measurements. Python main wall is 23648.618 s; Slurm elapsed is 23675 s.
These boundaries overlap with measurement phases and must not be summed.

Current RSS after exact load and before metadata is 38,126,653,440 bytes; after
metadata and exclusion-depth checks it is 38,965,436,416 bytes. The Python lifetime
peak at that boundary is 39,966,674,944 bytes. Slurm batch MaxRSS is 67106692 KiB
(63.998 GiB). These counters have different scopes; their difference is retained
without asserting a cause. Scheduler MaxRSS is close to the requested 64G, so
the request should not be treated as demonstrated spare capacity for a new job.

The job allocated 378,800 CPU-core seconds (16 × 23675); accounting reports
138,209 CPU execution seconds. Job and batch records describe the same work and
are not added. Neither quantity is GPU time or a monetary cost. An explicit
resource-rate basis and startup/build amortization remain part of final analysis.

## Reproduce and continue

The audit helper reads the safely extracted private bundle with NumPy and the
standard library. It does not execute archived code, load FAISS/index payloads,
run inference or overwrite results. It exports only selected scientific fields:

```bash
python -m analysis.task5_audit_exact_full PRIVATE_ROOT --output NEW_AUDIT_JSON
```

See [machine-readable audit](../../results/task5/exact-full-7164446-audit.json),
[audit helper](../../analysis/task5_audit_exact_full.py), and
[tests](../../tests/test_task5_audit_exact_full.py).

All 16 audit tests passed, including a separate root rerun. Portable checks and
actual-bundle tests cover independent export reproduction, transport/source
corruption, full/chunk and sample-array identity, timing arithmetic, routing,
scheduler outcomes and overwrite protection. Independent numerical and code
review found no blocker. Excluded large payload hashes are receipts from the
executed job, not locally recomputed hashes of unavailable payloads.

Remaining Task 5 work is the saved-index ANN serving/recall sweep and final
reproducible cost tables/plots/findings. The [serving instructions](../../scripts/pace/task5/ANN_SERVING_MEASUREMENTS.md)
use the same CPU node as the exact measurement, with isolated index loading and
no rebuild or new GPU job. Same-node placement does not guarantee exclusive use
or eliminate load variation. Task 6 is outside scope.
