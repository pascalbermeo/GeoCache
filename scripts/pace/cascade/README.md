# End-to-end cascade run (staged, one A40)

Added 2026-11-29. This job runs the whole cascade on real photos and measures it, so
accuracy and cost savings come from one run, not from adding separately measured stage
costs. It uses the GPU path from the Task 5 GPU addendum: the full FP32 MP16-Pro index
on one A40, the audited exact-search kernel, sequential G3 embedding, and vLLM serving
Qwen3-VL-8B-Instruct with the Task 5 timing settings.

## What one job does

| Stage | Program | Environment | Work |
|---|---|---|---|
| 1 | `retrieve.py` | `env` (Python 3.9, Torch 2.1.1) | Embed every photo live, search the full index on the GPU, remove the photo's own and same-photographer index photos, score top-10 agreement, route. The process then exits and frees the GPU. |
| 2 | `vlm_passes.py` | `task4-client` + `task4-vlm` server | Start vLLM. Send only the routed photos (cascade pass), then every photo (always-VLM baseline), at the same concurrency. |
| 3 | `evaluate.py` | `task4-client` | Read the truth only now. Accuracy at 1–2,500 km and measured cost for both. |

The index (37 GiB in FP32) and the VLM do not fit on one A40 together, so the stages
run one after the other. This measures batch cost on one GPU. It does not measure the
latency of a live service that answers one photo at a time.

**Router (exploratory):** retrieval if agreement ≥ 1, otherwise the VLM, for both
datasets. On Im2GPS3k, cross-fitting on the frozen photographer halves chose 1 on both
halves; YFCC4k uses the same value unchanged. The value was picked after looking at the
Task 4 agreement table, and the rule has no error limit (offline, about 37% of Im2 and
58% of YFCC retrieval answers are wrong at 25 km). Report it as exploratory, next to the
frozen 10%-risk router, not in place of it.

**Modes:**

- `throughput`: retrieval batches of 64; VLM client groups of 64 (server max-num-seqs
  stays 12). Passes run cascade, baseline, baseline, cascade; second repeats run in
  reverse order.
- `serial`: retrieval batch 1 and one VLM request at a time; cascade, then baseline.

**Cost views** (all one allocation shape, so a price per allocation-second cancels):

- steady state: cascade = retrieval loop + cascade VLM pass; baseline = baseline VLM pass;
- one session: both add VLM server startup; the cascade also adds index, metadata and
  model loading and retrieval warmups. Integrity hashes and self-tests are reported
  separately.

## Expected runtime

Estimated from the Task 5 GPU addendum (throughput) and the Task 4 serial timings.
Queue time is extra.

| Job | Work | Estimate | Request |
|---|---|---:|---:|
| Pilot (`GEO_CASCADE_LIMIT=128`) | either mode | ~20–25 min | 0:45 |
| `im2gps3k throughput` | 1,461 routed of 2,997 | ~50 min | 2:00 |
| `yfcc4k throughput` | 2,892 routed of 4,536 | ~50 min | 2:00 |
| `im2gps3k serial` | 29 min cascade + 59 min baseline | ~1.8 h | 3:00 |
| `yfcc4k serial` | 47 min cascade + 74 min baseline | ~2.4 h | 4:00 |

Routed counts are the offline ones; the live run decides its own.

## Run on PACE

The inputs are the ones the Task 4 rebuild already verified: `env`, `task4-vlm`,
`task4-client`, the staged Task 4 image folder and your own Task 4 prepare folder (used
only to reconcile live retrieval with the saved features).

```bash
cd ~/scratch/geocache
git -C code fetch origin && git -C code checkout cascade-e2e-2026-11-29
export GEO_CASCADE_EXPECTED_COMMIT=$(git -C code rev-parse HEAD)
export GEO_CASCADE_IMAGES_DIR="$PWD/data/<your task4-images folder>"
export GEO_CASCADE_REFERENCE_DIR="$PWD/results/task4/<your prepare folder>"
mkdir -p results/cascade/logs

# 1. Scheduler check, then a pilot (first 128 photos) to confirm the index and G3 fit
#    on the A40 together and the stages hand over cleanly.
sbatch --test-only code/scripts/pace/cascade/cascade.sbatch im2gps3k throughput
GEO_CASCADE_LIMIT=128 sbatch --time=00:45:00 \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=END,FAIL \
    code/scripts/pace/cascade/cascade.sbatch im2gps3k throughput

# 2. After the pilot ends with CASCADE RUN COMPLETE, the four full jobs:
unset GEO_CASCADE_LIMIT
for job in "im2gps3k throughput 02:00:00" "yfcc4k throughput 02:00:00" \
           "im2gps3k serial 03:00:00" "yfcc4k serial 04:00:00"; do
    set -- $job
    sbatch --time="$3" --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=END,FAIL \
        code/scripts/pace/cascade/cascade.sbatch "$1" "$2"
done
```

Add `--exclude=<node>` for any node known to hang. Keep node names out of the repository.

## Outputs and checks

Each job writes `results/cascade/<dataset>-<mode>[-pilotN]-<job>/`:

- `retrieval/summary.json`: coverage, setup and loop times, GPU memory after the index
  and model loads, and `reconciliation`, which counts photos whose live agreement, top
  coordinate or route differs from the saved Task 4 features. A few near-tie changes are
  expected (Task 5 saw score differences of about 1e-5); report them.
- `vlm/summary.json`: per-pass requests, invalid answers, walls and tokens. `all_valid`
  should be true.
- `report/report.md` and `report.json`: the accuracy table, routes, both cost views and
  answer stability across passes.
- `stages.jsonl`: start and end times for every stage of the job.

The log prints `CASCADE VLM STOPPED: RuntimeError` twice during the unit tests. Those
lines come from tests that fail on purpose, not from the run.

Per-photo records, `live-arrays.npz` (index row IDs) and logs stay on PACE scratch. Only
aggregate tables from `report.json` belong in the repository.

## Limits

- One run per mode on one node; throughput has two repeats per workload, serial has one.
- Staged batch cost, not online per-photo latency, and not PACE billing.
- The router was chosen after seeing Task 4 results and has no risk bound.
- VLM answers can differ slightly from Task 4's: the server's caches are off and
  requests overlap in throughput mode. `answer_stability` in the report counts this.
