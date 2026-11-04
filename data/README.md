# Data

Nothing in this folder except this file is kept in git. Large files belong on PACE ICE scratch
storage; the team's quota there has not been found yet.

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
pinned to commit `2100e9e`. The download commands are in the top-level README.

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
[G3's README](https://github.com/Applied-Machine-Learning-Lab/G3) links on MediaFire. Those files
have not been downloaded or checked.

## Candidates, not yet decided

| Dataset | Role | Size | Access |
|---|---|---|---|
| OSV-5M test subset | Hard, street-level workload | Not checked | Not checked |

Google Landmarks v2, the index in the proposal, was dropped on Nov 3. The reasons are in
`docs/findings/decision-record-2026-11-03.md`.
