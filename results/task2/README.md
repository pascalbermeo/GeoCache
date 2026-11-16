# Task 2: Always-VLM baseline

PACE ICE job `7061871` ran Qwen3-VL-8B-Instruct (revision
`0c351dd01ed87e9c1b53cbc748cba10e6187ff3b`) with vLLM 0.11.2 on one NVIDIA A40
on November 15, 2026. The 24-image smoke test passed. All 7,533 benchmark queries
returned valid, parseable coordinates. This is the model run for the GeoCache
experiment.

| Dataset | Valid coordinates | Within 25 km | Median geodesic error | Allocated GPU seconds/query |
| --- | ---: | ---: | ---: | ---: |
| Im2GPS3k | 2,997 / 2,997 | 834 / 2,997 (27.83%) | 241.01 km | 0.2483 |
| YFCC4k | 4,536 / 4,536 | 539 / 4,536 (11.88%) | 939.44 km | 0.1277 |
| Combined | 7,533 / 7,533 | 1,373 / 7,533 (18.23%) | 542.18 km | 0.1757 |

The full benchmark took 1,323.30 seconds at 12 concurrent requests (5.69 photos/s).
Model startup took 501 seconds; total Slurm elapsed time was 30:43. Allocated GPU
seconds/query divide batch wall time by the number of photos on one GPU and exclude
startup and smoke testing. The mean request latency was 2.08 seconds (p50 1.64 s,
p95 3.29 s). Request latency and GPU time divided across the batch answer different
questions.

- [Full metrics](full-summary.json) include accuracy at all seven distance cutoffs.
- [Per-photo predictions](full-predictions.jsonl.gz) include the query ID, prediction,
  error and request elapsed time. Join future runs by `(dataset, query_id)`.
- [PACE run instructions](../../scripts/pace/task2/README.md) cover staging and Slurm.
