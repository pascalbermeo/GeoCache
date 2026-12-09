# Router and index-density analysis (exploratory)

**2026-12-08. Descriptive.** These tables explain why always-retrieval beats the frozen
10%-risk router within 25 km, and where the VLM wins instead. Every table uses the test
labels, and none of it was planned in advance. The agreement ≥ 1 rule was picked after
looking at table C, and the [cascade page](../cascade/README.md) measures it end to end.

| File | Producing code | Contents |
|---|---|---|
| [router_breakdown.txt](router_breakdown.txt) | `analysis/router_breakdown.py` | Accuracy at 7 radii, the frozen router's decisions, agreement score, scene, photographer concentration, reused VLM answers, the agreement ≥ t sweep and the cross-fit |
| [index_density.txt](index_density.txt) | `analysis/index_density.py` | Correct within 25 km, binned by how many other photographers have an index photo within 25 km of the true location |

## Inputs

- Task 4 `records.jsonl` for Im2GPS3k (2,997 photos) and photographer-removed YFCC4k
  (4,536). Both come from reruns on PACE scratch that reproduce the frozen Task 4 counts:
  table A matches [Task 6 accuracy.csv](../task6/accuracy.csv) (1,020 / 842 / 968 / 1,275
  and 777 / 548 / 688 / 1,007 within 25 km). The outputs print each file's sha256, and
  the per-photo records stay private.
- The Places365 metadata CSVs from the Task 4 image bundle: true coordinates, plus scene
  labels for Im2GPS3k only.
- `data/mp16pro/metadata/MP16_Pro_filtered.csv`, the index metadata. Its sha256 in the
  output matches [data/README.md](../../data/README.md).
- The frozen photographer split, [im2gps3k_photographer_split_2026-11-13.json](../im2gps3k_photographer_split_2026-11-13.json).

```sh
python3 -I analysis/router_breakdown.py \
    --run im2gps3k IM2_RECORDS.jsonl im2gps3k_places365.csv \
    --run yfcc4k_photographer_removed YFCC_RECORDS.jsonl yfcc4k_places365.csv \
    --split results/im2gps3k_photographer_split_2026-11-13.json
python3 -I analysis/index_density.py data/mp16pro/metadata/MP16_Pro_filtered.csv \
    --run im2gps3k IM2_RECORDS.jsonl im2gps3k_places365.csv \
    --run yfcc4k_photographer_removed YFCC_RECORDS.jsonl yfcc4k_places365.csv
```

The density script takes about 20 s on a laptop. Checks: `tests/test_router_breakdown.py`
and `tests/test_index_density.py`.

## Router breakdown

- **The cutoff, not the score, causes the gap.** At agreement 0, the VLM is right more
  often than retrieval (Im2GPS3k 11.7% vs 3.4%; YFCC4k 5.4% vs 3.1%). From agreement 2 up,
  retrieval is ahead on both datasets, and at agreement 1 it is ahead by 5 and 19 photos.
  Yet the router sends every photo with agreement 1–6 to the VLM (915 and 1,253 photos),
  because its frozen cutoff (agreement 7 or 8) bounds the error of the answers it keeps at
  10%. It does not ask which method is more likely to be right.
- **Rule "retrieval if agreement ≥ 1, else VLM":** 1,142 (38.1%) and 842 (18.6%) correct
  within 25 km. The other methods get:
  - always-retrieval: 1,020 and 777;
  - the frozen router: 968 and 688;
  - always-VLM: 842 and 548.

  Cross-fitting on the frozen photographer halves picks t = 1 on both halves (1,142 in
  total). YFCC4k reuses t = 1 unchanged, which is also its in-sample best. The rule has no
  error bound: 565 of its 1,536 kept retrieval answers (Im2GPS3k) and 958 of 1,644
  (YFCC4k) are wrong at 25 km. On YFCC4k it loses to always-retrieval at 1 km and 2,500 km.
- **Router decision time:** median 32 µs per photo, from the records' `timings.router_s`.
- **Neither method is right within 25 km** for 1,722 Im2GPS3k photos (57.5%) and 3,529
  YFCC4k photos (77.8%). The VLM falls back on default answers. New York is its answer
  126 times on Im2GPS3k (7 right). On YFCC4k, New York (792), San Francisco (318) and
  (0, 0) (194) are right 54 times out of 1,304.
- **Fragile:** on Im2GPS3k, the 10 largest photographers account for 978 photos. On those,
  the VLM beats retrieval (35.5% vs 33.3%); on the other 2,019, retrieval leads (34.4% vs
  24.5%). 51.1% of Im2GPS3k photos share their exact true coordinates with another test
  photo (4.2% on YFCC4k).

## Index density

- Almost every test photo has another photographer's index photo within 25 km (99.0% and
  99.4%). The median is 477 and 484 other photographers.
- **Retrieval's lead over the VLM comes mostly from 50–999 other photographers:** +146 of
  the overall +178 on Im2GPS3k, and +167 of +229 on YFCC4k.
  - In the busiest places (1,000+) the VLM nearly ties: 54.5% vs 56.3%, and 26.8% vs
    29.7%.
  - Below 50, both are almost always wrong: retrieval at most 7.5%, the VLM at most 6.7%.
- Density uses the true location, so it explains the results but no router can use it.

## Limits

- Descriptive, with one run per dataset and no intervals. Task 6's photographer
  resampling shows these accuracies depend on which photographers are included.
- Density counts photographers with any index photo inside the radius. It does not check
  whether retrieval returned those photos, and a photographer with many photos counts once.
- The photo's own photographer is excluded from the count, as the photographer-removed
  search filter does. No Im2GPS3k photographer appears in the index. On YFCC4k, 2,437 of
  3,481 photographers (3,111 photos) have index photos.
- The November 28–29 versions of these tables came from scratch scripts that were not
  kept. These scripts were rewritten on 2026-12-08 and reproduce the figures quoted from
  that analysis.
