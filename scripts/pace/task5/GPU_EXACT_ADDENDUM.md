# Task 5 addendum: exact search on the GPU and pipelined embedding

> **Status, 2026-11-21 (added when this branch was merged into main).** This guide and
> `task5_gpu_exact.sbatch` are kept as drafted on 2026-11-20. They are not the published GPU
> result. Pascal reviewed the draft at `2c34ef7`, corrected it outside the repository and ran
> the full measurement on one A40. The audited results are in the
> [Task 5 GPU addendum](../../../docs/findings/task5-gpu-addendum-2026-11-20.md) and its
> [result guide](../../../results/task5/gpu-addendum/README.md). The public form of the
> program that ran is [`task5_gpu_measure.py`](task5_gpu_measure.py), described in
> [`GPU_ADDENDUM_REPRODUCTION.md`](GPU_ADDENDUM_REPRODUCTION.md). Cite those, not this file's
> full-job mode, which was not run as written.
>
> - The standalone smoke test below is a separate, index-only check. Its Slurm job ID is
>   omitted from this copy and shown as `[STANDALONE_GPU_JOB_ID]`.
> - The measured costs replace the what-if below. For example, YFCC4k at batch 64 and
>   ρ = 0.01 is −9.3% with pipelined embedding and −3.95% with sequential embedding (large-
>   session limit), against −3.4% projected here. Pipelined embedding was slower than
>   sequential.
> - One statement under "What to bring back" was wrong; a dated correction follows it.

`task5_gpu_exact.sbatch` (drafted 2026-11-20) tests the two overheads that make every
positive-rho exact-search cost cell lose money in the Task 5 model:

- **Exact search on 16 CPU cores** (about 0.23 s per photo at batch 64, 2.6 s serial).
  The job loads the full 4,122,119 x 2,304 FP32 index onto one A40 (38.65 GB padded) and
  searches it with `torch.mm` and top-k. TF32 is off, so the search stays exact.
- **Embedding with the GPU idle during decoding.** Job 7162800 decoded images serially
  with zero loader workers, so 12.9 of 24.6 ms per Im2GPS3k image (batch 64) was CPU
  preparation. The job re-times the same FP32 model with three background decode workers.

This is an addendum. Frozen Task 2–5 results stay as they are. It runs no VLM and makes
no new accuracy claim. The VLM stage times still come from job 7163423.

## What it reuses and checks

The search phase imports CPU exact job 7164446's measurement module unchanged, after
checking its hash against that job's `inputs.json` and the reviewed repository copy.
Only `index.search` is replaced. As a result, these are identical to the CPU run:

- the frozen-input checks
- the 512-query samples, batch sizes, repeats and warmups
- deep search with photographer exclusion
- metadata lookup, signals and frozen cutoffs

Exact ties follow FAISS 1.13 `IndexFlatIP`: among equal scores it keeps the smallest
rows and lists them by descending row. The job then reconciles against:

- **CPU job 7164446:** ordered and set neighbor IDs, agreement scores, routes and
  retrieval coordinates, for all 7,533 photos (`gpu-search/cpu-exact-reconciliation.json`)
- **Frozen Task 4 records:** the same comparison the CPU job made

The embedding phase checks the timing images, checkpoint, G3 sources and CLIP revision.
Every measured vector must match the saved job 7162800 arrays within the original tolerance.

The two phases are isolated. If one fails, the other still runs and `summary.json`
records the failure. `completed.txt` is written only when both pass.

## Running it

The Task 5 inputs were produced under the account that ran Task 5. Check that the
submitting account can read them before requesting a GPU:

```bash
scp scripts/pace/task5/task5_gpu_exact.sbatch <PACE login>:~/scratch/geocache/
# on PACE, from that directory:
GEO_TASK5_ROOT=~/scratch/geocache bash task5_gpu_exact.sbatch preflight
sbatch --account=<ACCOUNT> --mail-user=<EMAIL> task5_gpu_exact.sbatch
```

The preflight lists any missing prerequisite and checks the pinned source blobs. It
also imports the environment's packages, without a GPU or Slurm. If the inputs live in
another member's scratch, either that member submits the job, or `GEO_TASK5_ROOT` must
point to a copy the submitting account can write to, because outputs go under it.

The request is one A40, four CPUs, 64 GB and a two-hour cap. My expected runtime is
roughly 30–45 minutes, an estimate rather than a measurement:

- about 2–4 minutes hashing and loading the index
- about 10–15 minutes for the search sweep
- about 10 minutes for the embedding sweep

