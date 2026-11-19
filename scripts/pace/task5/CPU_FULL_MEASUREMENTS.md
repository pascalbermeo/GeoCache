# Task 5: full-index CPU stages

Current status: the [full Task 5 study](../../../docs/findings/task5-full-study-2026-11-19.md)
and [aggregate outputs](../../../results/task5/full-study/README.md) are complete.
See [Task 5 navigation](README.md) for local account/email configuration and the
[Task 6 evaluation](../../../docs/findings/task6-evaluation-2026-11-19.md) for subsequent analysis.
Submission/collection recipes below are retained for reproducibility, not a
request to repeat completed work. Preserve the verified separate environments,
saved arrays/indexes and original private execution receipts.

The [full embedding audit](../../../docs/findings/task5-full-embedding-audit-2026-11-18.md)
passed. The [full ANN build/reload evidence audit](../../../docs/findings/task5-full-ann-build-audit-2026-11-18.md)
also passed; reuse the completed saved indexes. The [exact-search evidence audit](../../../docs/findings/task5-full-exact-audit-2026-11-19.md)
passed with explicitly retained frozen-output differences. The final
[ANN serving/recall jobs](ANN_SERVING_MEASUREMENTS.md) also completed and passed audit.
These scripts reuse the existing Python 3.9 / FAISS
1.13.0 / NumPy 1.26.4 environment and pinned Git object
`e491aaf5a466e613f0843c33d5b276bd1029dbb8`. No installation, download, GPU,
checkout update or new model inference is required. Task 6 is excluded.

## Execution status and private evidence collection

Scoped accounting and completion markers supplied November 18, 2026 report:

| Stage | Job | State / exit | Elapsed | Slurm batch MaxRSS |
|---|---:|---|---|---:|
| HNSW build and fresh reload | 7164448 | COMPLETED / 0:0 | 00:25:45 | 113880436 KiB (108.60 GiB) |
| IVF-PQ training/build and fresh reload | 7164449 | COMPLETED / 0:0 | 00:22:11 | 41188104 KiB (39.28 GiB) |

Both logs include `TASK5 FULL ANN BUILD COMPLETE` with the matching index kind.
The returned archive and all 39 payload hashes passed the scoped scientific audit.
Both indexes cover all 4,122,119 source vectors through 413 contiguous chunks.
Batch MaxRSS covers the job's process scope and is **not isolated serving memory**.
Fresh-process RSS after load and before queries is 36.469 GiB for HNSW and
488.238 MiB for IVF-PQ. These are loaded-process baselines, not serving-sweep
peaks. See the linked findings for distinct memory/timing scopes and limitations.
Exact-search job 7164446 is complete and audited; its historical collection
instructions and reconciliation limits are below. VLM job 7163423 is complete and its returned
archive passed integrity/completeness checks and independent numerical
recomputation. Reproducible exports and the explicit cost model are published in the completed study linked above.
See the [VLM guide](VLM_FULL_MEASUREMENTS.md).

The collection below has completed and its private archive is preserved; do not
repeat it for these same jobs. These instructions remain for reproducibility.
Save [task5_collect_ann_builds.sh](task5_collect_ann_builds.sh) in the PACE project
root, then run these short commands individually:

```bash
cd ~/scratch/geocache
```

```bash
bash task5_collect_ann_builds.sh 7164448 7164449
```

The argument order is **HNSW job, then IVF-PQ job**. Upload the generated
`task5-ann-builds-7164448-7164449.tar.gz` and its `.sha256` sidecar privately.
The collector preserves original outputs and packages only explicitly listed
small receipts, timing/memory records, source snapshots, round-trip arrays,
IVF training row IDs, logs and fresh scoped accounting/quota. It checks completion
and small-file receipt/hash consistency. It only checks the saved indexes' file
type and byte count; it never loads, scans or includes those large files.
Their recorded build/reload checksums are preserved for reproducible audit.

This archive is measurement evidence, **not a backup of the saved ANN indexes**.
Keep both indexes on PACE for reuse in the serving sweep. No new benchmark,
inference, build or environment change is performed by collection. Raw records
and quota/account/system details remain private; only reviewed scientific exports
belong in GitHub. The original submission commands below are retained for
reproducibility; the two completed builds should be reused.

