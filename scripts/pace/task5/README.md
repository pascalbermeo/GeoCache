# Task 5: completed systems measurements and operational reference

Task 5 is complete. Start with the [full-study findings](../../../docs/findings/task5-full-study-2026-11-19.md)
and [reproducible tables and plots](../../../results/task5/full-study/README.md).
The [Task 6 evaluation](../../../docs/findings/task6-evaluation-2026-11-19.md) reuses that evidence.
All dated inventory, setup, pilot, submission and collection steps below are
historical records, not current actions. Reuse the saved arrays, indexes and
private archives; no completed job needs repeating for this cleanup.

For source availability after clean integration or old-branch deletion, read
[source preservation](SOURCE_REPRODUCTION.md). The current wrappers verify
frozen source bytes before using a current-checkout fallback; original execution
receipts and job-specific audits retain their historical meaning.

| Completed stage | Reproduction and settings |
|---|---|
| Full embeddings | [Embedding guide](FULL_MEASUREMENTS.md) |
| Exact search and saved ANN builds | [CPU guide](CPU_FULL_MEASUREMENTS.md) |
| Matched baseline/escalated VLM timing | [VLM guide](VLM_FULL_MEASUREMENTS.md) |
| Saved-index ANN serving | [ANN serving guide](ANN_SERVING_MEASUREMENTS.md) |

Preserve the separate verified G3, VLM client and VLM server environments.
Do not rerun older setup/install instructions on an existing environment. The
recorded runtime checkout was detached at `e491aaf5a466e613f0843c33d5b276bd1029dbb8`;
GitHub updates do not update it automatically. Historical submitted sources and
checksums remain in the private evidence archives; privacy edits to public wrappers
do not change what those completed jobs executed.

For a separately justified future reproduction, enter scheduler values locally:

```bash
read -r -p "Slurm account: " GEO_SLURM_ACCOUNT
read -r -p "Notification email: " GEO_SLURM_EMAIL
export GEO_SLURM_ACCOUNT GEO_SLURM_EMAIL
```

Supply these values through `sbatch --account` and `--mail-user`, with
`--mail-type=BEGIN,END,FAIL`. They are intentionally absent from batch directives.
Keep raw scheduler/runtime outputs and evidence archives private; publish only
reviewed scientific aggregates. Partition, QoS and resource requests below record
the experimental setup and remain subject to the user's authorized allocation.

## Historical collection step, November 18

The branch was refreshed at `2744d3f829ed4c2a6e88695a8d10882fe9d844a7`.
The only commit since the handoff updated Pascal's AI records. All seven other
visible branch heads were ancestors; no open PRs or newer full-study implementation
were found. This does not establish whether Jay has unpublished work.

Save `task5_collect_latest.sh` from this directory to `~/scratch/geocache/`
through the existing VS Code SSH connection. Run this single command on the PACE
login node, without sbatch:

```bash
bash ~/scratch/geocache/task5_collect_latest.sh
```

Return the terminal output and both files from `~/scratch/geocache/`:

- `task5-latest-7159893-7160156.tar.gz`
- `task5-latest-7159893-7160156.tar.gz.sha256`

This collects **existing** `ann-scale-7159893` and `vlm-pilot-7160156` evidence.
It includes the nested ANN build/serve reports, 170 NPZ files (42 exact, 126 ANN,
two reload references), query array and identity records, actual submitted scripts,
VLM code snapshots, all request/group/condition records, startup/settings/runtime
receipts, memory samples, server log and both job stdout logs. Supplemental small
historical setup/image/embedding receipts are included when present; missing ones
are listed explicitly. Saved ANN indexes, the full index, models, images and cache
contents are excluded and must remain on PACE.

The collector also captures `sacct` for both jobs, current personal `pace-quota`,
the user's queue, checkout HEAD and tracked checkout status. Each diagnostic has
a 30-second timeout; unavailable/failed diagnostics produce a warning and retained
status, not a claim that quota or scheduler completion was verified. Detached HEAD
is recorded as observed. It makes no fetch/checkout/environment changes and runs
no inference, benchmark, download or scheduler submission. Email directives apply
to future Slurm jobs; this collector is a login-node evidence operation.

Only known evidence directories are scanned. Files are capped at 16 MiB and total
payload at 100 MiB; symlinked evidence, changed files, missing required outputs and
existing archive/sidecar paths stop collection. It writes a per-file hash manifest,
verifies archive contents and writes the archive SHA256. Keep partial/existing output
and share the error if it stops. Creating this archive is not a scientific audit
or an off-PACE backup; the raw archive must be received and inspected first.

Local validation: eight fixture tests passed on Python 3.12.14, including shell
syntax/Python 3.9 grammar, actual output filenames, complete archive/manifest/hash
checks, original-file preservation, large-payload exclusion, missing-file/overwrite/
symlink/oversize guards and explicit failed quota diagnostics. Independent review
confirmed the producer layouts and found no blocker. These are transport tests,
not real PACE, FAISS, CUDA or numerical audit results.

Full-study scripts and measurements remain outstanding. The next implementation
stage follows the raw audit and quota review. [Code-review design notes](../../../docs/findings/task5-study-design-2026-11-18.md)
identify the historical YFCC depth-220 path, reusable full-index artifacts, timing
sample/repeat design and memory/cost boundaries. Those notes are proposals, not
executed measurements or validated full-build allocation requests. No extra generic
pilot or Task 4 accuracy rerun is indicated. Task 6 is excluded.

## Initial inventory status, November 18, 2026

Reviewed `pascal/task4-ai-log-2026-11-17` at
`3dc296ce33d63bad6912870659cdbf424c3575ea`, including AGENTS.md, README,
the team decision/progress documents, Jay's and Zixuan's AI logs, Pascal's linked
records, Task 2/3/4 evidence, and the existing ANN/G3 code and tests. All seven other
visible branch heads are ancestors of this head. No open PRs were found.

Jay's November 13 log documents the ANN batch wrapper, synthetic checks, 48 GB
smoke-memory correction and BLAS thread caps. It explicitly says it had not run
on PACE. No completed ANN or Task 5 systems reports were found in the inspected
tree. This cannot establish whether Jay has unpublished work. The confirmed
November 13 role assignment remains historical: Jay Tasks 5–6, Pascal Task 4.
Pascal now proposes helping with Task 5; this note does not assert team reassignment.

