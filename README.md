# GeoCache
Selective Image Geolocation Through Calibrated Retrieval and VLM Escalation

CS 6220 Big Data Systems & Analytics, Fall 2026, Group 11: Pascal Bermeo, Joseph Townsend,
Zixuan Weng.

GeoCache answers "where was this photo taken" from an index of geotagged photos when a calibrated
router trusts the match, and sends the photo to a vision-language model (VLM) otherwise. The
hypothesis, design and plan are in the proposal, `docs/proposal/group11_project_proposal.pdf`.

## Status, 2026-11-05

- **Index:** MP16-Pro with G3's ready-built index, in place of Google Landmarks v2. Joseph chose
  this on Nov 3; Pascal's and Zixuan's agreement is not recorded. The tests are still undecided.
- **Scope:** the embedding agent and the encoder comparison are deferred, to add back if time
  allows. Every decision so far, with how it was reached and what is still open, is in
  `docs/findings/decision-record-2026-11-03.md`.
- **Pipeline:** `geocache/index/g3_search.py` embeds test photos and searches G3's index, and
  `scripts/pace/` runs it on PACE ICE. It has been tried on 32 photos of each test set, not yet on
  the whole index. The other packages in `geocache/` are empty.
- **Measurements:** three, all computed from released result files with no GPU, photos or index.
  See `results/`.

## Layout

| Path | What goes there |
|---|---|
| `geocache/` | The pipeline, one package per component in the proposal (section 3, p2–p3) |
| `geocache/agent/` | Embedding agent: picks the encoder and index for each photo. Deferred |
| `geocache/index/` | Searching G3's ready-built index and building approximate indexes from it |
| `geocache/router/` | Trust signals, calibration and the cutoff |
| `geocache/vlm/` | VLM escalation |
| `geocache/telemetry/` | Per-query route, latency, cost and outcome |
| `analysis/` | One-off measurement scripts |
| `scripts/pace/` | PACE ICE job scripts. Its README has the steps |
| `results/` | Small outputs and performance measurements, kept in git |
| `data/` | Datasets, kept out of git. `data/README.md` lists sources and checksums |
| `docs/findings/` | What the team has found, and summaries of the related papers |
| `docs/proposal/` | The submitted proposal |
| `docs/ai-log/` | One AI-use log per member, for the course's AI documentation |

Add `eval/` (metrics and baselines) when its first file exists.

## Reproduce the first measurements

Needs Python 3 and nothing else. From the repository root:

```
cd data
BASE=https://raw.githubusercontent.com/Applied-Machine-Learning-Lab/GeoRanker/2100e9e7c4b95000e16434c7d1fd4e6a4b8424d6/dataset
curl -sLO $BASE/im2gps3k/im2gps3k.csv
curl -sLO $BASE/yfcc4k/yfcc4k.csv
shasum -a 256 *.csv        # compare with data/README.md
python3 -I ../analysis/retrieval_vs_vlm.py   im2gps3k.csv yfcc4k.csv
python3 -I ../analysis/index_test_overlap.py im2gps3k.csv yfcc4k.csv
python3 -I ../analysis/agreement_router.py   im2gps3k.csv yfcc4k.csv
```

`analysis/g3_row_alignment.py` also needs numpy, pandas and the files in `data/README.md`, one of
which needs Hugging Face access to MP16-Pro. Its command is at the top of the script.

## AI use

The course requires every deliverable that used AI, the project included, to document how. Each
member keeps a log in `docs/ai-log/`; the format is in `docs/ai-log/README.md`.
