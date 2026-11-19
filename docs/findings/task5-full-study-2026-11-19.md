# Task 5 full systems measurements

Task 5's planned full-study measurements, audits and cost report are complete.
They cover embedding, exact/approximate search,
metadata/exclusion/signals/routing, matched VLM service, index construction and
memory. This document separates observed measurements from a deployment cost
model. It does not establish new geolocation accuracy or unconditional savings.
Task 6 evaluation, workload mixes, signal ablations and final project deliverables
remain outside this study. Historical team responsibilities are unchanged.

## Completed workloads and evidence

| Stage | Job | Elapsed | Main evidence |
|---|---:|---:|---|
| Full G3 embeddings and batch sweep | 7162800 | 19 min 54 s | 7,533 saved aligned vectors; 54 timing conditions |
| Full exact search and downstream path | 7164446 | 6 h 34 min 35 s | 4,122,119-vector oracle; 54 timing conditions |
| HNSW construction and fresh reload | 7164448 | 25 min 45 s | Saved full index, build/storage/reload receipts |
| IVF-PQ training/construction and fresh reload | 7164449 | 22 min 11 s | Saved full index, training/build/storage/reload receipts |
| HNSW serving sweep | 7171465 | 7 min 11 s | Five search settings, 270 timing conditions |
| IVF-PQ serving sweep | 7171481 | 10 min 9 s | Five search settings, 270 timing conditions |
| Matched baseline/escalated VLM service | 7163423 | 3 h 31 min 6 s | 112 conditions, 26,740 measured responses |

All jobs report COMPLETED with exit 0:0. Elapsed time is the whole allocation
boundary, including overhead, not active GPU time or a sum of phase timings.
The two saved ANN indexes were built once and reused. No full flat-source copy
was loaded into either ANN serving process. The large inputs/indexes remain on
PACE; private archives retain the small evidence and executed sources.

The final ANN archive is 163,933,992 bytes, SHA256
`b9f85607c3aabaa4ca11e0470590bb7fa5bda45ccdc0cb8c09e9879f5a9cc0ab`.
All 316 payload hashes match; the manifest is member 317. The VLM archive is
4,381,425 bytes, SHA256
`09b1b9b3bf2543389e53e151cf763a810b938ab596f813c624c4cc2c412df993`,
with 32 verified payloads plus its manifest. Source/runtime receipts bind the
measurements to the submitted helpers and pinned project source
`e491aaf5a466e613f0843c33d5b276bd1029dbb8`. Excluded model/index payload
hashes are execution receipts, not hashes recomputed locally from absent data.
No raw logs, archives, query identities, account/node details or personal paths
are public exports.

## Study design and comparison boundaries

Both datasets use all 2,997 Im2GPS3k and 4,536 YFCC queries for full-reference
recall. Embedding and repeated CPU timings use a fixed 512-query sample per
dataset at batch sizes 1, 2, 4, 8, 16, 32 and 64, with two warmup batches per
condition and repeats 3/3/3/3/3/4/8. Each ANN search setting repeats this design.
Repeated observations are not independent additional images. Full-population
ANN recall is a separate batch-64 pass, including tails.

CPU search uses FAISS 1.13.0, Python 3.9.23, NumPy 1.26.4, 16 FAISS threads
and one BLAS thread. Exact and ANN serving use the same AMD EPYC 7513 node;
the two ANN sweeps run sequentially. Placement is not exclusive and cannot
eliminate unrelated system load. Builds ran on an Intel Xeon Gold 6226.
HNSW uses M=32/efConstruction=100; IVF-PQ uses nlist=4096, m=96, 8-bit codes,
and 262,144 source rows supplied for training. These are chosen configurations,
not a proof of globally optimal tuning. See the earlier build audit for internal
training subsampling and construction boundaries.

The measured path searches depth 20 for Im2 and **depth 220 for YFCC**, then
performs actual own-image and photographer exclusion, metadata lookup, trust
signals, agreement scoring and frozen cutoff routing. Search, exclusion,
metadata, signals, scoring, routing and residual instrumented overhead are
separate. Query selection, recall computation and writes are outside batch
timers but inside allocation use. Hash scans warm storage before load timing;
load measurements are not cold-cache measurements.

