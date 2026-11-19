# Task 5: matched VLM timing

Current status: the [full Task 5 study](../../../docs/findings/task5-full-study-2026-11-19.md)
and [aggregate outputs](../../../results/task5/full-study/README.md) are complete.
See [Task 5 navigation](README.md) for local account/email configuration and the
[Task 6 evaluation](../../../docs/findings/task6-evaluation-2026-11-19.md) for subsequent analysis.
Submission/collection recipes below are retained for reproducibility, not a
request to repeat completed work. Preserve the verified separate environments,
saved arrays/indexes and original private execution receipts.

Status: job 7163423 completed and its returned archive passed integrity, source
and completeness checks plus independent numerical recomputation. Reproducible
exports and the explicit cost model are published in the completed study linked above.
This is Task 5 service-cost measurement. Task 6 is excluded. The completed
Task 4 accuracy results, policies and splits remain unchanged.

## Execution status and private evidence collection

Scoped accounting supplied November 18, 2026 reports job 7163423 completed in
03:31:06, with batch MaxRSS 6545284 KiB. The log contains
`TASK5 FULL VLM COMPLETE`. This establishes reported successful execution; the
returned evidence checks below separately address counts, timing and memory.
Slurm batch MaxRSS is a host-memory counter, not GPU memory.

The returned archive checksum and all 32 payload hashes match. Initial independent
counts find 26,740 measured and 4,064 warmup requests, 112 conditions and 12,478
memory samples. Request records report valid responses and one attempt each.
Condition order, group request totals and source identities passed initial checks.
Subsequent independent numerical checks on November 19 passed for all 7,824
groups, 112 conditions, 28 pooled workload summaries, 14 paired comparisons,
request/group membership and order, telemetry aggregates/phase joins and startup
intervals. A separate root recomputation confirmed all pooled group walls,
throughputs/amortization and paired denominators. Measured group walls total
11295.367567 seconds; the sampled GPU maximum is 41591 MiB (40.6162 GiB).
These are descriptive saved-evidence checks. Excluded image/model payload hashes
were not recomputed locally. A reproducible public export/report helper is still
needed. The subsequent exact audit confirms unchanged routing membership for
these nested 256-query VLM samples despite a full-population mismatch. Matched
sample cost assembly is supported; old full-population coverage and accuracy
must not be transferred to fresh retrieval or ANN configurations.
The collection below has completed; preserve the existing archive and do not
repeat it. Instructions remain for reproducibility.

Save [task5_collect_vlm_full.sh](task5_collect_vlm_full.sh) in the PACE project
root, outside the checkout. Run these short commands individually:

```bash
cd ~/scratch/geocache
```

```bash
bash task5_collect_vlm_full.sh 7163423
```

Upload `task5-vlm-full-7163423.tar.gz` and its `.sha256` sidecar privately.
The collector preserves original outputs and packages explicitly listed small
receipts, request/group/condition timings, selection/provenance, source snapshots,
startup/memory/health records, logs and fresh scoped accounting/quota. It excludes
model, image, index, environment and cache payloads. It does not run inference,
start a server, submit a job or update the checkout. Existing archives are never
overwritten. Raw archives/logs and personal account/system details stay out of
GitHub; publish only reviewed scientific exports and necessary settings.

The final marker precedes the wrapper's EXIT cleanup. There is no separate
shutdown event or duration: server/Slurm logs and post-job accounting preserve
the available evidence, but do not establish measured graceful-shutdown time.
Memory-monitor stopping is recorded separately before the final marker.
Collection checks completeness and transport consistency; separate numerical
checks are reported above. Completed cost analysis is linked from the current-status note.

All 16 local collector tests passed, covering exact archive/member hashes,
normalized headers, original preservation, source/selection/count corruption,
failed completion/health/accounting, excluded payloads, overwrite/symlink/size
guards, private failed diagnostics, Bash syntax and Python 3.9 grammar.
Accounting/quota and measurement records in those tests are synthetic fixtures.
Actual PACE collection was subsequently completed and checked as described above.
Independent review found no blocker in the collector.
If accounting/quota commands are unavailable, their diagnostics are preserved
and flagged for later review; a returned failed/nonzero job outcome stops collection.

