# Task 4 full evaluation audit, November 18, 2026

All four saved-retrieval/live-VLM evaluations completed successfully and their supplied artifacts are internally consistent. The audit covers 16,605 workload/query records over 7,533 distinct dataset/query pairs. No rerun or runtime correction is indicated by these checks. Fresh embedding/search and full-system costs remain unmeasured by these runs.

## Evidence and scope

- Runtime commit: `e491aaf5a466e613f0843c33d5b276bd1029dbb8`. Jobs: `7152616`–`7152619`, run by Pascal on PACE ICE; the assistant audited their uploaded files, without direct PACE access.
- Source archive: `task4-full-7152616-7152619.tar.gz` (2,547,446 bytes), SHA-256 `45a47819fefe894595f156c7de69f4d68879e5ca1ffc2117abbe56d51ce812fc`. Pascal supplied the archive after supplying the four `COMPLETED / 0:0` accounting rows. The archive includes the logs, evaluation outputs and runtime/health receipts; it does not itself contain a sacct export.
- [Machine-readable audit](../../results/task4/full-evaluation-audit-2026-11-18.json) preserves exact correct-answer counts, artifact hashes, routing/error counts and timing summaries. Original per-query files remain in the archive and the matching PACE result folders.
- This updates the preparation-only status in the November 17 notes. Historical proposal/decision documents remain historical; this run uses the implemented Task 2 Qwen3-VL-8B-Instruct profile.

## Accuracy within 25 km

All percentages use the full workload denominator. The paired oracle takes the smaller retrieval/VLM error using ground truth; it is an upper bound, not a deployable router. The photographer-removed YFCC4k variant is the headline transfer test under decision-record row 13.

| Workload | Job | Cases | Retrieval | VLM | GeoCache | Oracle | GeoCache − VLM |
|---|---:|---:|---:|---:|---:|---:|---:|
| Im2GPS3k | 7152616 | 2,997 | 34.03% | 28.09% | 32.30% | 42.54% | +4.20 pp |
| YFCC4k unfiltered | 7152617 | 4,536 | 35.52% | 12.08% | 17.17% | 39.37% | +5.09 pp |
| YFCC4k own-image removed | 7152618 | 4,536 | 28.53% | 12.08% | 17.11% | 32.91% | +5.03 pp |
| YFCC4k photographer removed | 7152619 | 4,536 | 17.13% | 12.08% | 15.17% | 22.20% | +3.09 pp |

GeoCache improves on the paired always-VLM baseline in each workload at 25 km. Always-retrieval is more accurate at this distance in all four workloads, so these results do not establish that GeoCache is the best accuracy method. For Im2GPS3k, switching the accepted subset to retrieval gains 134 correct answers and loses 8 relative to VLM (net +126); relative to always-retrieval, escalation gains 247 but loses 299 (net −52). For photographer-removed YFCC4k, the corresponding nets are +140 versus VLM and −89 versus retrieval. These are descriptive observed differences, without a new significance claim.

## Routing and accepted-set errors

| Workload | Retrieval answers | VLM routes | Retrieval coverage | Wrong accepted answers (>25 km) | Accepted-set error |
|---|---:|---:|---:|---:|---:|
| Im2GPS3k | 574 | 2,423 | 19.15% | 34 / 574 | 5.92% |
| YFCC4k unfiltered | 492 | 4,044 | 10.85% | 19 / 492 | 3.86% |
| YFCC4k own-image removed | 488 | 4,048 | 10.76% | 20 / 488 | 4.10% |
| YFCC4k photographer removed | 391 | 4,145 | 8.62% | 31 / 391 | 7.93% |

The error rates are below the configured 10% target in these observed accepted subsets. This is not a formal 95% guarantee: repeated photographers challenge the independent-photo premise, and YFCC4k is a transfer test. `guarantee_established=false` is preserved. Im2GPS3k uses cutoff 7 on 1,499 records and cutoff 8 on 1,498 records, matching the committed photographer groups/counts; every YFCC variant uses cutoff 7. Held-out risk–coverage curves are descriptive and must not be used to retune these frozen policies.