VLM timing uses Qwen3-VL-8B-Instruct on an A40 with vLLM 0.11.2. Concurrency
caps are 1, 2, 4, 8, 16, 32 and 64; these are client request caps, not GPU
batch sizes. Server max-num-seqs remains 12. Prefix and multimodal processor
caches are disabled, unlike the original Task 4 server-cache settings. Each
dataset has 256 baseline queries and a nested frozen escalated subset, with four
passes per workload/cap. All 26,740 measured and 4,064 warmup responses are valid
single-attempt responses. No shutdown duration or active GPU-time measurement
is inferred from the completion marker.

Serial request latency, concurrent service throughput, batch wall time and
amortized time per query are different quantities. The final tables keep their
units and denominators explicit. These are separately measured stages, not a
new single-run end-to-end latency experiment.

## Full-index recall, time and memory

| Index / search setting | Im2 filtered recall@20 | YFCC filtered recall@20 |
|---|---:|---:|
| HNSW efSearch=32 | 93.3367% | 90.7033% |
| HNSW efSearch=64 | 97.0971% | 95.2436% |
| HNSW efSearch=128 | 98.7554% | 97.6025% |
| HNSW efSearch=256 | 99.4428% | 98.5813% |
| HNSW efSearch=512 | 99.7614% | 99.0002% |
| IVF-PQ nprobe=1 | 30.5072% | 28.0478% |
| IVF-PQ nprobe=4 | 37.3757% | 34.2945% |
| IVF-PQ nprobe=16 | 38.4535% | 35.7033% |
| IVF-PQ nprobe=64 | 38.5385% | 35.7970% |
| IVF-PQ nprobe=256 | 38.5369% | 35.7981% |

This is neighbor-set recall against fresh exact references, not geolocation
accuracy. IVF-PQ's small storage footprint comes with substantial recall loss
at these settings; increasing nprobe does not remove the observed compression
tradeoff. Raw YFCC depth-220 recall is reported separately from filtered top-20
recall. Low settings return some missing raw slots, counted as recall misses
and safely excluded from metadata lookup. The filtered top-20 candidates remain
complete, and no norm-incompatible signal path occurs in these results.

For HNSW efSearch=512, repeated-sample batch-64 search takes approximately
1.522/1.672 ms per query (Im2/YFCC), compared with exact search's
232.475/232.302 ms per query on the full 512-query timing samples. These are
phase amortizations, not serial latency or end-to-end speedups. At batch 1,
the same HNSW search takes approximately 6.093/6.532 ms per query. Batch/setting
effects are not necessarily monotone; retain all measured settings rather than
selecting a timing anomaly as an optimum.

| Storage / serving measurement | HNSW | IVF-PQ |
|---|---:|---:|
| Saved index bytes | 39,111,161,782 | 468,841,356 |
| Serving-process index load, seconds | 14.103 | 0.265 |
| RSS after index load, before query/metadata inputs, bytes | 39,178,944,512 | 537,014,272 |
| RSS after metadata/input preparation, bytes | 40,191,909,888 | 1,550,106,624 |
| Slurm batch MaxRSS, KiB | 41,409,380 | 2,874,788 |

IVF-PQ's serialized index is about 81 times smaller than the full exact source.
The table distinguishes the isolated index-loaded process from the later
metadata/input footprint and scheduler peak. RSS includes runtime/allocator
overhead; scheduler MaxRSS is not identical to Python's current/lifetime counters.
Build peaks, source loading and saved-index serialization are separate evidence.
The VLM sampled GPU maximum is 41,591 MiB (40.616 GiB); this does not measure
active GPU-seconds. Embedding Torch allocated/reserved memory has its own scope.

## Matched cost model and break-even coverage

