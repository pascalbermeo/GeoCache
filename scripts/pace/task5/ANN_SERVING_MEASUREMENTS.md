# Task 5: final saved-index ANN serving measurements

Current status: the [full Task 5 study](../../../docs/findings/task5-full-study-2026-11-19.md)
and [aggregate outputs](../../../results/task5/full-study/README.md) are complete.
See [Task 5 navigation](README.md) for local account/email configuration and the
[Task 6 evaluation](../../../docs/findings/task6-evaluation-2026-11-19.md) for subsequent analysis.
Submission/collection recipes below are retained for reproducibility, not a
request to repeat completed work. Preserve the verified separate environments,
saved arrays/indexes and original private execution receipts.

The full embedding, exact-search and ANN-build evidence is audited. These two
CPU jobs complete the planned ANN serving/recall measurement stage. They do not
rebuild indexes, regenerate embeddings, run a GPU model, update the checkout or
install packages. Their evidence audit, reproducible tables/plots and explicit
cost/amortization/break-even analysis are complete in the full study linked above.

On November 19, 2026, the user corrected the HNSW job ID to **7171465**;
IVF-PQ is **7171481**. Both were reported finished. Supplied accounting and the
completion marker confirm IVF-PQ completed with exit 0:0 in 609 seconds.
Subsequent evidence confirms HNSW completed with exit 0:0 in 431 seconds. Both
jobs passed the detailed numerical audit; the saved private archive was collected
and verified. Preserve it; do not resubmit measurements or overwrite the collection.

## Original submission recipe — retained for reproducibility

Save both standalone files in `~/scratch/geocache/`, outside `code/`:

- [task5_ann_serve_full.sbatch](task5_ann_serve_full.sbatch)
- [task5_submit_ann_serve_full.sh](task5_submit_ann_serve_full.sh)

For a justified reproduction, use the locally set `GEO_SLURM_ACCOUNT` and
`GEO_SLURM_EMAIL` values from the [main guide](README.md). The launcher requests Slurm
BEGIN,END,FAIL email notifications.

```bash
cd ~/scratch/geocache
```

```bash
bash task5_submit_ann_serve_full.sh hnsw "${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" "${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}"
```

```bash
bash task5_submit_ann_serve_full.sh ivfpq "${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" "${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}"
```

The second submission waits for the first to end using `afterany`, including
failure. In the original recipe, both could be queued together. The launcher obtains the completed exact job's
node from narrowly scoped accounting and uses it privately to match CPU hardware;
the node name is not a public setting. This prevents the two sweeps from
competing with one another. It does not provide exclusive use or eliminate
contention from other jobs. A private per-kind submission receipt prevents
accidental duplicate queued jobs. An ambiguous/failed submission or existing
output stops automatic resubmission; preserve and inspect the records first.

| Job | Saved build | Host RAM request | CPUs | Time cap |
|---|---:|---:|---:|---:|
| HNSW serving | 7164448 | 96G | 16 | 8 hours |
| IVF-PQ serving | 7164449 | 64G | 16 | 8 hours |

These are conservative requests, not measured serving requirements or duration
forecasts. Loaded-index baselines are approximately 36.47 GiB and 488.24 MiB,
but metadata, inputs and temporary buffers add memory. The completed exact job's
Slurm MaxRSS was close to 64G. Preserve results on any failure before deciding
whether a particular resource or software change is needed.

## Reuse, workload and boundaries

The wrapper verifies and copies the executed exact helper, historical G3
exclusion snapshot and eight pinned project source files from job 7164446.
It embeds the tested [serving helper](task5_ann_serve_full.py). Runtime checks
require the verified Python 3.9 / FAISS 1.13.0 / NumPy 1.26.4 / pandas 2.3.3
environment, AMD EPYC 7513 CPU, 16 FAISS threads and one BLAS thread.

Each fresh process verifies and loads **only its saved ANN index**, recording
hash time, load time and RSS before loading queries, metadata and small exact
reference arrays. The full flat source index is never loaded or duplicated.
Hashes/configuration bind both ANN indexes to all 4,122,119 source vectors of
dimension 2,304. Saved E arrays retain their verified manifest alignment.

| Index | Serving parameter sweep | Fixed construction |
|---|---|---|
| HNSWFlat | efSearch 32, 64, 128, 256, 512 | M=32, efConstruction=100 |
| IVF-PQ | nprobe 1, 4, 16, 64, 256 | nlist=4096, m=96, 8-bit codes |

For each setting, one full-query pass covers all 2,997 Im2GPS3k and 4,536 YFCC
queries in batches of 64. Separate repeated timings reuse the exact study's
512-query sample per dataset, batch sizes 1, 2, 4, 8, 16, 32, 64, two warmup
batches per condition, and repeats 3/3/3/3/3/4/8. This yields 270 conditions,
31,040 measured batches and 138,240 repeated query executions per index.
Repeated executions are not independent images. Full-population timings are
a single pass, not the repeated latency estimate.

