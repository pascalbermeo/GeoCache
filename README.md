# GeoCache

Selective image geolocation through calibrated retrieval and VLM escalation.
CS 6220 Big Data Systems & Analytics, Group 11: Pascal Bermeo, Joseph Townsend
and Zixuan Weng.

GeoCache returns a retrieved location when its router trusts the match and
otherwise invokes a vision-language model. The project tests whether that
selective escalation can reduce cost while preserving geolocation accuracy.

## Current results

Tasks 4–6 have completed their supported measurements and analysis. Start with
the [Tasks 4–6 overview](docs/findings/tasks4-6-overview.md) for the requirement
coverage, evidence boundaries and reproduction paths.

| Task | Completed work | Read first |
|---|---|---|
| 4: Integrated evaluation | Four PACE runs with saved retrieval, frozen routing and live paired VLM predictions; 16,605 workload records | [Task 4 results](results/task4/README.md) |
| 5: Systems and costs | PACE embedding/search/VLM timing, full-index ANN construction/serving, memory and modeled break-even coverage; GPU exact-search addendum | [Original study](results/task5/full-study/README.md), [GPU addendum](results/task5/gpu-addendum/README.md) |
| 6: Evaluation and analysis | Local CPU verification, paired comparisons, photographer-aware synthetic mixtures, signal comparisons and failure diagnosis; fresh GPU follow-up | [Original analysis](results/task6/README.md), [GPU follow-up](results/task6/gpu-addendum/README.md) |

At 25 km, frozen GeoCache scores **32.30%** on Im2GPS3k and **15.17%** on
photographer-removed YFCC4k, versus paired always-VLM scores of **28.09%** and
**12.08%**. Always-retrieval is more accurate at this radius: 34.03% and 17.13%.
The original CPU exact-search model shows negative savings at every tested
positive CPU/GPU price ratio. CPU-free and hypothetical ANN scenarios do not establish deployed
savings. [Task 6 findings](docs/findings/task6-evaluation-2026-11-19.md) explain
where the hypothesis succeeds, fails and remains untested.

The [Task 5 GPU addendum](docs/findings/task5-gpu-addendum-2026-11-20.md) measures
38.3–80.7× faster exact retrieval on matched workloads. Its primary large-session
cost model gives positive Im2 savings across sizes 1–64 at illustrative ρ=.05;
photographer-removed YFCC is positive only at size 1. This does not establish
deployed savings. Fresh GPU/CPU final predictions agree, while frozen Task 4
remains a separate accuracy reference.

The [Task 6 GPU follow-up](docs/findings/task6-gpu-addendum-2026-11-20.md)
adds the fresh paired oracle at all seven radii, CPU/GPU break-even comparisons
and explicitly synthetic workload mixtures. It reuses saved evidence; no new
PACE run or router calibration was needed.

## Implemented system and fixed evaluation

- **Retrieval:** G3's MP16-Pro index contains 4,122,119 vectors of dimension
  2,304. Metadata lookup and exclusion precede routing. The headline YFCC
  transfer test excludes every indexed photo by the query photographer;
  unfiltered and own-image-removed variants remain diagnostics.
- **Routing:** the evaluated policy uses geographic agreement among the top
  ten retrieved locations. Im2GPS3k uses two frozen photographer folds with
  cutoffs 7/8; YFCC uses cutoff 7 calibrated on Im2. The target is at most 10%
  retrieval-only errors beyond 25 km. Observed rates are empirical results,
  not a formal 95% guarantee.
- **VLM:** the executed Task 4/5 profile uses Qwen3-VL-8B-Instruct with vLLM.
  Earlier proposal references to Qwen2.5-VL are historical. Each experiment
  retains its own paired predictions and server settings.
- **Evaluation:** accuracy is reported at 1, 25, 100, 200, 750, 1,500 and
  2,500 km for always-VLM, always-retrieval, GeoCache and a truth-dependent
  paired oracle. Task 4 invokes the VLM on every photo to obtain paired
  comparisons; route coverage is not measured savings from that run.

The original multi-encoder agent and tool-using escalation are deferred.
Learned fusion and GEV scoring have optional code but lack the independent
development evidence needed for a new evaluation. ANN neighbor recall and
hypothetical cost substitutions do not establish ANN geolocation accuracy.

## Repository map

| Path | Purpose |
|---|---|
| [geocache/](geocache/) | Retrieval, routing, VLM client, pipeline and telemetry |
| [analysis/](analysis/) | Calibration, audits and CPU report generation |
| [scripts/pace/](scripts/pace/) | Recorded measurement runners and environment guidance |
| [tests/](tests/) | Regression and evidence-validation tests |
| [results/](results/README.md) | Scientific result guides, aggregates and plots |
| [docs/findings/](docs/findings/tasks4-6-overview.md) | Findings, current overview and dated design records |
| [docs/proposal/](docs/proposal/) | Historical submitted proposal |
| [docs/ai-log/](docs/ai-log/README.md) | Separate interaction, contribution and revision records |
| [data/](data/README.md) | Input descriptions and data preparation guidance |

## Reproduce and check

Use the task-specific result guides above to analyze the saved evidence first.
Private archives, per-photo Task 4–6 records and operational logs are required
for complete audits; aggregate tables alone cannot recreate raw measurements.
The inherited Task 2/3 calibration artifacts remain dependencies of those
checks. Existing successful PACE runs do not need to be repeated to regenerate
the CPU analyses.

The [Task 6 guide](results/task6/README.md) records the validated CPU environment,
commands and optional private integration-test inputs. The Task 4 and Task 5
runner guides preserve the separate model/client/search environments. Do not
apply older generic setup instructions over those verified environments.

## Historical records and attribution

The [proposal](docs/proposal/group11_project_proposal.pdf),
[decision record](docs/findings/decision-record-2026-11-03.md) and
[original work plan](docs/findings/remaining-work-2026-11-13.md) explain the design
and scope changes. Dated preparation notes and early released-file measurements
remain historical evidence; their old pending statuses, models and baselines
must not replace the completed Task 4–6 findings.

This consolidation covers the imported Task 4–6 work and selected contributor
record redactions. It does not claim that all inherited files or prior history
are free of identifiers. It does not reassign team responsibilities or infer
individual contribution from commit volume. Each member's AI assistance remains
separately attributed in the [AI-use records](docs/ai-log/README.md). Final
course submission packaging is a separate deliverable.

