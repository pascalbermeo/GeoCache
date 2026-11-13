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
| `g3_search_im2gps3k.txt` | `geocache/index/g3_search.py`, through `scripts/pace/search.sbatch` | Run on 2026-11-05 on PACE. The search of the whole index for every test photo: time taken, and agreement with G3's released results |
| `g3_search_yfcc4k.txt` | The same, as changed on 2026-11-09 | Run on 2026-11-10 on PACE. The same, searched 220 deep so the top 20 can be kept three ways (decision-record row 13): as returned, without the photo's own copy, and without any photo by its photographer. Ends with accuracy within 1 to 2,500 km for each |
| `cutoff_fix_validation_2026-11-09.txt` | `tests/test_agreement_router.py`; before/after runs of `analysis/agreement_router.py` | Regression validation of the cutoff fix. Ten tests pass; checksum-verified replays of both released datasets match the historical report exactly. No new geolocation-performance claim. |
| `im2gps3k_photographer_split_2026-11-13.json` | `analysis/im2gps3k_split.py` | Written on 2026-11-13. The agreed Im2GPS3k photographer split (decision-record row 12): seed, source checksum, and the photographers in each half with their photo counts. 1,499 and 1,498 photos, 99 photographers each |

## Headline numbers

- **Ceiling.** On Im2GPS3k, retrieval is right within 25 km on 34.03% of photos, so no router
  could answer more than that from this index without error.
- **Neither is right.** Retrieval and the VLM are both wrong within 25 km on 56.9% of Im2GPS3k.
- **Overlap.** With its own photos removed, YFCC4k retrieval within 25 km drops from 35.49% to
  28.51%.
- **Same photographer.** With every index photo by the test photo's photographer removed too,
  YFCC4k search within 25 km falls to 17.13%, below the VLM's 19.25%. As returned it is 35.52%, and
  28.53% with only the photo's own copy removed. For 1,572 of the 4,536 photos the top 20 had photos
  by the same photographer, and for 1,081 one of them came first. Im2GPS3k shares no photographers
  with the index, so its figures do not change.
- **Agreement signal.** Score = how many of results 2–10 lie within 25 km of result 1. Allowing
  10% of index answers to be wrong, the index answers 26.4% of Im2GPS3k, and the mix of index
  and VLM is right within 25 km on 36.20%, against 33.90% for the VLM alone. The cutoff was
  chosen on the same photos; split by photographer, the held-out error was 9.3% and 9.8%.
- **Same index.** G3's precomputed results and GeoRanker's files name the same top 20 index photos
  for every test photo, so the numbers above apply to G3's index, the one the project adopted.
  They were computed from released results.
- **Reproduced.** The team's own search of the whole index finds the same first result as G3 for
  99.13% of Im2GPS3k (2,971 of 2,997) and 99.47% of YFCC4k (4,512 of 4,536), and 99.4% of the top
  20 overlap. The same 20 in the same order: 40.64% and 38.34%, close to the 32-photo check; the
  cause of the order difference has not been found. The Nov 10 YFCC4k run, searched 220 deep on a
  different GPU node, gave the same 99.47% and 38.34% but a top-20 overlap of 99.04%, against
  99.41% on Nov 5. Of the 871 entries of G3's top 20 that it lacks, 857 sit at G3's ranks 18 to 20,
  so the change is at the edge of the list. Which of the two differences caused it is not known,
  because the Nov 5 files were overwritten.
- **Search speed.** One photo at a time, the search takes a median of about 3.0 seconds on 16 CPU
  threads, because it compares the photo with all 4,122,119 index vectors. All test photos at once:
  about 136 ms per photo.
