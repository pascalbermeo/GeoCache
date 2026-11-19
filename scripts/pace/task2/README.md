# Run the always-VLM baseline on PACE ICE

The baseline is complete; see [its saved results](../../../results/task2/README.md)
and [the current evaluation](../../../docs/findings/task6-evaluation-2026-11-19.md).
This is a historical reproduction recipe. Do not run its environment installation
against the verified Task 4/5 environments or repeat completed inference to read
saved results. Use a new directory only for a separately justified reproduction.

Keep the scheduler account and optional notification address out of source files.
Set the account locally before using the historical commands below:

```bash
read -r -p "Slurm account: " GEO_SLURM_ACCOUNT
export GEO_SLURM_ACCOUNT
```

For notifications, add `--mail-user="$GEO_SLURM_EMAIL" --mail-type=BEGIN,END,FAIL`
with a privately configured email. Partition, QoS and A40 resource settings remain
as recorded; use an allocation for which you have access.

Use a GPU environment that supports Qwen3-VL on your cluster. This recipe uses Python
3.11, vLLM 0.11.2 and Transformers 4.57.3. The model and benchmark files are pinned by
revision or SHA-256. Each image is converted to RGB, stripped of metadata by JPEG
re-encoding, and capped at 1,024 px on its long side. Requests contain the image and
instruction to give a best guess as structured latitude/longitude JSON.

From this branch's checkout on PACE:

```bash
export GEO_REPO="$(pwd -P)"
export GEO_BASE_PY="$(command -v python3.11)"
run_dir="$HOME/scratch/geocache/task2-qwen3vl-replay"
mkdir -p "$run_dir/logs"
cp "$GEO_REPO"/scripts/pace/task2/{benchmark.py,stage_data.py,stage.sbatch,run.sbatch} "$run_dir/"
cd "$run_dir"
env_job=$(sbatch --parsable -p ice-cpu --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" --qos=coc-ice -o logs/%x-%j.out stage.sbatch env)
assets_job=$(sbatch --parsable -p ice-cpu --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" --qos=coc-ice -o logs/%x-%j.out \
  --dependency=afterok:"${env_job%%;*}" --kill-on-invalid-dep=yes stage.sbatch assets)
sbatch --account="${GEO_SLURM_ACCOUNT:?Set GEO_SLURM_ACCOUNT}" -o logs/%x-%j.out --dependency=afterok:"${assets_job%%;*}" \
  --kill-on-invalid-dep=yes run.sbatch
```

If Python 3.11 is available through a module or a Conda environment, load it first and
set `GEO_BASE_PY` to that executable. Set `GEO_IM2_ARCHIVE` to a matching existing
Im2GPS3k ZIP to avoid downloading it again. Change the Slurm account, QoS or GPU
resource to suit your access. The published run used an A40.

The GPU job runs the 24-image smoke test before the full set and writes each stage to
`results/`. Use a fresh run directory for a repeat so recorded predictions are
preserved. View the [published result](../../../results/task2/README.md).
