# Running on PACE ICE

Each person runs this once, because scratch is per person. It needs the GT VPN, and Hugging Face
access to [`Jia-py/MP16-Pro`](https://huggingface.co/datasets/Jia-py/MP16-Pro).

| Job | What it does | Asks for |
|---|---|---|
| `setup.sbatch` | Installs Python 3.9, the packages in `requirements.txt` and G3's code | 4 CPUs, 8 GB, up to 1 hour |
| `download.sbatch` | Fetches about 44 GB and checks it against `checksums.sha256` | 4 CPUs, 8 GB, up to 6 hours |
| `search.sbatch <test>` | Embeds the test photos, searches `g3.index` and compares with G3's released results | 1 GPU, 16 CPUs, 64 GB, up to 4 hours |
| `ann.sbatch <hnsw\|ivfpq> <smoke\|full> [test]` | Builds an HNSW or IVF-PQ index from `g3.index` and measures recall and latency against exact search | 16 CPUs, no GPU, 128 GB, up to 8 hours |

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

The search saves the top 20 three ways (decision-record row 13): `I_g3_<test>.npy` as the index
returns them, `_own_removed` without the test photo's own copy, and `_photographer_removed` without
any photo by the test photo's photographer. Each has a matching `D_` file of scores. To keep 20 after
removing up to 199 photos by one photographer (MP16-Pro's limit), YFCC4k is searched 220 deep;
Im2GPS3k shares no photographers with the index, so it stays at 20 and its three files are the same.
The report ends with accuracy within 1 to 2,500 km for each.

Runs before Nov 9, 2026 saved only the first way. To get the other two, copy the code again (step 1)
and run `sbatch code/scripts/pace/search.sbatch yfcc4k`. Im2GPS3k needs a new run only for the
accuracy lines in its report.

One line of that report compares the search with G3's released results. The first runs, on Nov 5,
found the same first result for 99.13% (Im2GPS3k) and 99.47% (YFCC4k) of photos, and 99.4% top-20
overlap. Exact order is lower, 40.64% and 38.34%, for a reason not yet found. The Nov 10 YFCC4k run,
now in `results/`, matched both of those and had 99.04% overlap, the difference being at ranks 18 to 20.

## ANN sweep

`ann.sbatch` runs `analysis/ann_benchmark.py`. The queries are the test-photo embeddings
`E_g3_<test>.npy` that `search.sbatch` saved, so run that first. Start with a smoke run on the
first 200,000 index vectors and 200 queries, then the full index:

```
sbatch --mem=48G -t1:00:00 code/scripts/pace/ann.sbatch hnsw smoke
sbatch --mem=48G -t1:00:00 code/scripts/pace/ann.sbatch ivfpq smoke
sbatch code/scripts/pace/ann.sbatch hnsw full
sbatch --mem=64G code/scripts/pace/ann.sbatch ivfpq full
```

The smoke runs need 48 GB, not less: the benchmark loads the whole 38 GB `g3.index` before taking
the prefix. (Until Nov 13, 2026 this said 32 GB, which would have run out of memory.)

The log ends with `ANN DONE`. Each job writes `ann_<kind>_<mode>_<test>_<jobid>.json` (the
report) and `.faiss` (the built index) to `~/scratch/geocache/results/ann/`. A full HNSW index
is about 40 GB, so delete the `.faiss` files you no longer need, and copy the `.json` reports
into `results/` in git. Settings can be changed with environment variables, for example
`SEARCH_VALUES="32 64 128" HNSW_M=16 sbatch ...`; the defaults are at the top of the script.

The report gives recall@20 against exact search, and the batch and single-photo search times,
for each `efSearch` (HNSW) or `nprobe` (IVF-PQ). It does not save the ANN search results, so it
cannot yet show whether ANN changes the first result or the agreement score. Neither the full-index
build time nor its memory has been measured. Drafted Nov 13, 2026 and run only on a small fake
index on a Mac.

## If a job stops

- **Each job says why:** read its `.out` log, just above PACE's summary. In `search.sbatch`, the message "You are
  offline and the cache for model files..." is harmless: the same run on a Mac printed it and finished.
- **`search.sbatch` waits a long time:** it asks for CUDA 12 nodes, and `squeue -u $USER --start`
  may show an estimate. A waiting search job once showed the reason `BadConstraints` and still ran
  later, on a different GPU from the run before, so that reason alone is not a cause to cancel.
  Removing the `-C cuda12` line allows more GPUs, but a newer GPU can reject the PyTorch that G3 pins. The job would then stop early with a CUDA error, before loading the index.
