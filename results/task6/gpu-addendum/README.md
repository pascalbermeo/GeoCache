# Task 6 GPU follow-up — 2026-11-20

This additive CPU analysis replays fresh GPU retrieval with the unchanged
Task 4 cutoffs and the same paired VLM answers. The original
[Task 6 tables](../README.md), [Task 4 results](../../task4/README.md) and
[Task 5 CPU study](../../task5/full-study/README.md) remain separate.

Read the [GPU evaluation findings](../../../docs/findings/task6-gpu-addendum-2026-11-20.md)
for hypothesis diagnosis and remaining limits.

| Accuracy within 25 km | Paired VLM | Fresh retrieval | Fresh GeoCache | Paired oracle |
|---|---:|---:|---:|---:|
| Im2GPS3k | 842/2997 (28.0948%) | 1022/2997 (34.1008%) | 967/2997 (32.2656%) | 1276/2997 (42.5759%) |
| YFCC · photographer removed | 548/4536 (12.0811%) | 777/4536 (17.1296%) | 688/4536 (15.1675%) | 1007/4536 (22.2002%) |

The fresh oracle chooses the better candidate using truth; it is not deployable.
Frozen photographer folds and cutoffs 7/8 (Im2) and 7 (YFCC) are preserved.
The truth CSVs are hash-bound inputs from the original CPU exact archive.
All 42 overlapping fresh accuracy fractions match the completed
[Task 5 numerical audit](../../task5/gpu-addendum/numerical-audit.json).

The primary GPU cost model has positive savings in 77/168
positive-price scenarios; the original CPU model has
0/168. These are declared scenario counts, not probabilities.
All 448 published GPU cells are verified; 224 primary cells are compared with
the original CPU grid. The other 224 use historical sequential embedding.

## Artifacts and evidence boundaries

- `accuracy.csv`, `paired-differences.csv`, `routing.csv`: all seven radii, paired
  gains/losses, full-cohort route coverage and accepted errors beyond 25 km.
- `gpu-vs-frozen.csv`, `fresh-reconciliation.csv`: additive fresh/frozen differences.
- `agreement-risk-coverage.csv`: descriptive sweep only; no cutoff selection.
- `accuracy-workload-mixes.csv`: synthetic full-cohort photo shares, normalized
  within benchmark; 1,000 global photographer Poisson(1) resamples, seed 20261121.
  Percentiles describe sensitivity to observed photographer groups, not formal guarantees.
- `cost-comparison.csv`: all 224 primary matched256 CPU/GPU comparisons, prices,
  session horizons, startup amortization and coverage minus projected h*.
- `synthetic-workload-mixes.csv`: 560 deterministic mixtures of homogeneous
  matched256 benchmark windows. Conditional escalated VLM cost is recomputed.
  These are not per-photo timing resamples or measurements of mixed-batch throughput.
- `accuracy.svg`, `cost-coverage.svg`, `workload-mixes.svg`: selected views.
- `settings.json`, `validation.json`: method/source receipts, completed checks
  and deterministic output hashes. No raw query identities or operational paths.

The primary embedding prefix includes readiness/fill and iterator launch.
Partial incremental startup is charged once per shared session; the existing
exact corpus is a shared sunk input whose historical build cost is unknown.
The large-session limit removes one-time startup amortization; it is not a
measurement of a persistent loader. CPU and GPU seconds use explicit capacity
price ratios, never an invented PACE fee. Allocation is not active GPU time.
h* holds conditional VLM cost fixed only for its coverage projection.

Full-population accuracy and matched256 costs describe different populations.
Synthetic benchmark shares are not scene labels. Simultaneous residency,
model switching, dedicated idle capacity, RAM/storage prices and integrated
service savings remain unmeasured. Existing signal comparisons remain tied
to their original evidence; there is no new calibration, ANN accuracy claim
or formal confidence guarantee. See the [GPU systems addendum](../../task5/gpu-addendum/README.md).

## Reproduction

From the repository root, use the saved evidence and a new output directory:

```bash
python -m analysis.task6_gpu_report \
  --gpu-evidence PRIVATE_GPU_COLLECTION_ROOT \
  --exact-archive PRIVATE_CPU_EXACT_ARCHIVE.tar.gz \
  --out-dir NEW_OUTPUT_DIRECTORY \
  --replicates 1000 --seed 20261121
python -m unittest discover -s tests -p 'test_task6_gpu*.py'
```

The GPU input may also be the original collected archive. The loader checks
its manifest fingerprint and every consumed payload, the original CPU archive
hash, the published Task 4 record hashes and the frozen split checksum.
The default numerical audit and CPU/GPU cost inputs are the published Task 5
files in this repository. No model environment, GPU, search job or new inference
is required. NumPy and Matplotlib are the analysis dependencies.

Private integration tests use `GEO_TASK6_GPU_BUNDLE` and
`GEO_TASK6_GPU_EXACT_ARCHIVE` when set; otherwise they are skipped.
