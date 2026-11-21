# Task 6 follow-up to the Task 5 GPU addendum

The GPU measurement changes the cost diagnosis: search overhead is substantially
lower, and some matched scenarios now save under positive CPU/GPU price ratios.
The result still depends on dataset, batch/concurrency setting and session size.
This local CPU follow-up combines the completed
[Task 5 GPU evidence](task5-gpu-addendum-2026-11-20.md) with saved paired outcomes;
it runs no new search, embedding, VLM inference or calibration.

The [original Task 6 findings](task6-evaluation-2026-11-19.md) retain their frozen
accuracy and original CPU-cost scope. The new
[result guide](../../results/task6/gpu-addendum/README.md) provides additive
tables, figures, validation and reproduction instructions. Earlier Task 4–6
artifacts and the prior cleanup record are preserved.

## Requirements covered

| Task 6 objective | Follow-up evidence |
|---|---|
| Seven-radius accuracy, four methods | Fresh GPU retrieval, the saved paired VLM, fixed-policy GeoCache and their paired oracle; 56 fractions over the two headline cohorts |
| Coverage versus break-even h* | 224 matched CPU/GPU scenario comparisons; the underlying 448 GPU cost rows, including the secondary embedding substitution, are checked |
| Workload mixes | Photographer-resampled full-population accuracy mixtures, plus separately labeled deterministic cost mixtures of measured benchmark windows |
| Individual signals | Existing Task 3/6 calibrated comparisons retained; fresh agreement risk–coverage is descriptive and does not select a new cutoff |
| Hypothesis and failure diagnosis | All five proposal causes revisited below using the new measurement and its limits |

## Fresh accuracy and the frozen reference

All per-photo joins use unique `(dataset, query_id)` keys. The analysis preserves
the Im2 photographer folds and cutoffs 7/8, YFCC cutoff 7 and Task 4's own paired
VLM answers. YFCC here means the photographer-removed transfer workload; the
other frozen YFCC variants remain diagnostics in the original Task 6 results.

| Fresh fixed-policy replay, within 25 km | Always-VLM | Always-retrieval | GeoCache | Paired oracle |
|---|---:|---:|---:|---:|
| Im2GPS3k, 2,997 photos | 842 (28.09%) | 1,022 (34.10%) | 967 (32.27%) | 1,276 (42.58%) |
| YFCC photographer removed, 4,536 photos | 548 (12.08%) | 777 (17.13%) | 688 (15.17%) | 1,007 (22.20%) |

[accuracy.csv](../../results/task6/gpu-addendum/accuracy.csv) contains every
fraction at 1, 25, 100, 200, 750, 1,500 and 2,500 km. The new paired oracle takes
the smaller fresh-retrieval/paired-VLM error for each photo, using ground truth;
it is a hindsight ceiling, not a deployable router. At 25 km GeoCache gains 125
Im2 and 140 YFCC correct answers over VLM, while losing 55 and 89 relative to
always-retrieval. Thus the accuracy benefit depends on the chosen baseline.

GPU and fresh CPU exact search produce identical final GeoCache predictions.
Their neighbor orders and some sets differ, and one GPU retrieval coordinate
differs on a VLM-routed Im2 photo. Relative to frozen Task 4, fresh GeoCache
changes six Im2 final coordinates and loses one correct answer at each of the
first five radii; the two largest-radius counts and YFCC counts are unchanged.
These fresh/frozen differences already exist in the CPU exact reference and
must not be attributed to the GPU kernel.

Fresh accepted coverage is 573/2,997 for Im2 and 391/4,536 for YFCC. The respective
accepted error rates beyond 25 km are 34/573 (5.93%) and 31/391 (7.93%). Both are
observed rates below the configured 10% target, without a new formal guarantee.
They are population quantities, separate from matched timing coverage.

