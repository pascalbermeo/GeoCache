# Task 5 GPU exact-search and embedding addendum — 2026-11-20

The full GPU measurement and scoped evidence audits passed. GPU exact retrieval
was **38.3–80.7× faster per query** than the earlier CPU configuration on the
matched timing workloads. The resulting cost model is dataset-dependent: at
illustrative CPU/GPU price ratio ρ=.05, Im2 has 6.91–9.95% modeled savings across
sizes 1–64 in the large-session limit; photographer-removed YFCC has positive
savings only at size 1. These combine separately measured stages, not a timed
deployment of the complete cascade.

This extends the [original Task 5 study](task5-full-study-2026-11-19.md), whose
exact-search cost results used sixteen CPU cores. It preserves the original
ANN study and frozen Task 4/6 evidence. No additional hardware run is indicated
for this addendum. The [result guide](../../results/task5/gpu-addendum/README.md)
contains the public aggregates, code and private-evidence reproduction commands.

## Scope and completed checks

| Item | Audited result |
|---|---|
| Corpus and full queries | All 4,122,119 G3/MP16-Pro vectors, dimension 2,304; existing aligned embeddings for 2,997 Im2 and 4,536 YFCC images |
| Allocation | One A40, four CPU cores, 64 GiB host memory; successful 1,761-second allocation |
| Exact retrieval | FP32 blocked matrix multiplication and top-k, actual metadata/routing, and depth-220 YFCC own-image/photographer exclusions |
| Embedding | Three image-preparation workers; two fixed 512-image timing samples, compared with saved embedding references |
| Sweep | Sizes 1, 2, 4, 8, 16, 32, 64; respectively 3, 3, 3, 3, 3, 4, 8 repeats; each phase has 54 conditions and 6,208 measured batches |
| Correctness checks | 18 synthetic CUDA cases passed against the independent oracle; the separate real-query sanity check agreed on 64/64 top-1 IDs |
| Collection integrity | Archive checksum and all 209 payload hashes/sizes passed; 210 regular archive members |
| Provenance | Executed program, submitted wrapper, original delivered package and preserved historical exact helper reconciled |
| Matched VLM reuse | All 14 dataset/size cells passed independent identity, image-hash and routing checks, covering 13,824 repeated per-photo comparisons |
| Memory evidence | 1,541 successful periodic samples, zero failures; allocator peaks and scheduler accounting retained separately |

The executed environment was Python 3.9.23, NumPy 1.26.4, FAISS CPU 1.13.0,
Torch 2.1.1+cu121, Transformers 4.42.0, pandas 2.3.3 and Pillow 11.3.0.
Matrix-multiplication TF32 was disabled; cuDNN TF32 remained enabled. Main-process
Torch threading was one. CPU placement and allocation differ from the earlier
CPU run; the comparison describes these configurations, not an isolated causal
effect of the GPU kernel or parallel loader.

## Numerical and fixed-policy accuracy reconciliation

GPU and fresh CPU exact search have identical routing and final GeoCache
predictions for all 7,533 queries. Retrieval itself is not bitwise identical:
Im2 has 19 changed top-20 orders and three changed sets; YFCC has 23 and one,
respectively. Maximum full-depth score differences are 8.35×10⁻⁶ and 9.30×10⁻⁶.
One Im2 retrieval coordinate differs, but that image is VLM-routed. These
differences are retained explicitly rather than discarded as approximate ties.

The actual YFCC filtering path was exercised: 2,075 queries encountered
photographer exclusions, and every final top-20 list was complete. The audit
reconciles saved variants and executed exclusion semantics; excluded large
metadata bytes were not independently reloaded locally.

Frozen Task 4 is a separate reference. Applying its unchanged cutoffs to fresh
retrieval and the saved paired VLM answers changes six Im2 final predictions
relative to the frozen run, with one fewer correct prediction at 25 km. Those
final changes are already present in the fresh CPU exact reference. YFCC final
predictions remain unchanged.

| GeoCache accuracy within 25 km | Frozen Task 4 | Fresh CPU replay | GPU replay |
|---|---:|---:|---:|
| Im2GPS3k | 968/2,997 (32.2990%) | 967/2,997 (32.2656%) | 967/2,997 (32.2656%) |
| Photographer-removed YFCC | 688/4,536 (15.1675%) | 688/4,536 (15.1675%) | 688/4,536 (15.1675%) |

[accuracy.csv](../../results/task5/gpu-addendum/accuracy.csv) covers all seven
radii and separates frozen GeoCache, fresh CPU/GPU GeoCache, GPU retrieval and
paired VLM. This is a descriptive fixed-policy replay using existing VLM
answers, not new VLM inference, calibration, test-label tuning or a formal
accuracy guarantee. No Task 4 inference rerun was needed.

Newly timed embeddings passed the executed FP32/finite/shape and allclose checks
(atol=5×10⁻⁵, rtol=10⁻⁴); the maximum recorded absolute difference was
1.893×10⁻⁶. Their output arrays were not archived. The local audit verifies
comparison receipts and the exact executed predicate, not an independent replay
of those absent arrays. Full search used the previously saved query embeddings.