Coverage describes the fraction answered by retrieval under the policy. The evaluation still makes one VLM invocation per query to obtain the paired baseline, even on retrieval-accepted cases. Therefore coverage is not a measured percentage reduction in this batch’s executed calls, runtime or monetary cost.

## Accuracy at every recorded distance

| Workload | Method | 1 km | 25 km | 100 km | 200 km | 750 km | 1,500 km | 2,500 km |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Im2GPS3k | retrieval | 13.35% | 34.03% | 40.34% | 45.51% | 61.56% | 71.84% | 78.08% |
| Im2GPS3k | vlm | 7.44% | 28.09% | 38.20% | 47.38% | 67.83% | 76.84% | 82.25% |
| Im2GPS3k | geocache | 10.28% | 32.30% | 40.77% | 49.22% | 68.30% | 77.11% | 82.45% |
| Im2GPS3k | oracle | 17.22% | 42.54% | 51.92% | 59.53% | 77.14% | 85.12% | 89.69% |
| YFCC4k unfiltered | retrieval | 27.31% | 35.52% | 39.31% | 43.92% | 59.44% | 68.54% | 73.92% |
| YFCC4k unfiltered | vlm | 2.89% | 12.08% | 19.27% | 26.43% | 46.72% | 56.99% | 63.05% |
| YFCC4k unfiltered | geocache | 8.13% | 17.17% | 23.15% | 29.63% | 48.72% | 58.29% | 64.15% |
| YFCC4k unfiltered | oracle | 28.51% | 39.37% | 45.75% | 52.03% | 69.40% | 78.00% | 82.78% |
| YFCC4k own-image removed | retrieval | 19.07% | 28.53% | 32.91% | 37.90% | 55.00% | 65.17% | 71.05% |
| YFCC4k own-image removed | vlm | 2.89% | 12.08% | 19.27% | 26.43% | 46.72% | 56.99% | 63.05% |
| YFCC4k own-image removed | geocache | 7.43% | 17.11% | 23.08% | 29.61% | 48.70% | 58.29% | 64.15% |
| YFCC4k own-image removed | oracle | 20.37% | 32.91% | 39.99% | 46.85% | 66.20% | 75.71% | 81.02% |
| YFCC4k photographer removed | retrieval | 8.25% | 17.13% | 21.80% | 27.36% | 47.42% | 59.85% | 66.75% |
| YFCC4k photographer removed | vlm | 2.89% | 12.08% | 19.27% | 26.43% | 46.72% | 56.99% | 63.05% |
| YFCC4k photographer removed | geocache | 5.29% | 15.17% | 21.41% | 28.02% | 47.69% | 57.58% | 63.56% |
| YFCC4k photographer removed | oracle | 9.61% | 22.20% | 30.47% | 38.40% | 61.27% | 72.69% | 78.73% |

## Runtime and comparability

Each job used one NVIDIA A40. Recorded client Python is 3.9.23; server Python is 3.11.18, vLLM 0.11.2 and Torch 2.9.0+cu128. The request profile is `task2`, with the same prompt, preprocessing, seed, temperature and output requirements across runs. All 16,605 responses have valid coordinates, `finish_reason=stop`, one recorded attempt, no recorded retry and no unresolved answer. The three YFCC runs have exactly matching per-query VLM coordinates, VLM errors and token counts.

| Workload | VLM mean | VLM p50 | VLM p95 | Slurm elapsed (user accounting) |
|---|---:|---:|---:|---:|
| Im2GPS3k | 1.1794 s | 1.1416 s | 1.3342 s | 01:11:17 |
| YFCC4k unfiltered | 1.0093 s | 0.9900 s | 1.1695 s | 01:27:17 |
| YFCC4k own-image removed | 0.9822 s | 0.9670 s | 1.1252 s | 01:18:36 |
| YFCC4k photographer removed | 0.9818 s | 0.9668 s | 1.1255 s | 01:17:36 |

