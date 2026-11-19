# Task 5 full embedding measurement: audited

Job 7162800 passed the scoped full-embedding audit. Both reusable query arrays
are verified: Im2GPS3k 2,997 × 2,304 and YFCC 4,536 × 2,304, float32, finite,
in the original manifest order, with three unit-normalized blocks. The complete
archive and checksum are preserved privately; raw logs, quota/account details
and source payloads are not published here. Task 6 remains outside this work.

The audit checked the outer archive SHA256 and all 45 payload hashes, exact
submitted measurement source, input/provenance receipts, deterministic sample
selection, full array contents, pilot agreement and all timing aggregates.
The first 64 Im2GPS3k vectors differ from the verified pilot by at most
1.038e-6 in absolute value, within the unchanged tolerance. The largest recorded
repeated-vector difference from saved E is 1.892e-6. Image/model payloads and
individual measured GPU activations are not in this archive: their execution-time
checks are supported by the pinned script and receipts, not replayed here.

## Measured workload and boundaries

One A40, four CPU cores, G3 FP32, four Torch threads and zero loader workers.
The verified runtime/settings are in the [audit JSON](../../results/task5/embed-full-7162800-audit.json).
Full array generation is separate from timing. The timing sweep uses 512 unique
images per dataset in fixed seed-20261118 hash order, with three passes at batches
1–16, four at 32 and eight at 64. All 54 conditions, 6,208 measured batches,
27,648 measured image executions and 108 warmup batches reconcile. Repeated
executions are not independent new images.

Batch wall includes image decode/preparation, blocking host-to-device transfer,
synchronized model execution and device-to-host transfer. Startup, validation,
hash scans and writes are outside measured batch wall. Preparation contains its
decode/processor subparts; do not add parent and children. The measured state is
warm and sequential, not cold-storage latency or concurrent service throughput.

| Batch | Im2GPS3k ms/image | YFCC ms/image | Im2GPS3k images/s | YFCC images/s |
|---:|---:|---:|---:|---:|
| 1 | 30.493 | 23.389 | 32.795 | 42.755 |
| 2 | 27.976 | 21.004 | 35.744 | 47.611 |
| 4 | 26.521 | 19.435 | 37.706 | 51.453 |
| 8 | 26.646 | 18.743 | 37.528 | 53.352 |
| 16 | 29.939 | 17.862 | 33.402 | 55.985 |
| 32 | 24.898 | 17.740 | 40.164 | 56.370 |
| 64 | 24.632 | 17.608 | 40.597 | 56.793 |

Values are total measured batch wall divided by image executions, and its
throughput counterpart. Only batch 1 is serial embedding latency. At batch 64,
batch-completion p95 is 1.596 seconds for Im2GPS3k and 1.145 seconds for YFCC;
the table's per-image amortization is not individual request latency. Im2GPS3k
batch 16 is non-monotonic in this run; no cause or universal optimum is inferred.
The results describe one job and these fixed samples.

![Amortized embedding wall and batch completion p95](../../results/task5/embed-full-7162800/embedding-batches.svg)

## Startup, memory and allocation

Slurm elapsed time is 1,194 seconds. The Python main section is 1,080.565 seconds,
including 143.455 seconds of preflight hash/validation work, 17.646 seconds of
model load, 168.443 seconds of full-array generation, 632.063 seconds of measured
batch wall, 65.405 seconds of warmup batch wall and remaining instrumented work.
These boundaries differ; neither main wall nor job elapsed is a per-query
steady-state latency.

Maximum recorded Torch peak allocation is 2,894,332,928 bytes and peak reservation
is 3,141,533,696 bytes. These are allocator measurements, not whole-device memory.
Recorded Python lifetime peak RSS reaches 4,375,871,488 bytes; Slurm batch MaxRSS
is 6,351,656 KiB. Different process/accounting scopes must remain separate.

The job allocated one GPU for 1,194 seconds and four CPU cores for 4,776 core-seconds.
Slurm reports 1,545.739 seconds of total CPU time. Active GPU time was not measured.
No unspecified combination of CPU/GPU seconds, monetary saving, full-system cost,
retrieval coverage or break-even h* is inferred from this embedding stage.

## Reproduce and continue

With the private archive extracted safely outside the repository:

```bash
python -m analysis.task5_audit_embed_full --root <EXTRACTED_ROOT> --archive <ARCHIVE> --sha256 <SIDECAR> --out <NEW_AUDIT_JSON>
```

Generate the table/figure in a new directory:

```bash
python -m analysis.task5_embed_full_report --out-dir <NEW_REPORT_DIRECTORY>
```

The audit helper passed 12 local tests, including the actual evidence and targeted
transport/semantic corruption cases. Report CSV values were checked against the
audit JSON and the rendered figure was visually inspected. This audit ran no new
inference. [CSV](../../results/task5/embed-full-7162800/embedding-batches.csv) and
[SVG](../../results/task5/embed-full-7162800/embedding-batches.svg) retain the full
descriptive batch table and figure.

The saved E arrays are ready as inputs to the full-index CPU study. Fresh exact
neighbors and frozen routing still need reconciliation before historical coverage
is used in a cost model. ANN construction, isolated serving/recall measurements,
matched VLM timing, explicit resource pricing/allocation assumptions and final
amortization remain separate stages. No new geolocation accuracy claim is made.
