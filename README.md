# GeoCache
Selective Image Geolocation Through Calibrated Retrieval and VLM Escalation

CS 6220 Big Data Systems & Analytics, Fall 2026, Group 11: Pascal Bermeo, Joseph Townsend,
Zixuan Weng.

GeoCache answers "where was this photo taken" from an index of geotagged photos when a calibrated
router trusts the match, and sends the photo to a vision-language model (VLM) otherwise. The
hypothesis, design and plan are in the proposal, `docs/proposal/group11_project_proposal.pdf`.

## Status, 2026-11-09

- **Index:** MP16-Pro with G3's ready-built index, in place of Google Landmarks v2. Joseph chose
  this on Nov 3; Pascal confirmed his agreement in the Nov 9 working session (the earlier
  approval date was not supplied). Zixuan's agreement is not recorded. The tests are still undecided.
- **Scope:** the embedding agent and the encoder comparison are deferred, to add back if time
  allows. Every decision so far, with how it was reached and what is still open, is in
  `docs/findings/decision-record-2026-11-03.md`.
- **Pipeline:** `geocache/index/g3_search.py` embeds test photos and searches G3's index, and
  `scripts/pace/` runs it on PACE ICE. Saved Nov 5 reports cover the full 4,122,119-vector index
  on Im2GPS3k and YFCC4k. The router, VLM and telemetry packages remain placeholders.
- **Measurements:** offline analyses of released predictions, coordinate-alignment checks,
  sample-index checks and the full PACE search reports are in `results/`. Search-order differences
  remain unexplained; no end-to-end cost saving or conformal guarantee has been established.
- **Cutoff analysis:** `cutoff_for()` now checks every observed cutoff; empirical accepted-set
  error can fall again after a failing cutoff. Ten regression tests pass, and checksum-verified
  replays of both released datasets match the historical report exactly. See
  `results/cutoff_fix_validation_2026-11-09.txt`.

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
| `tests/` | Standard-library regression tests for the analysis code |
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


## Run regression tests

From the repository root, with Python 3 and no third-party packages:

```
python3 -m unittest discover -s tests -v
```

These tests cover empirical cutoff selection, including non-monotone error rates, ties,
empty input and boundary cases. They do not validate a conformal guarantee or the GPU pipeline.

## AI use

The course requires every deliverable that used AI, the project included, to document how. Each
member keeps a log in `docs/ai-log/`; the format is in `docs/ai-log/README.md`.
When assisting Pascal, record every request involving repository access, including read-only
questions, in his linked records. `AGENTS.md` preserves that instruction for future sessions.

## Framework draft for review, 2026-11-11

The additive implementation on `draft/framework-components-2026-11-11` connects fresh retrieval
to routing, VLM fallback and evaluation, with optional learned scoring and ANN experiments.
See [the draft guide](docs/findings/framework-draft-2026-11-11.md) for commands, its relationship
to `test-plan-rulings`, validation and remaining decisions. Existing source files are unchanged.
The status and historical measurements above remain the baseline; real end-to-end accuracy,
cost savings and a dataset-level calibration guarantee have not been measured for this draft.
