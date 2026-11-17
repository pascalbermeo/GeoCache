# Task 3: Router calibration on real retrieval results

PACE ICE job `7116423` evaluated the rerun Im2GPS3k G3/FAISS arrays (job `7092748`),
Jay's November 10 full YFCC4k arrays, and the Task 2 Qwen3-VL-8B-Instruct predictions
(job `7061871`). All 7,533 VLM predictions were joined by dataset and query ID.

| Workload | Agreement cutoff | Direct retrieval coverage | Accepted retrieval error (>25 km) | AUROC: agreement / top-1 distance |
| --- | ---: | ---: | ---: | ---: |
| Im2GPS3k, two held-out folds | 7 / 8 | 574 / 2,997 (19.15%) | 34 / 574 (5.92%) | 0.933 / 0.709 |
| YFCC4k, same photographer excluded | 7 | 391 / 4,536 (8.62%) | 31 / 391 (7.93%) | 0.896 / 0.617 |

| Within 25 km | Always-VLM | Always-retrieval | Agreement routing | Paired oracle |
| --- | ---: | ---: | ---: | ---: |
| Im2GPS3k | 27.83% | 34.03% | 32.23% | 42.54% |
| YFCC4k, same photographer excluded | 11.88% | 17.13% | 15.01% | 22.02% |

The paired oracle uses ground truth to select the lower-error answer. The plain top-1
distance policy had no qualifying threshold and routed every query to the VLM.
The agreement score counts how many of neighbors 2–10 fall within 25 km of neighbor 1.
Tune the cutoff on the opposite Im2GPS3k photographer fold, and use a single cutoff
from all Im2GPS3k data for transfer to all three YFCC4k variants.

The code uses the one-sided exact binomial bound from [Geifman and El-Yaniv (2017),
Lemma 3.1](https://arxiv.org/abs/1705.08500), with a Bonferroni correction over the fixed
threshold grid and, for crossfit, the two folds. The run cross-checked 747 computed
bounds with independent beta quantiles. Repeated photographers can violate the IID
premise, and the YFCC4k result is empirical transfer performance. This is a replay of
saved retrieval and VLM predictions; it does not measure end-to-end cost.

- [Summary](task3-summary.json) covers all three YFCC4k variants.
- [Calibration grid and selected cutoffs](task3-calibration.json.gz)
- [Risk–coverage data](task3-risk-coverage.csv.gz) and [figure](task3-risk-coverage.png)
- The per-query files are `per-query-*.jsonl.gz`, one per workload.

## Reproduce

Use Python 3.11 with NumPy and SciPy in this branch's checkout. Stage these inputs
according to [the data guide](../../data/README.md):

1. Im2GPS3k's `D/I` pair and `SHA256SUMS` from PACE job `7092748` in
   `~/scratch/geocache/task3-im2gps3k-di-20261115/results/7092748`. The full-index
   search found the same top-1 ID and the same set of 20 neighbors as G3's release
   for all 2,997 photos. The hashes in the summary identify the exact supplied arrays.
2. Jay's `g3_yfcc4k_DI_2026-11-10.zip` and an authorized copy of
   `metadata/MP16_Pro_filtered.csv`.
3. G3's two `*_places365.csv` benchmark manifests and the uncompressed
   `full-predictions.jsonl` from the Task 2 branch.

The pinned photographer split is copied from Jay's [Task 1 PR #8](https://github.com/pascalbermeo/GeoCache/pull/8)
at `63374ae`. The runner checks the reproduced partition against the committed
photographer membership before evaluating.

```bash
python -m analysis.task3_calibration \
  --im2 "$IM2_DI_DIR" --yfcc-zip "$YFCC_DI_ZIP" \
  --metadata "$MP16_FILTERED_CSV" --manifests "$G3_MANIFESTS" \
  --vlm "$TASK2_PREDICTIONS" --split results/task3/im2gps3k_photographer_split.json \
  --im2-retrieval-slurm 7092748 --vlm-slurm 7061871 --yfcc-retrieval-date 2026-11-10 \
  --out "$RUN_OUTPUT"
python -m analysis.task3_plot_risk "$RUN_OUTPUT"
```

`RUN_OUTPUT` must be a new directory. The plot script additionally uses Matplotlib.