All 15 local collector tests passed, including archive/hash verification, receipt
and binary corruption guards, output preservation, index exclusion, symlink/size
checks, private failed diagnostics, Bash syntax and Python 3.9 grammar. They use
transport fixtures with mocked accounting/quota, not actual PACE outputs or a
numerical audit. Independent review found no blocker.

## Completed exact measurement: audited with scoped reconciliation

Scoped accounting and completion receipts supplied November 19, 2026 report
job 7164446 and its batch/extern steps COMPLETED / 0:0 in 06:34:35. Batch
MaxRSS is 67106692 KiB (about 64.00 GiB), close to the requested 64G allocation;
this one completed run does not establish spare memory or a minimum safe budget.
The final `TASK5 FULL EXACT MEASUREMENTS COMPLETE` marker is present.

| Receipt flag | Reported value | Meaning |
|---|---|---|
| `measurement_complete` | true | The planned measurement sequence finished. |
| `frozen_coverage_applicable` | false | At least one fresh-versus-frozen output check differs; earlier coverage is not authorized for direct reuse. |
| `repeated_shape_consistent` | true | Repeats at each batch size agree with that batch size's first deep-neighbor output within the configured tolerance. |

The repeated-shape flag does not establish equality across different batch sizes.
The frozen comparison includes ordered neighbor IDs, scores, signals, routing
decisions and retrieval coordinates. A mismatch can be only in neighbor order;
the false flag alone does not establish changed routing coverage or its cause.
The returned archive and all 189 payload hashes now pass audit. Independent
recomputation verifies all 54 timing conditions and full/sample references.
Im2GPS3k has one retrieval-to-VLM route change (574 to 573 retrieval decisions)
and 26 coordinate changes, five on queries accepted by retrieval in both versions.
YFCC has eight ordered-neighbor changes with unchanged sets, coordinates and routes.
The broad Im2 score drift has no established cause. The 512-query timing samples
and nested 256-query VLM samples retain routing membership, allowing matched
sample cost analysis without transferring old full-population coverage or accuracy.
See the linked exact findings for scope and memory-counter differences.
Preserve the completed run; no automatic rerun or tolerance relaxation is warranted.

Collection below is complete; retain these instructions for reproducibility
and do not repeat it for the same outputs.

Save [task5_collect_exact_full.sh](task5_collect_exact_full.sh) in the PACE project
root, outside the checkout. Run these commands individually:

```bash
cd ~/scratch/geocache
```

```bash
bash task5_collect_exact_full.sh 7164446
```

Upload `task5-exact-full-7164446.tar.gz` and its `.sha256` sidecar privately.
The collector preserves all exact references, per-batch/per-condition records,
reconciliation diagnostics, source snapshots, runtime/load/memory receipts and
logs. It also includes the small frozen features, policies, primary evaluation
records, query manifests, bindings and D/I arrays needed to diagnose differences.
Only fixed evidence classes are collected; referenced files are restricted to
the project root, size-limited and checked against the recorded hash chain.
The large index/metadata table, models, images, environments, caches and full E
arrays are excluded. The E arrays are already preserved in the embedding archive.

Completion and receipt/hash consistency are checked while false reconciliation
flags are retained explicitly. This is collection, not numerical validation or
permission to reuse old coverage. The original outputs and existing archives
are not overwritten. No FAISS load, search, embedding, VLM, calibration, job
submission or checkout update runs. Raw archives/logs and personal/system details
stay private; only reviewed scientific exports belong in GitHub.

All 16 local exact-collector tests passed, including independent/root reruns.
They cover archive/member hashes and normalized headers, original preservation,
false reconciliation flags, incomplete/corrupt receipts, frozen-input hash/path
guards, missing chunks/mismatch diagnostics, record counts, private accounting
failures, payload exclusions, overwrite/symlink/size checks, Bash syntax and
Python 3.9 grammar. Synthetic transport records and opaque array fixtures do
not establish numerical array validity. The returned evidence subsequently passed
the separate numerical audit: 16 audit tests passed, including actual-bundle
reproduction and targeted corruption checks. Independent review found no blocker.
Unavailable accounting/quota commands are retained as flagged diagnostics;
returned failed or incomplete job accounting stops collection.