Task 4's four saved-retrieval/live-VLM accuracy jobs are complete and audited.
Their results, splits and policies remain frozen. This stage adds systems evidence;
it does not repeat those accuracy jobs. The archive holds raw predictions; the
GitHub audit is a summary. Neither archive nor PACE files were reopened in this
inventory-preparation session. See the [Task 4 audit](../../../docs/findings/task4-full-evaluation-2026-11-18.md).

## First action: read-only inventory

Download `task5_inventory.sh` and copy it, unchanged, to
`~/scratch/geocache/task5_inventory.sh` using the existing VS Code SSH connection.
This avoids changing the pinned Task 4 checkout just to inspect available resources.
Run one short command on the PACE login node:

```bash
bash ~/scratch/geocache/task5_inventory.sh
```

Return the terminal output for review. The script writes only stdout/stderr; it
does not submit jobs, activate/install environments, download files, change the
checkout, decode images, load ML packages or read the full index. It inspects:

- Checkout branch, HEAD and tracked status; personal quota, filesystem space and
  the current user's queue. `pace-quota` is documented in the supplied L14 PACE
  setup slides. A missing/failed quota command leaves quota unknown; `df` is not
  a substitute for personal quota.
- Standard G3 checkpoint/index/source paths, index metadata header, query CSVs,
  image filename matches and saved E/I/D array headers. Alternate handoff/result
  locations are scanned to a limited depth with output/directory caps.
- Separate G3, Task 4 CPU, client and VLM environment package metadata using their
  explicit Python interpreters. Cache output reports directory presence only.
- Existing ANN/Task 5 outputs, without claiming access to Jay's private account.

Missing files at a standard location do not establish that no copy exists elsewhere.
An E array must have 2,997 or 4,536 rows and 2,304 columns as appropriate, but shape
alone does not establish row alignment or numerical correctness. Presence, sizes
and headers are not checksum validation. Package versions are not import/CUDA
compatibility checks. Metadata row alignment, full hashes and offline model loading
belong in subsequent allocated preflight jobs. Do not run `setup.sbatch` as a
diagnostic: it installs packages and replaces `g3-code`.

## Inventory observed on PACE, November 18 at 09:26 EST

The supplied inventory stdout came from a PACE login node. This is
user-run evidence, not assistant access to PACE. The pinned checkout is clean for
tracked files and detached at e491aaf5a466e613f0843c33d5b276bd1029dbb8; the blank
branch-name output is expected. No active jobs were listed.

| Item | Observed evidence |
|---|---|
| Personal scratch quota | Checked privately at the time; account-specific capacity and usage are omitted. Not a host-RAM measurement. |
| Metadata and manifests | Readable 747,101,414-byte MP16 metadata; 2,997/4,536 unique query filenames in the two manifests. Full metadata/hash alignment was not rechecked. |
| Task 4 inputs | Preparation/calibration folders present. Staged image folders contain 2,997/4,536 direct files under data/task4-images-7147482; canonical G3 image folders absent. Existing staged images can be reused after filename/receipt checks. |
| Retrieval handoffs | Im2GPS3k D/I and all three YFCC D/I pairs found with expected (N,20) headers. These are neighbors/scores, not 2,304-dimensional query embeddings. |
| G3 prerequisites | g3.index, g3.pth, g3-code/utils/G3.py, canonical env interpreter, E_g3 arrays and canonical CLIP cache not found in checked locations. This is not an exhaustive account-wide search. |
| Existing Task 4 environments | CPU Python 3.9.23/NumPy 1.26.4/pandas 2.2.3; client additionally Pillow 11.3.0. Server Python 3.11.18/vLLM 0.11.2/Torch 2.9.0 metadata; no faiss-cpu in these environments. No import/GPU compatibility check occurred. |

### Next action: separate CPU G3 setup

Download `task5_g3_setup.sbatch` from this directory, upload it unchanged to
`~/scratch/geocache/`, then run the following short commands individually:

```bash
cd ~/scratch/geocache
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=BEGIN,END,FAIL task5_g3_setup.sbatch
```

The job requests cse/coc-cpu/coc-ice, four CPUs, 16 GB and one hour. This is a
resource request, not a measured runtime estimate. It creates the absent canonical
`env/` and `g3-code/` paths, using Python 3.9.23, the existing pinned G3 requirements
read from Git object e491aaf, and upstream G3 commit
b4e3acf7c0ac51221f21b7877fefb4826715c9e2. It does not change the checkout or Task 4
environments. Existing/partial target paths, including symlinks, cause it to stop.
Failed attempts retain their partial files for inspection; do not blindly rerun
or delete them.

The job runs pip dependency checks, imports the G3 class without constructing a
model, and checks tiny CPU FAISS/Torch operations. It records script/source hashes,
the actual submitted script, package and Conda manifests, timestamps and runtime
checks. Successful output ends with `TASK5 G3 CPU SETUP COMPLETE`.
Log: `~/scratch/geocache/task5-g3-setup-JOBID.out`; receipts:
`~/scratch/geocache/results/task5/g3-setup-JOBID/`.
Return the submission output, then the last 80 log lines after completion:

```bash
tail -n 80 ~/scratch/geocache/task5-g3-setup-JOBID.out
```

Replace JOBID with the actual submitted number. Local validation covered Bash
syntax, embedded Python 3.9 grammar, direct/source invocation guards and
existing-path/dangling-symlink preservation using a mocked git check. Installation,
package availability, CPU import checks, downloads and PACE execution remain
pending; these are not local test results.

After this passes, selectively stage only missing g3.index/g3.pth and CLIP assets.
Reuse existing metadata/manifests/images. Then verify G3 GPU execution on a small
image sample. Jay may have the saved `E_g3_im2gps3k.npy` and `E_g3_yfcc4k.npy`
arrays (about 69 MB combined float32 payload) with query-order/provenance evidence,
which would avoid regenerating all embeddings; fresh embedding timing still needs
a small GPU pilot. Do not run the original setup/download/search wrappers wholesale:
they can replace G3 source, repeat existing downloads or regenerate retrieval arrays.
No Task 4 accuracy rerun is needed.

## G3 CPU setup completed: job 7158725, November 18

Pascal supplied the setup log ending at 09:52:24 EST. It reports
`TASK5 G3 CPU SETUP COMPLETE`, no broken pip requirements, the expected
Python 3.9.23 / NumPy 1.26.4 / FAISS 1.13.0 / Torch 2.1.1+cu121 /
Transformers 4.42.0 / pandas 2.3.3 / Pillow 11.3.0 versions, successful G3 class
import, and successful tiny CPU FAISS and Torch/NumPy checks.