The retained CPU-exact archive supplies original truth CSVs for both headline
cohorts. This follow-up rederives frozen retrieval, VLM, GeoCache and oracle
errors before replaying fresh predictions, strengthening the earlier Task 6
stored-error audit for these cohorts. It also cross-checks 42 overlapping fresh
accuracy fractions against the completed Task 5 numerical audit. It does not
retroactively change the original report's recorded validation scope.

## Matched costs and coverage

Primary costs retain exactly the validated matched256 identities: 44/256
retrieval answers for Im2 and 25/256 for YFCC. All measured sizes/repeats passed
the Task 5 membership gate, so the historical baseline and escalated VLM timing
groups remain applicable. Their different conditional costs are preserved.

The model charges one GPU plus four CPU cores during both embedding and complete
GPU retrieval, including host-side retrieval work, and one GPU plus eight cores
for VLM service. The four illustrative CPU-core/GPU-slot price ratios are
0, .01, .05 and .1; they are not PACE fees. h* holds conditional escalated VLM
cost fixed while projecting coverage; direct cost at observed coverage is primary.

Of the 168 primary GPU cells with positive price ratio, 77 have positive modeled
savings versus always-VLM, compared with zero in the original CPU grid. GPU
GeoCache costs less than CPU GeoCache in all 168 paired positive-price cells.
Across all four ratios and session horizons, 100/224 primary GPU cells save.
These are counts over the declared scenario grid, not probabilities or an optimum.

At rho=.05 in the large-session limit, Im2 savings range from 6.91% to 9.95%
across sizes 1–64. YFCC is positive only at size 1. At size 64, observed coverage
17.19% exceeds Im2 h*=9.24%, giving 7.86% modeled savings; YFCC coverage 9.77%
falls below h*=16.93%, giving −7.05%. The
[comparison table](../../results/task6/gpu-addendum/cost-comparison.csv) retains
all CPU/GPU costs, h* values and coverage gaps.

Finite sessions amortize the recorded 83.93-second incremental GPU startup once
per session. Shared VLM startup of 410.59 seconds is charged to both alternatives.
The large-session limit removes this session-startup term but retains measured
prefix readiness/fill and iterator launch; it is not a persistent-loader
measurement. Hashing warms storage before loading. Imports, other checks, warmups,
teardown and model switches remain outside the partial startup boundary. The
existing exact index is reused; its historical construction cost is unknown.

## Two distinct workload analyses

The accuracy analysis uses both complete benchmark populations. Five synthetic
Im2 photo shares—0%, 25%, 50%, 75% and 100%—are combined with photographer-removed
YFCC. For each of 1,000 draws, one Poisson(1) multiplier is shared across all
photos and paired methods belonging to a photographer, then benchmark totals
are normalized separately before mixing. The seed is 20261121. The descriptive
2.5th/97.5th percentile ranges condition on observed photographers and fixed
policies; they are not formal confidence or error-control guarantees.

The cost analysis is different: its 560 deterministic scenarios mix measured
**benchmark-homogeneous 256-image windows**, with the same five photo shares,
seven sizes, four prices and four session horizons. It weights embedding,
retrieval, baseline/escalated VLM work and coverage, then recomputes conditional
escalated cost as mixed VLM work divided by the mixed escalated fraction. It does
not average savings percentages or assume equal VLM costs. Shared session startup
is charged once.

At rho=.05, size 64 and the large-session limit, savings at increasing Im2 shares
are −7.05%, −1.22%, +2.77%, +5.66% and +7.86%. The 50:50 scenario becomes −0.74%
at 10,000 queries/session and −10.96% at 1,000. These scenarios show sensitivity
to composition and amortization; they do not measure interleaved mixed batches,
new throughput or a persistent pipeline.

Cost scenarios have no resampling intervals. Parallel loader timings depend on
pipeline fill and ordering, so this analysis does not reinterpret individual
prefetched batches as independent per-photo costs. First-batch-excluded timing
changes the sample and remains a diagnostic. The original Task 6 serial CPU-cost
resampling retains its own scope. Neither analysis identifies landmark-heavy or
street-level populations: verified scene labels remain unavailable.

## Routing signals and proposal diagnosis

