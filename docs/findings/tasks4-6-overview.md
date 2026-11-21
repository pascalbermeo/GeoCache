# Tasks 4–6: completed work and evidence guide

GeoCache's supported Task 4–6 study is complete. The measurements show higher
frozen-policy accuracy than the paired VLM baseline, but the original CPU
exact-search model has no saving at the tested positive CPU/GPU price ratios.
The [GPU addendum](task5-gpu-addendum-2026-11-20.md) reports faster retrieval
and dataset-dependent modeled savings. This is a measured diagnosis of
the hypothesis, not a claim that a deployed cascade jointly achieved the
reported accuracy and costs.

This overview consolidates navigation and scope. It does not replace the dated
reports, alter the measurements, reassign team responsibilities or assemble
the final course submission.

## Read and reproduce by task

| Task | Where it ran | Findings | Results and reproduction |
|---|---|---|---|
| 4: Integrated evaluation | PACE; four saved-retrieval/live-VLM runs | [Task 4 findings](task4-full-evaluation-2026-11-18.md) | [Task 4 guide](../../results/task4/README.md) |
| 5: Systems and costs | PACE measurements; local evidence audits/report generation | [Original findings](task5-full-study-2026-11-19.md), [GPU addendum](task5-gpu-addendum-2026-11-20.md) | [Full-study guide](../../results/task5/full-study/README.md), [GPU guide](../../results/task5/gpu-addendum/README.md) |
| 6: Evaluation and analysis | Local CPU analysis of saved Task 2–5 evidence | [Task 6 findings](task6-evaluation-2026-11-19.md) | [Task 6 guide](../../results/task6/README.md) |
| 6: GPU follow-up | Local CPU analysis of saved GPU retrieval and paired Task 4/5 evidence | [GPU follow-up findings](task6-gpu-addendum-2026-11-20.md) | [GPU follow-up guide](../../results/task6/gpu-addendum/README.md) |

The original [Task 4–6 definitions](remaining-work-2026-11-13.md) and
[proposal, section 5](../proposal/group11_project_proposal.pdf) establish the
questions. Old status/effort estimates are historical. Current execution
evidence governs what has actually been measured.

## Requirement coverage

| Task / objective | Completed evidence or analysis | Boundary or remaining limit |
|---|---|---|
| 4: Connect retrieval, routing, VLM and outcome recording | Full runner, frozen-policy checks and 16,605 valid workload records over 7,533 distinct dataset/query pairs; no failures/retries | Retrieval is saved; VLM is invoked on every photo for the paired baseline. This is not a fresh-search deployment timing test |
| 4: Four methods and four workloads | Always-VLM, always-retrieval, GeoCache and paired oracle on Im2 plus three YFCC filters; all 112 accuracy fractions | Photographer-removed YFCC is the headline transfer test; variants are not independent datasets |
| 4: Preserve calibration and comparability | Im2 photographer split/cutoffs 7/8 and YFCC cutoff 7; recorded request profile and experiment-specific paired VLM | Stored errors are reaggregated; original-truth distances and a formal 95% guarantee are not independently established |
| 5: Time each component at sizes 1–64 | Embedding, exact/ANN search, exclusion, metadata, signals, scoring/routing and matched VLM measurements at seven sizes | Client concurrency, batch size, serial latency, throughput and amortized stage wall have different meanings |
| 5: Full-index ANN systems comparison | HNSW and IVF-PQ construction, training where applicable, saved-index reuse, memory/storage and recall/time sweeps over 4,122,119 vectors | Neighbor recall measures agreement with exact search; it does not establish ANN geolocation accuracy |
| 5: Costs and break-even h* | Matched256 baseline/escalated VLM cost; explicit CPU/GPU rates, component startup and ANN-build amortization | An elastic stage-slot model, not PACE billing or observed deployment savings; allocated GPU time is not active GPU time |
| 6: Consolidate accuracy | Verified all 112 fractions at 1, 25, 100, 200, 750, 1,500 and 2,500 km; paired gains/losses and photographer sensitivity | Task 4's paired predictions remain separate from earlier Task 2/3 predictions and fresh Task 5 retrieval |
| 6: Compare coverage with h* | Recomputed all 224 exact and 2,240 hypothetical ANN cost cells; exported explicit coverage gaps | Matched h is 44/256 and 25/256; full-population 19.15%/8.62% is not substituted |
| 6: Vary workload mixes | Five synthetic benchmark photo shares; 1,000 seeded photographer-block resamples of outcomes and serial timing evidence | Fixed fitted policies; no new landmark/street labels or concurrent per-photo cost assignment |
| 6: Compare routing signals | Reproduced Task 3 agreement/top-1 diagnostics; separately calibrated exploratory distance-margin comparator | Top-1 and margin have no qualifying cutoff on their stated grids; GEV/learned fusion lack independent development evidence |
| 6: Diagnose the hypothesis | All five proposal failure-table causes mapped to observations, modeled costs and limits | Hindsight coverage ceilings and paired accuracy oracle are distinct; neither is deployable |

## Headline results and interpretation

