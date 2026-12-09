# End-to-end cascade results (one A40, agreement ≥ 1)

**Draft, 2026-12-02. Exploratory.** Four PACE jobs ran the whole cascade on every
photo and measured it: embed, search, filter, route, then the VLM on the routed photos,
against an always-VLM baseline on every photo. The [runner guide](../../scripts/pace/cascade/README.md)
describes the job, the modes and the cost views.

The router keeps the retrieval answer if at least one of neighbours 2–10 lies within
25 km of neighbour 1, and otherwise asks the VLM. This rule was chosen after looking at
the Task 4 agreement table and has **no error limit**. It does not replace the frozen
10%-risk router. YFCC4k here is the photographer-removed variant.

## Accuracy: photos correct within 25 km

| Method | Im2GPS3k (2,997) | YFCC4k (4,536) |
|---|---:|---:|
| Cascade, agreement ≥ 1 (measured, same in both modes) | **1,141 (38.1%)** | **842 (18.6%)** |
| Offline estimate for that rule | 1,142 | 842 |
| Always retrieval (measured) | 1,022 (34.1%) | 777 (17.1%) |
| Always VLM (measured, throughput / serial) | 836 / 842 | 542 / 548 |
| Frozen 10%-risk router (Task 4, not rerun here) | 968 (32.3%) | 688 (15.2%) |
| Paired oracle (measured, throughput / serial) | 1,276 / 1,276 | 1,002 / 1,007 |

- On Im2GPS3k the cascade beats always-retrieval and always-VLM at all seven radii. From
  750 km up its lead over the VLM is 14–41 photos out of 2,997.
- On YFCC4k it beats both from 25 to 1,500 km, but loses to always-retrieval at 1 km and
  2,500 km.
- Retrieval answers kept by the rule and wrong at 25 km: 568 of 1,540 (36.9%) on
  Im2GPS3k and 958 of 1,644 (58.3%) on YFCC4k.

[accuracy.csv](accuracy.csv) has every method, mode and radius.

## Cost: GPU time against always-VLM

Both sides use the same allocation (one A40, 8 cores, 64 GB), so a price per
allocation-second cancels.

| Run | Photos skipping the VLM | Steady state: cascade / baseline | Saving | One session: cascade / baseline | Saving | Break-even photos |
|---|---:|---:|---:|---:|---:|---:|
| Im2GPS3k serial | 51.4% | 2,104.1 / 3,540.2 s | 40.6% | 2,435.4 / 3,777.2 s | 35.5% | ~200 |
| Im2GPS3k throughput | 51.4% | 488.6 / 771.6 s | 36.7% | 844.6 / 1,032.8 s | 18.2% | ~1,000 |
| YFCC4k serial | 36.2% | 3,466.3 / 4,584.3 s | 24.4% | 3,831.0 / 4,857.6 s | 21.1% | ~370 |
| YFCC4k throughput | 36.2% | 544.4 / 613.6 s | 11.3% | 909.4 / 885.1 s | **−2.7%** | ~6,100 |

- **On YFCC4k in throughput mode, one session of the cascade took longer than always-VLM.**
- The one-session view adds VLM server start-up (237–273 s) to both sides, and index,
  metadata and model loading plus warmups (91–95 s) to the cascade only. Break-even is
  that cascade-only time divided by the steady-state saving per photo.
- The saving is smaller than the share of photos that skip the VLM because retrieval runs
  on every photo: 120 s of 489 s on Im2GPS3k and 160 s of 544 s on YFCC4k (throughput).
- Always-retrieval is far cheaper than the cascade. In throughput mode its loop alone took
  120 s and 160 s; the cascade's extra VLM time buys 119 and 65 more photos correct
  within 25 km.
- **Repeats (throughput only, two passes each):** cascade passes differed by 0.6% on Im2GPS3k
  and 1.3% on YFCC4k, baseline passes by 0.03% and 0.5%. Over every pairing of passes the
  steady-state saving was 36.5–36.8% and 10.7–11.9%. In the one-session view the YFCC4k
  cascade was 20–28 s slower in every pairing. The retrieval loop and the setup ran once
  per job, so their variation is not measured.

[cost.csv](cost.csv) has the components.

## Checks

- No invalid VLM answer in any pass.
- In serial mode the cascade and baseline passes gave identical coordinates for every
  routed photo (1,457 and 2,892). In throughput mode 63% (Im2GPS3k) and 73% (YFCC4k)
  matched. Batched serving is the likely cause; it was not isolated.
- 12 of 2,997 Im2GPS3k photos changed route compared with the saved Task 4 features, 8 to
  retrieval and 4 to the VLM. On
  YFCC4k no photo's agreement, top coordinate or route differed from the saved features.
- The index and G3 model together used 38.05 of 44.47 GiB on the A40.

## Limits

- The rule was selected on these test results. On Im2GPS3k, cross-fitting on the frozen
  photographer halves also chose 1; YFCC4k reuses it unchanged. No intervals were computed
  here, and Task 6's photographer resampling shows these accuracies are sensitive to
  which photographers are included.
- One job per dataset and mode. Serial mode has a single pass per workload.
- Staged batch cost on one GPU: the index and the VLM do not fit together, so this is not
  the latency of a live service and not PACE billing.
- The frozen 10%-risk router was not timed in these jobs, so only its accuracy is shown.
- The baseline VLM pass took 0.135 s per photo on YFCC4k and 0.257 s on Im2GPS3k in
  throughput mode. YFCC4k requests averaged 227 prompt tokens against 753, with similar
  output lengths (29 and 30 tokens). That is the likely reason; it was not isolated.
- `cost.csv` comes from the jobs' `report.json` files. The measured rows of `accuracy.csv`
  were transcribed from `report.md` and then matched to `report.json` with no differences.
  The `report.json` files, per-photo records and logs stay private.