These are serial request timings, including the recorded first call, and exclude model setup from each request’s time. They are not directly comparable to Task 2’s allocated GPU-seconds/query at 12 concurrent requests. Slurm elapsed includes setup/checks and the paired baseline workload, so it is not a measured deployment latency for selectively escalating GeoCache. Retrieval and GeoCache end-to-end latency, dollar costs, savings and break-even remain `null`.

The new paired VLM scores differ slightly from the historical Task 2 baseline: 842/2,997 versus 834/2,997 correct at 25 km on Im2GPS3k, and 548/4,536 versus 539/4,536 on YFCC4k. Task 3 reused those historical predictions. The exact reason for the changed predictions was not isolated here; use the current run’s paired baseline for its comparisons and preserve the earlier results as separate experiments.

## Checks performed and limits

- Independently recomputed all eight record/summary hashes against completion receipts, all four query-order fingerprints, unique query IDs, full counts and artifact/run/spec/model identity consistency.
- Checked every route against its cutoff; GeoCache prediction/error against the chosen route; oracle error against the smaller candidate error; coordinate validity, response status, attempt counts and final server-health receipts.
- Recomputed all 112 accuracy fractions, their GeoCache–VLM deltas, 40 descriptive risk–coverage points, accepted-set risks/coverage and VLM mean/p50/p95 timing. A second independent audit agreed.
- Compared Im2GPS3k photographer membership and per-photographer photo counts with the committed November 13 split, and checked its 7/8 cutoff assignment. Checked identical YFCC query order and VLM outcomes across variants.
- Source provenance: the pinned GitHub client and pilot files match the hashes logged by all four jobs; the local full wrapper and batch files also match the logged hashes. A local snapshot’s extra trailing blank line in the client/pilot files was resolved against the pinned source and is not a run discrepancy.
- Each log contains eight passing wrapper tests and the full production completion marker. Six-query fixture runs and deliberate mock failures in those tests are separate from production outcomes.
- The original truth CSVs, images, retrieval arrays, policies and upstream receipt files are not included. This audit recomputes aggregate accuracy from stored geographical errors; it does not independently re-derive distances from original truth, rerun calibration or rehash the unavailable upstream inputs. Recorded provenance and runtime validation are evidence about those inputs, not substitutes for reopening them.

## Next step

The four-workload saved-array/live-VLM portion of Task 4 is executed and audited. The immediate next project step is to combine these frozen results with Task 5’s embedding/search/router/VLM cost and systems measurements, then complete Task 6’s comparison and break-even analysis. The November 13 decision record assigns Tasks 5–6 to Jay and Task 4/debugging/report-start to Pascal; this audit does not reassign those roles or establish the current completion status of Jay’s separate work.

Use this report and the archived records as the Task 4 handoff and the starting results text for Pascal’s report contribution. No repeat full evaluation is warranted by this audit. Fresh-image-to-answer timing and a cost-saving claim still require the missing systems evidence. Any future changed policy or model is a new experiment; retain these frozen outcomes.

## Related records

- [Task 4 runner and output definitions](../../scripts/pace/task4/README.md)
- [Task 3 historical calibration/replay results](../../results/task3/README.md)
- [Task 2 historical VLM baseline](../../results/task2/README.md)
- [Team decisions and confirmed roles](decision-record-2026-11-03.md)
- [Task numbering and original work plan](remaining-work-2026-11-13.md)
- [Pascal’s AI-use record](../ai-log/pascal-bermeo.md)

## Privacy-preserving snapshot, 2026-11-19

The public audit stores SHA-256 fingerprints of private run identifiers. The
Task 6 verifier checks those fingerprints against the private summary/completion
receipts and continues to check every record against that same run. Original
archive, record and summary hashes, all counts, timings and accuracy values are
unchanged. This is a publication change, not a new evaluation.