The log is `task5-gpu-exact-JOBID.out`. Outputs go to `results/task5/gpu-exact-JOBID/`.

## Standalone mode: index-only smoke test

Added 2026-11-20 for an account that has the G3 environment and index but not the Task 4/5
job outputs. It needs only `env/` and `data/g3/g3.index` under `GEO_TASK5_ROOT`:

```bash
GEO_TASK5_ROOT=~/scratch/geocache bash task5_gpu_exact.sbatch standalone-preflight
sbatch --account=<ACCOUNT> --mail-user=<EMAIL> task5_gpu_exact.sbatch standalone
```

It runs the same Python file as the full job, copied byte for byte from the script, with
the same environment, package and A40 checks. It:

- hashes the index and records whether it matches the Task 5 index. A mismatch is
  labelled, not fatal.
- loads the index onto the A40 the same way the full job does
- uses 512 rows of the index itself as queries (seed 20261118)
- times GPU search with job 7164446's batch sizes, repeats, warmups and condition
  rotation, at that job's two search depths (20 for Im2GPS3k, 220 for YFCC4k)
- checks that every batch size returns the same neighbours as the batch-64 pass
- compares the first 128 queries per depth with FAISS 1.13 reading the same file. FAISS
  runs in a separate process without torch, as in job 7164446, because the two packages
  bundle separate OpenMP runtimes.

Outputs go to `results/task5/gpu-standalone-JOBID/`. The log is still
`task5-gpu-exact-JOBID.out`. My expected runtime is 20–30 minutes, an estimate rather
than a measurement. To bring back:

- `summary.json`, `search-timing.csv` and `self-retrieval.json`: aggregates only
- `faiss-comparison.json`: lists index row numbers for any mismatch, so keep it private

Do not commit `gpu-reference.npz` or the `faiss/` folder.

How to read it:

- Read `equivalent` in `faiss-comparison.json` first. Self-retrieval is a weak check: in
  local tests, a deliberately misread index still found every query's own row, while the
  FAISS comparison caught the error.
- `search-timing.csv` gives GPU search seconds per query by depth and batch size. Compare
  it with job 7164446's `search_s` at the same depth and batch size.

What it does not show:

- route equivalence on the real 7,533 photos, or anything about accuracy
- downstream time (exclusion, metadata, signals and routing), which needs the Task 4
  features
- pipelined embedding time, which needs the photos and the job 7162800 arrays

Its search times estimate the time for real queries. The work scales with index size,
depth and batch size rather than query content, but the job does not test that
assumption. This is a smoke test, not the addendum result. The full job is still needed
for the cost model's downstream term and for `routing_equivalent`.

`status: passed` on a phase means the phase ran to completion. It is not the equivalence
verdict, which is `equivalent`.

### Results: standalone smoke test, job [STANDALONE_GPU_JOB_ID] (2026-11-20)

Run from Jay's account on one A40 (AMD EPYC 7452 host, four cores) with the pinned Python
3.9.23 packages and TF32 off. The Python that ran has SHA-256 `74f89d2c…ddc44b1`, the same
as this commit's heredoc. Raw outputs and the log are kept privately and are not committed.

- **Run:**
  - Slurm elapsed was 11 min 8 s, against the 20–30 minute estimate.
  - The index hash took 29.9 s and the device load 7.7 s (warm, after the hash).
  - The GPU phase took 465 s and the FAISS phase 80 s.
- **Index:** the hash matches the Task 5 index (`e93b979c…`). The largest deviation of a
  row's squared norm from 3 is 9.5e-7.
- **GPU memory:** 38.69 GB allocated after loading, peaking at 39.22 GB, out of 47.75 GB.

