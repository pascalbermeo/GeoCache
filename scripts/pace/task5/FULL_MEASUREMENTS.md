# Task 5 full measurements: embedding stage

Current status: the [full Task 5 study](../../../docs/findings/task5-full-study-2026-11-19.md)
and [aggregate outputs](../../../results/task5/full-study/README.md) are complete.
See [Task 5 navigation](README.md) for local account/email configuration and the
[Task 6 evaluation](../../../docs/findings/task6-evaluation-2026-11-19.md) for subsequent analysis.
Submission/collection recipes below are retained for reproducibility, not a
request to repeat completed work. Preserve the verified separate environments,
saved arrays/indexes and original private execution receipts.

Status: job 7162800 passed the full embedding audit after Slurm COMPLETED / 0:0
in 1,194 seconds. Both full E arrays, all 54 timing conditions and 6,208 measured
batches are verified. See the [audited findings](../../../docs/findings/task5-full-embedding-audit-2026-11-18.md)
and [scientific receipt](../../../results/task5/embed-full-7162800-audit.json).
This guide records the completed embedding stage. The [matched VLM timing](VLM_FULL_MEASUREMENTS.md)
and [full-index CPU stages](CPU_FULL_MEASUREMENTS.md) also completed. Exact/ANN
serving reused the saved E arrays; index construction did not require those arrays.

## Historical embedding submission recipe

Save [task5_embed_full.sbatch](task5_embed_full.sbatch) in the project root on
PACE, outside the checkout. Run these commands individually on the login node.
Set `GEO_SLURM_ACCOUNT` and `GEO_SLURM_EMAIL` locally as shown in the [main guide](README.md); keep their values private.

```bash
cd ~/scratch/geocache
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" task5_embed_full.sbatch
```

The script requests one A40, four CPU cores, 32G RAM and a two-hour **cap**,
with BEGIN/END/FAIL notifications. The cap is not a runtime forecast.
It reuses the verified Python 3.9 G3 environment, offline model cache and images.
It installs/downloads nothing and reads pinned embedding code from Git object
`e491aaf5a466e613f0843c33d5b276bd1029dbb8` into its output directory.
There is no need to update the detached PACE checkout for this standalone script.

## Outputs and measurement design

Outputs: `results/task5/embed-full-JOBID/`, with two reusable float32 arrays:

| Array | Shape |
|---|---|
| `im2gps3k/E_g3_im2gps3k.npy` | 2,997 × 2,304 |
| `yfcc4k/E_g3_yfcc4k.npy` | 4,536 × 2,304 |

Generation uses batch 64, including partial tails, and preserves original query
manifest order. It records row identities and hashes, checks finite vectors with
three normalized blocks, and compares the first 64 Im2GPS3k vectors with the
verified pilot at the existing tolerance. Complete arrays get generation receipts
before timing begins. Partial arrays/records remain on failure. A prior full or
partial embed-full array causes a stop for reviewed reuse; do not delete or
automatically regenerate it.

Timing uses 512 unique images per dataset, selected by fixed SHA256 order from
seed 20261118, dataset and filename independently of labels/routes. Batch sizes:
1, 2, 4, 8, 16, 32, 64. Repeats: three for 1–16, four for 32, eight for 64.
Two warmup batches precede each condition, with rotated/reversed condition order.
The sweep has 54 measured conditions, 6,208 measured batches and 27,648 measured
image executions, using 1,024 distinct images. At least 64 measured batches exist
for each dataset/size. Repeated images are not independent new samples.
Every warmup/measured output is checked against its corresponding saved E rows.

Timers distinguish decode/RGB, processor/stack, other preparation, blocking H2D,
synchronized forward, D2H and total batch wall. Preparation subparts are contained
in preparation time. Startup, validation, hashing and writes are outside batch
timers. Generation wall includes incremental validation/writes but excludes
initial array setup and the final generation-receipt write. Hashing/generation
warm filesystem/runtime state; these are not cold-storage timings.
The pilot's FP32/TF32/thread settings are preserved.

Memory distinguishes current/lifetime peak RSS and Torch CUDA allocated,
reserved and peak memory. Condition device peaks reset after warmups.
Generation device peaks retain history since the model-load reset, rather than
isolating each dataset. These are not whole-device memory or active GPU time.
Batch completion, serial latency, throughput and amortized time remain distinct.

