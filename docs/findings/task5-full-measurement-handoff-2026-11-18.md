# Task 5 full-measurement handoff — November 18, 2026

Historical handoff retained with private contact, account and system values
redacted. Its November 18 plans and pending statuses were superseded by the
[completed Task 5 study](task5-full-study-2026-11-19.md) and
[Task 6 evaluation](task6-evaluation-2026-11-19.md). Start with those findings and
the [current operational navigation](../../scripts/pace/task5/README.md).
Do not execute the historical next actions below as a new request, reinstall
verified environments, or rerun completed measurements.

At this handoff, the planned pilots had passed and full measurements were next.
The following sections preserve that historical context and the verified settings.

## Repository, responsibility and records

- Repository: https://github.com/pascalbermeo/GeoCache
- Working branch: `pascal/task4-ai-log-2026-11-17`. Refresh before changes; reuse it.
  Do not merge into main without Pascal's instruction.
- Handoff review began at `55a98c978888f081b65bc875252a875e2dfd70d2`; this document
  and the latest result summaries are subsequent additions on that branch.
- Read `AGENTS.md`, relevant code/configuration, `scripts/pace/task5/README.md`,
  `docs/ai-log/README.md` and current team progress/AI logs. Older November 13
  README/decision-record passages predate Tasks 2–4 completion and the verified
  Qwen3-VL setup; do not restore Qwen2.5 or assume those packages are still empty.
- Jay historically owned Tasks 5–6. Pascal was helping; this did not reassign ownership.
  Earlier repository checks found ANN scaffolding and synthetic tests, no completed
  Task 5 runs from Jay. Refresh visible work before implementing; unpublished work
  remains unknown. Do not infer reassignment or send a teammate message without
  Pascal's instruction. Task 6 is not the current scope.
- Maintain Pascal's interactions, code contributions and revisions:
  `docs/ai-log/pascal-bermeo.md`,
  `docs/ai-log/pascal-bermeo/code-contributions.md`,
  `docs/ai-log/pascal-bermeo/revisions.md`.
  This conversation is session PB-2026-11-18-01, with the exact-exchange appendix
  `docs/ai-log/pascal-bermeo/task5-inventory-conversation-2026-11-18.md`.
  Record every new interaction, actual changes/checks/publication and draft
  helpfulness; preserve earlier entries and teammates' attribution.

## PACE and reusable inputs

No assistant has direct PACE access. Pascal runs supplied short individual commands
or saved scripts through VS Code SSH. Avoid long terminal pastes. For a justified
future run, supply private account/email through local `sbatch --account` and
`--mail-user` options with `--mail-type=BEGIN,END,FAIL`; do not hardcode recipients.

Project root `~/scratch/geocache`; its account-specific physical path is omitted.
The checkout is `code/`, last inventoried clean
for tracked files and detached at `e491aaf5a466e613f0843c33d5b276bd1029dbb8`.
Recent helper scripts read pinned code using git show into their output directories;
publishing to GitHub has not updated that checkout. Inspect before changing it.

| Input/environment | Existing location or identity |
|---|---|
| Full exact source | `data/g3/g3.index`, IndexFlatIP, 4,122,119 × 2,304, 37,989,448,749 bytes |
| Index SHA256 | e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861 |
| G3 weights/code | `data/g3/g3.pth`, `g3-code/`; verified by setup/staging/pilot receipts |
| CLIP | Pinned openai/clip-vit-large-patch14 cached under `hf/hub/`; offline resolution verified |
| Full metadata | `data/mp16pro/metadata/MP16_Pro_filtered.csv`; preserve row identity |
| Query manifests | `data/g3/im2gps3k_places365.csv` (2,997), `data/g3/yfcc4k_places365.csv` (4,536) |
| Images | `data/task4-images-7147482/im2gps3k/`, `data/task4-images-7147482/yfcc4k/` |
| G3/ANN environment | `env/`: Python3.9.23, NumPy1.26.4, FAISS1.13.0, Torch2.1.1+cu121, Transformers4.42.0, Pillow11.3.0 |
| VLM client | `task4-client/env/`: Python3.9.23, NumPy1.26.4, pandas2.2.3, Pillow11.3.0 |
| VLM server | `task4-vlm/env/`: Python3.11.18, vLLM0.11.2, Torch2.9.0, Transformers4.57.3; verify exact setup receipt |
| Staged VLM | `task4-vlm/model/`, Qwen/Qwen3-VL-8B-Instruct, revision0c351dd01ed87e9c1b53cbc748cba10e6187ff3b |
| Saved pilot embeddings | `results/task5/embed-pilot-7159137/E_g3_im2gps3k_pilot.npy`, float32 (64,2304), three unit blocks |
| Prior retrieval arrays | Im2GPS3k under `data/handoffs/im2gps3k/`; YFCC variants under `data/handoffs/yfcc4k/g3_yfcc4k_DI_2026-11-10/` |

Full E arrays for 2,997/4,536 queries were absent at checked paths in the initial
inventory. Only the 64-row pilot E is currently verified. Obtain aligned E arrays
from Jay if available, or generate/save full arrays once in new Task 5 outputs.
D/I neighbor arrays are not embeddings. Reuse staged images/models and existing
successful setups; do not rerun old download/setup/search wrappers wholesale.