## Original submission recipe — retain for reproducibility

All three jobs below have completed. Reuse their saved outputs; do not resubmit
them to collect evidence or investigate reconciliation differences.

Save these standalone files in the project root on PACE, outside the checkout:

- [task5_exact_full.sbatch](task5_exact_full.sbatch)
- [task5_ann_build_full.sbatch](task5_ann_build_full.sbatch)

Each wrapper embeds its tested helper. The exact job uses the audited arrays
under `results/task5/embed-full-7162800/`. ANN construction uses corpus vectors
only and does not depend on that job or the exact measurement job. All three
could be queued independently; later ANN search sweeps need both saved indexes
and exact references. The separately completed VLM timing job had no dependency
on query embeddings.

For a justified reproduction, run these commands individually with locally set account/email variables
and keep their values out of the repository:

```bash
cd ~/scratch/geocache
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" task5_exact_full.sbatch
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mem=192G task5_ann_build_full.sbatch hnsw
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" task5_ann_build_full.sbatch ivfpq
```

| Job | CPU cores | Host RAM request | Time cap |
|---|---:|---:|---:|
| Exact references, search and downstream components | 16 | 64G | 8 hours |
| HNSW construction and fresh reload validation | 16 | 192G | 8 hours |
| IVF-PQ training/construction and fresh reload validation | 16 | 64G | 8 hours |

These were the original requested budgets. The completed runs do not establish
minimum safe allocations or runtime forecasts for other workloads. HNSWFlat
stores an additional vector representation and
graph; transient vector-capacity growth makes the older blanket 128G claim
unreliable. The full exact source has 35.38 GiB of vector payload. The IVF-PQ
training array alone is 2.25 GiB, before clustering/scratch buffers. The HNSW
wrapper rejects a request below 192G before expensive work. BEGIN/END/FAIL
notifications use the private recipient supplied at submission.

## Exact references and historical downstream path

The exact helper validates full E hashes, shape/dtype/norms, original query order,
selection hashes and frozen metadata/query/binding/feature/policy/record identities
before loading the source. It checks the exact index's checksum, bytes, type,
inner-product metric, 4,122,119 rows and 2,304 dimensions. It loads that index
directly once; it never creates another full exact index or full reconstructed
source array. Memory is recorded before and after source load and after metadata
load, with scopes stated explicitly.

It generates references for all 2,997 Im2GPS3k and 4,536 YFCC queries in batches
of 64, preserving row order and partial tails. It recomputes the historical
dataset-wide exclusion depth and requires the verified values: 20 for Im2GPS3k
and 220 for YFCC. The actual pinned vectorized exclusion functions compute
unfiltered, own-image-removed and photographer-removed top-20 results. The primary
photographer-removed results then pass through the existing `Metadata.candidates`,
trust signals, agreement scorer and frozen cutoff comparison. Im2GPS3k retains
its original crossfit assignments/cutoffs 7 and 8; YFCC retains transfer cutoff 7
from Im2GPS3k calibration. No fitting or calibration is repeated.

The historical depth/exclusion path is measured deliberately. It is distinct from
`LiveG3Search`'s per-query depth optimization. Downstream lookup receives already
filtered top 20, matching Task 4's saved-input behavior. Deep exclusion diagnostics
can differ from Task 4's downstream filtering diagnostics; retained neighbors,
scores, signals, retrieval coordinates and routes are compared instead.

The fixed 512-image-per-dataset sample matches embedding selection and contains
the 256-image VLM sample. Batch sizes 1, 2, 4, 8, 16, 32 and 64 use the embedding
stage's repeat schedule, yielding 54 conditions and at least 64 measured batches
per dataset/size. Warmups precede each condition. Raw deep/filtered full-query
references and separate sample references for each batch shape are retained for
later ANN comparisons, including arithmetic/tie differences.