## Timing, memory and allocation

The matched cost sample contains exactly the same first 256 images per dataset
as the earlier baseline/escalated VLM study. Its retrieval coverage is 44/256
(17.1875%) for Im2 and 25/256 (9.765625%) for YFCC, not the full-population
coverage. Search/embedding repeats and VLM's four repeats are pooled using their
own denominators. Batch completion latency, client request latency, group
throughput and amortized stage wall remain different quantities.

Parallel embedding is not uniformly faster than the earlier configuration.
Each pass starts fresh workers: the primary matched prefix includes remaining
worker readiness and pipeline fill, with iterator launch explicitly added.
Removing the first batch changes the image sample and is only a diagnostic.
Between-batch bookkeeping and worker shutdown lie outside batch timers; their
512-pass residual is reported separately, not assigned to the 256-image prefix.

| Memory scope | Search | Embedding |
|---|---:|---:|
| Sampled device maximum | 37.12 GiB | 3.62 GiB |
| Torch peak allocated | 36.52 GiB | 2.72 GiB |
| Sampled parent-process RSS maximum | 3.10 GiB | 4.43 GiB |

Periodic sampled maxima are lower bounds, and sampling began after initial
self-tests. Parent RSS excludes image-worker RSS. Scheduler MaxRSS has a
different scope. Search, embedding and the historical VLM were measured
separately; their simultaneous residency is unmeasured. The whole allocation
corresponds to 0.4892 GPU-hours and 1.9567 CPU-core-hours, including startup,
checks and writes. Allocated GPU time is not active GPU computation time, and
component times must not be added to that allocation ledger.

## Conditional costs and break-even coverage

The model prices GPU and CPU capacity explicitly. With ρ equal to CPU-core-
second price divided by A40-GPU-second price, E and G are matched embedding and
complete GPU-retrieval wall per original query. Vb and Vs are baseline and
escalated VLM group wall divided by that same original query count:

```text
baseline = (1 + 8ρ) Vb
GeoCache = (1 + 4ρ) (E + G) + (1 + 8ρ) Vs
Ve = (1 + 8ρ) Vs / (1 - observed_coverage)
h* = 1 - ((1 + 8ρ) Vb - retrieval_cost_with_incremental_startup) / Ve
```

The GPU remains charged during host-side retrieval work. Conditional escalated
VLM cost is measured; equal baseline/escalated per-request costs are not assumed.
The h* projection holds conditional Ve fixed as coverage varies; values above
100% are unattainable under that model, and nonpositive values are formal
projections. It is not an accuracy/coverage frontier.

The [cost table](../../results/task5/gpu-addendum/cost-sensitivity.csv) contains
448 scenarios: four illustrative ratios (0, .01, .05, .1), four session horizons
(large-session limit, 1,000, 10,000, 1,000,000 queries), seven sizes, two datasets
and two embedding choices. The secondary choice substitutes the earlier measured
sequential embedding stage; it is not another execution. The blank horizon
removes one-time session startup amortization but retains measured prefix
readiness/fill and worker launch. It is not persistent-loader steady state.

Measured incremental startup for the primary model is 83.93 seconds of
index/metadata hashing/loading plus cache/model initialization. Shared measured
VLM startup of 410.59 seconds is charged equally to both scenarios. Hash scans
warm storage before load. Imports, other checks, warmups, teardown and model
switching are outside this partial startup boundary. The existing exact corpus
is reused as a shared sunk input; its historical construction cost is unknown.

At ρ=.05, size 64 gives 7.856% modeled savings and h*=9.244% for Im2; YFCC gives
−7.054% and h*=16.925%. Positive margins can disappear at finite session horizons.
RAM/storage and persistent idle capacity are unpriced; the model assumes stage
capacity can be released or reassigned. It is neither PACE billing nor a measured
integrated-service saving. VLM concurrency caps are not GPU batch sizes;
max-num-seqs remained 12 and the historical timing caches were disabled.

## Artifacts, validation and remaining boundaries

The [GPU result guide](../../results/task5/gpu-addendum/README.md) links integrity,
runtime and numerical receipts, accuracy/timing/cost CSVs and two SVG figures.
The four generic audit/report scripts read retained private evidence without
executing archived benchmark code. Hashes bind the numerical eligibility gate
to the same GPU manifest and three historical archives used by cost analysis.
Raw-batch/group recomputation and all 448 cost identities passed; the independent
arithmetic check differed by at most 4.44×10⁻¹⁶. Published validation also records
the completed reproduction and source checks.

Large images, models, index payloads, per-photo identities, submitted operational
wrappers and raw logs remain outside these public aggregates. Their retained
receipts permit scoped provenance checks; absent large payloads were not locally
rehash-verified. This addendum does not establish ANN geolocation accuracy,
simultaneous model residency, a calibrated new policy or deployed savings. The
original Task 4/6 reports remain historical findings for their own inputs.
