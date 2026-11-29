# Task 4: align the client and check real integration

Task 4 is complete: all four full workloads were audited, totaling 16,605 records
with no failures or retries. See the [Task 4 findings](../../../docs/findings/task4-full-evaluation-2026-11-18.md),
[Task 5 systems measurements](../../../docs/findings/task5-full-study-2026-11-19.md)
and [Task 6 evaluation](../../../docs/findings/task6-evaluation-2026-11-19.md).
The dated setup/pilot/submission steps below are historical reproduction notes.
Do not repeat completed jobs or reinstall the verified separate CPU, client and
server environments to use the saved results.

Public wrappers no longer embed a private Slurm account or email. For a separately
justified future run, enter them locally and supply them as submission options:

```bash
read -r -p "Slurm account: " GEO_SLURM_ACCOUNT
read -r -p "Notification email: " GEO_SLURM_EMAIL
export GEO_SLURM_ACCOUNT GEO_SLURM_EMAIL
```

Historical execution settings and source receipts remain preserved in the private
archives; the redacted public wrappers do not replace those executed snapshots.

This step follows Pascal's successful A40 smoke job `7149809` (November 17, 2026):
24/24 valid coordinates and `COMPLETED / 0:0`. That job exercised Task 2's benchmark.
This pilot exercises `GeoCache.predict` with the existing retrieval arrays, frozen
policies and a fresh Qwen3-VL server. It is not a full dataset evaluation or a
measurement of fresh embedding/search latency.

## What changed

The framework's existing `generic` VLM profile remains the default. The explicit
`task2` profile matches `scripts/pace/task2/benchmark.py`: EXIF orientation, RGB,
long side capped at 1024 pixels, JPEG quality 90, image before text, the same
best-guess prompt, temperature 0, 96 output tokens, seed 20261114 and structured
latitude/longitude JSON. It allows at most two attempts with the benchmark's
transient HTTP statuses and 0.5-second delay. Historical Task 2 scripts/results
are unchanged. The full evaluator accepts `--vlm-profile task2` and records the
resolved request settings.

The client now validates the API response shape before accessing its fields;
malformed responses produce an explicit failed result. It still requires
`finish_reason="stop"` and retains unknown total token usage after retries.
Task 2 records finish reason but accepts any parseable coordinate response and
records usage from the successful attempt. These response/accounting differences
are deliberate and recorded; matching requests does not establish identical
outcomes or costs. The pilot records finish reasons and failures for inspection.

## Inputs and environments

The batch defaults use Pascal's existing layout under `~/scratch/geocache`:

| Input | Path |
| --- | --- |
| Updated repository checkout | `code/` |
| Verified retrieval/features | `results/task4/prepare-7146768/` |
| Frozen policies | `results/task4/calibrate-7147078/` |
| Staged query images | `data/task4-images-7147482/` |
| Verified CPU Conda environment | `task4-env/` (Python 3.9, NumPy 1.26.4, pandas 2.2.3) |
| Verified server environment/model | `task4-vlm/` (Python 3.11, vLLM 0.11.2) |

### Use rebuilt inputs (added November 29, 2026)

The prepare, calibrate and image folders above are defaults. A scratch that
rebuilt and verified its own copies can point the three wrappers at them without
editing the tracked files, which the jobs refuse. Export these variables in the
same shell as `GEO_TASK4_EXPECTED_COMMIT`, before each `sbatch`:

```bash
cd ~/scratch/geocache
export GEO_TASK4_PREPARE_DIR="$PWD/results/task4/prepare-PREPARE_JOB_ID"
export GEO_TASK4_CALIBRATE_DIR="$PWD/results/task4/calibrate-CALIBRATE_JOB_ID"
export GEO_TASK4_IMAGES_DIR="$PWD/data/task4-images-STAGE_JOB_ID"
```

- **Unset means unchanged:** any variable left unset falls back to the default
  folder in the table.
- **Checked before any output:** each value must be an existing absolute directory.
  Otherwise the job stops before it creates its output folder.
- **Recorded:** the log's `Inputs:` line shows the three folders relative to
  `~/scratch/geocache`. `pilot-plan.json` records the full paths.
- **No checks are skipped:** the variables only choose folders. The Python
  preflight still requires the calibration receipt to name the same prepare
  folder, and checks the array and photo hashes and the frozen seed, cutoffs and
  retrieval settings. Folders from different builds therefore fail.
