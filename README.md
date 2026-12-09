# GeoCache

Selective image geolocation through calibrated retrieval and VLM escalation.
CS 6220 Big Data Systems & Analytics, Group 11: Pascal Bermeo, Joseph Townsend
and Zixuan Weng.

GeoCache guesses where a photo was taken. It first searches a **retrieval index**:
4,122,119 geotagged Flickr photos (G3's MP16-Pro index), compared by G3's image
encoder. A **router** then decides whether to trust the location of the closest
index photo. If it does, that location is the answer. If not, the photo goes to a
**vision-language model (VLM)**, Qwen3-VL-8B-Instruct, which guesses coordinates
from the image alone. The project tests whether skipping the VLM for trusted
photos lowers cost while keeping accuracy comparable to calling the VLM on every
photo.

## Results at a glance

| Correct within 25 km | Always-VLM | Always-retrieval | GeoCache (frozen router) | Paired oracle |
|---|---:|---:|---:|---:|
| Im2GPS3k, 2,997 photos | 28.09% | 34.03% | **32.30%** | 42.54% |
| YFCC4k, photographer removed, 4,536 photos | 12.08% | 17.13% | **15.17%** | 22.20% |

- **Accuracy:** GeoCache beats always-VLM but not always-retrieval at 25 km. Among
  the photos it answered from the index, 5.92% (Im2GPS3k) and 7.93% (YFCC4k) were
  more than 25 km off, under the 10% target. These are observed rates, not a formal
  95% guarantee. The paired oracle uses the true location to pick the better answer,
  so it is a ceiling, not a method.
- **Cost:** with exact search on CPU, the cost model shows negative savings at every
  tested positive CPU/GPU price ratio. Exact search on the GPU is 38.3–80.7× faster,
  and the model then gives positive savings on Im2GPS3k; photographer-removed YFCC4k
  is positive only at batch size 1. These are modeled from separately measured stages.
- **Measured end to end:** an exploratory cascade rule (agreement ≥ 1, no error
  bound) got 1,141 of 2,997 Im2GPS3k photos right (38.1%), more than either baseline,
  with 36.7–40.6% less GPU time than always-VLM. On YFCC4k it saved 11.3–24.4%, but
  one throughput-mode session took 2.7% longer than always-VLM. See
  [After Task 6](#after-task-6-the-measured-cascade-and-the-router-analysis).

## The work, task by task

On Nov 13, 2026 the team split the project into numbered tasks
([work plan](docs/findings/remaining-work-2026-11-13.md)). Each task uses what the
earlier ones produced: the decisions fix the test, the VLM baseline and the router
are built separately, Task 4 joins them on real data, Task 5 prices each stage, and
Task 6 judges the hypothesis.

| Task | Question it answers | Outcome | Start here |
|---|---|---|---|
| 1. Decisions and setup | What exactly is tested, and with what error target? | Error target, confidence level, test split and cutoff rules fixed before any real run | [Decision record, Task 1](docs/findings/decision-record-2026-11-03.md#task-1-decisions-nov-13) |
| 2. Always-VLM baseline | How accurate is the VLM on every photo, and how long does it take? | All 7,533 test photos answered; 27.83% and 11.88% within 25 km | [Task 2 results](results/task2/README.md) |
| 3. Router calibration | Can cheap retrieval signals tell right index answers from wrong ones? | The agreement score (AUROC 0.93 and 0.90); cutoffs 7/8 and 7 | [Task 3 results](results/task3/README.md) |
| 4. End-to-end evaluation | Does the whole pipeline beat always-VLM on the same photos? | 32.30% vs 28.09% (Im2GPS3k), 15.17% vs 12.08% (YFCC4k) | [Task 4 results](results/task4/README.md) |
| 5. Systems and cost | Does skipping the VLM save compute once retrieval is paid for? | Not with CPU exact search; GPU exact search makes Im2GPS3k savings positive in the model | [Task 5 study](results/task5/full-study/README.md), [GPU addendum](results/task5/gpu-addendum/README.md) |
| 6. Evaluation and analysis | Where does the hypothesis hold, fail or remain untested? | Every radius, workload mixes, routing signals compared, failure diagnosis | [Task 6 findings](docs/findings/task6-evaluation-2026-11-19.md) |

### Task 1: Decisions and setup

Fixes the test plan before any real measurement, so that no setting is tuned on the
results.

- **Before Task 1**, the [decision record](docs/findings/decision-record-2026-11-03.md)
  (rows 1–18) had settled the design: MP16-Pro as the index in place of Google
  Landmarks v2, G3's ready-built index and encoder as the only search model,
  Im2GPS3k as the main test, and YFCC4k as a transfer test with each photo's own
  copy, and then every photo by the same photographer, removed from the index results.
- **Task 1 (Nov 13)** fixed the remaining settings:
  - the error target α = 0.10: at most 10% of index answers may be more than 25 km
    off, at 95% confidence (δ = 0.05);
  - one cutoff tuned on all of Im2GPS3k, reused unchanged on YFCC4k;
  - Im2GPS3k split by photographer into two halves (1,499 and 1,498 photos, 99
    photographers each, none in both), fixed with a seed before any run;
  - the VLM served with vLLM on PACE ICE. Task 1 named Qwen2.5-VL-7B; Task 2 ran
    Qwen3-VL-8B-Instruct, and every later run uses it.
- **Records:** the decision record's section
  [Task 1 decisions, Nov 13](docs/findings/decision-record-2026-11-03.md#task-1-decisions-nov-13),
  and the split in
  [results/im2gps3k_photographer_split_2026-11-13.json](results/im2gps3k_photographer_split_2026-11-13.json),
  written by `analysis/im2gps3k_split.py`.

### Task 2: Always-VLM baseline

Measures the method GeoCache has to beat: the VLM on every photo.

- **What ran:** Qwen3-VL-8B-Instruct (revision `0c351dd`) served by vLLM 0.11.2 on
  one NVIDIA A40 on PACE (Nov 15), asked for coordinates for all 7,533
  test photos (2,997 Im2GPS3k and 4,536 YFCC4k). Every answer parsed into valid
  coordinates.
- **Result:** 27.83% of Im2GPS3k and 11.88% of YFCC4k within 25 km. At 12 concurrent
  requests it answered 5.69 photos per second: 0.25 and 0.13 allocated GPU seconds
  per photo.
- **Code and results:** [scripts/pace/task2/](scripts/pace/task2/README.md) (staging,
  `benchmark.py`, `run.sbatch`), the prompt and JSON schema in
  `geocache/vlm/client.py`, and [results/task2/](results/task2/README.md).

### Task 3: Router calibration

Builds the router's trust signal and sets its cutoff on real search results.

- **The signal:** the **agreement score** counts how many of neighbors 2–10 lie within
  25 km of neighbor 1. The router keeps the index answer when the score reaches the
  cutoff.
- **The cutoff:** chosen with the binomial bound of Geifman and El-Yaniv (2017) so that,
  at 95% confidence, at most 10% of index answers are more than 25 km off. Each
  Im2GPS3k photographer half is calibrated on the other half; YFCC4k uses one cutoff
  from all of Im2GPS3k.
- **Result:** cutoffs 7 and 8 on the two Im2GPS3k halves, 7 on YFCC4k. The index
  answers 19.15% of Im2GPS3k and 8.62% of YFCC4k, and 5.92% and 7.93% of those
  answers are wrong. Agreement ranks index answers far better than the top-1 distance
  (AUROC 0.933 vs 0.709, and 0.896 vs 0.617). The top-1 distance had no cutoff that met
  the target.
- **Scope:** a replay of saved search results and Task 2's VLM answers. It does not
  measure cost.
- **Code and results:** `geocache/router/` (`signals.py`, `calibration.py`),
  `analysis/task3_calibration.py` and `analysis/task3_plot_risk.py`, and
  [results/task3/](results/task3/README.md).

### Task 4: End-to-end evaluation

Runs the whole pipeline on PACE and scores four methods on the same photos.

- **What ran:** saved search results, then the router with the frozen cutoffs, then
  the VLM (`geocache/pipeline.py`). To compare methods on identical photos, the VLM was
  called on every photo, so this run measures accuracy, not savings.
- **Methods:** always-VLM, always-retrieval, GeoCache, and the paired oracle.
- **Workloads:** Im2GPS3k, and YFCC4k three ways: as released, own photo removed, and
  every photo by the same photographer removed (the headline). 16,605 records over
  7,533 photos, with no VLM failures or retries.
- **Result at 25 km:** GeoCache 32.30% against 28.09% for always-VLM and 34.03% for
  always-retrieval on Im2GPS3k; 15.17% against 12.08% and 17.13% on YFCC4k.
- **Code and results:** [scripts/pace/task4/](scripts/pace/task4/README.md)
  (`full.py`, `full.sbatch`), `geocache/pipeline.py` and `geocache/telemetry/`, the
  [Task 4 findings](docs/findings/task4-full-evaluation-2026-11-18.md) and
  [results/task4/](results/task4/README.md).

### Task 5: Systems and cost

Times every stage and asks whether skipping the VLM saves anything once retrieval
is paid for.

- **What ran:** seven PACE jobs timed embedding, exact and approximate search, the
  photographer filter, metadata lookup, routing and the VLM at batch sizes 1 to 64.
  HNSW and IVF-PQ indexes were built over all 4,122,119 vectors and measured for build
  time, memory, and recall against search time. The cost model computes the
  break-even hit rate h\*: the share of photos that must skip the VLM for GeoCache to
  cost less than always-VLM.
- **Result:** with exact search on CPU, the cost model shows negative savings at every
  tested positive CPU/GPU price ratio. The GPU addendum moved exact search to the A40:
  38.3–80.7× faster, and its large-session model gives 6.91–9.95% savings on Im2GPS3k
  at an illustrative price ratio ρ = 0.05. Photographer-removed YFCC4k is positive only at batch size 1.
  Approximate-search recall measures agreement with exact search, not geolocation
  accuracy.
- **Code and results:** [scripts/pace/task5/](scripts/pace/task5/README.md),
  `analysis/task5_*.py`, `geocache/index/` (`g3_search.py`, `ann.py`), the
  [original findings](docs/findings/task5-full-study-2026-11-19.md) and
  [GPU addendum findings](docs/findings/task5-gpu-addendum-2026-11-20.md), and
  [results/task5/full-study/](results/task5/full-study/README.md) and
  [results/task5/gpu-addendum/](results/task5/gpu-addendum/README.md).

### Task 6: Evaluation and analysis

Judges the hypothesis from the saved Task 2–5 evidence, on a CPU, with no new PACE
run.

- **What it covers:** all 112 accuracy fractions (4 methods × 4 workloads × 7 radii:
  1, 25, 100, 200, 750, 1,500 and 2,500 km), the share of photos the index answers
  against h\*, synthetic workload mixes from 1,000 photographer-block resamples, a
  comparison of routing signals, and the proposal's five failure causes matched to the
  evidence.
- **Result:** GeoCache is more accurate than always-VLM; with CPU exact search it saves
  nothing; with GPU exact search the modeled savings depend on the dataset. The
  [GPU follow-up](docs/findings/task6-gpu-addendum-2026-11-20.md) adds a fresh paired
  oracle at every radius and CPU/GPU break-even comparisons.
- **Code and results:** `analysis/task6_*.py`, the
  [Task 6 findings](docs/findings/task6-evaluation-2026-11-19.md) and
  [results/task6/](results/task6/README.md), with the
  [GPU follow-up results](results/task6/gpu-addendum/README.md).

The [Tasks 4–6 overview](docs/findings/tasks4-6-overview.md) maps each task's
requirements to its evidence and states the limits of each result.

## After Task 6: the measured cascade and the router analysis

Two follow-ups for the final report, Nov 29 – Dec 8. Both are exploratory.

- **End-to-end cascade** ([scripts/pace/cascade/](scripts/pace/cascade/README.md),
  [results/cascade/](results/cascade/README.md)): four PACE jobs, a serial and a
  throughput run for each dataset, each embed every photo live, search the full index
  on the GPU, route, and call the VLM only for escalated photos, against an always-VLM
  baseline in the same job. Its rule, agreement
  ≥ 1, was chosen after seeing the Task 4 results and has no error bound. It does not
  replace the frozen router. Im2GPS3k: 1,141 right (38.1%) against 1,022 for
  always-retrieval and 842 for always-VLM.
- **Router breakdown and index density** (`analysis/router_breakdown.py`,
  `analysis/index_density.py`, [results/router-analysis/](results/router-analysis/README.md)):
  why always-retrieval beats the frozen router at 25 km, and where the VLM wins
  instead. Every table uses the test labels.

## How the system works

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
| [geocache/](geocache/) | The system: `index/` (search and photographer filter), `router/` (signals, calibration, scoring), `vlm/` (client), `pipeline.py`, `telemetry/` |
| [analysis/](analysis/) | Calibration (Task 3), audits and report generation (Tasks 5–6), router breakdown and index density |
| [scripts/pace/](scripts/pace/README.md) | PACE ICE runners: `task2/`, `task4/`, `task5/`, `cascade/`, plus setup and download jobs |
| [tests/](tests/) | Regression and evidence-validation tests |
| [results/](results/README.md) | Result guides, aggregates and plots: `task2/` to `task6/`, `cascade/`, `router-analysis/` |
| [docs/findings/](docs/findings/tasks4-6-overview.md) | Findings, the Tasks 4–6 overview, and dated design records |
| [docs/proposal/](docs/proposal/) | Historical submitted proposal |
| [docs/ai-log/](docs/ai-log/README.md) | Separate interaction, contribution and revision records |
| [data/](data/README.md) | Input descriptions and data preparation guidance |

## Getting started

- **Inputs:** [data/README.md](data/README.md) lists every input, its size and hash,
  and where it is kept. Nothing large is in git; the index and photos live on PACE
  scratch storage.
- **Running on PACE:** [scripts/pace/README.md](scripts/pace/README.md), then the
  runner guide for the task you need. Each task keeps its own verified environment;
  do not install one task's requirements into another's.
- **Tests:** from the repository root, with Python 3.9 or later, NumPy and SciPy:

  ```bash
  OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests
  ```

  Some Task 5 runner tests read Linux-only paths such as `/proc` and fail on macOS.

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