| Frozen accuracy within 25 km | Always-VLM | Always-retrieval | GeoCache | Paired oracle |
|---|---:|---:|---:|---:|
| Im2GPS3k, 2,997 photos | 28.09% | 34.03% | 32.30% | 42.54% |
| Photographer-removed YFCC, 4,536 photos | 12.08% | 17.13% | 15.17% | 22.20% |

Among retrieval-accepted photos, the frozen error rates beyond 25 km are 5.92%
and 7.93%, below the configured 10% target in these observed subsets. They do
not establish formal error control. In the original CPU study, at rho=.01,
exact matched256 serial
steady-state savings are
−19.37% and −31.38%; all 168 exact grid cells with positive tested rho have
negative modeled savings. The CPU-free and ANN alternatives are qualified
scenarios, not a demonstrated deployment improvement.

The GPU follow-up measures 38.3–80.7× faster exact retrieval on matched samples.
At illustrative rho=.05 its primary large-session model gives 6.91–9.95%
savings on Im2, while headline YFCC has positive savings only at size 1.
It retains prefix worker readiness/launch and separate-stage cost boundaries.
Fresh GPU and CPU final GeoCache predictions agree; their Im2 replay has
967/2,997 correct at 25 km versus frozen Task 4's 968/2,997. The frozen table
above and Task 6's original CPU-cost analyses retain their historical scope.

The [Task 6 GPU follow-up](task6-gpu-addendum-2026-11-20.md) completes the fresh
four-method comparison at all seven radii, compares CPU/GPU costs and coverage
against h*, and updates synthetic mixtures and the proposal's failure diagnosis.
Its truth-CSV audit independently rederives the two headline cohorts' paired
distances, extending the evidence available to the original report; it does not
change the frozen results or establish a formal guarantee. Accuracy resampling
uses full photographer groups, while cost mixtures use measured benchmark windows
and are explicitly modeled rather than newly timed mixed workloads.

The [Task 6 tables and figures](../../results/task6/README.md) contain the
remaining radii, diagnostic YFCC variants, risk/coverage, signal comparisons
and synthetic mixtures. The [Task 5 tables and figures](../../results/task5/full-study/README.md)
retain all measured settings, resource boundaries and price sensitivities.

## Scientific settings that must remain linked

- **Index and workload:** MP16-Pro/G3, 4,122,119 vectors × 2,304 dimensions;
  2,997 Im2 and 4,536 YFCC photos. The same YFCC photos appear in three
  exclusion variants. The adopted index replaces the proposal's GLDv2 plan.
- **Frozen router:** agreement among the top ten locations, error distance
  25 km, alpha=.10, photographer-separated Im2 calibration/evaluation and
  unchanged transfer cutoff. No test-label retuning is performed.
- **Model pairing:** the executed VLM is Qwen3-VL-8B-Instruct. Task 4's
  predictions differ slightly from Tasks 2/3. Task 5 disables prefix/multimodal
  processor caches and keeps max-num-seqs=12; Task 4 used different cache
  settings. Keep each experiment's baseline and timing context.
- **Fresh versus frozen retrieval:** Task 5 changes one Im2 route and 26
  retrieval coordinates relative to frozen results. Unchanged membership
  inside the timing samples does not establish unchanged fresh accuracy.
  The GPU addendum records its additional numerical differences and explicitly
  replays the fixed policy with saved VLM answers; it does not recalibrate.
- **Cost scope:** Task 5 uses nested matched256 samples from the 512-photo
  timing samples. CPU/GPU rates and session/rebuild horizons are explicit.
  Task 6 recomputes conditional escalated VLM cost when resampling serial
  workloads; cost evidence remains separate from full-population accuracy.

## Reproduction and provenance

Use the task guides to regenerate aggregates from existing private evidence.
Task 4 has a saved-evidence verifier; Task 5 supplies stage audit/report modules;
Task 6 supplies one CPU report runner and tests. Input hashes, frozen artifacts
and measured settings bind the results to their experiments. Sanitized source
organization does not mean the cleaned checkout was executed on PACE.

The [Task 5 source-preservation note](../../scripts/pace/task5/SOURCE_REPRODUCTION.md)
explains the checked fallback for historical wrappers after old-branch deletion.
It preserves the original source bytes without requiring the original Git history.

Retain the separate verified client, model-server and G3/search environments.
No new GPU inference, embedding, search or construction is needed for the
supported CPU reanalysis. Task 4–6 raw archives, logs and per-photo identities
remain private. Inherited Task 2/3 public calibration artifacts are retained
as required dependencies; this consolidation does not certify all inherited
content or historical commits as identifier-free.

The [clean snapshot record](tasks4-6-clean-snapshot-2026-11-19.md) describes the
consolidation scope and its recorded checks. The
[preservation manifest](../../results/tasks4-6-preservation.json) records the
file comparisons used to verify what the snapshot retains. Read those records
for the final validation and publication status.

The [AI-use records](../ai-log/README.md) remain separate from findings and
record the assistance, code changes, checks and publication status. Course
requirements for final architecture attribution, at least four measurements,
examples and submission packaging belong to the final deliverable stage;
this snapshot supplies the scientific results rather than claiming that
submission is assembled.

