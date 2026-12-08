# Scientific results

The current evaluation is organized by task. The
[Tasks 4–6 overview](../docs/findings/tasks4-6-overview.md) maps requirements to
reports, code and evidence. New Task 4–6 outputs contain scientific aggregates;
raw archives, per-photo Task 4–6 records and operational logs remain private.
Inherited Task 2/3 artifacts remain the frozen dependencies of the current audits.

## Current task guides

| Task | Result guide | Evidence boundary |
|---|---|---|
| 2: Historical VLM baseline | [task2/README.md](task2/README.md) | Earlier paired predictions used by Task 3 |
| 3: Frozen calibration | [task3/README.md](task3/README.md) | Photographer split, agreement/top-1 comparison and frozen cutoffs |
| 4: Integrated evaluation | [task4/README.md](task4/README.md) | PACE saved-retrieval/live-VLM accuracy; four workload variants |
| 5: Systems and cost model | [task5/full-study/README.md](task5/full-study/README.md) | PACE component measurements plus explicit cost/startup/build assumptions |
| 5: GPU exact-search addendum | [task5/gpu-addendum/README.md](task5/gpu-addendum/README.md) | Full-index GPU exact/parallel embedding, numerical reconciliation, fixed-policy replay and matched modeled costs |
| 6: Evaluation and analysis | [task6/README.md](task6/README.md) | Local CPU reaggregation, synthetic mixtures, signal comparisons and diagnosis |
| 6: GPU follow-up | [task6/gpu-addendum/README.md](task6/gpu-addendum/README.md) | Fresh paired accuracy/oracle, CPU/GPU coverage versus h*, photographer resampling and modeled benchmark-window mixtures |
| End-to-end cascade (draft, exploratory) | [cascade/README.md](cascade/README.md) | Four staged one-A40 runs with the agreement ≥ 1 rule: measured accuracy and GPU time against always-VLM |
| Router and index-density analysis (exploratory) | [router-analysis/README.md](router-analysis/README.md) | Descriptive breakdowns of two Task 4 runs by route, agreement score, scene, photographer and index density; uses test labels |

For consolidated frozen Task 4 accuracy, use [Task 6 accuracy.csv](task6/accuracy.csv):
four methods × four workloads × seven distance thresholds. It preserves Task 4's
paired VLM baseline. Photographer-removed YFCC is the headline transfer test;
the other YFCC variants use the same photos and are diagnostic comparisons.

The separate [GPU addendum accuracy](task5/gpu-addendum/accuracy.csv) compares
fresh GPU/CPU retrieval with that frozen reference using saved VLM answers.
It does not replace Task 4/6 accuracy or their original CPU-cost conclusions.
The [Task 6 GPU follow-up](task6/gpu-addendum/README.md) extends that fresh replay
with the paired oracle, outcome contrasts and scoped workload analyses.

Task 5's matched256 cost coverage is 44/256 for Im2 and 25/256 for YFCC. It is
separate from Task 4's population coverage. Fresh exact-search changes are not
substituted into frozen accuracy; ANN recall is not geolocation accuracy.
Task 6's benchmark mixtures are explicitly synthetic and preserve photographer
dependence. The task guides give full assumptions and reproduction commands.

## Historical measurements

The files below are retained as earlier evidence, not current deployment results.
October 13 analyses used checksum-verified GeoRanker released predictions;
their VLM outcomes differ from the team's later Task 2 and Task 4 runs.
Subsequent November searches and validation files retain their original scope.

| File | Producing code | Historical purpose |
|---|---|---|
| [retrieval_vs_vlm.txt](retrieval_vs_vlm.txt) | `analysis/retrieval_vs_vlm.py` | Released-file accuracy, paired correctness categories, Im2 scene split and fixed-guess baseline |
| [index_test_overlap.txt](index_test_overlap.txt) | `analysis/index_test_overlap.py` | Direct YFCC self-retrieval overlap and own-image removal |
| [agreement_router.txt](agreement_router.txt) | `analysis/agreement_router.py` | Early geographic-agreement exploration; not the frozen Task 3 policy |
| [g3_row_alignment.txt](g3_row_alignment.txt) | `analysis/g3_row_alignment.py` | Alignment of released index rows and coordinates |
| [g3_sample_check.txt](g3_sample_check.txt) | `analysis/g3_sample_index.py` | Small real-index search check |
| [g3_search_im2gps3k.txt](g3_search_im2gps3k.txt) | `geocache/index/g3_search.py` | Earlier full-index Im2 search and released-result comparison |
| [g3_search_yfcc4k.txt](g3_search_yfcc4k.txt) | `geocache/index/g3_search.py` | Earlier deep YFCC search with three exclusion variants |
| [cutoff_fix_validation_2026-11-09.txt](cutoff_fix_validation_2026-11-09.txt) | `tests/test_agreement_router.py` | Cutoff-selection regression checks and historical replay |
| [framework_draft_validation_2026-11-11.txt](framework_draft_validation_2026-11-11.txt) | Framework tests | Synthetic draft validation before the PACE experiments |
| [task4_integration_validation_2026-11-17.txt](task4_integration_validation_2026-11-17.txt) | Task 4 pilot tests | Integration preparation checks |
| [task4_full_validation_2026-11-17.txt](task4_full_validation_2026-11-17.txt) | Task 4 full-run tests | Wrapper validation before the full evaluations |

The frozen split and its provenance are documented in the Task 3 guide. Earlier
same-sample cutoff explorations, zero-error retrieval ceilings and historical
VLM scores must not be presented as results of the frozen calibrated policy.
Current tests and scientific limits are recorded in the task-specific findings.

