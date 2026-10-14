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

## Candidates, not yet decided

| Dataset | Role | Size | Access |
|---|---|---|---|
| [MP16-Pro](https://huggingface.co/datasets/Jia-py/MP16-Pro) | Index photos with coordinates | About 395 GB of photos; metadata under 1 GB per file | Gated on Hugging Face: automatic approval, needs a login |
| [G3 checkpoint and index](https://huggingface.co/Jia-py/G3-checkpoint) | Ready-built exact FAISS index over MP16-Pro, 4.12M vectors | 38 GB index, 1.8 GB checkpoint | Open; coordinates need MP16-Pro's gated `metadata/MP16_Pro_filtered.csv` |
| OSV-5M test subset | Hard, street-level workload | Not checked | Not checked |
| [Google Landmarks v2](https://github.com/cvdfoundation/google-landmark) | Index in the proposal | About 595 GB | Public; ships no coordinates |

The reasons for and against each are in `docs/findings/decision-record-2026-10-13.md`.
