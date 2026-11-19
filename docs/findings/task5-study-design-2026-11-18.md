# Task 5 full-study implementation notes — November 18, 2026

**Status:** proposed measurement design following a code review, not executable
full-study scripts or observed full-study results. Baseline reviewed:
`pascal/task4-ai-log-2026-11-17` at `2744d3f829ed4c2a6e88695a8d10882fe9d844a7`.
The immediate operational step remains collecting and auditing jobs 7159893 and
7160156 with `scripts/pace/task5/task5_collect_latest.sh`. No new pilot is planned.
Task 6 is outside this session. Pascal is helping; Jay's historical assignment is
not changed. All seven other visible branch heads were ancestors of this baseline;
no open PRs or newer full-study implementation were found. Unpublished work is unknown.

## Order and reusable artifacts

1. Audit the two existing jobs' raw arrays/records, code identities, warmups,
   startup, memory and scheduler accounting; inspect refreshed personal quota.
2. Pin a study manifest: source/model/runtime identities, both full query orders,
   frozen preparation/calibration identities, workload selection and batch order.
   Reuse aligned full E arrays only with adequate provenance; otherwise generate
   and save them once, without running Task 4 again.
3. Save full-query exact references from the existing full IndexFlatIP and
   reconcile fresh retrieval/filtering/router outputs with frozen inputs. Keep
   all 2,997/4,536 queries in full-index neighbor recall evaluation.
4. Build each chosen HNSW/IVF-PQ configuration once, retain serialized indexes
   and receipts, and reuse them for searches in fresh serving processes.
5. Run embedding, exact/ANN search, filtering/routing and matched VLM timing
   sweeps at 1,2,4,8,16,32,64; publish raw records and reproducible aggregations.
6. Use explicit allocation and deployment assumptions for amortization and h*.
   Report CPU-core-hours and GPU-hours separately unless a common priced basis
   has been supplied and documented. No numerical saving or h* exists yet.

## Preserve the measured retrieval path

`geocache/index/g3_search.py:exclusion_depth` computes a dataset-wide maximum
search depth, followed by `exclude`. The historical full YFCC report
`results/g3_search_yfcc4k.txt` records **220**, including for queries that need
fewer extra neighbors. `LiveG3Search` in `geocache/index/live.py` instead computes
per-query depths, depending on the filter. Those are different workloads.

The full study should explicitly time depth-220 YFCC search and the real
own/photographer exclusions. Any optimized per-query-depth experiment must have
a separate label; top-20 unfiltered latency cannot stand in for the historical
filtered path. Recompute the depth from verified current metadata/manifests and
investigate a mismatch rather than silently hardcoding a new behavior.

Downstream timing should use `Metadata.candidates`, `trust_signals`,
`ScoreModel.score` and frozen threshold decisions. Retain lookup/filter,
signals/scoring, decision and complete downstream wall time separately. Check
query alignment, candidate IDs/scores and route decisions before linking fresh
measurements with Task 4 coverage. Incomplete ANN survivors remain explicit
outcomes. ANN neighbor recall alone does not validate accuracy or frozen routing.

## Timing workload and boundaries

Full-query recall and representative timing samples need different labels.
Repeating every query at every serial condition may be unnecessarily expensive:
the old approximately 3 s/query serial rate would imply about 18.8 hours for
three passes over 7,533 queries at batch 1 alone, if it persisted. This arithmetic
is motivation to budget the study, not a runtime forecast for new hardware.

A candidate timing design is 512 unique IDs per dataset selected by a fixed
seed/hash independent of labels/routes, matched across indexes. Use three passes
at batches 1–16, four at 32 and eight at 64, giving at least 64 measured groups per
condition. Record actual counts, warmups and rotated orders; report descriptive
quantiles without treating repeated queries as independent new images. Final
sample/order/resource choices belong in the executable manifest before a run.

Embedding: retain pilot arithmetic/runtime settings; time decode/RGB/preprocess,
H2D, synchronized forward, D2H and complete batch wall. Save full row identities
and compare the first 64 Im2GPS3k outputs with the existing pilot. Record model
startup, process RSS and Torch allocated/reserved memory separately. Validation,
hashing and writes remain outside component timers but inside allocation use.

VLM: use the baseline sample and its frozen escalated subset, with explicit
repeats and balanced condition order. Keep prefix/processor caches disabled and
max-num-seqs=12 as in the timing pilot. Concurrency caps are not GPU batch sizes.
Retain request latency, group completion, throughput, payload time, tokens,
errors/retries, startup and timestamped memory. Measure conditional VLM costs;
do not assume the escalated subset costs the same as all requests.

## Build, memory and cost safeguards

Use `g3.index` itself as the full exact oracle. Do not call `build(source, 'exact')`
at full size or materialize all source vectors as another NumPy array. HNSW's
own vector storage is unavoidable with HNSWFlat, but chunk growth can temporarily
exceed source plus final-index sizes. Include this headroom before selecting RAM.
The proposed IVF-PQ training matrix alone is 262,144 × 2,304 × 4 bytes = 2.25 GiB,
before training/centroid buffers. Neither 128G nor 64G is validated for full builds.

Separate source load, training (included in build), additions, serialization,
hashing and reload. Persist progress and completed indexes before sweeps. Serving
memory must come from a fresh process with no full source loaded. Reserve quota
for final indexes and any proposed temporary/checkpoint copies. Hashing before
load warms storage; do not label that load cold. Scheduler cput/CPU allocation
must not be described as measured active CPU use.

Cost outputs should distinguish observed component/allocation measurements from
modeled deployment totals. Declare request count, session/startup frequency,
index rebuild amortization, dedicated/idle resources and rates if used. Under
the matched equal-VLM-cost simplification only, h*=(R+ΔF/N)/V in a common unit;
otherwise compare baseline and conditional escalated workload totals directly.
This does not authorize new accuracy claims or Task 6 experiments.

Review and assistance: [PB-2026-11-18-02](../ai-log/pascal-bermeo.md), with a
read-only delegated code review. No full-study/PACE execution occurred for these
notes, and no existing runtime, frozen policy or result was changed.
