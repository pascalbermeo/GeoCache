# Task 5 GPU addendum: audited results and reproduction

The full GPU exact-search/embedding measurement and scoped audits passed.
See the [findings](../../../docs/findings/task5-gpu-addendum-2026-11-20.md) for
interpretation. This directory extends the [original CPU/ANN study](../full-study/README.md)
without replacing its measurements or frozen Task 4/6 accuracy.

The [Task 6 GPU follow-up](../../task6/gpu-addendum/README.md) adds the fresh
paired oracle, CPU/GPU break-even comparisons, synthetic workload analysis
and the updated hypothesis diagnosis using this evidence.

GPU exact retrieval is 38.3–80.7× faster per query than the earlier CPU
configuration on the matched seven-size sweep. At illustrative ρ=.05, Im2
has 6.91–9.95% modeled savings in the large-session limit; the headline YFCC
sample has positive savings only at size 1. These are separate-stage models,
not observed integrated-service savings. GPU/fresh-CPU final predictions agree
for all 7,533 queries; both differ from frozen Task 4 on six Im2 predictions.

## Published artifacts

| File | Purpose and scope |
|---|---|
| [integrity.json](integrity.json) | Archive SHA256, manifest identity and all 209 payload hashes/sizes; integrity alone is not a scientific audit |
| [runtime-audit.json](runtime-audit.json) | Executed-source/delivery reconciliation, actual checks, environment, allocation, startup and separately scoped memory |
| [numerical-audit.json](numerical-audit.json) | Full-query GPU/CPU/frozen comparisons, exclusion checks and independent eligibility for all 14 matched cost cells |
| [accuracy.csv](accuracy.csv) | Seven radii for GPU retrieval, paired VLM, GPU/fresh-CPU/frozen GeoCache; fixed-policy saved-answer replay |
| [component-timing.csv](component-timing.csv) | 28 matched256/all512 rows, repeats, batch percentiles and amortized component times |
| [matched-service.csv](matched-service.csv) | 14 identity-aligned embedding/search/VLM input cells, including worker-launch treatment |
| [cost-sensitivity.csv](cost-sensitivity.csv) | 448 explicit price/session/embedding scenarios, direct costs and conditional h* |
| [cost-audit.json](cost-audit.json) | Raw timing/group checks, startup, assumptions and same-input numerical-audit binding |
| [validation.json](validation.json) | Recorded analysis validation; separate from a report-generator output |
| [component-timing.svg](component-timing.svg) | CPU/GPU retrieval and embedding timing comparisons |
| [cost-sensitivity.svg](cost-sensitivity.svg) | Primary matched model, price sensitivity and observed coverage versus h* |

Only scientific aggregates, relevant measurement/analysis code and supporting
documentation are published. The [measurement source guide](../../../scripts/pace/task5/GPU_ADDENDUM_REPRODUCTION.md)
explains the preserved executed program and eligibility helper. Raw archives,
per-photo rows, operational logs and the original submitted operational package
remain private. Public tables cannot reconstruct those raw measurements.

## Reproduce from retained private evidence

Use Python with NumPy and matplotlib. The four analysis scripts support Python
3.9 syntax; their local audit execution does not need a GPU, FAISS, Torch or
model downloads. Keep assertions enabled: **do not use `python -O`**. Run from
the repository root; the commands below use isolated Python and suppress bytecode
writes. Capitalized paths are placeholders for private inputs and fresh outputs,
not literal repository paths.

First verify the delivered compressed archive and its SHA256 sidecar:

```bash
python -I -B analysis/task5_audit_gpu_archive.py GPU_ARCHIVE GPU_SHA256_SIDECAR --output AUDIT_OUTPUT/integrity.json
```

Only after that passes, extract the verified archive into a new, empty private
directory, preserving its layout. The archive auditor rejects duplicate names,
links, nonregular files, unsafe paths and unbounded payload sizes; it does not
extract or execute members. In the remaining commands:

- `EXTRACTED_GPU_BUNDLE` is the extraction root containing `collection/manifest.json`.
- `GPU_JOB_DIRECTORY` is its nested completed GPU run directory containing
  `summary.json`, `gpu-search/` and `embedding/`.
- `EMBEDDING_ARCHIVE`, `CPU_EXACT_ARCHIVE` and `VLM_ARCHIVE` are the three original
  retained full-study archives, supplied compressed to the scripts.
- `ORIGINAL_DELIVERED_PACKAGE_DIRECTORY` and `ORIGINAL_DELIVERY_RUNNER` are the
  intact delivered measurement package and top-level runner used for this run.
  A current checkout or generic draft runner is not a substitute for those bytes.

Audit executed-source provenance, settings, accounting and memory:

```bash
python -I -B analysis/task5_audit_gpu_runtime.py --run GPU_JOB_DIRECTORY --delivery ORIGINAL_DELIVERED_PACKAGE_DIRECTORY --runner ORIGINAL_DELIVERY_RUNNER --accounting EXTRACTED_GPU_BUNDLE/collection/sacct.psv --output AUDIT_OUTPUT/runtime-audit.json
```

The GPU archive omits the package's `local-validation.json`; its intact delivered
copy matches the recorded package manifest. Keep that original delivery with
the evidence. This is a collection omission resolved by existing bytes, not a
reason to rerun the hardware job.

Reconcile numerical differences, saved VLM identities and all matched routing
conditions, then compute timing/cost aggregates:

