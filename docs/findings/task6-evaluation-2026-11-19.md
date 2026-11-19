# Task 6 evaluation and analysis

The supported Task 6 analysis is complete using saved evidence only. Frozen
GeoCache improves observed accuracy over its paired always-VLM baseline, but
the exact-search cost model does **not** save at any tested positive CPU/GPU
price ratio. Positive savings occur under selected CPU-free assumptions; faster
ANN substitutions remain hypothetical. These results do not establish the full
proposal hypothesis for a deployed system, and a negative cost result is a valid
evaluation outcome.

Source baseline: `c885d2f5647b89606b2b7878a0412462e742680d`; Task 5 scientific
publication: `63cb58c63efdc0fa8a569d2aeadd55813fc69999`. The refreshed working
branch, main, available systems/calibration branch trees and relevant team
records contained no newer Task 6 analysis. Unpublished work is unknown and
historical team responsibilities are unchanged. No contact, PACE job, model
inference, embedding, search or index build was performed in this session.

## What was reused and added

| Requirement | Existing evidence reused | Task 6 contribution |
|---|---|---|
| Seven-radius accuracy, four methods | Task 4's 16,605 records and 112 fractions | Independently verified all fractions, paired gains/losses, and photographer sensitivity |
| Coverage versus break-even h* | Task 5 matched256 cost/startup/build grids | Recomputed 224 exact and 2,240 hypothetical ANN cells; explicit coverage gaps |
| Workload mixes | Saved paired outcomes and serial per-photo stage timings | Five synthetic benchmark proportions with 1,000 photographer-block resamples |
| Routing signals | Task 3 agreement/top-1 comparisons and Task 4 saved features | Reproduced historical diagnostics; new separately calibrated margin comparator |
| Hypothesis/failure diagnosis | Proposal p.4 and Tasks 3–5 | Five-cause diagnosis below, preserving unevaluated original scope |

The [output guide](../../results/task6/README.md) links all 12 aggregate tables,
five figures, provenance and reproduction commands. The original Task 2–5
records and policies remain unchanged. Task 7 submissions and historical
privacy cleanup are outside this work.

## Frozen accuracy

All joins use `(dataset, query_id)` with unique keys and explicit cohort checks.
Task 4's stored geographical errors reproduce all published correct counts.
The original truth CSVs are absent, so this is an independent reaggregation,
not a fresh derivation of distances from ground truth. Task 3 retrieval errors,
scores and routes agree by identity; Task 4's paired VLM predictions remain
separate from the earlier Task 2/3 baseline.

| Headline workload, within 25 km | Always-VLM | Always-retrieval | GeoCache | Paired oracle |
|---|---:|---:|---:|---:|
| Im2GPS3k, 2,997 photos | 28.09% | 34.03% | 32.30% | 42.54% |
| YFCC photographer removed, 4,536 photos | 12.08% | 17.13% | 15.17% | 22.20% |

GeoCache gains 126 correct Im2 answers (+4.20 percentage points) and 140 YFCC
answers (+3.09 points) relative to its paired VLM at 25 km. Relative to always-
retrieval, its nets are −52 and −89 answers. The accuracy component is therefore
favorable against VLM but does not establish dominance over retrieval. GeoCache
has positive observed differences versus VLM at all seven radii in all four
workloads. The paired oracle selects the smaller retrieval/VLM error with ground
truth and is not deployable.

Im2 retains the frozen photographer split and cutoff 7/8 assignment; all YFCC
variants retain cutoff 7. Retrieval coverage is 574/2,997 (19.15%) and 391/4,536
(8.62%) on the headline workloads. Accepted retrieval errors at 25 km are 34/574
(5.92%) and 31/391 (7.93%). These are empirical rates below the 10% target,
not a formal 95% guarantee. In particular, the YFCC accepted-risk resampling
range is 5.41–10.53%, illustrating observed-cluster sensitivity around that target.

![Frozen accuracy](../../results/task6/accuracy.svg)

All seven radii—1, 25, 100, 200, 750, 1,500 and 2,500 km—are in
[accuracy.csv](../../results/task6/accuracy.csv). Unfiltered and own-image-removed
YFCC remain diagnostic variants of the same photos, not independent additional
test sets. Their shared VLM predictions were verified identical by identity.

## Resampling and synthetic workloads

Each of 1,000 seeded draws assigns one Poisson(1) multiplicity per photographer,
shared by all that photographer's photos and paired outcomes. Identities are
shared across datasets/variants where present; there are actually no shared
photographers between the two headline datasets. Im2 has 198 groups and YFCC
3,481. Draws are normalized within benchmark before applying fixed Im2 photo
shares 0%, 25%, 50%, 75% and 100%, with the remainder photographer-removed YFCC.
This preserves the specified photo mixture despite unequal cluster sizes.

The ranges are descriptive 2.5th/97.5th percentiles conditional on the observed
clusters, fixed fitted policies and measured timings. Cutoffs are not refitted
within draws; repeated timings are not independent new photos; run-to-run or
out-of-distribution uncertainty is not estimated. The seed is 20261119.

