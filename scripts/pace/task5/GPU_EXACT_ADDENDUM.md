# Task 5 addendum: exact search on the GPU and pipelined embedding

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
point to a readable copy.

The request is one A40, four CPUs, 64 GB and a two-hour cap. My expected runtime is
roughly 30–45 minutes, an estimate rather than a measurement:

- about 2–4 minutes hashing and loading the index
- about 10–15 minutes for the search sweep
- about 10 minutes for the embedding sweep

The log is `task5-gpu-exact-JOBID.out`. Outputs go to `results/task5/gpu-exact-JOBID/`.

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

The job's sanity check stops early if GPU top-1 rows disagree with CPU exact search.