Im2 searches depth 20; YFCC searches depth 220 before actual own-image and
photographer exclusions. Timers separate search, exclusion, metadata lookup,
trust signals, agreement scoring, cutoff routing and instrumented batch wall.
Recall calculation and result writes are outside those timers, but consume job
allocation time. Basic validity/diagnostic work remains in residual batch overhead;
it can differ from exact processing. Search timing is the cleanest phase comparison.
Hash scans warm the filesystem, so load times are not cold-storage measurements.

Set recall uses fresh exact references: full batch-64 arrays for the full pass,
matching batch-shape references for samples. Report both raw depth-20/220 recall
and filtered top-20 recall, plus top-1 agreement. Missing ANN neighbors count as
misses and are filtered safely without indexing metadata at `-1`.

Frozen routing thresholds are **diagnostic only** for these ANN outputs. Incomplete
candidates or PQ scores outside the exact G3 norm assumption are recorded and
routed diagnostically to VLM; incompatible frozen signals/scoring are skipped,
not clamped. If this occurs, downstream timing is conditional on skipped work.
Recall/search results remain interpretable, but those rows do not measure a
calibrated ANN routing pipeline. Calibration/evaluation is required before new
GeoCache accuracy or realized ANN-based system-savings claims.

The [exact audit](../../../docs/findings/task5-full-exact-audit-2026-11-19.md)
retains its false frozen-agreement flag. The existing VLM timing sample's routes
are unchanged, supporting matched exact-system sample cost assembly; this does
not authorize full-population coverage or accuracy transfer. Serial latency,
batch amortization, concurrent VLM throughput, CPU execution time and allocated
CPU/GPU time remain distinct until an explicit cost basis is defined.

## Outputs and evidence

Outputs are `results/task5/ann-serve-full-KIND-JOBID/`, with stdout
`task5-ann-serve-full-JOBID.out`. Completion requires `completion.json`, a hashed
`summary.json`, `completed.txt` and `TASK5 FULL ANN SERVING COMPLETE KIND`.
Preserve full/sample neighbor arrays, batch/condition records, load/memory/runtime
receipts and executed sources. Large indexes stay in their existing build folders.
Do not archive large index/model payloads.

## Collect the finished jobs privately

Save [task5_collect_ann_serve.sh](task5_collect_ann_serve.sh) in the experiment
root outside the checkout. Run each command individually:

```bash
cd ~/scratch/geocache
```

```bash
bash task5_collect_ann_serve.sh 7171465 7171481
```

Arguments are **HNSW job ID, then IVF-PQ job ID**. Upload both generated files
in the private working conversation:

- `task5-ann-serve-7171465-7171481.tar.gz`
- `task5-ann-serve-7171465-7171481.tar.gz.sha256`

The collector checks completion and evidence consistency, preserves fixed
classes of small source/receipt/neighbor/timing/memory/log records, obtains scoped
accounting for these two jobs and refreshes quota. It preserves false repeat
consistency and norm-incompatible diagnostics for later interpretation rather
than silently treating them as successful agreement. The previous exact archive
supplies the reference arrays for the subsequent numerical audit.

Original outputs and existing archives are not overwritten. Large index, image,
model, embedding, environment and cache payloads are excluded; no index is loaded
or scanned, and no job, benchmark or inference is run. Missing, failed or
inconsistent evidence stops collection; inspect the reported error before retrying.
Collection checks are not a numerical audit or a claim that Task 5 is complete.

All 14 collector tests passed, including independent and root runs. They cover
production-shaped two-job counts, archive/payload hashes and normalized headers,
source/reference/submission identities, missing or corrupt evidence, false-repeat
and norm diagnostics, accounting failures, exclusions, preservation, path/symlink/
size guards, Bash syntax and Python 3.9 compatibility. Fixtures use synthetic
measurements and opaque NPZ payloads; real ANN recall/timing has not been audited.
Unavailable accounting/quota commands are retained as flagged diagnostics; returned
failed/nonzero job or step accounting stops collection with private diagnostics.

Raw results, logs, scheduler/account/quota/node details, private submission receipts
and any failure-only launcher diagnostics remain outside GitHub. Public exports
must select scientific fields explicitly. The scripts and reviewed findings are
public; a whole result folder or raw archive is not a public export.

All 31 serving tests passed (15 helper and 16 wrapper/launcher), with independent
review and root reruns. They use small real FAISS 1.13.0 indexes and mocked Slurm
submission, checking reference alignment, deep exclusion, missing/out-of-norm
neighbors, fresh-process index isolation, repeats, submission dependencies,
preservation guards, exact embedded helper bytes, Bash and Python 3.9 syntax.
Local Python is 3.12 with NumPy 2.3.5; PACE packages were not changed. These
checks do not predict full-scale runtime or memory. See linked tests:
[serving helper](../../../tests/test_task5_ann_serve_full.py) and
[wrapper/launcher](../../../tests/test_task5_ann_serve_wrapper.py).