Accuracy mixtures use the full frozen Task 4 populations. Cost mixtures use only
the separate Task 5 matched256 timing samples, containing 98 Im2 and 251 YFCC
photographer groups. Three embedding/search repeats and four VLM repeats are
averaged within photo before resampling. Baseline and escalated VLM work retain
their separately measured timings. Only batch/concurrency 1 is additive at this
granularity; concurrent group-wall timings are not reassigned to individual photos.

At a synthetic 50:50 mix, serial steady-state modeled saving is **−24.97%** at
rho=.01, with a descriptive range of −28.48% to −21.14%. With rho=0 it is
**+12.23%**. Conditional VLM time per escalated photo changes from 0.975 s at
the YFCC endpoint to 1.145 s at the Im2 endpoint; it is recomputed for each mix
and draw rather than assumed constant. Full-population accuracy and sampled
cost mixtures are separate evidence, not a single measured deployment result.

![Synthetic workload analysis](../../results/task6/workload-mixes.svg)

These are benchmark mixtures. Saved scene labels do not identify landmark-heavy
versus street-level workloads; no such interpretation or OSV-5M result is claimed.

## Matched cost and coverage

Task 5's model prices a CPU-core-second at rho times an A40 GPU-second; rho is
0, .01, .05 or .1, not an actual PACE fee. E is embedding wall/query, R is complete
retrieval-stage wall/query, and Vb/Vs are measured baseline/escalated VLM group
wall per original query. The steady-state elastic stage-slot model is below;
finite-horizon additions are described immediately afterward:

```text
baseline = (1 + 8*rho) * Vb
GeoCache = (1 + 4*rho) * E + 16*rho * R + (1 + 8*rho) * Vs
Ve = (1 + 8*rho) * Vs / (1 - observed_sample_coverage)
h* = 1 - ((1 + 8*rho)*Vb - incremental_retrieval_cost) / Ve
```

Incremental retrieval cost includes the measured embedding/search startup phases
amortized per session and, for hypothetical ANN substitution, full build/reload
CPU allocation amortized per rebuild. Training is already inside construction.
Shared VLM startup remains in both absolute totals and cancels their difference.
The grid retains steady state and 1,000/10,000/1,000,000 requests per session and
rebuild; the prior cost function also permits different session/rebuild horizons.
The original supplied exact-index construction is unmeasured and treated as sunk.

| Exact matched256 scenario, rho=.01 | Sample h | h* | Modeled saving |
|---|---:|---:|---:|
| Im2, serial, steady state | 17.19% | 36.55% | −19.37% |
| YFCC, serial, steady state | 9.77% | 41.94% | −31.38% |
| Im2, batch/cap 64, steady state | 17.19% | 21.67% | −4.44% |
| YFCC, batch/cap 64, steady state | 9.77% | 37.43% | −27.25% |
| Im2, batch/cap 64, 10,000/session | 17.19% | 28.21% | −9.40% |
| YFCC, batch/cap 64, 10,000/session | 9.77% | 50.09% | −30.40% |

Coverage is exactly 44/256 and 25/256 here. The historical 19.15%/8.62% population
figures are not substituted. All 168 exact grid rows with a positive tested rho
have negative modeled savings. At rho=0, 31 of 56 grid scenarios save; for example,
batch/cap 64 steady state saves 8.55% for Im2 but costs 2.03% more for YFCC.
Those counts describe this grid, not probabilities or an optimum.

h* holds conditional VLM cost fixed as coverage changes; it is not a calibrated
accuracy-cost frontier. Values outside [0,1] are retained. The direct cost at
observed matched coverage is primary. Stage-slot cost assumes unused capacity
can be released/reassigned. Dedicated idle resources, model switching,
co-residency, RAM/storage prices and unrecorded startup are excluded. Serial
latency, concurrent throughput, amortized stage wall and whole-job allocation
retain their distinct boundaries. Allocated GPU time is not active GPU time.

At rho=.01 and cap 64, hypothetical HNSW efSearch=512 substitution changes Im2
steady-state saving to +8.80%, but to −5.54% with a 10,000-request session/rebuild.
YFCC remains negative in both examples. These reuse exact routing membership and
VLM work while changing retrieval time; no ANN routing calibration or new accuracy
is established. The full 2,240-cell original ANN grid was checked, with a compact
128-row diagnostic subset exported. Both startup and build amortization remain.

## Signal comparison

Task 3 already supplied agreement/top-1 AUROC, risk–coverage, calibrated acceptance
and paired oracle comparisons. Task 6 reproduces those retrieval diagnostics
before adding margin. The saved margin is 1 minus the nearest/second-nearest
distance ratio, not a raw similarity ratio. Its 0,.01,...,1 grid was fixed for this
exploratory comparison; calibration uses the opposite frozen Im2 photographer
fold and then all Im2 for unchanged transfer to YFCC. No held-out labels select
cutoffs. The exact-binomial/Bonferroni numerical rule is reused, without asserting
IID validity or a joint guarantee across these signal experiments.