The epilog reports four CPUs, 16 GB requested and 00:07:01 walltime; its
`cput=00:28:04` is exactly four times walltime and is not evidence of measured
active CPU execution. Memory is reported as `10545768K`; it is setup-job accounting,
not model/index serving memory. GPU compatibility remains unverified, and no full
model or index was loaded. No repeat setup is indicated by this evidence. The
assistant has read the pasted log, not directly inspected the PACE environment
or its receipts.

### Next action: stage only the missing assets

Download `task5_stage_assets.sbatch` and upload it unchanged to
`~/scratch/geocache/`. Run these individually:

```bash
cd ~/scratch/geocache
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=BEGIN,END,FAIL task5_stage_assets.sbatch
```

This CPU-only job requests four CPUs, 16 GB and up to six hours (a time limit,
not a runtime estimate). It downloads only these assets:

| Asset | Pinned source | Destination |
|---|---|---|
| g3.index and g3.pth | Jia-py/G3-checkpoint, 12d886fc2a1e59b3b52821acee193084420409cc | data/g3/ |
| CLIP safetensors, configuration, image processor and tokenizer files (eight files) | openai/clip-vit-large-patch14, 32bd64288804d66eefd0ccbe215aa642df71cc41 | hf/hub/ |

The total is roughly 42 GB, with exact sizes obtained from pinned remote metadata
and written to receipts. G3 files download directly to their local directory,
avoiding a second full-index cache copy. Existing completed files are reused only
after streaming size/hash checks; mismatches stop the job without replacement.
Hugging Face partial-download files remain available for a later resume. Do not
delete them or resubmit blindly after an error; return the log for inspection.

The script uses the G3 environment, does not install packages, and does not touch
existing query manifests, metadata, images, retrieval arrays, calibration or Task 4
environments/results. It does not require repeating the gated MP16 metadata login.
It does not load a model or FAISS index, so the 16 GB allocation is for downloading
and streaming verification rather than holding the roughly 38 GB index in memory.

G3's upstream code requests CLIP using the default `main` revision. Downloading
only by commit SHA may leave that offline reference absent. The script creates
`refs/main` only if absent and only after verifying the pinned files; a conflicting
existing reference causes a stop. It then tests offline resolution of all eight
CLIP files. This is file-cache verification, not model construction or a CUDA test.

Progress is retained after each verified file. Logs are
`~/scratch/geocache/task5-assets-JOBID.out`; receipts are under
`results/task5/assets-JOBID/`:

- `plan.json`, the submitted script, expected G3 checksums and their input hashes;
- `verified-files.jsonl`, per-file source, revision, size, SHA-256, Hub identity and reuse status;
- `completion.json` and `completed.txt` only after all ten assets and offline CLIP resolution pass.

G3 SHA-256 values come from the pinned repository checksum manifest. CLIP files
are checked against the pinned Hub metadata identities (SHA-256 for large files,
Git blob SHA-1 for Git files), with SHA-256 also recorded for every file.
`download_and_verify_s` excludes the initial metadata request;
`asset_loop_wall_s` is the loop/offline-resolution duration after planning, not
full Slurm allocation or active CPU/GPU time. Neither is a serving benchmark.

After the job finishes, return the last 80 lines, replacing JOBID:

```bash
tail -n 80 ~/scratch/geocache/task5-assets-JOBID.out
```

Expected final marker: `TASK5 ASSET STAGING COMPLETE`. If it is absent or any error
appears, preserve outputs and share the log. After successful staging, the next
step is a small G3 GPU embedding pilot and then the CPU ANN pilot; saved E arrays
from Jay may reduce embedding regeneration if their provenance/order matches.
Task 4's four accuracy jobs remain complete.

Validation performed locally: Bash syntax, embedded Python 3.9 grammar,
direct/source guards, and a mocked ten-asset workflow including both identity
hash formats, verified reuse, per-file receipts, offline default-ref resolution,
corrupt-file/conflicting-ref/wrong-revision rejection and preservation of a Task 4
sentinel. The delegate's read-only review found no material blocker. Actual
Hugging Face/PACE downloads, large-file verification, scheduler execution and GPU
compatibility are pending. No real assets were downloaded for these local checks.