The detailed model and reproducible tables are in
[the full-study output guide](../../results/task5/full-study/README.md).
Measured whole-job CPU-core seconds and GPU-seconds form an allocation ledger;
they are not added without an explicit rate conversion. No PACE billing rate,
cloud price, dollar saving or active GPU time is asserted.

The service model uses the **first 256 rows of the same seeded 512-query timing
sample**, matching the VLM baseline sample exactly. All batch sizes divide 256.
It compares measured baseline VLM work with the actually measured nested
escalated work. It does not assume equal VLM cost for all and escalated queries.
The measured sample retrieval fractions are 44/256 (17.1875%) for Im2 and
25/256 (9.765625%) for YFCC. Independent stage ordering/repetition and system
load variation remain limitations; this assembly is modeled, not an observed
end-to-end execution.

Let E be embedding wall seconds per original query, R be CPU retrieval/downstream
wall seconds per original query, Vb be baseline VLM group wall per original query,
and Vs be escalated VLM group wall per original query. Let rho be the price of
one CPU-core second divided by the price of one A40 GPU-second. In normalized
GPU-price units, the declared elastic service-slot model is:

```text
baseline = (1 + 8*rho) * Vb
GeoCache = (1 + 4*rho) * E + 16*rho * R + (1 + 8*rho) * Vs
```

The model charges each stage's GPU/CPU allocation only during its measured wall
time, with capacity released or reassigned between stages. Dedicated idle GPUs,
network costs, storage/RAM prices, model-switch overhead and simultaneous model
residency are not measured. Reported illustrative rho values are sensitivity
scenarios, not real fees. The whole-job allocation ledger separately retains
experimental overhead and idle allocation.

For projected coverage h, conditional VLM cost Ve is
(1 + 8*rho)*Vs/(1-h_observed), in the same normalized units. Retrieval cost is
C_R = (1 + 4*rho)*E + 16*rho*R. With incremental fixed startup/
build cost per request deltaF/N, the break-even threshold is:

```text
h* = 1 - (baseline - C_R - deltaF/N) / Ve
```

This projection holds conditional VLM cost fixed as coverage changes; it is not
an empirical guarantee about a different router/workload. Values above 1 mean
no coverage in [0,1] breaks even under that scenario. A negative threshold is
also a fixed-conditional-cost projection, not an empirical guarantee at zero
coverage or outside the measured workload. Known startup phases and
whole ANN build/reload allocations are amortized over declared session/rebuild
query counts. Training is already inside build allocation and is not added twice.
Shared VLM startup cancels the comparison when both alternatives start one equal
session, while remaining part of their absolute modeled totals. Known startup
phase sums omit uninstrumented gaps; they are not a complete production-startup
measurement.

For illustration, take **rho=0.01**: one CPU-core second has 1% of the chosen
GPU-second price. This is a declared sensitivity scenario, not a PACE tariff.
The steady-state exact-search model gives the following results before finite-
session startup amortization:

| Dataset | Embedding/search batch and VLM cap | Sample retrieval fraction | Modeled h* | Modeled saving vs baseline |
|---|---:|---:|---:|---:|
| Im2GPS3k | 1 | 17.1875% | 36.5520% | -19.3739% |
| Im2GPS3k | 64 | 17.1875% | 21.6739% | -4.4371% |
| YFCC | 1 | 9.7656% | 41.9450% | -31.3811% |
| YFCC | 64 | 9.7656% | 37.4283% | -27.2533% |

Negative saving means higher modeled cost. Even when CPU cost is assigned zero,
batch-64 Im2 saves only 8.5485% in this model and YFCC costs 2.0316% more; the
embedding overhead and measured conditional VLM work matter. Thus these data do
not justify a blanket claim that retrieval coverage translates into savings.
The report includes every batch/cap and the declared rate/session/rebuild
sensitivities, not only these examples. A prebuilt exact G3 index is an available
shared input; its original upstream construction is not charged as a newly
measured cost. ANN conversion/build allocation is charged in finite-rebuild models.