Account-specific quota and usage were checked privately and are omitted here.
Before any justified new run, refresh quota and active jobs; filesystem `df` does not establish
personal quota or host RAM. Full HNSW storage and transient build memory need headroom.

## Frozen completed work

Tasks 2 and 3 evidence is under `results/task2/`, `results/task3/`.
Task 4 full saved-retrieval plus live-VLM evaluation is complete and audited:
jobs 7152616–7152619, respectively Im2GPS3k (2,997) and YFCC unfiltered,
own-image-removed, photographer-removed (4,536 each), total 16,605 records,
no VLM failures/retries/unresolved answers.

Preserve splits, cutoffs, policies and results. No repeat of those four accuracy jobs
is needed. Full raw predictions are in `task4-full-7152616-7152619.tar.gz`, saved
in ChatGPT Library; GitHub summary:
`docs/findings/task4-full-evaluation-2026-11-18.md` and
`results/task4/full-evaluation-audit-2026-11-18.json`.
Task 4 did not measure fresh embedding/search, full-system cost/savings or h*.
Its 19.15% Im2GPS3k and 8.62% photographer-removed YFCC retrieval coverage is not
measured cost savings.

## Completed Task 5 preparation and pilots

| Job | Work | Evidence status |
|---|---|---|
| 7158725 | Separate G3 CPU environment/setup | Passed; archived scoped audit |
| 7158886 | G3 index/weights and offline CLIP assets | Passed; archived scoped audit |
| 7159137 | A40 G3 embedding, 64 images, batches 1/8 | Passed; archived scoped audit |
| 7159594 | Exact/HNSW/IVF-PQ on a 10k prefix, 64 queries | Passed; archived scoped audit |
| 7159893 | 200k ANN scaling, batches 1/2/4/8/16/32/64, separate build/serve processes | Stdout reviewed; detailed receipts still to collect/audit |
| 7160156 | A40 VLM timing, client concurrency 1/8/64 | Stdout reviewed; detailed receipts still to collect/audit |

The first four jobs' `task5-pilots-7159137-7159594.tar.gz` and `.sha256` are saved
in ChatGPT Library. Archive SHA256:
`b8353c55c6a6ffcefe9ac215680b1384072fd2120e408c92387ec042d34dcb47`.
All 110 manifest payloads and42 NPZ files passed the scoped audit; see
`docs/findings/task5-pilot-audit-2026-11-18.md` and
`results/task5/pilot-audit-2026-11-18.json`. Large model/image/index payloads are
not included in this small evidence archive.

The 200k run finished in459 s on 4 CPUs/64G. HNSW M=32/efConstruction=100 built in 73.50 s,
stored 1,897,622,370 bytes, serving RSS≈1.811GiB, best recall@20=99.21875% at efSearch=128.
IVF-PQ nlist=256/m=96/8 bits/train=50k built in 28.48 s including 15.73 s training,
stored 25,520,820 bytes, serving RSS≈70.656MiB, best recall 50.546875% at nprobe=64/256.
These are prefix neighbor recalls, not full-index/geolocation accuracy.
IVF settings changed from 10k, so comparisons are not size-only scaling.
See `results/task5/ann-scale-7159893-summary.json`.

The final VLM pilot 7160156 passed all six conditions:384 measured responses, zero
invalid responses/retries,384 attempts,146 measured groups,515 successful memory samples.
The matching published helper requires73 additional valid single-attempt warmups
before reporting client completion; collect actual submitted code/receipts to verify
that chain. It uses64 unique images, two reversed passes, not a broad final workload.

| Client concurrency cap | Pooled throughput req/s | Amortized group s/request | Per-pass request median range |
|---|---:|---:|---:|
| 1 | 0.8693 | 1.1504 | 1.1167–1.1175s |
| 8 | 3.1001 | 0.3226 | 2.3845–2.3868s |
| 64 | 3.8126 | 0.2623 | 10.2781–10.2895s |

Pooled throughput is128 requests divided by combined group-wall time.
Concurrency improves throughput while increasing response latency; 0.2623s is not
the response time at concurrency 64. Only two measured groups of 64 exist.
These are HTTP concurrency caps, not GPU batches: server max-num-seqs=12.

Measured group wall totals 222.1111 s. Job allocation was681s (11m21s), giving
0.189167 allocated A40-hours and1.513333 allocated CPU-core-hours; reported cput is
exactly 8×walltime, not measured active CPU. Printed prolog/epilog span 679 s, a different
boundary; retain the 681 s accounting figure until sacct is collected.
Sampled device memory max 40,431 MiB (39.483GiB), server-tree RSS sum 6.164 GiB (shared
pages may be counted twice), client process-lifetime peak 728.613 MiB. These boundaries
differ; samples include startup+serving, and cannot identify a condition's peak alone.
Startup/warmup times must come from receipts, not subtracting 222.11 s from allocation.