Reference checks: [pinned CLIP commit](https://huggingface.co/openai/clip-vit-large-patch14/commit/32bd64288804d66eefd0ccbe215aa642df71cc41),
[Hub download guide](https://huggingface.co/docs/huggingface_hub/main/guides/download),
and the [installed Hub v0.36.2 download implementation](https://github.com/huggingface/huggingface_hub/blob/v0.36.2/src/huggingface_hub/file_download.py).
The pinned package implementation, rather than newer API examples, governs this
script.

## Asset staging completed: job 7158886, November 18

Pascal supplied the complete short staging log, ending at 10:15:39 EST.
It reports all ten assets verified and offline CLIP cache resolution passed, then
`TASK5 ASSET STAGING COMPLETE`. The listed file sizes total 41,468,972,683 bytes.
The index and checkpoint hashes match the pinned repository checksums; the
reported CLIP hashes match the staged identities. This is user-run evidence.
The assistant has not directly inspected PACE files or the underlying receipts.

Slurm reports four CPUs, 16 GB requested, 00:08:44 walltime, memory 16786788K
and cput=00:34:56. CPU time again equals allocated CPUs times walltime; it is
not measured active CPU use. The memory figure is close to the requested limit
and is staging-job accounting, not a model/index serving-memory estimate.
The log has a completion marker and no shown error; no repeat staging is indicated.
No model, GPU inference or full index was loaded by this download job.

### Next action: small GPU embedding pilot

Download `task5_embed_pilot.sbatch`, upload unchanged to `~/scratch/geocache/`,
then run individually:

```bash
cd ~/scratch/geocache
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=BEGIN,END,FAIL task5_embed_pilot.sbatch
```

It requests one A40, four CPUs, 32 GB host RAM and 30 minutes. These are proposed
allocation limits, not measured requirements or a runtime promise. It uses the
separate G3 environment, offline staged files, and the first 64 Im2GPS3k manifest
rows. It reads `g3_search.py` from Git object e491aaf into its new output directory
and calls its existing `load_model` and `embed_batch` functions. The checkout and
existing results are unchanged. It loads the existing full G3 model, including
its text/location parameters, and does not load the 38 GB index or MP16 metadata.

The pilot verifies setup/package/staging receipts, hashes the model/processor files,
checks the default CLIP cache reference, verifies the query manifest/checkpoint
against pinned checksums, records image identities and checks the G3 class source
against its setup receipt. It records the other G3 Python source hashes. The
Task 4 image receipt is retained by hash; this pilot does not re-audit all images
or frozen retrieval/policy artifacts.

Settings: FP32, eval/no_grad, no autocast, four Torch threads, zero loader workers,
sequential blocking transfers, TF32 matmul off, cuDNN TF32 on and benchmark off.
Each batch size (1 and 8) receives two warmup batches before each of three measured
passes. Condition order alternates 1/8, 8/1, 1/8. No concurrency or prefetch.
File hashing warms the filesystem cache before measurement.

Each batch records CPU decode/RGB conversion/CLIP preprocessing/stack time,
host-to-device transfer, synchronized model time, device-to-host transfer and total
batch wall time. Validation, hashes and output writes are outside those timers.
Model construction/checkpoint load/device transfer are measured separately.
Synchronization adds overhead. Batch p50/p95 and amortized seconds per image are
reported separately; neither is a concurrent-throughput result or active GPU time.

Outputs are checked for shape (64,2304), float32, finite values and three unit-length
768-dimensional blocks. Repeats and batch sizes must agree with the first measured
batch-1 pass within atol=5e-5 and rtol=1e-4. A mismatch stops and retains evidence;
it is not silently accepted or used to modify frozen accuracy claims. The fixed
prefix is an instrumentation check, not representative accuracy or full-study timing.

Memory reports distinguish process-lifetime RSS high-water (Linux KiB) from Torch
allocated/reserved device bytes. Device peak counters reset after each warmup,
with the baseline recorded. They include the resident G3 model and are not total
device usage; allocator cache is cleared outside timing before each warmup.
The model-load receipt includes its own peak-memory observation.

Log: `~/scratch/geocache/task5-embed-pilot-JOBID.out`. New output directory:
`results/task5/embed-pilot-JOBID/`. It retains the submitted script, pinned embedding
source, runtime/provenance/selection JSON, model-load receipt, incremental
`batches.jsonl` and `conditions.jsonl`, and `E_g3_im2gps3k_pilot.npy`.
The 64-row embedding sample is for the subsequent CPU ANN pilot and does not
replace full query embeddings. `summary.json` and `completed.txt` indicate success.

After completion, return (replace JOBID):

```bash
tail -n 80 ~/scratch/geocache/task5-embed-pilot-JOBID.out
```

Expected marker: `TASK5 EMBEDDING PILOT COMPLETE`. Keep partial outputs if it fails.
After a successful GPU pilot, prepare the small CPU ANN pilot and measure actual
source-index load/build memory before scaling. No full sweep or Task 4 rerun yet.

Local checks: Bash syntax, Python 3.9 grammar, direct/source invocation guards,
and synthetic image/tensor checks of sequential timing boundaries, synchronization,
normalization/invalid-vector checks, receipt no-overwrite and image preservation.
A read-only delegate review identified the need to recheck CLIP's default reference;
that guard was added. These checks do not run the actual G3 model or CUDA. PACE
execution and real GPU compatibility are pending.

## GPU embedding pilot passed: job 7159137, November 18

Pascal supplied the log for the A40 run, 10:50:17–10:53:11 EST. It reports all six
conditions passed, finite (64,2304) outputs, three unit-length blocks and batch
consistency, ending with `TASK5 EMBEDDING PILOT COMPLETE`. G3's separate environment
has now demonstrated offline model loading and GPU inference on this sample.
The TypedStorage deprecation warning did not prevent completion. No rerun indicated.

| Observation from supplied log | Batch 1 | Batch 8 |
|---|---:|---:|
| Mean measured embedding wall time per image, all 3 passes | 31.008 ms | 26.105 ms (amortized) |
| Individual pass median batch wall times | 30.606–30.808 ms | 209.536–211.420 ms |
| Peak Torch allocated device memory during measured passes | 1.674 GiB | 1.785 GiB |
| Peak Torch reserved device memory during measured passes | 1.699 GiB | 1.857 GiB |

Per-image means are the sum of the three 64-image pass times divided by 192.
They include preprocessing/transfers and exclude validation, file writes and startup.
The batch-8 amortized value is not the response latency of an individual request.
Largest batch-vs-reference absolute embedding difference was 1.8798746168613434e-6.
Process-lifetime peak RSS in condition records was 4,271,792 KiB (4.074 GiB).

Slurm reports one A40, four CPUs, 32 GB requested, 174 seconds allocation walltime,
memory 5292956K and cput 696 seconds. These are separate job-level measurements;
allocated GPU time is not active inference time, and the CPU figure equals four
times walltime. GPU: NVIDIA A40, 46068 MiB, driver 615.71.09. No full-system cost,
savings, h*, full-study batch curve or new geolocation accuracy is established.

The assistant inspected pasted stdout, not PACE files or per-batch/model-load
receipts. The CPU pilot below checks the saved embedding hash and row identities
against the pilot receipts before using them.

### Next action: exact/HNSW/IVF-PQ CPU pilot

Download `task5_ann_pilot.sbatch`, upload unchanged to `~/scratch/geocache/`, then:

```bash
cd ~/scratch/geocache
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=BEGIN,END,FAIL task5_ann_pilot.sbatch
```

One CPU-only job requests four CPUs, 64 GB RAM and one hour. These are unverified
allocation limits, not a runtime forecast. It runs HNSW and IVF-PQ in separate,
sequential Python processes, reusing the 64 query embeddings from job 7159137.
Each process loads the full 4,122,119-vector source but builds on only its first
10,000 rows. The full roughly 38 GB source load is why this small pilot still
requests substantial RAM. It does not build either ANN index on the full corpus.

The helper reads the existing `ann.py` from Git object e491aaf and calls its
`build`/`recall_at_k` functions. Existing wrappers/code, checkout, images,
retrieval arrays, policies and results remain unchanged. FAISS uses four OpenMP
threads; BLAS threads are capped at one. Exact inner-product semantics and original
prefix row IDs are preserved, with no vector normalization or PQ reranking.

Settings: HNSW M=32 / efConstruction=100, efSearch=32/128; IVF-PQ nlist=32, pq_m=96,
nbits=8, training=10,000 source-prefix vectors, nprobe=1/8/32. Seed 20261118 is recorded
but does not guarantee bitwise multithreaded HNSW reproducibility. Evaluation query
vectors/labels are not used for training. Exact and ANN search use batch sizes 1/8,
two warmups per condition and three measured passes. Exact references use matching
batch shapes. Search timers exclude validation and output writes.

Preflight streams the full source hash once, verifies the query hash/shape/unit
blocks and selected row order, and saves input identities. Each child then checks
the source size/mtime, exact type, metric, dimension and full row count. It verifies
the exact 10k prefix against reconstructed source vectors, records source-load and
exact/ANN build phases, and saves each built ANN index before search sweeps.
Training time is included in build time; do not add it again. Serialization and
reload verification are separate. The source hash warms storage cache, so subsequent
load time is not a cold-storage measurement.

Output: `results/task5/ann-pilot-JOBID/`, with runtime/input/selection receipts,
submitted script, pinned ANN source and a copy of the small query array.
Subdirectories `hnsw/` and `ivfpq/` retain phase/batch/condition JSONL, per-repeat
scores/IDs, serialized index+hash and final summary. A timeout/failure preserves
earlier evidence. Reusing the output directory is rejected.

Recall@20 measures set overlap on the same 10k corpus; missing -1 slots are counted.
Low recall or non-monotonic recall does not by itself mean the software failed.
IVF-PQ remains lossy even when all 32 lists are searched. Ties/numerical differences
can affect overlap. These are unfiltered neighbor comparisons, not geolocation
accuracy or YFCC photographer-filtered results. Changing retrieval for a future
accuracy claim still requires appropriate calibration/evaluation.

Current and peak process RSS include the full source, exact prefix, ANN/training
and reload, not isolated ANN memory. Serialized bytes are storage measurements.
Separate processes avoid carrying the previous algorithm's lifetime memory peak,
but do not make CPU/filesystem cache state identical. Small-prefix performance
cannot establish full-build time, full-corpus recall or full-index RAM needs.

After completion, replace JOBID and return:

```bash
tail -n 80 ~/scratch/geocache/task5-ann-pilot-JOBID.out
```

Expected final marker: `TASK5 ANN PILOT COMPLETE`, following both
`ANN KIND COMPLETE: hnsw` and `ANN KIND COMPLETE: ivfpq`.
Then review resource use/recall and preserve the pilot receipts before preparing
larger builds and the remaining component/batch-size study. No full-sweep command yet.

Local validation: Bash syntax, Python 3.9 grammar and direct/source guards passed.
With actual FAISS 1.13.0 / NumPy 1.26.4 on local Python 3.12.14, a synthetic 512 × 2304 source,
256-vector prefix and 64 queries exercised complete preflight and both algorithm
paths (smaller nlist/nbits for the fixture). Checks covered matching-batch exact
references, per-repeat outputs, index serialization/reload, hash verification,
input preservation, unused outputs, query corruption, invalid IDs and missing
exact neighbors. Missing/duplicate ANN IDs correctly reduce recall. This is API
and workflow verification, not a PACE/full-size benchmark; the production Python 3.9
environment guard was not exercised by the local 3.12 test. Read-only delegate
review found no blocking defect. Actual CPU pilot execution subsequently passed in job 7159594, as recorded below.

## CPU ANN pilot passed: job 7159594, November 18

Pascal supplied stdout ending with both algorithm completion markers and
`TASK5 ANN PILOT COMPLETE`. The full source loaded as `IndexFlatIP`, with
4,122,119 rows and 2,304 dimensions. Both ANN indexes were built and searched on
the **first 10,000 source rows**, using 64 saved query embeddings. All reported
conditions returned complete neighbor slots, agreed across repeated searches,
and passed saved-index reload checks. No repeat of this pilot is indicated.

| Setting | Recall@20 | Mean serial search, ms/query | Batch-8 amortized search, ms/query |
|---|---:|---:|---:|
| Exact (HNSW process) | Reference | 6.716 | 2.184 |
| HNSW efSearch=32 | 96.09% | 0.299 | 0.092 |
| HNSW efSearch=128 | 99.84% | 0.790 | 0.232 |
| Exact (IVF-PQ process) | Reference | 6.653 | 2.207 |
| IVF-PQ nprobe=1 | 47.73% | 0.143 | 0.038 |
| IVF-PQ nprobe=8 | 62.89% | 0.295 | 0.082 |
| IVF-PQ nprobe=32 | 63.13% | 0.684 | 0.168 |

Recall is same-prefix neighbor-set overlap, not geolocation accuracy. The three
repeats reuse the same 64 queries. Batch-8 values divide total batch time by images;
they are not individual response latency. At nprobe=32, all 32 lists are searched,
but lossy PQ scoring remains. Increasing probing alone cannot remove quantization
error. This is a successful operational check without a minimum-recall pass rule.

HNSW build: 1.506 s; saved storage: 94,881,698 bytes. IVF-PQ build: 8.103 s,
**including** 7.559 s training; saved storage: 3,694,644 bytes. Source loads:
16.168/15.183 s, after a 29.265 s hash scan that warmed the filesystem cache.
Source-inclusive process peak RSS: 38,282,809,344 / 38,313,611,264 bytes
(35.65/35.68 GiB); these are not isolated ANN serving memory measurements.
Instantaneous RSS and process-peak counters are separately sampled; preserve both.

Slurm reports four CPUs, 64 GB requested, 95 s walltime, cput 380 s and memory
39471544K, on coc-cpu / coc-ice. The node identifier is omitted; no GPU was allocated.
The cput figure equals allocated CPUs times walltime, not measured active CPU use.
Pasted stdout is the evidence available so far; raw receipts have not yet been
independently audited by the assistant. Full-corpus runtime, recall, resource needs,
the remaining component/batch sweep and costs/h* remain unmeasured.

### Next action: collect existing evidence, no benchmark

Download `task5_collect_pilots.sh` into `~/scratch/geocache/`, then run on the
login node (no sbatch):

```bash
bash ~/scratch/geocache/task5_collect_pilots.sh
```

Return `~/scratch/geocache/task5-pilots-7159137-7159594.tar.gz` and its
`.sha256` sidecar. The collector includes small results from setup 7158725,
staging 7158886, embedding 7159137 and ANN 7159594: submitted scripts, versions,
provenance, query embeddings, per-batch/condition records, scores/IDs, index
hashes/sizes and job logs. It adds read-only Slurm accounting, current quota and
checkout identity, recording unavailable diagnostics explicitly.

The collector scans only six known result directories, caps each file at 10 MiB
and total payload at 50 MiB, rejects missing required evidence and existing output,
writes a manifest and verifies archive contents without extraction. It excludes
model weights, images, full source and saved ANN index payloads; keep those on
PACE. Archive creation does not itself provide an off-PACE backup. The assistant
must receive and inspect the archive before claiming an independent audit.

Local checks: Bash syntax and Python 3.9 grammar; synthetic collection, contents/
manifest/checksum verification, large-index exclusion, source preservation and
existing-output/missing-input guards. Actual PACE collection remains pending.

Before larger runs, review the receipts and current quota, and measure build growth
if needed for allocation. Do not simply raise the pilot's PREFIX_N to the full
corpus: its separate exact prefix would duplicate another roughly 38 GB source.
A full-study helper should reuse the source as its exact baseline and measure
isolated ANN serving memory separately. No full-build command is supplied yet; prepare resource estimates and an appropriate
measurement helper first.

## Pilot archive audited; next 200k scaling measurement

The uploaded pilot archive and checksum passed the November 18 scoped audit.
All 110 manifest-listed payload hashes match; 42 saved search-result NPZs reproduce
all 30 ANN recall values, and search/embedding timing aggregates agree.
All four jobs have Slurm COMPLETED / 0:0 status. Scratch quota was checked privately.
See [findings](../../../docs/findings/task5-pilot-audit-2026-11-18.md) and
[audit JSON](../../../results/task5/pilot-audit-2026-11-18.json) for scope and limits.
No pilot needs repeating to recover these receipts.

### Run the 200,000-vector scaling job

Download `task5_ann_scale.sbatch` into `~/scratch/geocache/`, then run separately:

```bash
cd ~/scratch/geocache
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=BEGIN,END,FAIL task5_ann_scale.sbatch
```

This CPU-only job requests four CPUs, 64 GB and a one-hour limit. Supply the
private notification address at submission for BEGIN/END/FAIL mail. The limit is an allocation cap, not a
runtime forecast. It reuses the 64 embeddings from job 7159137; no GPU or repeated
Task 4 evaluation is needed. Outputs are exclusive at
`results/task5/ann-scale-JOBID/`, and partial evidence survives interruption.

The specific questions are build growth beyond the 10k corpus and ANN serving
memory when the full source is absent. The build process loads the source, builds
a 200k exact prefix, saves exact reference searches for each batch size and releases
that prefix before ANN construction. It saves the ANN index, build receipts and a
small serialization reference. A separate fresh serving process verifies and loads
only the saved ANN plus small evidence arrays; it checks the roundtrip and measures
ANN recall, search times and process memory. Serving RSS includes Python/libraries
and query/result arrays; it is not the pure index payload size. Exact timing remains
in the source-inclusive build process and is labeled accordingly.

| Setting | Value |
|---|---|
| Corpus/query sample | First 200,000 source vectors; same 64 Im2GPS3k queries |
| HNSW | M32, efConstruction100; efSearch32/128 |
| IVF-PQ | nlist256, m96, 8 bits, 50,000 sampled prefix training vectors; nprobe1/8/64/256 |
| Batches | 1,2,4,8,16,32,64; two warmups per condition; three measured passes |
| Threads | FAISS OpenMP4, BLAS1; hardware and CPU affinity recorded |

IVF settings change along with corpus size, so its build-time difference is not a
controlled corpus-only scaling comparison. Query labels are not used for training.
Batch64 yields only three measured batches; its percentiles are descriptive.
The run is a resource measurement with a small query sample, not the final
component/batch study or full-index recall benchmark. Small-prefix HNSW timing and
memory do not prove full-build requirements; transient vector-storage growth also
needs headroom. Future full-corpus code must avoid duplicating the exact source.

After completion, return (replace JOBID):

```bash
tail -n 80 ~/scratch/geocache/task5-ann-scale-JOBID.out
```

Expected final marker: `TASK5 ANN SCALE COMPLETE`. Both algorithms have separate
`build/` and `serve/` receipts, saved neighbor arrays, per-batch/condition JSONL,
indexes and hashes. The earlier pilot collector targets only the four earlier jobs;
keep the new scaling outputs for subsequent collection.

Local verification used actual FAISS1.13.0/NumPy1.26.4 on Python3.12, with a synthetic
512×2304 source, 256-row prefix and 64 queries and reduced IVF training settings.
Preflight, separate-process build/serve, all seven batches, 42 ANN conditions,
126 ANN NPZ recall recomputations, index roundtrip/hash, source preservation,
existing-output rejection and corrupted-index rejection passed. Serving also
succeeded with the fixture's full source moved aside, confirming no source load
on that path. Bash syntax, Python3.9 grammar and direct/source/no-Slurm guards passed.
These checks do not execute the production Python3.9 guard or the 200k PACE job.

## ANN scaling run completed: job 7159893

Pascal supplied the final 80 stdout lines on November 18. Both build/serve paths
and `TASK5 ANN SCALE COMPLETE` are present. This is a review of supplied stdout,
not yet an independent audit of the complete receipts/NPZ files or scheduler status.
The earlier HNSW exact-reference and preflight lines are outside this excerpt.
The [machine-readable summary](../../../results/task5/ann-scale-7159893-summary.json)
records the attachment hash, visible measurements and limitations.

The 200,000-vector prefix/64-query run completed in 459 seconds with four CPUs
and 64G requested. The epilog reports 41,950,752K memory (about 40.01 GiB if K means
KiB). All 42 visible ANN conditions cover batches 1/2/4/8/16/32/64 and three passes,
with no missing neighbor slots or inconsistent repeated IDs.

| Index | Build seconds | Serialized bytes | Maximum observed serving RSS | Best measured recall@20 |
|---|---:|---:|---:|---:|
| HNSW M32, efConstruction100 | 73.50 | 1,897,622,370 | 1.811 GiB | 99.21875%, efSearch128 |
| IVF-PQ nlist256, m96, 8 bits | 28.48 | 25,520,820 | 70.656 MiB | 50.546875%, nprobe64/256 |

IVF training (15.73 s) is already included in build time; do not add it again.
Serving RSS comes from a fresh process without the full source index, but includes
Python/libraries/query arrays. Build memory includes the roughly 38 GB source.
Current RSS and the process peak counter use different observations and are
retained separately. These recalls measure exact-neighbor agreement on the prefix,
not full-index recall or geolocation accuracy. Searching all IVF lists does not
eliminate PQ approximation. IVF settings also changed from the 10k pilot, so this
is not a size-only scaling comparison.

This run establishes that the prepared scaling job fits its allocation.
It does not establish full HNSW construction time, full IVF training requirements,
dollar costs, active CPU time or h*. The four-CPU allocation over 459 s is 0.51
allocated CPU-core-hours. No additional ANN pilot is planned unless a concrete
problem appears. Preserve its output directory and saved indexes for collection.

## Final planned pilot: VLM timing

`task5_vlm_pilot.sbatch` is the last planned pilot before full Task 5 measurements,
conditional on the results. It reuses the staged Qwen/Qwen3-VL-8B-Instruct model,
vLLM 0.11.2, separate Task 4 server/client environments, pinned request code and
the same 64 original Im2GPS3k images selected for embedding job 7159137.
It installs/downloads nothing and leaves the checkout and frozen Task 2–4 evidence
unchanged. It requires the completed embedding and ANN-scaling receipts.

Save the helper at `~/scratch/geocache/task5_vlm_pilot.sbatch`, then run individually:

```bash
cd ~/scratch/geocache
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=BEGIN,END,FAIL task5_vlm_pilot.sbatch
```

It requests one A40, eight CPUs, 48G RAM and a one-hour walltime cap; these are
allocation requests, not measured requirements or a runtime prediction.
BEGIN/END/FAIL notifications use the private address supplied at submission. Output goes to `results/task5/vlm-pilot-JOBID/`; existing output paths
are rejected. After completion, replace JOBID:

```bash
tail -n 80 ~/scratch/geocache/task5-vlm-pilot-JOBID.out
```

Expected final marker: `TASK5 VLM PILOT COMPLETE`. On failure, retain all outputs
and inspect them before any rerun.

The pilot caps concurrent client requests at 1, 8 or 64, with two passes in
opposite orders. Each condition processes the same 64 images: 384 measured
requests plus 73 separately labeled warmup requests. These are HTTP request groups,
**not literal GPU batches**: the server retains `max-num-seqs=12`, so groups of
64 can queue. There are only two measured groups of size 64; this is a feasibility
check rather than a stable tail-latency estimate.

The model identity, weights, client request profile, prompt, decoding settings and
normal server limits match the Task 4 setup. This timing regime explicitly
disables prefix caching and the multimodal processor cache, to avoid those caches
favoring repeated images. It is therefore a documented server-cache configuration
change, not a direct remeasurement of Task 4 job costs. Other runtime/model/file
cache state remains warm. See the
[vLLM 0.11.2 serving options](https://docs.vllm.ai/en/v0.11.2/cli/serve/).

Recorded boundaries:

- Request wall time includes image payload preparation, HTTP transport, server
  queueing/inference and response parsing. Payload preparation is also timed
  separately; subtracting it does not produce pure GPU inference time.
- Group wall time covers dispatch through all responses; divided by group size it
  yields amortized completion time, not individual request latency. Throughput
  includes every outcome, with valid-response throughput reported separately.
- Server startup, model/environment verification and warmups are recorded
  separately from measured groups. All consume allocation time.
- Nominal one-second telemetry samples device memory/utilization for the actual
  allocated CUDA GPU UUID, plus RSS of the launched server process tree. Sampled
  maxima can miss peaks; summed RSS can count shared pages repeatedly. Device
  memory is not Torch allocated/reserved memory, and utilization is not active
  GPU-hours. Client RSS is reported separately.
- Incremental request/group/condition records retain errors, retries, token counts
  and response status. Clean completion requires valid, single-attempt responses
  (including warmups), healthy server and complete memory sampling. A dead server
  leaves a partial failure summary; unknown/unobserved fields remain null.

Local verification passed on Python 3.12.14/Pillow 13.0.0 using actual fixture
images and mocked HTTP responses: 457 calls/149 groups, request-profile parity,
both condition orders/concurrency limits, timing aggregates, retained invalid
responses/retries/unknown tokens, dead-server partial summaries, image tampering,
source preservation and output-reuse rejection. Shell syntax, seven embedded
Python3.9 grammar blocks, direct/source guards, exact client/monitor embedding,
GPU UUID mapping/mismatch checks and process-tree/sampling fixtures also passed.
The CUDA UUID byte property was checked against upstream PyTorch v2.9.0
[`Module.cpp`](https://github.com/pytorch/pytorch/blob/v2.9.0/torch/csrc/cuda/Module.cpp).
These local checks do not execute the production Python3.9/3.11 environments,
vLLM, CUDA or the PACE job; those remain the purpose of this pilot.

After a clean result, proceed to full embedding/search/routing/VLM measurements,
full-index HNSW/IVF-PQ benchmarking and explicit allocation/amortization analysis.
No additional ANN or embedding pilot is currently planned.

## VLM timing pilot passed: job 7160156, November 18

The supplied stdout reports successful preflight/model-environment verification,
server readiness, all six conditions, client completion and final
`TASK5 VLM PILOT COMPLETE`. All 384 measured responses are valid, with no retries,
384 attempts and146 measured groups. All 515 GPU/server telemetry samples succeeded.
The matching helper requires73 valid single-attempt warmups before completion;
their detailed records and actual submitted-script identity still need collection.
This is stdout review plus arithmetic verification, not an independent raw audit
or a claim of verified Slurm exit status.

| Client concurrency cap | Pooled req/s | Amortized group s/request | Per-pass request median range |
|---|---:|---:|---:|
| 1 | 0.8693 | 1.1504 | 1.1167–1.1175s |
| 8 | 3.1001 | 0.3226 | 2.3845–2.3868s |
| 64 | 3.8126 | 0.2623 | 10.2781–10.2895s |

Rates use128 requests divided by the two passes' combined group wall time; per-pass
percentiles are not pooled percentiles. Higher concurrency improves throughput but
increases individual response latency. HTTP group 64 is not a literal 64-image GPU
batch: the server retains max-num-seqs=12. Only two measured groups of 64 exist.

Reported walltime 681 s (11m21s), one A40/eight CPUs/48G requested; 0.189167 allocated
A40-hours and1.513333 allocated CPU-core-hours. Reported cput 5448 s equals 8×walltime,
not measured active CPU. Printed prolog/epilog span 679 s; retain both boundaries and
verify scheduler accounting from sacct. Measured group wall sum 222.111083 s excludes
warmups/healthchecks/startup and is not whole-job cost. Startup needs its own receipt.

Sampled maximum GPU device memory 40,431 MiB (39.483GiB), server-tree RSS sum 6.164 GiB,
client lifetime peak 728.613 MiB. Server RSS can double-count shared pages; device
memory is not Torch allocated/reserved memory or active GPU time. Overall samples
cover startup and serving, so do not assign the maximum to one concurrency level.
Slurm host memory 9138000K (~8.715GiB if KiB) has a different boundary.

Sources: [supplied stdout](../../../results/task5/vlm-pilot-7160156-stdout.txt),
[derived summary](../../../results/task5/vlm-pilot-7160156-summary.json).
The cache controls and timing boundaries described above remain applicable.
No full-index performance, final workload curve, new accuracy, dollar savings or
numerical h* is established. No repeat or extra generic pilot is indicated.

Pascal requested a new Work conversation for full measurements. Follow the
[full Task 5 handoff](../../../docs/findings/task5-full-measurement-handoff-2026-11-18.md).
First collect/audit existing jobs 7159893/7160156 and refresh quota; that is evidence
preservation, not another benchmark. Then prepare the full-study helpers.
The old collector only covers the earlier four jobs.

## Pilot sequence after reviewing the inventory

The GPU and CPU pilots have passed as recorded above. Their detailed evidence
has passed the scoped archive audit above. The 200k resource run passed the stdout review above; detailed receipt audit remains pending. The final VLM timing pilot passed in job 7160156 as recorded above. Full-study settings remain proposals. Reconcile any additional reports or
unpublished work Jay shares before filling missing evidence.

1. Small G3 GPU pilot: completed in job 7159137; reuse its 64 saved query embeddings.
   Batch 1/8 consistency and G3/A40 execution passed. Broader batch/component
   measurements remain outstanding.
2. CPU preflight: passed in job 7159594: `IndexFlatIP`, 2,304 dimensions,
   4,122,119 rows. The helper verified source/query identities; the archived 10k pilot receipts passed the scoped audit above.
3. Small ANN pilot: completed in job 7159594, using a 10,000-vector prefix and
   the 64 saved Im2GPS3k pilot queries, one algorithm at a time. Executed HNSW M=32, efConstruction=100,
   efSearch=32/128; IVF-PQ nlist=32, pq_m=96, nbits=8, training=10,000 index
   vectors, nprobe=1/8/32. Use fresh output paths, scheduler accounting and
   retained progress. The dedicated `task5_ann_pilot.sbatch` above implements this
   pilot; the older `ann.sbatch smoke` uses 200,000 vectors.
4. The existing reader loads the whole roughly 38 GB source index even for a small
   prefix. The completed 64 GB allocation sufficed for the 10k pilot. The dedicated
   200k helper above now measures build growth and standalone ANN serving memory;
   it passed in job 7159893 as recorded above. Prefix results do not predict full HNSW build
   time or full-corpus recall.
5. Final planned VLM timing pilot: passed in job 7160156 with the verified Task 4 request profile,
   Qwen3-VL-8B-Instruct, separate server/client environments and explicit timing-study cache controls.
6. After relevant pilot checks, prepare batches 1,2,4,8,16,32,64 and full-index ANN
   sweeps. Existing 128 GB HNSW / 64 GB IVF-PQ / eight-hour requests remain
   estimates. Review measured memory, storage and runtime before full allocation.
   No full-build submission command is supplied at this stage.

## Measurement gaps to fill before the full study

`analysis/ann_benchmark.py` and `geocache/index/ann.py` already measure train/build
seconds, serialized index bytes, process peak RSS, exact-search timing and ANN
neighbor recall. They preserve source row order and train IVF-PQ on index vectors.

| Required addition | Reason |
|---|---|
| Explicit batch sweep and repeated samples | Current timing covers one all-query batch plus 20 serial requests. |
| Saved reusable indexes and incremental reports | Current invocation rebuilds; its report is written after serialization and can be lost on timeout/quota failure. |
| Load, build, write and serving-phase measurements | Current `build_s` excludes source load/write; peak RSS combines source, exact baseline, ANN and training. |
| Embedding, metadata/filtering/router and VLM measurements | Existing ANN code only covers search/build. Include image preprocessing/transfers in explicitly named boundaries. |
| Provenance and accounting | Record code/input identities, hardware, package versions, threads, allocation, job IDs, setup time, warmups, repeats and failures. |
| Saved ANN scores/IDs and matched filtering | Recall@20 on unfiltered neighbors does not validate the YFCC photographer-excluded path. |

Keep per-request latency (including p50/p95), batch completion time, throughput and
amortized time per query as distinct fields. Record warm/cold setup separately and
synchronize asynchronous GPU work at timer boundaries. Report OOM/failure at a
batch size rather than silently dropping it. Separate process RSS, accelerator
allocated/reserved memory and vLLM server memory. Timing should include the actual
YFCC deeper-search/filtering path; top-20 unfiltered latency cannot stand in for it.

The ANN experiment remains separate from frozen accuracy results. If ANN changes
retrieval settings, new calibration/evaluation is required before new GeoCache
accuracy claims. Test-label tuning of the frozen policy is not part of Task 5.

## Cost/allocation basis and break-even

First report resource use as allocated GPU-hours, CPU-core-hours and memory/storage
requirements, with setup/build and serving separated. Allocated GPU time is not
active GPU time. If dollars are reported, state the dated rates and what each rate
includes; do not double-count CPUs bundled with a GPU rate or assume PACE is a
priced cloud service. Without rates, retain resource quantities separately rather
than adding unlike CPU/GPU seconds into a scalar cost.

For a stated common cost unit and a matched serial regime, let R be mean per-query
embedding + search + lookup/filtering/router cost, V the assumed identical VLM
cost for baseline and escalated requests, h retrieval coverage, and ΔF incremental
setup/build cost relative to always-VLM over N served queries. Then:

`C_GeoCache = R + (1-h)V + F_GeoCache/N`

`C_alwaysVLM = V + F_alwaysVLM/N`

`h* = (R + ΔF/N) / V`, for V > 0; savings require h > h*.

This simplification requires equal per-request VLM cost and comparable allocation/
batching assumptions. If escalated requests cost differently or concurrency changes
utilization, calculate workload totals directly with conditional VLM measurements;
do not force those data into this scalar formula. Show amortization over explicit
request counts N, index rebuild frequency and session startup frequency. Use the
saved policy coverage only with its unchanged retrieval path. The observed 19.15%
and 8.62% coverages are not measured savings; no numerical h* is established yet.

## Validation of the inventory helper

Local checks use synthetic/missing-input fixtures, not PACE. Bash syntax and embedded
Python 3.9 grammar are checked. Fixture runs cover file/header reporting, missing
images, malformed/truncated array headers, malformed CSVs, unreadable text encoding,
missing roots and no content/file additions under the inspected fixture. Environment
metadata is checked with an existing local interpreter. These checks do not establish
G3 runtime compatibility, PACE quota, real file integrity or benchmark results.

AI assistance is recorded in [Pascal's interactions](../../../docs/ai-log/pascal-bermeo.md)
and linked code/revision records under session PB-2026-11-18-01.

