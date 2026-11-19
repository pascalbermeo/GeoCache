# Data

Nothing in this folder except this file is kept in git. Large files belong on PACE ICE scratch
storage: 300 GB and 1,000,000 files per person, against 30 GB for home (`pace-quota`, Nov 4). Scratch
is per person and has no backups. `scripts/pace/` fetches everything below onto it.

## In use now

GeoRanker's per-photo result files for the two standard test sets. Each row holds a test photo's
true location, the top 20 retrieved index photos with their locations, and 10 zero-shot VLM
guesses. That is enough to compare retrieval with a VLM without a GPU, photos or an index. The
files carry no similarity scores.

| File | Rows | Size | SHA-256 |
|---|---|---|---|
| `im2gps3k.csv` | 2,997 | 15.3 MB | `ebe94f6e61c21bb14760a697e860e38720e959272236ad3936223771e4a8faa3` |
| `yfcc4k.csv` | 4,536 | 25.1 MB | `3064409a4e77c9a76972a338c71b80e7057c99f5dd0767fa5b63a7d3e6aaa094` |

Source: [Applied-Machine-Learning-Lab/GeoRanker](https://github.com/Applied-Machine-Learning-Lab/GeoRanker/tree/2100e9e7c4b95000e16434c7d1fd4e6a4b8424d6/dataset),
pinned to commit `2100e9e`. To reproduce these historical released-file analyses,
start from the repository root and download the two public files into `data/`:

```bash
cd data
GEO_RELEASED_DATA_BASE=https://raw.githubusercontent.com/Applied-Machine-Learning-Lab/GeoRanker/2100e9e7c4b95000e16434c7d1fd4e6a4b8424d6/dataset
curl -fLO "$GEO_RELEASED_DATA_BASE/im2gps3k/im2gps3k.csv"
curl -fLO "$GEO_RELEASED_DATA_BASE/yfcc4k/yfcc4k.csv"
sha256sum im2gps3k.csv yfcc4k.csv
```

Compare the hashes with the table above before analysis. The commands and
interpretation for the historical comparison are also documented in
[`analysis/retrieval_vs_vlm.py`](../analysis/retrieval_vs_vlm.py).

Caveat: 467 of the 4,536 YFCC4k test photos are themselves in the index these files were made
with, so YFCC4k retrieval scores are inflated (`results/index_test_overlap.txt`).

## Index, chosen 2026-11-03

About 40 GB in all. The photos themselves, about 395 GB, are not needed unless the encoder
comparison returns.

| File | Role | Size | Access |
|---|---|---|---|
| [`g3.index`](https://huggingface.co/Jia-py/G3-checkpoint) | Exact FAISS index over MP16-Pro: `IndexFlatIP`, 2,304 dimensions, 4,122,119 vectors (read from the file header) | 38 GB, and about 38 GB of memory to search | Open |
| [`g3.pth`](https://huggingface.co/Jia-py/G3-checkpoint) | G3's model, which embeds the query photos | 1.8 GB | Open |
| [`metadata/MP16_Pro_filtered.csv`](https://huggingface.co/datasets/Jia-py/MP16-Pro) | Index row number to coordinates | 0.75 GB | Gated on Hugging Face: automatic approval, needs a login |

The same checkpoint repository has `I_g3_im2gps3k.npy` and `I_g3_yfcc4k.npy`: the top 20 index rows
for each test photo, with no similarity scores. Scores need the test photos, which
[G3's README](https://github.com/Applied-Machine-Learning-Lab/G3) links on MediaFire:

| File | Holds | Size | SHA-256 |
|---|---|---|---|
| `im2gps3ktest.zip` | All 2,997 Im2GPS3k test photos, plus 3 the test table does not list | 477 MB | `c3c069a7632983998efcfed52f77687bf6375984fcfb02ec0c5d21fc78ff1892` |
| `yfcc4k.zip` | All 4,536 YFCC4k test photos, plus a text file | 567 MB | `2c9da12d81a75ccf269cfaeb01a4217adb089d7b4fd84c8dc22b983ba7e2c415` |

MediaFire publishes no checksums, so these record the copies downloaded on Nov 5.

Downloaded so far, to `data/mp16pro/` and `data/g3/`. The coordinates file needs a Hugging Face login
with access to MP16-Pro.

```
hf download Jia-py/MP16-Pro metadata/MP16_Pro_filtered.csv --repo-type dataset --local-dir data/mp16pro
hf download Jia-py/G3-checkpoint I_g3_im2gps3k.npy I_g3_yfcc4k.npy im2gps3k_places365.csv yfcc4k_places365.csv --local-dir data/g3
```

| File | SHA-256 |
|---|---|
| `metadata/MP16_Pro_filtered.csv` | `9c53a91992f7d2d25dd079d36e0317d310b51cb475b52e77ad842c30090ea3cb` |
| `I_g3_im2gps3k.npy` | `12ee1bba2552c16d017384e43bcce78a5b740936894094f067e25720633de750` |
| `I_g3_yfcc4k.npy` | `21860e151131d42bfdb7175ae8628c44f13df52915eb0a872435e1032a9e18b0` |
| `im2gps3k_places365.csv` | `0f243d1e23cbb4ab8f0a83fa045ebae642dac2458fb94a1540db6f5f5588031d` |
| `yfcc4k_places365.csv` | `7de78c5d013d99eefa2a970707942166d08f96b4f9da403b8c3c5cab33228d32` |

## Candidates, not yet decided

| Dataset | Role | Size | Access |
|---|---|---|---|
| OSV-5M test subset | Hard, street-level workload | Not checked | Not checked |

Google Landmarks v2, the index in the proposal, was dropped on Nov 3. The reasons are in
`docs/findings/decision-record-2026-11-03.md`.