Task 3 and the original Task 6 already compare frozen agreement, top-1 distance
and a separately calibrated exploratory distance margin. Agreement has nonzero
acceptance; top-1 and margin have no qualifying cutoff on their stated grids.
Those results remain tied to their original features and calibration. The fresh
agreement sweep here describes risk and coverage only; held-out labels do not
retune the policy. GEV values remain null and independent development evidence
for learned fusion is unavailable. No new signal or ANN policy is claimed.

The [proposal](../proposal/group11_project_proposal.pdf), section 5, p.4 lists five
failure causes. The updated diagnosis is:

| Proposed cause | Evidence after the GPU addendum | Remaining boundary |
|---|---|---|
| Retrieval coverage below h* | The original CPU model fails every positive-price cell; GPU moves some cells above break-even, with YFCC often still below it | Matched identities, explicit prices and session horizons only; h* is a conditional-cost projection |
| Escalation overhead | Faster retrieval removes much of the CPU bottleneck, but embedding/readiness and measured escalated VLM work can still exceed avoided VLM cost | The proposed tool-using agent remains deferred; agentic overhead and deployed model switching are unmeasured |
| Router too conservative | Fresh coverage is 19.12%/8.62%, below the hindsight empirical-risk≤10% ceilings of 37.87%/19.03% | The paired accuracy oracle is a different ceiling; neither oracle justifies relaxing cutoffs or guarantees attainable coverage |
| Router too permissive | Fresh accepted errors are 5.93%/7.93%, below alpha=.10 on the observed cohorts | Photographer dependence, transfer and fixed fitted policies prevent a new formal guarantee |
| Index/ANN misses | Exhaustive GPU search is reconciled against exact CPU output; original HNSW/IVF-PQ recall evidence remains available | Floating-point/tie differences are retained; no new ANN routing calibration or geolocation accuracy follows |

For the risk-constrained ceiling, accept all c retrieval-correct photos and at
most floor(c/9) wrong ones, capped at the population size. Fresh c is 1,022 for
Im2 and 777 for YFCC, giving 1,135/2,997 and 863/4,536. These use test labels and
are not comparable directly to h* from the separate matched timing sample.

The proposal's numerical accuracy margin remains unspecified. Observed fresh
GeoCache accuracy improves over paired VLM while some cost scenarios save, but
these are separate population replays and matched stage-cost models. They do
not establish a formal noninferiority result or a deployment jointly achieving
both numbers. CPU placement/allocation also changed, so timing contrasts compare
observed configurations, not an isolated causal GPU or loader effect.

## Reproduction and limits

The [result guide](../../results/task6/gpu-addendum/README.md) lists the analysis
inputs, commands and checks actually recorded in
[validation.json](../../results/task6/gpu-addendum/validation.json). The
[separate review receipt](../../results/task6/gpu-addendum/review-validation.json)
records 390 passing tests, four existing FAISS-dependent module skips, exact
reproduction of ten Task 5 artifacts and all fifteen generated Task 6 files,
and visual review of the three new figures. All 23 new Task 6 tests ran.
The
[GPU source guide](../../scripts/pace/task5/GPU_ADDENDUM_REPRODUCTION.md)
distinguishes the preserved private executed program from its public source
representation. Reproducing this follow-up uses saved evidence on CPU; no new
Task 4 evaluation or PACE allocation is needed.

Keep large-payload and timing boundaries from Task 5: newly timed embedding
arrays were not archived, so their consistency relies on executed checks and
receipts; index/model/image payloads were not independently rehashed locally.
Search, embedding and VLM were measured separately. Simultaneous residency,
persistent idle capacity, RAM/storage prices and end-to-end service savings
remain unmeasured or unpriced. Allocated resource time is not active GPU time.

Only aggregates, relevant code/tests, minimal settings and redacted records are
published. Private evidence and query identities stay private. This follow-up
does not alter the earlier cleanup scope, assign teammate responsibilities or
prepare Task 7 submission deliverables.