| Signal | Im2 AUROC | YFCC removed AUROC | Accepted fraction under its policy |
|---|---:|---:|---|
| Frozen agreement | .9327 | .8957 | 19.15% / 8.62% |
| Historical top-1 distance | .7092 | .6168 | 0% / 0% |
| New distance margin | .6027 | .6012 | 0% / 0% |

Neither top-1 nor margin has a feasible cutoff on its specified grid under this
rule; both therefore use VLM for every query. This is not proof that no possible
margin policy could work. All seven-radius policy comparisons use Task 4's paired
VLM. GEV values are null in every saved record; independent development inputs
for GEV/learned fusion are unavailable and those components remain unevaluated.
The learned router and embedding/tool-using agents were deferred in the current
work plan; this session does not silently restore the older multi-encoder design.

## Proposal failure diagnosis

This maps every row of the proposal's section 5 table (p.4) to current evidence.

| Proposed cause | Current diagnosis | Limit |
|---|---|---|
| Retrieval coverage below h* | Confirmed for every tested positive-rho exact cost cell; h<h* agrees with direct negative saving | Matched samples and declared rates only; benchmark mixtures are not landmark shares |
| Escalation overhead | Embedding/search overhead and measured conditional VLM work can exceed avoided VLM work | The proposed tool-using escalation agent is deferred; its extra agentic overhead is unmeasured |
| Router too conservative | Frozen coverage is below a hindsight empirical-risk<=10% ceiling: 19.15% vs 37.80% Im2; 8.62% vs 19.03% YFCC | Uses test labels; not deployable, not achievable coverage guaranteed by available signals, and not comparable directly to sampled-cost h* |
| Router too permissive | Observed accepted errors 5.92% and 7.93% are below alpha=10% | Photographer dependence and transfer prevent a new formal guarantee; resampling YFCC risk extends above 10% |
| Index/ANN misses | Task 5 HNSW ef512 filtered recall@20 is 99.76%/99.00%; IVF-PQ nprobe256 is 38.54%/35.80% | Neighbor recall is not geolocation accuracy; no new ANN-based routing result |

The risk-constrained coverage ceiling accepts all c retrieval-correct photos plus
at most floor(c/9) wrong ones, capped at the dataset size. It is distinct from the
paired accuracy oracle, which selects the smaller retrieval/VLM error per photo.
The gap indicates potential headroom, not evidence that simply relaxing the
agreement cutoff preserves risk or reduces deployment cost.

## Interpretation, validation and remaining limits

The original hypothesis asks for lower cost at a stated accuracy margin, but the
proposal never specifies a numerical margin. Observed paired accuracy improves;
no formal noninferiority test or new 95% calibration guarantee is claimed. Costs
are conditional models assembled from separate measurements. Task 5 fresh exact
Im2 retrieval changes one route and 26 coordinates, including five still-accepted
photos. Matched timing membership is unchanged but does not establish unchanged
fresh accuracy. Task 4 and Task 5 also use different server-cache settings. Thus
the frozen accuracy and fresh sampled costs do not prove one deployment jointly
achieves both numbers.

All five available Task 5 archive sidecars and their 621 payload hashes passed
verification. Task 4's archive hash matches its published audit; its eight
record/summary hashes and 16,605 outcomes passed revalidation. All 36 new Task 6
tests pass, including actual-evidence corruption checks, identity/order checks,
calibration separation, paired calculations, conditional cost, startup/build
accounting, whole-output identity exclusion, Python 3.9 grammar, overwrite
protection and byte-identical regeneration of the 12 CSVs, five SVGs and JSON
report. All five new figures were rendered and reviewed. These checks are local
CPU evidence analysis, not additional PACE measurements.

Actual landmark/street evaluation needs verified scene labels; GEV/learned fusion
needs independent development data; new ANN accuracy needs a separately calibrated
experiment. Original truth CSVs would permit a stronger distance audit. None is
required to fabricate a result or repeat completed expensive jobs; each remains
an explicit limitation of the supported Task 6 conclusion. Final course packaging
is a separate task. The final-report requirement of at least four measurements
(course instructions p.1) is supported by these analysis assets and Tasks 4–5,
without claiming that the final submission has been prepared.

Sources: [Task 4 findings](task4-full-evaluation-2026-11-18.md),
[Task 5 findings](task5-full-study-2026-11-19.md),
[Task 5 exact audit](task5-full-exact-audit-2026-11-19.md),
[Task 3 evidence](../../results/task3/README.md),
[current work plan](remaining-work-2026-11-13.md), and the
[proposal](../proposal/group11_project_proposal.pdf), pp.1–4.
AI-use continuation: [interactions](../ai-log/task6-evaluation-2026-11-19/interactions.md),
[code contributions](../ai-log/task6-evaluation-2026-11-19/code-contributions.md),
[revisions](../ai-log/task6-evaluation-2026-11-19/revisions.md).