**Search time** (ms per query, first 256 sample positions). The CPU column is
`search_only_s_per_query` from `results/task5/full-study/matched-service.csv` (job
7164446, 16 cores, the photos' own query vectors):

| Batch | GPU, depth 20 | GPU, depth 220 | CPU, Im2GPS3k / YFCC4k | Speed-up |
|---:|---:|---:|---:|---:|
| 1 | 66.14 | 66.25 | 2,619.7 / 2,773.2 | 40× / 42× |
| 2 | 33.82 | 33.87 | 1,512.6 / 1,505.6 | 45× / 44× |
| 4 | 17.11 | 17.14 | 834.7 / 842.4 | 49× / 49× |
| 8 | 9.357 | 9.371 | 464.2 / 464.1 | 50× / 50× |
| 16 | 4.841 | 4.849 | 228.3 / 232.1 | 47× / 48× |
| 32 | 2.516 | 2.520 | 282.5 / 283.8 | 112× / 113× |
| 64 | 2.388 | 2.390 | 232.5 / 232.2 | 97× / 97× |

- Depth changes GPU time by at most 0.2%, because the matrix product dominates.
- At batch 1, each query reads the 38.7 GB device index at about 585 GB/s. That is close to
  the A40's rated 696 GB/s, so the batch-1 time is consistent with memory bandwidth.
- The first-256 and all-512 scopes differ by less than 0.1%.

**Exactness against FAISS 1.13** (first 128 queries per depth, batch 64 on both sides):

- **Depth 20:** the ordered neighbour lists are identical for 128 of 128 queries. All 13,824
  timed query executions match the batch-64 pass.
- **Depth 220:** neighbour sets and top-1 rows agree for 128 of 128 queries, but the ordered
  lists differ for 36 of them, so `equivalent` is `false`.
  - The first difference falls at rank 33–218 (median 149).
  - At every rank, GPU and FAISS scores agree within 7.2e-6.
  - Each differing query has 14–42 adjacent pairs of FAISS scores within 5e-5 of each other.
  - The GPU's own depth-220 lists also change with batch size: 3,339 of 13,824 timed query
    executions differ from the batch-64 pass in at least one position.

My interpretation, not tested here: float32 rounding differs between cuBLAS and FAISS's
CPU BLAS, and between cuBLAS kernels for different batch shapes. That swaps neighbours whose
scores are within a few millionths, deep in the list. Job 7164446 saw the same kind of effect
on the CPU, with about 1–2e-6 between batch shapes and eight reordered YFCC lists against
frozen Task 4 but no route change (`docs/findings/task5-full-exact-audit-2026-11-19.md`).

This job cannot show whether the swaps reach the filtered top-20 lists that feed the YFCC
agreement scorer after photographer exclusion, so routes may change. The full job's
`routing_equivalent` answers that. Self-retrieval found every query's own row first at both
depths (512 of 512).

**Cost what-if** (a projection, not a measured cost; Task 5's published results are
unchanged). Each Task 5 exact-search cell is recomputed with the 16-core retrieval term
replaced by GPU search on the embedding slot:

`GeoCache = (1 + 4ρ)(E + S_gpu + D) + (1 + 8ρ)Vs`, `baseline = (1 + 8ρ)Vb`

There is no startup amortization. The same script, before substituting the GPU times,
reproduced all 56 published exact-search cells without amortization exactly. At ρ = 0.01:

| Batch | Im2GPS3k published | Im2GPS3k with GPU search | YFCC4k published | YFCC4k with GPU search |
|---:|---:|---:|---:|---:|
| 1 | −19.4% | +8.7% | −31.4% | +3.2% |
| 2 | −17.9% | +9.4% | −38.0% | −3.8% |
| 4 | −15.8% | +7.8% | −33.4% | −0.2% |
| 8 | −13.6% | +5.0% | −34.7% | −3.2% |
| 16 | −1.7% | +7.9% | −25.7% | −7.9% |
| 32 | −8.1% | +6.9% | −35.5% | −7.0% |
| 64 | −4.4% | +7.9% | −27.3% | −3.4% |

- **Im2GPS3k:** positive at every batch size and every ρ from 0.01 to 0.1 (+5.0% to +11.0%).
- **YFCC4k:** stays negative at batch 2, 8, 16, 32 and 64 for every ρ from 0.01 to 0.1. It
  is positive only at batch 1 (+3.2% to +4.9%) and at batch 4 for ρ of 0.05 or more.
- **At ρ = 0:** CPU search is free, so GPU search lowers the saving slightly. Above about
  ρ = 0.0006, GPU search is the cheaper option at batch 64.
- **Why YFCC4k stays negative:** at batch 64, escalation saves only 14.9 ms of VLM time per
  query (Vb − Vs), against 17.6 ms of embedding.
  - **Break-even embedding time:** 12.9 ms at ρ = 0.01, and 16.5 ms at ρ = 0.1.
  - **What pipelining must hide:** job 7162800's YFCC4k preparation is 5.9 of those 17.6 ms.
    Pipelined decoding would have to hide at least 81% of it at ρ = 0.01, or 18% at ρ = 0.1.
  - **Batches 16 and 32:** they need cuts of 76% and 57%, more than their whole preparation
    share (about a third), so pipelining alone cannot make them positive.

Assumptions in the what-if:

- **Inputs:** E (sequential embedding, job 7162800), Vb, Vs, coverage and D all come from
  `matched-service.csv`.
- **D:** measured on 16 cores and assumed unchanged on the four-core slot. It is 0.2–3.4 ms.
- **S_gpu:** comes from index-row queries.
- **Index residency:** the index occupying GPU memory between queries is not charged.
- **Routing equivalence:** assumed, not shown.

The completion line appears twice in the log, once from the Python and once from the
wrapper. This is harmless, and the script is committed as it ran.

## What to bring back

These files are small aggregates:

- `summary.json`
- `cost-inputs.csv`
- `gpu-search/timing-summary.json`
- `gpu-search/index-load.json`
- `gpu-search/sanity.json`
- `embedding/timing-summary.json`

`gpu-search/cpu-exact-reconciliation.json` lists query IDs for any mismatches. Bring it
back privately, but do not commit it or any per-photo file.

How to read them:

- `routing_equivalent: true` for both datasets means every route, agreement score and
  retrieval coordinate matches CPU exact search, so Task 4 accuracy carries over unchanged.

  *Correction, 2026-11-21:* the last part does not follow. Fresh CPU exact search already
  differs from frozen Task 4 by one Im2GPS3k route and 26 retrieval coordinates
  (`docs/findings/tasks4-6-overview.md`). Matching CPU exact search shows only that GPU
  equals fresh CPU, not that Task 4 accuracy is unchanged. Pascal's review found this. In
  his run, the GeoCache replay has 967/2,997 Im2GPS3k photos within 25 km, against frozen
  Task 4's 968; the fresh CPU replay already had that difference.
- `cost-inputs.csv` puts the following side by side, per dataset, batch size and sample
  scope (`first256` matches the matched VLM sample):
  - CPU exact and GPU search time
  - downstream time (exclusion, metadata, signals and routing)
  - sequential and pipelined embedding time
- To re-run the cost model, charge GPU search and downstream to the embedding slot
  (1 GPU + 4 cores) in place of the 16-core retrieval term:
  `GeoCache = (1 + 4*rho) * (E + S_gpu + D) + (1 + 8*rho) * Vs`.

## Limits

- The elastic cost model charges a GPU only while a stage runs, so it does not charge
  for the index sitting in GPU memory.
- An index of 38.65 GB plus the embedding model's 3.1 GB peak (job 7162800) fits on one
  A40, but this job measures the two phases one after the other, not together.
- Stage timings are still assembled into a model, not measured as one end-to-end run.
- Pipelined embedding time includes loader waits and pipeline fill but excludes worker
  startup, which is recorded separately.

## Local verification before submission (2026-11-20, CPU only)

Tested without CUDA, G3 weights or PACE data:

- bash syntax
- Python 3.9 grammar
- the index header parser and loader against a real FAISS-written `IndexFlatIP`
- search against FAISS on CPU at depths 20 and 220 and batches 1, 7 and 64: identical
  ordered results, including 30 duplicate vectors at the depth cutoff and a duplicate in
  the padded last chunk
- the loader pipeline's order and content against sequential processing, with 0 and 2 workers
- the summary and reconciliation helpers on synthetic records
- preflight on an empty root (exit 1, missing items listed) and on a complete mock root (exit 0)

Not tested locally:

- the CUDA kernels and A40 timing
- G3 model loading
- the real frozen inputs

### Standalone mode (2026-11-20, CPU only)

Tested on macOS with Python 3.13, torch 2.15 and FAISS 1.16. These are not the PACE
versions, which the job itself enforces.

- the extracted Python is byte-identical to the file the full job's heredoc writes, and it
  parses as Python 3.9, including the FAISS child script
- on a 5,003-row FAISS-written index with exact duplicates (one in the padded last chunk,
  two of a sampled query): both phases passed, and the first 48 queries per depth matched
  the FAISS child exactly, including tie order
- all 96 sampled queries matched float64 brute-force neighbour sets; every batch size
  matched the batch-64 pass
- timing records and the CSV cover every condition and query once per repeat
- a wrong expected hash is labelled and the run continues
- a misread loader is caught by the FAISS comparison
- a GPU-phase failure skips the FAISS phase; a header mismatch stops before either phase
- modes: usage without arguments, missing-file and passing standalone preflights, an
  unknown job argument refused, and the full preflight still listing all 32 prerequisites
- the job flow up to the environment check, which refuses a non-PACE Python and writes
  `failure.json`
- `tests/test_task5_source_materialization.py` passes. Its wrapper count is now 11: it
  expected 10, and had failed since this script was added in 40e811d.

Not tested: CUDA, A40 timing, the real index, and FAISS 1.13 on Linux.

The job's sanity check stops early if GPU top-1 rows disagree with CPU exact search.