Timers distinguish exact search, historical exclusion, metadata lookup, signals,
scoring, cutoff routing and total instrumented batch wall. Query selection/input
materialization and result writes are outside the batch timer; validation/output
assembly inside the timer is retained as other overhead. Python processing within
a batch is sequential. Amortized batch time is not concurrent request latency.
Source hashes warm the filesystem before load timing; these are not cold-load
measurements. FAISS/OpenMP uses 16 threads, with BLAS libraries capped at one
thread consistently across these CPU stages. This is a declared configuration,
not a claim of optimal thread tuning.

`summary.json` separates `measurement_complete`, `frozen_coverage_applicable`
and `repeated_shape_consistent`. Full-population reconciliation uses batch 64;
other batch shapes are checked on the fixed sample. Ordered neighbor IDs are
strict, and score/signal tolerance is recorded. Any mismatch remains in the
receipts rather than being silently waived as a tie. A successful scheduler
exit/completion marker alone does not authorize reuse of old coverage or accuracy
claims. Review those flags and mismatch records before cost assembly.

## Build each ANN index once and reuse it

| Index | Fixed construction settings |
|---|---|
| HNSWFlat | M=32, efConstruction=100, seed=20261118 |
| IVF-PQ | nlist=4096, m=96, nbits=8, 262,144 sampled corpus rows passed to training, seed=20261118 |

The measured builder follows the pinned `geocache.index.ann` construction logic.
It adds vectors in original row order using bounded 10,000-row reconstructions.
IVF training selects source-index vectors only, saves the sampled row IDs and
their checksum, and records FAISS coarse/PQ clustering settings. Internal FAISS
subsampling may apply; the supplied training count is not a claim that every
clustering substage uses all those rows. No evaluation query or label is used in
training. Parallel HNSW construction may not be bitwise deterministic despite
the fixed seed.

Source hashing/loading, index creation, training sample reconstruction, training,
chunk reconstruction/addition, serialization and index hashing have separate
wall/CPU records. Construction RSS includes the source, ANN and temporary buffers.
After the build process exits, a fresh process verifies and loads only the saved
ANN, records its load/serving-process RSS, and checks a small serialization sample.
The sample uses corpus vectors and establishes round-trip integrity, not retrieval
recall, geolocation accuracy or serving throughput. Load RSS is recorded before
the sample query arrays are loaded, with runtime/library overhead retained.

The saved index, source identity, configuration, hashes and construction receipts
are reusable. Existing complete or partial builds of the same kind cause a stop
for reviewed reuse instead of an automatic rebuild. Preserve partial files on
failure; an interrupted attempt may need a specific recovery decision. Final
full-query ANN recall/latency sweeps at multiple efSearch/nprobe settings are a
subsequent stage, using the completed saved indexes and exact references.

## Evidence and local checks

Outputs:

- `results/task5/exact-full-JOBID/`
- `results/task5/ann-build-full-hnsw-JOBID/`
- `results/task5/ann-build-full-ivfpq-JOBID/`

Expected markers are `TASK5 FULL EXACT MEASUREMENTS COMPLETE` and
`TASK5 FULL ANN BUILD COMPLETE`. Return the three job IDs and outcomes in the
private working conversation. Preserve outputs and inspect errors before retrying.
Large saved ANN indexes remain on PACE; the collector above excludes
them while retaining recorded index checksums and scientific measurements. Raw logs and
operational accounting/quota details remain private.

All 32 local CPU-stage tests passed: 20 exact-stage tests and 12 ANN-stage tests.
They use real FAISS 1.13.0 on small corpora, Python 3.12 and NumPy 2.3.5 in a
separate local test dependency directory. PACE environments were not changed.
Coverage includes deep exclusion/routing, exact references, frozen transfer-policy
identity, provenance corruption, reconciliation gates, partial preservation,
corpus-only training, chunk order, serialization/fresh reload, allocation guards,
privacy fields, Bash syntax, Python 3.9 grammar and exact embedded helper bytes.
Independent review found and corrected preflight/comparability issues before
publication. Small tests do not establish full-corpus memory or runtime.

Task 5 still requires the full ANN serving sweeps, reproducible VLM/report exports
and a declared resource/cost basis with startup/build amortization and h*.
CPU time, CPU-core allocation and GPU allocation remain separate until
an explicit conversion/rate assumption is stated. New retrieval configurations
require appropriate calibration/evaluation before new geolocation accuracy claims.