Scientific receipts retain relative paths, source/input hashes, model/CPU/GPU
types, versions and resource counts. Personal email/account settings are private
submission arguments. Raw terminal/errors and operational scheduler linkage must
stay private; do not publish entire output directories.

## Return the result

After completion, replace JOBID and inspect this locally:

```bash
grep -F 'TASK5 FULL EMBEDDING COMPLETE' ~/scratch/geocache/task5-embed-full-JOBID.out
```

Expected marker: `TASK5 FULL EMBEDDING COMPLETE`. Share the job ID and result in
the private working conversation. On failure, preserve outputs and share the
error before retrying. Public results should contain allowlisted scientific
fields only; omit personal values, raw terminal boilerplate and account metadata.

For the completed embedding job, save
[task5_collect_embed_full.sh](task5_collect_embed_full.sh) beside the standalone
submission script, outside the checkout. Run these separately on the login node:

```bash
cd ~/scratch/geocache
```

```bash
bash task5_collect_embed_full.sh 7162800
```

This is evidence collection, with no Slurm submission, GPU inference or
environment changes. It checks the required result layout and completion
indicators, then preserves an explicit list of receipts, per-batch/condition
records, selections, submitted/snapshot code, private terminal output and both
full E arrays (about 66 MiB combined). It collects scoped scheduler accounting
and a private quota snapshot. Model weights, images, full indexes, environments
and cache contents are not collected. Existing result files remain unchanged.

The output pair in the project root is:

- `task5-embed-full-7162800.tar.gz`
- `task5-embed-full-7162800.tar.gz.sha256`

Upload both to the private working conversation for hash/provenance, array and
timing audit and backup. These archives contain private operational evidence and
must not be committed wholesale. Later public tables/receipts require a reviewed
scientific-field allowlist. Archive verification establishes transport integrity,
not scientific validity. If collection stops, preserve existing outputs and
report the short error before any retry or regeneration.

The collector passed 12 local tests using synthetic receipts, small valid NPY
files and mocked accounting/quota commands. They cover archive/member hashes,
source preservation, missing/failed completion evidence, changed array hashes,
overwrite/symlink/size guards, failed optional diagnostics, Bash syntax and
Python 3.9 grammar. Independent review found no blocker. These are transport
checks; the returned archive later passed the separate numerical/provenance
audit linked above. The private backup includes both verified full arrays.

## Checks and remaining stages

Fourteen local tests passed with real small Pillow images and mocked Torch/CUDA/
G3 execution, including complete main execution through all 54 conditions.
Checks cover row order/tails, deterministic sample order, provenance tampering,
numerical mismatch, partial-output retention, no-overwrite, timings/aggregates,
privacy fields, Bash syntax and Python 3.9 grammar. Independent review found no
blocker. Local execution used Python 3.12.14, NumPy 2.3.5 and Pillow 13.0.0;
the production run and scoped scientific audit are now complete. The audit helper
passed 12 additional checks, including actual evidence and deliberate corruption.

Next, use the verified E arrays to prepare full-query exact references and
reusable HNSW/IVF-PQ indexes over all 4,122,119 source vectors, then measure
search and the actual YFCC exclusion/deeper-search path, downstream routing,
matched baseline/escalated VLM workloads and explicit allocation/cost amortization.
Use the full exact index directly, avoiding a second full source copy; isolate
ANN serving from construction and source memory. Full ANN RAM/time requests
remain unvalidated. No generic pilot is planned.

Fresh retrieval/routing must reconcile with the frozen inputs before Task 4
coverage is used in cost calculations. Existing Task 2–4 evidence, policies and
splits remain unchanged. Neighbor recall is not a new geolocation accuracy claim.

AI assistance and continuation records:
[interactions](../../../docs/ai-log/pascal-bermeo/task5-full-measurements-2026-11-18/interactions.md),
[code contributions](../../../docs/ai-log/pascal-bermeo/task5-full-measurements-2026-11-18/code-contributions.md),
[revisions](../../../docs/ai-log/pascal-bermeo/task5-full-measurements-2026-11-18/revisions.md).