VLM timing deliberately disabled prefix and multimodal processor caches; this
differs from original Task 4 server-cache settings. Other runtime/file state is warm.
Request profile, prompt/model/decoding settings were retained. Preserve and name
this timing regime when expanding it; do not silently mix it with Task4 job timing.
See `scripts/pace/task5/task5_vlm_pilot.sbatch`,
`results/task5/vlm-pilot-7160156-summary.json` and
`results/task5/vlm-pilot-7160156-stdout.txt`.

## Historical next actions at the November 18 handoff

1. Refresh the branch, instructions, relevant team work and code. Read this handoff
   and the Task 5 guide. No broad inventory/setup/pilot loop is needed.
2. Prepare a small evidence collector for **existing** directories
   `results/task5/ann-scale-7159893/` and `results/task5/vlm-pilot-7160156/`.
   Include submitted scripts, input/runtime/model receipts, startup/preflight,
   selections, JSON/JSONL, small exact/ANN NPZ arrays and their hashes, job/server
   logs, sacct state/exit/allocation/MaxRSS and current quota/checkout identity.
   Exclude large index/model/image/cache payloads; retain those on PACE.
   The old `task5_collect_pilots.sh` only collects the earlier four jobs.
   Have Pascal upload the new archive+SHA256 and audit raw aggregates/provenance.
   This is evidence preservation, not another benchmark/pilot; do not rerun inference.
3. Implement locally tested full-study helpers with explicit inputs/settings,
   unique outputs, incremental records and reusable saved artifacts. Give Pascal
   short submission commands. No full-study helper has been published yet.
4. Generate/reuse the full aligned query E arrays once. Measure fresh embedding
   phases at batches 1,2,4,8,16,32,64: decode/RGB/preprocess, transfers, synchronized
   model execution, total wall, startup and CPU/GPU memory. Preserve full array
   row identities and compare provenance/results to prior evidence; investigate
   any mismatch before linking new retrieval with frozen routing claims.
5. Benchmark exact/HNSW/IVF-PQ on **all 4,122,119 vectors**, with matched queries,
   metric/top-k/batch shapes and repeated conditions. Reuse the source as the exact
   baseline rather than copying a second full exact index. Build once per chosen
   configuration; save indexes/reference arrays and reuse them for search sweeps.
   Separate source load, training/build (training is included), serialization/load,
   and fresh-process serving memory/timing. Include full-query Im2GPS3k/YFCC
   recall/latency evaluation with explicit query/sample policy and adequate repeated
   batches, not just the64 pilot queries.
6. Time metadata lookup, own-image/photographer exclusion including deeper search,
   trust features and routing against frozen policies. Measure both the matched
   exact retrieval path used for cost interpretation and ANN experiments separately.
   ANN neighbor recall alone does not establish unchanged routing or accuracy.
7. Expand VLM timing to concurrency 1,2,4,8,16,32,64 with adequate fixed workload and
   repeats, clearly distinguishing actual server scheduling. Predeclare sample
   selection, warmups, order/cache regime and tokens/errors. For cost comparisons,
   measure matched always-VLM and escalated workloads or justify equal conditional
   cost; avoid multiplying overall mean VLM time by coverage without checking this.
   This is new systems measurement, not a repeat of the four Task 4 accuracy jobs.
8. Use measured allocation quantities and setup/build/serving boundaries to complete
   costs, amortization and h*. State CPU/GPU counts, RAM/storage and dated pricing
   basis if dollars are used; otherwise report resource quantities separately.
   Separate observed measurements from workload-cost scenarios. Model session startup,
   query count N, index rebuild frequency and dedicated/idle allocation consistently.
9. Finish with saved raw evidence/checksums, machine-readable results, reproducible
   scripts, tables/plots, findings, operational instructions and linked AI records.
   Reconcile Task 5 completion against every requested measurement before declaring done.

Inspect the original `scripts/pace/ann.sbatch`, `analysis/ann_benchmark.py`,
`geocache/index/ann.py` and `scripts/pace/README.md`, plus the newer Task 5 helpers.
The original benchmark lacks the complete batch/component/phase study.
Its full defaults are proposals: HNSW M32/efC100 with efSearch16–512; IVF-PQ
nlist4096/m96/8bits/train262144 with nprobe1–256. Existing 128G HNSW/64G IVF/eight-hour
requests are **unverified**, not proven safe from a 200k build. Review final settings,
vector-buffer growth, training/transient memory, storage, threads and checkpointing
before full jobs. No further pilot is planned unless a specific defect/resource
uncertainty actually requires one; explain any such need rather than silently
restarting preparation.

For a common cost unit and matched serial/equal-VLM-cost assumptions:
`h* = (R + ΔF/N) / V`, where R=embedding+search+lookup/filter/router cost per query,
V=VLM cost, ΔF=incremental fixed setup/build cost versus always-VLM, N=served queries.
If routed VLM costs or utilization differ, compare workload totals instead.
Do not combine CPU seconds with GPU seconds as if they were the same cost, confuse
concurrent throughput with serial latency, or equate allocation with active GPU time.
Changing retrieval/index settings requires calibration/evaluation before new GeoCache
accuracy claims. No measured savings or numerical h* is established yet.
