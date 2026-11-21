# Task 5 reproducible measurement report

These tables use audited evidence from seven completed full-study jobs. The
plots describe measurements; the cost tables are explicitly modeled stage costs.
No new model execution, calibration or accuracy evaluation is performed here.

The [2026-11-20 GPU addendum](../gpu-addendum/README.md) separately measures
full-index GPU exact retrieval and parallel image preparation, reconciles
numerical/fixed-policy differences, and adds matched cost scenarios. The
tables and exact-search cost conclusions below describe the original CPU
configuration and remain unchanged; they are not conclusions about GPU search.

## Reproduce

Use Python with NumPy and matplotlib, the five scientific audit JSONs under
`results/task5/`, and the safely extracted private evidence bundles. Keep raw
bundles outside GitHub. Use a new output directory; existing outputs are preserved.

```bash
python -m analysis.task5_full_report --embed-root EMBEDDING_BUNDLE --exact-root EXACT_BUNDLE --build-root BUILD_BUNDLE --ann-root ANN_SERVING_BUNDLE --vlm-root VLM_BUNDLE --out-dir NEW_OUTPUT_DIRECTORY
```

The five audit helpers must be run successfully before this report. Source audit
hashes and each raw payload read by this report are recorded in `report.json`.
Only scientific aggregates are exported; image IDs and private system data are
not copied. SVG figures are deterministic with date metadata omitted.

## Read the measurements

- `component-timing.csv`: all seven batch sizes, all ANN search settings, 512
  unique timing queries per dataset, repeated 3/3/3/3/3/4/8 times. Batch completion
  percentiles and amortized per-query durations are not concurrent request latency.
- `full-ann-recall.csv`: all 2,997 / 4,536 queries against the full 4,122,119-vector
  exact reference. YFCC uses depth 220 before actual exclusions. Recall measures
  neighbor agreement, not location accuracy. No ANN configuration is calibrated.
- `vlm-performance.csv`: separately measured baseline / nested escalated workloads
  across concurrency caps 1–64; server max-num-seqs remains 12. Client request
  latency differs from group-wall amortization and throughput.
- `matched-service.csv`: first 256 rows of the identical embedding/search sample,
  exactly matching VLM query identity. Embedding/search repeats differ from VLM's
  four repeats and execution orders differ; these are descriptive combinations
  of separate measurements, not a replay of an end-to-end system.
- `index-resources.csv`: build includes training; do not add training again.
  Storage, isolated loaded-process RSS, process lifetime peak and Slurm MaxRSS
  have distinct scopes. Hash scans warm files before load. CPU models differ
  between construction and serving; see the individual audit settings.
- `accelerator-memory.csv`: embedding process / PyTorch allocator peaks and VLM
  one-second device / server-process-tree samples retain their distinct scopes.
  Sampled maxima are not continuous peaks; summed process RSS can double-count
  shared pages. They are not directly comparable to scheduler MaxRSS.
- `allocation-ledger.csv`: actual whole-job elapsed × allocated cores / GPUs,
  with execution CPU and scheduler MaxRSS separately scoped. It includes warmups,
  references, checks, startup and writes. Do not add component/startup times to
  these totals. Allocated GPU seconds are not active GPU seconds. These seven jobs
  are the full-study ledger, excluding earlier setup, pilots and Tasks 2–4.

## Explicit cost basis

Let ρ be the price of one CPU-core-second divided by the price of one A40 GPU-
second. The illustrative values 0, .01, .05 and .1 are sensitivity scenarios,
not PACE prices or dollars. ρ=0 isolates GPU-slot cost and treats CPU as free.
Host RAM and storage are reported but unpriced. Normalized cost is GPU-slot
seconds + ρ × CPU-core-slot seconds, assuming capacity can be released or
reassigned outside each measured stage. Dedicated idle GPU/CPU time, model
switching, co-residency and production orchestration are unmeasured and excluded.

E and R are matched embedding and complete retrieval-stage wall per original
query. Vb and Vs are measured baseline and escalated VLM group-wall per original
query, respectively. Stage resource slots match the experiments: embedding one
GPU + four cores, VLM one GPU + eight cores, retrieval sixteen CPU cores.

    baseline = (1 + 8ρ) Vb
    GeoCache = (1 + 4ρ) E + 16ρ R + (1 + 8ρ) Vs

`exact-cost-sensitivity.csv` is this original CPU study's primary matched-sample model. The ANN table
is hypothetical: it holds exact-sample routing coverage and VLM workload fixed
while substituting ANN measured retrieval time. It is not realized ANN-based
system saving or a claim of maintained accuracy. Incompatible ANN diagnostic
signals would also condition downstream timings; counts are retained.

For finite horizons, embedding preflight/model-load and index/metadata hash/load
components are charged once per session. These omit imports and other unrecorded
startup work, and the embedding preflight includes full-manifest validations.
Shared VLM preflight/validation/server-ready components are charged equally to
both scenarios; they cancel from the difference but remain in both cost totals.
ANN construction is charged using the entire measured build/reload CPU allocation
once per index rebuild. The CSV grid sets requests/session = requests/rebuild
to the same illustrative horizon (1,000 / 10,000 / 1,000,000); the function allows
them to differ. Blank horizons mean the steady-state limit. No corpus-embedding
construction cost is known; the existing source index is a shared sunk input.

Using observed sample coverage h, conditional VLM cost is Ve=(1+8ρ)Vs/(1-h).
For retrieval cost Rcost including incremental startup/build amortization:

    h* = 1 - ((1+8ρ)Vb - Rcost) / Ve

This projection holds conditional Ve fixed as coverage varies; no equal-VLM-cost
assumption is used. It is not a fitted coverage/accuracy frontier. Negative
formal thresholds and thresholds above 100% are retained and labeled rather than
clamped. A negative formal threshold is not evidence of saving at h=0: changing
coverage changes the conditional workload, whose cost has not been measured.
Direct costs at the observed matched h are the primary comparison.

Fresh exact full-population outputs differ from frozen Task 4 evidence. The
matched timing/VLM subsets retain routing membership, which supports these cost
samples, not unchanged coordinates, accuracy, or full-population savings.