```bash
python -I -B analysis/task5_audit_gpu_numerical.py --job GPU_JOB_DIRECTORY --cpu-archive CPU_EXACT_ARCHIVE --embedding-archive EMBEDDING_ARCHIVE --vlm-archive VLM_ARCHIVE --out AUDIT_OUTPUT/numerical-audit.json
```

```bash
python -I -B analysis/task5_gpu_report.py --gpu-evidence EXTRACTED_GPU_BUNDLE --embedding-archive EMBEDDING_ARCHIVE --exact-archive CPU_EXACT_ARCHIVE --vlm-archive VLM_ARCHIVE --numerical-audit AUDIT_OUTPUT/numerical-audit.json --outdir REPORT_OUTPUT
```

The numerical script writes the file specified by `--out` and a sibling
`accuracy.csv`; its parent directory must exist (the first command creates
`AUDIT_OUTPUT`). The report script
regenerates the three timing/cost CSVs, `cost-audit.json`, two SVG/PNG figures
and a generated cost README. This curated guide additionally documents the
full audit sequence. The integrity/runtime receipts and recorded validation
are separate artifacts.

The cost script checks that numerical eligibility belongs to the same GPU
collection manifest and exact/embedding/VLM archive hashes it consumes. Its
audit receipt also records the numerical JSON hash. The runtime receipt binds
the original submitted wrapper, executed program, preserved CPU helper and
delivery; the current analysis scripts did not produce the historical PACE
measurements. Content hashes identify those exact bytes without publishing
private operational records.

## Timing and numerical boundaries

The corpus is 4,122,119 × 2,304 FP32 values. Full search reuses all 7,533 saved
query embeddings. Each new phase measures 512 fixed images per dataset at
sizes 1–64, repeated 3/3/3/3/3/4/8 times. All 54 conditions and 6,208 batches per
phase are covered. Primary cost uses the same first 256 identities as the
historical VLM workload; the independent gate checks all 13,824 repeated
matched comparisons. VLM has four repeats and its own client/group boundaries.

Matched coverage is 44/256 for Im2 and 25/256 for YFCC. Whole-population coverage
is not substituted. The actual YFCC depth-220 own-image/photographer exclusions
are included. GPU/CPU neighbor orders and some sets differ despite unchanged
routes and final predictions. Frozen Task 4's Im2 25-km accuracy remains
968/2,997; fresh CPU/GPU replay is 967/2,997. YFCC remains 688/4,536.

The new embedding sample passes the executed FP32/shape/finite/allclose
comparisons, but newly timed arrays were not archived. Local verification
therefore covers those receipts and exact predicate rather than replaying
the absent arrays. Large index/model/image bytes are also absent locally;
their compute-node hash receipts are checked, not their contents rehashed.

Batch completion time, serial request latency, group throughput and amortized
wall per query are distinct. The first 256 embedding images include remaining
worker readiness and pipeline fill; iterator launch is added explicitly.
First-batch exclusion changes identities and is diagnostic only. Between-batch
bookkeeping and final worker shutdown are outside batch timers and their
512-pass residual is not assigned to the 256-image prefix. CPU allocation and
placement changed, so speedups compare configurations, not one isolated cause.

## Explicit allocation and cost basis

Let ρ be CPU-core-second price / A40-GPU-second price. The illustrative grid
0, .01, .05, .1 is not PACE pricing. Both new embedding and complete GPU
retrieval use one GPU plus four CPU cores; VLM uses one GPU plus eight cores.
E and G denote matched embedding/retrieval wall per original query, and Vb/Vs
denote baseline/escalated group wall divided by that same original count:

```text
baseline = (1 + 8ρ) Vb
GeoCache = (1 + 4ρ) (E + G) + (1 + 8ρ) Vs
Ve = (1 + 8ρ) Vs / (1 - observed_coverage)
h* = 1 - ((1 + 8ρ) Vb - retrieval_cost_with_incremental_startup) / Ve
```

Conditional escalated VLM cost is measured, not assumed equal to baseline
per-request cost. The h* projection holds Ve fixed as coverage changes; values
above 100% are unattainable under that model, while nonpositive values are
formal projections. No clamping or fitted accuracy/coverage frontier is used.

Blank `session_queries` is the large-session/no-session-startup-amortization
limit. It **retains measured prefix readiness/fill and worker launch**, not a
persistent-loader steady-state measurement. Finite horizons are 1,000, 10,000
and 1,000,000 queries. Recorded incremental primary startup is 83.93 seconds;
shared VLM startup is 410.59 seconds and is charged to both sides. Hash-before-
load warms storage; these are not cold-cache loads. Imports, other checks,
warmups, teardown and model switching remain outside this partial boundary.
The preexisting exact index is a shared sunk input with unknown construction
cost. The secondary sequential-embedding rows are a modeled substitution of
earlier measured embedding, not another run.

The model assumes stage capacity can be released or reassigned. RAM/storage,
persistent idle capacity and combined index/model/VLM residency are unpriced
or unmeasured. The GPU stays allocated during host-side retrieval work.
Whole-job allocation includes setup/checks/writes and is reported separately
from stage costs; it is not active GPU time. Periodic memory maxima are lower
bounds, parent RSS excludes workers, and scheduler MaxRSS has a separate scope.

The VLM client concurrency cap is not GPU batch size; max-num-seqs remains 12
and the historical timing caches were disabled. This addendum establishes
neither a newly calibrated policy, ANN geolocation accuracy, formal error
control nor measured deployed savings. No further hardware execution is
needed to reproduce these scoped analyses.