## Original submission recipe — retain for reproducibility

Do not resubmit the completed job to collect evidence.

Save [task5_vlm_full.sbatch](task5_vlm_full.sbatch) in the PACE project root,
outside the checkout. Run these commands individually, replacing placeholders
locally and keeping their values out of the repository:

```bash
cd ~/scratch/geocache
```

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" task5_vlm_full.sbatch
```

The standalone script requests one A40, eight CPU cores, 48G RAM and a six-hour
**cap**, with BEGIN/END/FAIL notifications. The cap is an allocation limit, not
a runtime forecast. No embedding-job dependency is needed: this job uses images
and frozen Task 4 routing records already on PACE. Queue wait is unknown.

It installs/downloads nothing and does not update the detached checkout. It
reads the unchanged Task 2 VLM client from Git object
`e491aaf5a466e613f0843c33d5b276bd1029dbb8`, verifies source hashes, and embeds
the matching full-study client and memory monitor. Python 3.9 in
`task4-client/env/` and Python 3.11 in `task4-vlm/env/` remain separate.

## Frozen inputs and matched workload

The two primary Task 4 workloads supply routing decisions: Im2GPS3k and YFCC
photographer-removed. Exact records/manifest hashes, row order, full counts,
route/cutoff consistency and the image-staging receipt are checked before model
startup. Selected image hashes are recorded and checked again during execution.
No reference coordinates, route scores or dataset labels are sent to the VLM.

For each dataset, select the first 256 images under the same seed-20261118
SHA256 ordering used by the embedding stage: seed, dataset and filename,
separated by newlines, with a filename tie-break. Selection does not use labels
or routes. The escalated workload is the exact nested subset whose frozen route
is VLM; it is not independently resampled.

| Dataset / frozen policy | Baseline images | Escalated images | Sample retrieval coverage |
|---|---:|---:|---:|
| Im2GPS3k | 256 | 212 | 17.1875% |
| YFCC photographer-removed | 256 | 231 | 9.765625% |

These sample coverages differ from the full-dataset 19.15%/8.62% figures. The
primary comparison uses actual sample totals. Do not multiply the baseline VLM
mean by population coverage and call it measured full-system savings. A later
population projection requires explicit representativeness assumptions and
separately measured retrieval/routing costs.

The four workload lanes run at HTTP concurrency caps 1, 2, 4, 8, 16, 32, 64,
with four repeats and two warmup groups per condition. Predeclared rotated and
reversed condition/image orders reduce fixed order effects. There are 112
measured conditions, 26,740 measured requests and 4,064 warmup requests. The
512 unique baseline images are reused; repeated executions are not independent
new images. At cap 64, each baseline lane contributes 16 full measured groups;
each escalated lane contributes 12 full groups and four tails (20 or 39 images).
Full and partial groups remain distinguishable.

## Runtime and timing boundaries

The model remains Qwen/Qwen3-VL-8B-Instruct, revision
`0c351dd01ed87e9c1b53cbc748cba10e6187ff3b`, under verified vLLM 0.11.2 and
Torch 2.9.0. Server settings match the final timing pilot: bfloat16, context
4096, max-num-seqs 12, max-num-batched-tokens 8192, GPU-memory-utilization
0.86, eager execution, one image/no video, disabled prefix cache and zero
multimodal processor cache. This cache configuration differs from original
Task 4 accuracy runs. Client concurrency 64 includes queueing behind the server's
12-sequence limit; it is not GPU batch size 64.

The pinned Task 2 request profile preserves its prompt, image preparation,
temperature 0, max output tokens 96, seed 20261114 and structured coordinate
response. Image preparation uses EXIF transpose, RGB, maximum side 1024 and
JPEG quality 90. The existing retry policy remains; retries and invalid responses
are retained and prevent a clean timing completion.

Request latency includes payload preparation, HTTP, server queueing/generation
and parsing. Payload preparation is also timed separately; subtracting it does
not yield pure GPU time. A closed group starts before dispatch and ends after
all requests finish. Its timer includes dispatch/client work but excludes the
between-group health check and record writes. Report request latency, group
completion time, pooled throughput (requests / sum of group walls) and amortized
group wall per request separately. Summed overlapping request/preparation times
are not group elapsed time. This is closed-group throughput, not an open-loop
arrival-rate experiment.

Preflight, model validation/load, server readiness, warmups, checks, record
writes and total run/allocation time are separate from measured group timers.
CPU RSS and sampled GPU memory accompany relative-clock phase records. One-second
samples can miss short peaks; summed server-process RSS can double-count shared
pages. Sampled GPU utilization and allocated GPU time are not active GPU time.
An explicit allocation/pricing basis and startup/build amortization are still
required for the final cost model and break-even coverage h*.

## Preserve and inspect outputs

Outputs are under `results/task5/vlm-full-JOBID/`. The script refuses reuse of
an existing output directory and retains partial records on failure. Scientific
records include selection/provenance, request/group/condition timings, paired
summaries, runtime settings, startup events and memory samples. Raw server and
scheduler logs stay private; do not publish the whole output directory.
Personal recipient/account values are private submission arguments, not script
defaults. Public exports must use an explicit scientific-field allowlist.

After completion, replace JOBID and inspect locally:

```bash
tail -n 80 ~/scratch/geocache/task5-vlm-full-JOBID.out
```

Expected marker: `TASK5 FULL VLM COMPLETE`. Share the job ID and outcome in the
private working conversation. Preserve outputs and inspect any failure before
resubmitting; completed measurement groups may be recoverable.

## Local verification

Twenty-nine local tests passed: 16 client/workload tests and 13 wrapper/monitor
tests. They cover a complete 112-condition mocked sweep, production plan counts,
full/tail groups at cap 64, actual tiny-image Task 2 payload/EXIF parity, frozen
provenance and mutation guards, retry/failure accounting, partial preservation,
no-overwrite, timing/paired aggregates, mocked process/GPU telemetry, conservative
phase joins, private-field omission, Bash syntax and Python 3.9 grammar. The
wrapper embeds the exact tested client/monitor bytes. The local imported Task 2
client differs from the audited pin only by a trailing blank line; executable
content is identical. Independent scientific/runtime review found no blocker.
Tests used Python 3.12.14 and Pillow 13.0.0, with HTTP/CUDA/process telemetry
mocked. Subsequent supplied accounting reports successful real execution within
the six-hour cap. Returned receipts and independent numerical recomputation
support the evidence checks above; excluded model/image payloads remain on PACE.

## Interpretation and next stages

Paired VLM summaries divide baseline and nested escalated group-wall totals by
the same planned original baseline query count (256 × 4 per dataset/cap). They
measure each workload separately and do not assume equal VLM cost. They exclude
retrieval, startup and allocation overhead, so they are not final cost savings
or h*. They cover only the two stated primary policies; they do not establish
costs for the other YFCC variants or new ANN-based routing policies.

The [full embedding audit](../../../docs/findings/task5-full-embedding-audit-2026-11-18.md)
and [full ANN construction/reload audit](../../../docs/findings/task5-full-ann-build-audit-2026-11-18.md)
have passed. Reuse the saved E arrays and ANN indexes. Exact-search job 7164446
has passed its [detailed evidence audit](../../../docs/findings/task5-full-exact-audit-2026-11-19.md)
with frozen-output differences retained. The actual YFCC exclusion/deeper-search,
metadata and routing path is measured. One full-population Im2 route changes,
outside the timing/VLM samples; measured escalated subsets remain intact.
The [final ANN serving sweep](ANN_SERVING_MEASUREMENTS.md) and reproducible
cost/report assembly are complete in the full-study findings linked above. Frozen Task 4 accuracy remains separate.

Related [embedding instructions](FULL_MEASUREMENTS.md) and AI records:
[interactions](../../../docs/ai-log/pascal-bermeo/task5-full-measurements-2026-11-18/interactions.md),
[code contributions](../../../docs/ai-log/pascal-bermeo/task5-full-measurements-2026-11-18/code-contributions.md),
[revisions](../../../docs/ai-log/pascal-bermeo/task5-full-measurements-2026-11-18/revisions.md).
