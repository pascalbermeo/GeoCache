# Task 6 reproducible evaluation

Start with the [findings](../../docs/findings/task6-evaluation-2026-11-19.md).
These files consolidate frozen Task 4 accuracy and separately modeled Task 5
sample costs. They are scientific aggregates; per-photo identities, private
logs and archives are not exported. No new model execution or PACE job is needed.

## Reproduce locally

Use an existing CPU Python 3.9+ environment with NumPy, SciPy and Matplotlib.
The validated environment used Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0 and
Matplotlib 3.10.8; source grammar also passes Python 3.9 parsing. This analysis does not modify the
separate PACE runtime environments. Safely extract the existing private Task 4,
embedding, exact and VLM evidence archives outside the repository. Verify their
available SHA256 sidecars; Task 4's expected hash is in its published audit.
Each argument below is the archive's extraction root, including the original
relative member directories. The output must not already exist.

```bash
OPENBLAS_NUM_THREADS=1 python -m analysis.task6_report \
  --task4-root TASK4_BUNDLE \
  --embedding-root EMBEDDING_BUNDLE \
  --exact-root EXACT_BUNDLE \
  --vlm-root VLM_BUNDLE \
  --out-dir NEW_OUTPUT_DIRECTORY \
  --replicates 1000 --seed 20261119
```

The repository must retain the committed Task 3 per-query `.jsonl.gz` files,
split, SHA256SUMS and summary; Task 4's published audit; and Task 5's full-study
tables/report. The new code reuses `analysis/task5_full_report.py`'s cost equation
and hash-checked bundle reader. It rechecks every existing cost cell and uses
the actual serial per-photo timings for resampling. No ANN archive/index payload
is needed to reproduce Task 6: ANN diagnostics reuse the validated Task 5 tables.
The original five Task 5 archive manifests were checked in this session.

```bash
OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests -p 'test_task6_*.py' -v
```

Portable tests always run. Private integration tests use optional environment
variables documented in their modules: `GEO_TASK6_EVIDENCE_ROOT` is a directory
containing the named extracted archive folders for the report tests;
the evidence test also recognizes the sibling `private_extracted` directory. If private inputs
are absent, those tests are explicitly skipped, not claimed passed. No private
input should be committed to satisfy a test. Byte-identical reproduction was
verified in the current environment; Matplotlib/version differences can change
SVG bytes without changing the scientific tables.

## Files and boundaries

| File | Content |
|---|---|
| [accuracy.csv](accuracy.csv) | All 112 fractions: 4 workloads × 4 methods × 7 radii; descriptive photographer ranges |
| [paired-differences.csv](paired-differences.csv) | GeoCache gains/losses versus paired VLM and retrieval at each radius |
| [routing.csv](routing.csv) | Frozen coverage, accepted errors/risk, photographer counts and resampling ranges |
| [agreement-risk-coverage.csv](agreement-risk-coverage.csv) | Descriptive agreement sweep; never used for test-label cutoff tuning |
| [accuracy-workload-mixes.csv](accuracy-workload-mixes.csv) | Five synthetic benchmark shares using frozen full-population outcomes |
| [signal-summary.csv](signal-summary.csv) | AUROC, calibrated acceptance/risk and distinct hindsight coverage ceilings |
| [signal-accuracy.csv](signal-accuracy.csv) | Three signal policies at seven radii, using Task 4's paired VLM |
| [signal-calibration.csv](signal-calibration.csv) | Aggregate fixed-grid calibration rows and selected/null thresholds |
| [signal-inventory.csv](signal-inventory.csv) | Existing, new, unavailable and deferred signal components |
| [cost-coverage.csv](cost-coverage.csv) | All 224 exact matched256 cost/coverage/h* cells |
| [ann-cost-diagnostic.csv](ann-cost-diagnostic.csv) | 128 hypothetical ANN cells at largest tested search settings (ef512/nprobe256); 2,240 original cells verified |
| [synthetic-serial-cost-mixtures.csv](synthetic-serial-cost-mixtures.csv) | 80 matched-sample serial mixture/rate/session scenarios with conditional VLM recomputation |
| [report.json](report.json) | Input/source/output hashes, aggregate evidence checks, assumptions and table counts |

Figures: [accuracy](accuracy.svg), [risk–coverage](risk-coverage.svg),
[matched cost](cost-coverage.svg), [routing signals](signals.svg),
[synthetic workloads](workload-mixes.svg).

Mixtures combine fixed **photo shares** of Im2GPS3k and photographer-removed YFCC.
They are not labeled landmark/street populations. One Poisson(1) multiplier per
photographer per draw applies to every associated photo and paired method;
benchmark totals are normalized separately. Percentile ranges are descriptive
sensitivity of fixed fitted policies to observed clusters, not formal confidence
or error-control guarantees. YFCC variants are diagnostics on the same photos.

Costs use Task 5's matched fractions 44/256 and 25/256, never full-population
coverage. rho prices CPU-core seconds relative to A40 GPU seconds, not actual
PACE fees. h* fixes conditional VLM cost only for its projection; serial mixture
analysis recomputes that cost from the resampled escalated photos. Blank horizons
mean steady state. Finite horizons charge known startup and ANN construction,
including training once; shared VLM startup appears in both alternatives.
Allocated slots, active GPU time, latency and amortized throughput are distinct.

No new ANN geolocation accuracy, GEV/learned fusion result, original-truth distance
audit, formal 95% guarantee or fresh end-to-end deployment measurement is claimed.
Fresh Task 5 exact results are not substituted into frozen Task 4 accuracy.

AI-use records: [interactions](../../docs/ai-log/task6-evaluation-2026-11-19/interactions.md),
[code contributions](../../docs/ai-log/task6-evaluation-2026-11-19/code-contributions.md),
[revisions](../../docs/ai-log/task6-evaluation-2026-11-19/revisions.md).
