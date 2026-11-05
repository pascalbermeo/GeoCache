# Results

Outputs of the scripts in `analysis/`, run on 2026-10-13 against the two files listed in
`data/README.md` (checksums matched). They are computed from released files, not published
numbers. "Retrieval" is the first retrieved location with no re-ranking; "VLM" is the first of the
released zero-shot guesses.

| File | Script | What it shows |
|---|---|---|
| `retrieval_vs_vlm.txt` | `analysis/retrieval_vs_vlm.py` | Accuracy at 1 / 25 / 200 / 750 / 2,500 km, the right/wrong box, a scene split for Im2GPS3k, and a fixed-guess baseline |
| `index_test_overlap.txt` | `analysis/index_test_overlap.py` | YFCC4k test photos that are themselves in the index (467 of 4,536), and the scores with them removed |
| `agreement_router.txt` | `analysis/agreement_router.py` | How much a router could answer from the index using only geographic agreement of the top 10 results |
| `g3_row_alignment.txt` | `analysis/g3_row_alignment.py` | Run on 2026-11-03. Whether G3's precomputed search results line up with MP16-Pro's coordinates, and whether they match GeoRanker's files |
| `g3_sample_check.txt` | `geocache/index/g3_search.py`, `analysis/g3_sample_index.py` | Run on 2026-11-05 on a Mac. Whether the search script finds what G3 released, for 32 photos of each test set against real index rows |

## Headline numbers

- **Ceiling.** On Im2GPS3k, retrieval is right within 25 km on 34.03% of photos, so no router
  could answer more than that from this index without error.
- **Neither is right.** Retrieval and the VLM are both wrong within 25 km on 56.9% of Im2GPS3k.
- **Overlap.** With its own photos removed, YFCC4k retrieval within 25 km drops from 35.49% to
  28.51%.
- **Agreement signal.** Score = how many of results 2–10 lie within 25 km of result 1. Allowing
  10% of index answers to be wrong, the index answers 26.4% of Im2GPS3k, and the mix of index
  and VLM is right within 25 km on 36.20%, against 33.90% for the VLM alone. The cutoff was
  chosen on the same photos; split by photographer, the held-out error was 9.3% and 9.8%.
- **Same index.** G3's precomputed results and GeoRanker's files name the same top 20 index photos
  for every test photo, so the numbers above apply to G3's index, the one the project adopted.
  They were computed from released results; the team has not yet run the search itself.