ANN cost rows explicitly hold exact-sample coverage and conditional VLM work
fixed as a counterfactual. No matched ANN-escalated VLM experiment was performed.
They show what faster search could change under those assumptions, not realized
ANN system savings. ANN calibration and accuracy evaluation are required before
changing the deployed retrieval/router configuration or making new accuracy claims.

## Frozen-results limitation and completion boundary

Fresh exact output differs from historical Im2 retrieval: one full-population
route changes from retrieval to VLM, and 26 retrieval coordinates change, including
five queries still accepted by retrieval. YFCC routes/coordinates remain unchanged.
The 512 timing samples and nested VLM256 samples retain routing membership, which
supports the matched sample cost assembly. It does not establish unchanged fresh
geolocation accuracy. The broader historical Im2 score drift has no established
cause. Frozen Tasks 2–4 splits, policies and results remain untouched.

This study supplies component/system measurements and an explicit cost model.
It does not require a positive savings result to be complete. Retrieval coverage
19.15%/8.62% from Task 4 is not a measured saving and is not substituted for the
matched sample fractions. Task 6 and final course deliverable assembly remain
separate work; this is not a claim that the entire project is complete.

Related evidence: [embedding audit](task5-full-embedding-audit-2026-11-18.md),
[exact audit](task5-full-exact-audit-2026-11-19.md),
[build audit](task5-full-ann-build-audit-2026-11-18.md),
[ANN scientific export](../../results/task5/ann-serve-7171465-7171481-audit.json),
[VLM scientific export](../../results/task5/vlm-full-7163423-audit.json).

## Reproduction and validation

The [ANN auditor](../../analysis/task5_audit_ann_serve.py) recomputes full and
sample recall from saved arrays and checks 540 conditions against their measured
batch records. Its 14 tests pass, including the actual private bundle and
deliberately corrupted numerical/provenance evidence. The
[VLM auditor](../../analysis/task5_audit_vlm_full.py) recomputes requests, groups,
conditions, pooled/paired timing and memory intervals. Its 14 tests pass,
including actual-bundle reproduction and corruption/privacy checks.
Neither auditor runs the archived source, loads an index or performs inference.

From the repository root, each auditor accepts a safely extracted private
bundle and a new output path. These commands document local evidence analysis;
the completed PACE measurements do not need to run again.

```bash
python -m analysis.task5_audit_ann_serve ANN_BUNDLE --exact-root EXACT_BUNDLE --output NEW_ANN_AUDIT.json
python -m analysis.task5_audit_vlm_full VLM_BUNDLE --output NEW_VLM_AUDIT.json
```

The [report generator](../../analysis/task5_full_report.py) combines the five
scientific audits with hash-checked timing/startup records, verifies matched
query identities internally, and exports only aggregates. Reproduction inputs,
cost equations, table definitions and the command are in the
[output guide](../../results/task5/full-study/README.md). Independent numerical
and privacy reviews checked the new exports and documentation. All 10 report
tests pass, including exact reproduction of every CSV/SVG artifact, matched
sample corruption checks, allocation accounting, conditional VLM costs and
startup/build amortization. In total, the three new modules have 38 passing
tests. All five figures were rendered and reviewed for units and legibility.
Private raw
evidence and previously published historical records are preserved.

## Figures

![Full-index neighbor recall and repeated search time](../../results/task5/full-study/ann-recall-tradeoff.svg)

![Exact-search modeled cost sensitivity](../../results/task5/full-study/exact-cost-sensitivity.svg)

Additional figures: [component performance](../../results/task5/full-study/component-performance.svg),
[VLM performance](../../results/task5/full-study/vlm-performance.svg), and
[conditional break-even coverage](../../results/task5/full-study/exact-break-even.svg).

AI-use continuation records: [interactions](../ai-log/task5-completion-2026-11-19/interactions.md),
[code contributions](../ai-log/task5-completion-2026-11-19/code-contributions.md), and
[revisions](../ai-log/task5-completion-2026-11-19/revisions.md). These redacted
records document this completion without copying older private account/system
details into the update. Historical cleanup remains separate.
