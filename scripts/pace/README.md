# Running on PACE ICE

Each person runs this once, because scratch is per person. It needs the GT VPN, and Hugging Face
access to [`Jia-py/MP16-Pro`](https://huggingface.co/datasets/Jia-py/MP16-Pro).

| Job | What it does | Asks for |
|---|---|---|
| `setup.sbatch` | Installs Python 3.9, the packages in `requirements.txt` and G3's code | 4 CPUs, 8 GB, up to 1 hour |
| `download.sbatch` | Fetches about 44 GB and checks it against `checksums.sha256` | 4 CPUs, 8 GB, up to 6 hours |
| `search.sbatch <test>` | Embeds the test photos, searches `g3.index` and compares with G3's released results | 1 GPU, 16 CPUs, 64 GB, up to 4 hours |

## Steps

1. From the repository root on your own computer, copy the code. Run this again whenever the code
   changes. The repository is private, so this is simpler than cloning it on PACE.
   ```
   ssh <gt-username>@login-ice.pace.gatech.edu 'mkdir -p ~/scratch/geocache/code'
   rsync -av --exclude .git --exclude data ./ <gt-username>@login-ice.pace.gatech.edu:scratch/geocache/code/
   ```
2. On PACE, install. Logs land in the folder you submit from.
   ```
   cd ~/scratch/geocache
   sbatch code/scripts/pace/setup.sbatch
   ```
   Wait until `squeue -u $USER` no longer lists the job, then check that the log has `SETUP DONE`
   just above the job summary PACE adds at the very end.
3. Log in to Hugging Face, using a read token from <https://huggingface.co/settings/tokens>. Nothing
   appears as you paste it. Answer `n` if it asks about a git credential.
   ```
   source code/scripts/pace/common.sh
   hf auth login
   ```
4. Download. The log has `DOWNLOAD DONE` above PACE's summary.
   ```
   sbatch code/scripts/pace/download.sbatch
   ```
5. Search one test set. The log has `SEARCH DONE` above PACE's summary.
   ```
   sbatch code/scripts/pace/search.sbatch im2gps3k
   ```

The output is in `~/scratch/geocache/results/`. Scratch has no backups, and files untouched for 120
days are deleted at the end of a semester, so copy `g3_search_<test>.txt` into `results/` in git.

The last line of that report compares the search with G3's released results. The first runs, in
`results/`, found the same first result for 99.13% (Im2GPS3k) and 99.47% (YFCC4k) of photos, and
99.4% top-20 overlap. Exact order is lower, 40.64% and 38.34%, for a reason not yet found.

## If a job stops

- **Each job says why:** read its `.out` log, just above PACE's summary. In `search.sbatch`, the message "You are
  offline and the cache for model files..." is harmless: the same run on a Mac printed it and finished.
- **`search.sbatch` waits a long time:** it asks for CUDA 12 nodes, and `squeue -u $USER --start`
  may show an estimate. A waiting search job once showed the reason `BadConstraints` and still ran
  later, on a different GPU from the run before, so that reason alone is not a cause to cancel.
  Removing the `-C cuda12` line allows more GPUs, but a newer GPU can reject the PyTorch that G3 pins. The job would then stop early with a CUDA error, before loading the index.