- **Environment:** `sbatch` passes the submitting shell's environment to the job by
  default. If your account restricts that, add
  `--export=ALL,GEO_TASK4_PREPARE_DIR=...` (and the other two) to `sbatch`.

Evidence and limits: from November 25 to 28, Joseph rebuilt these inputs under his
own scratch. Client setup, the pilot and a full Im2GPS3k rerun all passed, and the
rerun matched the frozen Task 4 audit. Those runs used local copies of these
wrappers with the three paths edited by hand. The variable version in this file
has been syntax-checked and tested on a Mac only; it has not yet run on PACE.

`client_setup.sbatch` creates `task4-client/env` as a Python 3.9 venv inheriting
the verified CPU Conda environment, and installs only Pillow 11.3.0 into that
venv. The existing CPU and server environments are not modified. Runtime guards
check the base/prefix and package versions. Pillow 11.3.0 supports Python 3.9
([release metadata](https://pypi.org/project/pillow/11.3.0/)).
Image/request parity tests compare both implementations under the same runtime;
byte-identical preprocessing across Pillow versions has not been established.

## Run the CPU preflight first

Fetch and check out the reviewed Task 4 commit before these commands. The batch
jobs require that exact commit and refuse tracked changes in the runtime source.
Do not change that checkout while jobs are queued or running. Submit from the
outer `geocache` directory so Slurm can create its relative log paths.

```bash
cd ~/scratch/geocache
mkdir -p results/task4/logs
export GEO_TASK4_EXPECTED_COMMIT="$(git -C code rev-parse HEAD)"
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=BEGIN,END,FAIL \
    code/scripts/pace/task4/client_setup.sbatch
```

Use the returned job ID in `tail` and `sacct`. Success requires
`TASK4 CLIENT READY` and `COMPLETED` with exit code `0:0`.
The job runs the new client and pilot tests under Python 3.9, then validates the
real full feature/policy inputs and writes a proposed sample without contacting
any model. Outputs go to `results/task4/client-setup-JOBID/`; existing files are
never overwritten.

## Submit the integration pilot

After the CPU job passes, in the same shell and with the same checkout:

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=BEGIN,END,FAIL \
    code/scripts/pace/task4/pilot.sbatch
```

If reconnecting first, re-export `GEO_TASK4_EXPECTED_COMMIT` after verifying the
checkout is still the reviewed commit. Optional notification directives can be
supplied through `sbatch --mail-user="$GEO_SLURM_EMAIL" --mail-type=BEGIN,END,FAIL`.
Use an actual address; no recipient is hardcoded.

The pilot requests the same one-A40 allocation and vLLM settings as the successful
smoke job. It rechecks model files and package versions, launches a new local
server, and keeps IPC sockets in a short private `/tmp` directory. On exit it
stops the server and removes only that temporary socket directory. Persistent
logs and results remain under `results/task4/pilot-JOBID/`.

The default pilot chooses two accepted and two escalated queries per workload,
16 cases total. Selection uses frozen router scores/cutoffs and stable query-ID
order, never geographic correctness. Original feature files, bindings and
photographer assignments remain intact. All four workloads are validated before
requests begin. During each serving call, an accepted query must invoke no VLM;
an escalated query must invoke it once. The paired always-VLM baseline then uses
one invocation sequence per query, reusing the fallback result when available.
Network retries are recorded within that invocation sequence.

Both batch scripts pass `--require-task4-settings`, which enforces the original
split seed, Im2GPS3k cutoffs 7/8, YFCC4k cutoff 7, top-k 20, agreement-k 10 and
25 km distances. Preflight also reproduces the full accepted/error counts in
`calibration-check.json` before selecting the sample.

Success requires the expected routing/call behavior and valid coordinates for
every selected query. It does not require geographic correctness. Inspect
`TASK4 INTEGRATION PILOT PASSED`, the job's `COMPLETED / 0:0`, and the records.
The selected sample deliberately covers both routes and is not representative;
its accuracy/coverage are diagnostic, not full dataset estimates.

## Outputs and interpretation

- `server.log`, `results/gpu.txt`, server/client runtime JSON and startup timing.
- `results/pilot/pilot-plan.json`: selected IDs and frozen artifact provenance.
- `results/pilot/records.jsonl`: route, predictions, errors, client failures,
  call counts and measured partial timings for each selected case.
- `results/pilot/summary.json`: pass status and diagnostic four-method metrics.

Saved-array retrieval does not measure embedding or search. Full GeoCache
latency, full retrieval latency and costs remain unknown (`null`). Serial client
times are not Task 2's 12-worker throughput. No savings or statistical guarantee
is claimed. This pilot must pass before scaling to all queries.

Fully live evaluation later needs G3's index/checkpoint/runtime. Adding their
hashes changes the resource identity, so create new bound/prepared/calibrated
artifacts, preserve the frozen split/settings, and verify equivalence; do not
edit existing bindings in place.

## Local validation

The focused checks use actual small image fixtures and a substituted HTTP
transport, plus synthetic retrieval/policy inputs. They verify request parity,
malformed-response handling, branch selection, fallback reuse, artifact guards
and failed-run reporting. They do not simulate actual GPU inference.

```bash
python -m unittest discover -s tests -p test_vlm_task2.py -v
python -m unittest discover -s tests -p test_task4_pilot.py -v
bash -n scripts/pace/task4/client_setup.sbatch
bash -n scripts/pace/task4/pilot.sbatch
bash -n scripts/pace/task4/full.sbatch
```

The initial local test results and remaining limits are recorded in
`results/task4_integration_validation_2026-11-17.txt`. Subsequent user-supplied
PACE evidence on November 17 establishes that CPU job `7150641` passed its
23 tests and real-input preflight, and GPU pilot `7151110` passed all 16 selected
cases with `COMPLETED / 0:0` in 9:41. The uploaded summary and records reconcile.
See Pascal's AI-use record, Rounds 58 and 63–65, for the actual evidence and limits.

## Full evaluation preparation, November 17, 2026

`full.py` reuses the existing frozen-input preflight and
`analysis.framework_draft.evaluate`. Unlike the balanced pilot, it evaluates every
query in one selected workload, retaining the original manifest order and policies.

| Workload argument | Queries | Policy |
| --- | ---: | --- |
| `im2gps3k` | 2,997 | Frozen two-fold crossfit, cutoffs 7/8 |
| `yfcc4k_unfiltered` | 4,536 | Frozen Im2-to-YFCC transfer, cutoff 7 |
| `yfcc4k_own_removed` | 4,536 | Corresponding frozen transfer, cutoff 7 |
| `yfcc4k_photographer_removed` | 4,536 | Corresponding frozen transfer, cutoff 7 |

These are 16,605 workload/query cases over 7,533 distinct dataset/query images.
Each workload retains its own live VLM calls; no cross-workload response cache is
introduced. For each query the evaluator produces retrieval, VLM, GeoCache and
oracle outcomes, with one VLM invocation sequence including the paired baseline.
Escalated results are reused; accepted queries receive a baseline call after routing.
The Task 2 request profile, retry rules and failure denominators remain unchanged.

Before any model request, the full runner rechecks all four frozen inputs using the
pilot's stronger preflight and enforces the complete 2,997/4,536 query counts. Its
preflight may print messages about selecting two pilot queries; those are validation
samples only and do not limit the full evaluation. It then releases preflight's
large objects and runs the complete selected manifest through the existing evaluator.

### Resources and scheduler validation

`full.sbatch` requests one A40, 8 CPUs, 48G and four hours for **one workload**.
Model files, Python environments, server arguments and the short IPC path follow
successful pilot `7151110`; no packages are installed. Before model startup it runs
`test_task4_full.py` in the actual Python 3.9 client environment.

Pascal's November 17 scheduler output reports `coc-gpu` maximum time 16 hours,
default time one hour, and job QoS `coc-ice` with `MaxSubmitJobsPU=50`. The displayed
job-QoS/account walltime fields are blank. The partition also attaches a separate
`coc-gpu` QoS whose limits were not supplied. Therefore four hours is a proposed
request within the partition time limit, not a guarantee of admission or completion.
Check the actual request with `sbatch --test-only` on PACE. This validates scheduler
requirements without submitting or executing the program; it is not a runtime test.

### Future reproduction: select a reviewed current ref

The completed results need no new run. For a separately justified future
reproduction, use a reviewed current `main` commit or clean release ref. This
recipe does not depend on the former task branch; original execution sources
remain in the private evidence snapshots.

Before changing the PACE checkout, inspect local files:

```bash
git -C ~/scratch/geocache/code status --short --untracked-files=normal --ignored
```

If it prints changes or local files, inspect them before continuing. Do not use
force, reset or clean. Once the checkout is clean and no earlier job is using it,
replace `REVIEWED_CURRENT_REF` with the reviewed branch/tag and
`REVIEWED_FULL_COMMIT` with its exact full commit SHA. The fetched ref must
resolve to that reviewed commit before switching:

```bash
cd ~/scratch/geocache
GEO_TASK4_REVIEWED_REF=REVIEWED_CURRENT_REF
GEO_TASK4_REVIEWED_COMMIT=REVIEWED_FULL_COMMIT
git -C code fetch origin "$GEO_TASK4_REVIEWED_REF"
test "$(git -C code rev-parse FETCH_HEAD)" = "$GEO_TASK4_REVIEWED_COMMIT"
git -C code switch --detach "$GEO_TASK4_REVIEWED_COMMIT"
export GEO_TASK4_EXPECTED_COMMIT="$GEO_TASK4_REVIEWED_COMMIT"
mkdir -p results/task4/logs
sbatch --test-only --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    code/scripts/pace/task4/full.sbatch im2gps3k
```

The full batch requires that exact exported commit and rejects tracked runtime
changes. Stop if fetch or the commit comparison fails. Keep the checkout fixed
while any job is queued or running. If the
scheduler check reports a limit or permission error, inspect that result before
choosing a different time or submitting. A queue estimate is not a promised start.

### Submit one workload

For a justified reproduction after the scheduler check succeeds, use the locally
set account/email and submit once from the outer `~/scratch/geocache` directory:

```bash
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" \
    --mail-user="${GEO_SLURM_EMAIL:?Set GEO_SLURM_EMAIL}" --mail-type=BEGIN,END,FAIL \
    code/scripts/pace/task4/full.sbatch im2gps3k
```

The other three workload arguments are listed above. Each submission creates a
separate job; check the first completed full run before submitting the remaining
workloads. A new SSH session needs the expected-commit export again. Job names are
all `geocache-task4-full`; identify each run by its returned job ID and output path.

### Completion, outputs and interruption

Logs are `results/task4/logs/full-JOB_ID.out`. Persistent outputs are under
`results/task4/full-WORKLOAD-JOB_ID/`, with server/runtime/startup files alongside:

- `results/evaluation/full-plan.json`: frozen inputs, full query count and order hash.
- `results/evaluation/records.jsonl`: all per-query outcomes, flushed after each row.
- `results/evaluation/summary.json`: full-workload four-method metrics.
- `results/evaluation/completion.json`: full count/order/policy/routing and summary
  consistency receipt, plus separate failed-response and unresolved counts.
- `results/server-health.json`: the server was alive and answered the model endpoint
  after the evaluator completed.

Successful batch execution requires `TASK4 FULL BATCH COMPLETED`, Slurm
`COMPLETED / 0:0`, and the matching full-count completion receipt. Inspect with:

```bash
tail -n 100 ~/scratch/geocache/results/task4/logs/full-JOB_ID.out
sacct -j JOB_ID --format=JobID,State,ExitCode,Elapsed
```

`evaluation_complete=true` means every expected query was processed and recorded.
It does **not** mean all model responses were valid or geographically correct.
Failed responses remain in the denominators; review `vlm_failures`, `unresolved`
and `all_vlm_responses_valid` rather than discarding them. A dead/unresponsive server
at the final health check makes the batch exit nonzero even if all rows were written.

If a run is interrupted, retain its partial records and logs. The summary is written
only after the evaluator finishes; the completion receipt is written only after
full-manifest verification. Output reuse is rejected. There is no resume mechanism;
a deliberate rerun uses a new Slurm job/output directory. A requeued job retaining
the old ID will refuse that existing directory, preserving its earlier artifacts.

These remain saved-array evaluations. Embedding/search time, full-system latency,
monetary costs and savings remain unknown. Serial client latency is not Task 2's
12-worker throughput. This wrapper does not recalibrate or introduce a guarantee.
Local checks and unexecuted PACE checks are recorded in
`results/task4_full_validation_2026-11-17.txt`.

