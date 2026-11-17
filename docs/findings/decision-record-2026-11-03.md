# GeoCache project progress: decision record

Nov 3, 2026, updated Nov 13 · @Jay

**Update recorded Nov 9, 2026:** Pascal confirmed his agreement with the current scope
(rows 11, 17 and 18: MP16-Pro, G3's ready-built index and deferred embedding agent / encoder
comparison). He stated that he had already given agreement; its original date was not supplied.
Zixuan's agreement and notification of the instructor remain unrecorded. This update corrects
Pascal's current approval status; earlier AI-log entries retain the evidence available at their
respective snapshots. Source: [Pascal's Nov 9 working session](../ai-log/pascal-bermeo.md).

**Update recorded Nov 13, 2026:** Jay confirmed rows 11, 17 and 18 on Nov 7, and Pascal on Nov 9
(above). Pascal has also agreed to Jay's rulings on rows 12 to 16; Jay reported this on Nov 13,
and the date of Pascal's agreement was not supplied. Zixuan's agreement to rows 11 to 18 is not
recorded. Source: [Joseph's AI log, Nov 11 to 13](../ai-log/joseph-townsend.md).

**Update recorded Nov 13, 2026, later the same day:** with all three members present, Jay
reported in one Claude Code session that Zixuan agrees to rows 11 to 18, and the team settled the
YFCC4k cutoff, the error limit and confidence level, the VLM, the role split and the photographer
split. The instructor has not been told about the scope change; the team does not expect to send
an email. See [Task 1 decisions, Nov 13](#task-1-decisions-nov-13). The earlier Nov 13 note above
is kept as written. Source: [Joseph's AI log, Nov 13 Task 1 entry](../ai-log/joseph-townsend.md).

> **Snapshot.** Exported on 2026-10-13 from the decision record in Claude Docs (revision 48), then
> updated by hand on 2026-11-03 with the same edits made to that document. AI use:
> drafted with Claude (Opus 5.5). It cites files in the course-notes folder `courses/CS-6220/project/`.
> In this repository, `PROGRESS.md` is `docs/ai-log/joseph-townsend.md`, the three scripts are in
> `analysis/`, the proposal is in `docs/proposal/`, and `GeoCache-paper-summaries.pdf` is
> `docs/findings/paper-summaries.pdf`. `Proposal_AI_Documentation.pdf` and
> `Group11_Proposal_GeoCache.docx` are not in this repository. On 2026-11-10 the rulings on rows 12
> to 16 were added to this copy only; the Claude Docs document does not have them yet. Nor does it
> have the Nov 13 update on who agreed.

GeoCache has a submitted proposal, a settled data and test plan, and a search of G3's index that reproduces G3's released results. The router, the VLM step and telemetry are not built. The Oct 2 proposal settled the design. On Nov 3, Jay replaced Google Landmarks v2 with MP16-Pro and G3's ready-built index, and deferred the embedding agent and the encoder comparison. Jay confirmed these on Nov 7 and Pascal on Nov 9. Jay ruled on the test plan, rows 12 to 16, between Nov 7 and Nov 10, and Pascal has agreed to those rulings. Zixuan agreed to rows 11 to 18 on Nov 13, when the team also settled the cutoff settings, the VLM and the roles. The demo slides are due Nov 30, 2026.

Each row of the decision log carries a status the team can change when it rules.

## Decision log

All eighteen decisions are settled.

| # | Decision | Status | Date |
| --- | --- | --- | --- |
| 1 | Answer from a retrieval index and call the VLM only when the match is not trusted | Decided | Oct 2 |
| 2 | Judge a match with several trust signals, not the distance to the nearest image alone | Decided | Oct 2 |
| 3 | Keep an embedding agent in front, as a small classifier, checked first by an oracle-gap test. Row 18 defers this | Decided | Oct 2 |
| 4 | Build the router as a learned score, calibrated per index, plus a cutoff set by conformal risk control. Row 15 starts with an untrained score and sets the cutoff with reference \[25\]'s method | Decided | Oct 2 |
| 5 | Test one hypothesis: GeoCache costs less than always-VLM once the hit rate passes the break-even rate h\* | Decided | Oct 2 |
| 6 | Treat the tool-using VLM agent as a stretch goal | Decided | Oct 2 |
| 7 | Claim novelty against GeoRouter: GeoCache skips the VLM call, GeoRouter runs both paths first | Decided | Oct 2 |
| 8 | Use Google Landmarks v2 as the index, with its test split, an OSV-5M subset and Im2GPS3k as tests. Row 11 replaces the index. Rows 12 to 14 replace the tests | Decided | Oct 2 |
| 9 | Choose data that the related work shares, so results compare with at least one paper | Decided | Oct 12 |
| 10 | Check any project-wide choice against all four related-work sectors | Decided | Oct 13 |
| 11 | Index: MP16-Pro in place of Google Landmarks v2 | Decided | Nov 3 |
| 12 | Main test: Im2GPS3k, split by photographer into two halves. Tune on each half, test on the other, and report over all 2,997 photos | Decided | Nov 7 |
| 13 | Second test: YFCC4k, reported as released, with its 467 own photos removed, and with every photo by the same photographer removed, the headline. It uses the Im2GPS3k cutoff unchanged | Decided | Nov 9 |
| 14 | Hard workload: an OSV-5M subset of 1,000 to 2,000 photos searched against `g3.index`, as a stretch goal. Drop the Google Landmarks v2 test split | Decided | Nov 10 |
| 15 | Tune the router's cutoff on Im2GPS3k photos, not on MP16-Pro photos held out of the index. Start with the agreement score, and bound the share of index answers that are wrong with reference \[25\]'s method | Decided | Nov 10 |
| 16 | Target GeoRouter as the paper to improve on, with the claim made on cost at matched accuracy | Decided | Nov 10 |
| 17 | Use G3's ready-built index and G3's own search model as the only encoder | Decided | Nov 3 |
| 18 | Defer the embedding agent and the encoder comparison, and add them back only if time allows | Decided | Nov 3 |

Rows 1 to 8 are in the proposal submitted on Oct 2. Rows 9 and 10 are the working rules for the data step: row 9 follows the instructor's Oct 8 advice, and row 10 the need for the Oct 15 presentation to cover all four sectors. Rows 11 to 16 come from the Oct 12 and Oct 13 dataset reviews. Jay adopted row 11 on Nov 3 and added rows 17 and 18. Jay confirmed all three on Nov 7, and Pascal on Nov 9. Jay ruled on rows 12 to 16 between Nov 7 and Nov 10, and Pascal has agreed to them; Jay reported this on Nov 13, and the date of Pascal's agreement was not supplied. Zixuan agreed to rows 11 to 18 on Nov 13. The rulings and the Nov 13 decisions are in the last two sections before the open decisions.

## How the design was decided (rows 1 to 8)

The design came out of one AI-assisted session on Oct 2 and a hand revision by the team. Most choices began as a proposed idea that was then reviewed for soundness and cost. T1 to T6 are the tasks in `Proposal_AI_Documentation.pdf`; page numbers are the proposal's.

| # | What prompted it | What settled it | Recorded in |
| --- | --- | --- | --- |
| 1 | The starting topic, VLM geolocation, lacked novelty | Six directions were ranked by fit to a big-data-systems course. The top one, a retrieval cascade with calibrated uncertainty, was adopted | T1; p1 |
| 2 | The first plan compared the distance to the single nearest image | A review found that distance uncalibrated: it varies with how densely a region is covered and fails on lookalikes | T2; p2 |
| 3 | An agent that picks the encoder for each image was added | Moving agentic work to the escalation path was considered. The agent stayed in front on two conditions: it stays cheap, and an oracle-gap test shows the choice matters | T3; p2, p4 |
| 4 | How to set the router's confidence interval was open | The question was split into a score and a cutoff. Distances from different encoders cannot be compared, so calibration is per index | T5; p2 |
| 5 | It was unclear whether a learned router beats running the VLM on every image | The break-even rate, h\* = overhead ÷ VLM cost, made the question measurable. A falsifiable hypothesis with a plan if it fails was added | T5, T6; p1, p3 |
| 6 | The Round 7 edit that folded in the hypothesis | The tool-using VLM agent became a stretch goal, with its extra cost counted | Appendix B; p3 |
| 7 | The first draft's related work was written from memory and missed GeoRouter | GeoRouter was found during the revision, and the novelty claim was narrowed | T1, Team revision; p1 |
| 8 | The plan started from landmark images | The first draft named Google Landmarks v2 and the tests. No check of which data the geolocation papers use is recorded | T2, T4; p3 |

The hand revision also set the error bound to a distance D in place of 25 km and relabelled always-VLM a reference baseline. It added a best-fixed-encoder baseline and the 100 km and 1,500 km thresholds, and tied index scale to available resources.

Two caveats were recorded with these decisions and are still open. The proposal states the conformal bound without its exchangeability condition. The break-even formula leaves out the one-time cost of building the index.

## How the data plan was reached (rows 9 to 11)

MP16-Pro was adopted as the index on Nov 3 because it is the only data the geolocation papers share. Google Landmarks v2 is the index or test set of none of them.

1. **Oct 2.** The proposal names Google Landmarks v2 as the index, joined to coordinates through Wikidata (p3).
2. **Oct 8, instructor meeting.** Advice: pick one set of related work and use the dataset it shares, so the project shows progress over at least one paper. Prefer open code and pre-trained parts, and use the hardest dataset.
3. **Oct 12.** The search for a dataset common to the cited work (row 9) covered five geolocation papers: G3 and GeoRouter index MP16-Pro, and Img2Loc indexes its parent set, MP-16. The other three sectors share no dataset. The first recommendation was MP16-Pro.
4. **Oct 13.** That recommendation had been checked against one sector only, so it was re-checked against all four (row 10). The 25 cited papers and GeoRanker were searched for their data, limits and assumptions, not read end to end.
5. **Oct 13.** The recommendation held for the index. It changed for YFCC4k (row 13) and for how the router is tuned (row 15).

|  | MP16-Pro | Google Landmarks v2 |
| --- | --- | --- |
| Use in the geolocation papers | Index for G3 and GeoRouter; Img2Loc uses MP-16 | Index or test set of none. PIGEON's second model trains on 340,579 of its photos |
| Coordinates | A GPS tag on every photo | None in the release, so a Wikidata join is needed |
| Images to download | About 395 GB | About 595 GB |
| Ready-made parts | G3's checkpoint and a 38 GB exact index of about 4.12 million vectors | Not checked |

DINOv2, one of the proposal's encoders, was trained on 1.58 million Google Landmarks v2 photos. That would blur an encoder comparison run on the same data.

The four-sector check, which decided step 5:

| Sector | Can MP16-Pro carry it? | What it takes |
| --- | --- | --- |
| Geolocation | Yes | It is the index G3 and GeoRouter use, with Im2GPS3k as the test |
| Routing and caching | Yes, with conditions | The five text papers share no data with any image set. GeoRouter is the only image router, and it uses MP16-Pro. The hit rate must be measured without the YFCC4k overlap |
| Retrieval at scale | Yes for systems measurements, no for landmark matching | About 4.12 million vectors is the scale of Google Landmarks v2. Comparing encoders needs the photos or a subset |
| Trust and calibration | Yes, with conditions | Run the search ourselves to get similarity scores. Tune and test on photos from one pool, split by photographer |

No dataset covers all four sectors by sharing data with the cited papers. In three of the four, most of the cited work uses no geolocation data.

## How the tests were chosen (rows 12 to 14)

This section gives the reasoning of Oct 13. Im2GPS3k was recommended as the main test because all three target papers report on it and none of its photos is in the index. YFCC4k moved to second place because 467 of its 4,536 photos are in the index. The Nov 7 to 10 rulings changed rows 12 and 13; see the section on them.

| Test | Proposed role, Oct 13 | Why | Evidence |
| --- | --- | --- | --- |
| Im2GPS3k, 2,997 photos | Main test, split by photographer into a tuning half and a test half | Img2Loc, G3 and GeoRouter all report on it. No test photo retrieves itself | 198 photographers took it and ten of them supply 32.6%. A random split would put one person's photos on both sides |
| YFCC4k, 4,536 photos | Second test, reported two ways | 467 photos (10.3%) are in the index and retrieve themselves. The papers do not mention removing them | Search within 25 km is 35.49% as released and 28.51% with the photo's own copy removed |
| OSV-5M subset | Hard workload with few index hits | Street-level photos. No training image lies within 1 km of a test image | OSV-5M p4. Already in the proposal (p3) |
| Google Landmarks v2 test split | Dropped with the index | No coordinates in the release. 99% of its 118k test images are out-of-domain | GLDv2 p2 to p3; the release README |

The overlap was found on Oct 13 by matching Flickr photo ids in the file names of GeoRanker's released results. The Oct 12 entry had listed the check as open and said it needed gated data. The overlap is between test photos and the index the search reads; it is not the VLM recalling training photos.

On Im2GPS3k the first search result is within 25 km on 34.03% of photos, and the VLM's first guess on 33.90%. Both are wrong on 56.9%. So the index can answer about a third of this test at most, and the break-even rate h\* will be set against that ceiling.

- These figures use G3's search, as released in GeoRanker's files, and GeoRanker's VLM guesses. The team has run neither model.
- The proposal's 2,000 calibration queries (p3) do not fit in a tuning half of about 1,500 photos.
- OSV-5M says 35% of Im2GPS3k cannot be located by eye. The source is one sentence, with no procedure given.

## How the router plan was reached (rows 15 and 16)

The cutoff should be tuned and tested on photos from one pool, because both calibration papers the proposal cites assume it.

**Row 15, tuning.** The Oct 12 plan tuned on MP16-Pro photos held out of the index. The Oct 13 check found that conformal risk control (the proposal's reference \[20\]) assumes exchangeable tuning and test data, and selective classification (reference \[25\]) assumes a labelled sample from the test distribution. The plan was corrected to two halves of Im2GPS3k. A cutoff tuned there carries no guarantee over to OSV-5M.

**Row 16, GeoRouter.** It is the only image router in the cited work, and it uses MP16-Pro and Im2GPS3k.

- It runs search and the VLM on every photo before it routes (Figure 2, p4).
- It reports the router's own overhead only: 0.1054 s per photo and about 65 GiB of GPU memory on Im2GPS3k (Appendix J).
- Across the five distance thresholds it averages 61.61 on Im2GPS3k, against 65.84 for its own oracle (Table 3, p8).
- No code or routing dataset was found.

One caution for the novelty claim. GeoRouter's ablation routes without the VLM's answer and averages 60.25, against 61.60 for the full router (Table 2, p7). So deciding before the VLM answers is not untested. What GeoCache adds is using that decision to skip the call, with a cost target and an error bound. That framing is an interpretation, not the paper's.

**What this means for the build.** GeoRanker's released files hold the coordinates of the top 20 results and no similarity scores. Three of the proposal's four trust signals need scores, so the team must run the search itself. The fourth, geographic agreement, needs only coordinates.

**First check of that signal, Oct 13.** The score is how many of results 2 to 10 lie within 25 km of result 1. On Im2GPS3k all nine agree for 374 photos, and the index is right on 96.5% of them. None agree for 1,461 photos, and it is right on 3.4%.

With the cutoff set for at most 10% error among index answers, the index answers 26.4% of Im2GPS3k. Accuracy within 25 km is then 36.20%, against 33.90% for always-VLM. The cutoff was chosen on the same photos; chosen on half the photographers and applied to the other half, the error was 9.3% and 9.8%.

Interpretation: the signal separates right from wrong index answers, so the hypothesis is worth testing. The saving is capped by the index's 34% hit rate, and h\* is not yet measured.

## Scope decision, Nov 3 (rows 11, 17 and 18)

Jay chose MP16-Pro with G3's ready-built index and deferred the embedding agent and the encoder comparison. The aim is a measured h\* before the demo slides are due on Nov 30.

| Area | Effect |
| --- | --- |
| Index | One exact index, `g3.index`, replaces the proposal's two or three indexes. The 395 GB of photos is not needed unless the encoder comparison returns |
| Search model | G3's `g3.pth` embeds every query. It is not one of the proposal's three encoders |
| Left out for now | Objective 3 (p1), the oracle gap, the best-fixed-encoder and rank-fusion baselines (p4), and the novelty claim on per-image embedding selection (p3) |
| Break-even | With no agent, h\* = (C_embed + C_search + C_router) ÷ C_vlm |
| Systems measurements | Build time can be measured only for approximate indexes. `g3.index` stores raw vectors, so those can be built from it without the photos. This has not been tried |
| Adding them back | The agent needs a second index to choose between, so it depends on the encoder comparison. That needs a new index, built from the photos or a subset |

Checked on Nov 3, without running the search:

- **Index.** The header of `g3.index` shows a flat inner-product FAISS index with 2,304 dimensions and 4,122,119 vectors. It needs about 38 GB of memory.
- **Scores.** `I_g3_im2gps3k.npy` holds the top 20 row numbers for 2,997 photos and no scores. The team must still embed the test photos and run the search to get similarity scores.
- **Coordinates.** The gated metadata file has 4,122,119 rows, one per index vector, and turns G3's row numbers into coordinates. No row has missing coordinates.
- **Test photos.** G3's README links the Im2GPS3k and YFCC4k photos on MediaFire. The links respond, but the files were not downloaded.
- **Same search as the earlier measurements.** G3's precomputed results name the same top 20 index photos as GeoRanker's files, on all 2,997 Im2GPS3k and 4,536 YFCC4k photos. So the 34.03% ceiling, the agreement-signal figures and the 467 overlapping photos all apply to this index. With coordinates shifted out of line as a control, Im2GPS3k accuracy within 25 km falls to 0.23%.
- **Not yet checked on Nov 3.** The precomputed results had not been reproduced from `g3.index` and `g3.pth`. The Nov 5 runs on PACE did so: the same first result for 99.13% of Im2GPS3k and 99.47% of YFCC4k photos (`results/g3_search_*.txt`).

Sources: [Jia-py/G3-checkpoint](https://huggingface.co/Jia-py/G3-checkpoint), [Jia-py/MP16-Pro](https://huggingface.co/datasets/Jia-py/MP16-Pro) and [G3's code](https://github.com/Applied-Machine-Learning-Lab/G3).

## Test-plan rulings, Nov 7 to 10 (rows 12 to 16)

Jay ruled on rows 12 to 16 between Nov 7 and Nov 10, after confirming rows 11, 17 and 18 on Nov 7. Pascal confirmed rows 11, 17 and 18 on Nov 9, and has agreed to these rulings; Jay reported this on Nov 13, and the date of Pascal's agreement was not supplied. Zixuan's agreement is not recorded.

| # | Ruling | What it means for the build |
| --- | --- | --- |
| 12 | Split Im2GPS3k by photographer into halves A and B. Tune on A and test on B, then the reverse, and report over all 2,997 photos | Every photo is answered by a cutoff that never saw its photographer, and the results compare with the papers, which report on all 2,997. Each fold tunes on about 1,500 photos, not the proposal's 2,000 (p3). The list of photographers in each half is to be committed |
| 13 | Report YFCC4k three ways: as released, with the photo's own copy removed, and with every photo by the same photographer removed. The last is the headline. YFCC4k uses the Im2GPS3k cutoff unchanged, as a transfer test | The exclusion happens in the search, not by filtering the released top 20. `g3_search.py` searches 220 deep and keeps the first 20 that survive. MP16-Pro has at most 199 photos per photographer, so this equals searching an index without them |
| 14 | Search an OSV-5M subset of 1,000 to 2,000 photos against `g3.index`, after the Im2GPS3k pipeline works, as a stretch goal. Drop the Google Landmarks v2 test split | No new index, in line with row 17. It shows whether the router sends almost every photo to the VLM when the index rarely hits |
| 15 | Tune the cutoff on Im2GPS3k photos. Start with the agreement score, which needs no training. Keep the proposal's limit, the share of index answers that are wrong, and set the cutoff with reference \[25\]'s method in place of conformal risk control \[20\] | The guarantee covers Im2GPS3k only; YFCC4k and OSV-5M results are transfer tests without one. A trained score, if added, is trained on MP16-Pro photos so the Im2GPS3k photos stay unseen |
| 16 | Position against GeoRouter, with the claim made on cost at matched accuracy | Four setups, measured with the team's own parts: always-VLM, always-index, both run with the better answer kept for each photo (43.14% within 25 km on Im2GPS3k, the upper bound), and GeoCache. GeoRouter reaches 50.48% with Gemini-2.5-Flash and has no released code, so its numbers are cited as context only. G3 and always-VLM are the measured baselines |

**Why row 13 gained a third way, Nov 7.** MP16-Pro's metadata names the photographer of each index photo. A check of G3's released top 20 against it found:

- Im2GPS3k shares no photographers with the index (0 of 198), so its results do not change.
- 2,437 of YFCC4k's 3,481 photographers also have index photos, and they took 68.6% of its test photos. For 23.8% of the test photos, the first result is by the same photographer.
- Search within 25 km on YFCC4k is 35.49% as released, 28.51% with the photo's own copy removed, and 17.00% with the photographer's photos removed. The VLM alone gets 19.25%.
- Among YFCC4k photos the agreement signal would trust (score 5 or more), 39% have a first result by the same photographer. Accuracy on that set falls from 90.5% to 68.0% once those photos are removed.

The check filtered the released top 20, so 17.00% is slightly low: for 48 photos all 20 results were by the same photographer and count as wrong. Its script is not yet in `analysis/`. The search with the exclusion built in, `g3_search.py` as changed on Nov 9, gives the exact figures. It was tested on a Mac with synthetic data.

**Exact figures, Nov 10.** That search, run on PACE over the whole index (`results/g3_search_yfcc4k.txt`), puts YFCC4k within 25 km at 35.52% as returned, 28.53% with the photo's own copy removed, and **17.13%** with the photographer's photos removed. The VLM alone gets 19.25%. A check of the saved top 20 against MP16-Pro's metadata found no result by the test photo's photographer in the last of the three, and 20 results for every photo.

**Row 14, OSV-5M download, checked Nov 10.** The Hugging Face dataset `osv5m/osv5m` needs no access request and is licensed CC BY-SA 4.0. Its test set is 210,122 photos in five zip files (four of 50,000 and one of 10,122), 9.43 GB in all, plus a 116 MB table with coordinates, country, the drive each photo came from (`sequence`) and the photographer (`creator_username`). Suggested, not ruled: download all five zips and sample at random from the table, at most one photo per drive, because frames from one drive are near-duplicates and a single zip may not be a random sample. It is not yet in the download job.

**Row 15, interpretation.** Conformal risk control needs a loss that only falls as the cutoff rises, and the share of index answers that are wrong need not. That \[25\]'s method bounds that share is a reading of the two papers, not yet checked by whoever owns calibration. `analysis/agreement_router.py` picks the cutoff from the plain error rate on the tuning photos, with no confidence margin. A cutoff set with a margin answers at most as many photos from the index as its 26.4%, and likely fewer.

## Task 1 decisions, Nov 13

Task 1 of `docs/findings/remaining-work-2026-11-13.md`. Jay put these questions to the team in a
Claude Code session on Nov 13 and stated that all three members were present for the decisions.
The answers were entered through Jay's session; the session record is in
[Joseph's AI log](../ai-log/joseph-townsend.md), with a pointer entry in
[Pascal's](../ai-log/pascal-bermeo.md).

| Item | Decision | What it means for the build |
| --- | --- | --- |
| Rows 11 to 18 | Zixuan agrees to all eight rows | All three members have now agreed to rows 11 to 18 |
| Row 15, error limit | α = 0.10: at most 10% of the photos answered from the index may be more than 25 km off | The `--alpha 0.10 --error-km 25` settings of Pascal's `crossfit` and `calibrate` commands |
| Row 15, confidence level | 95% (δ = 0.05) | `--delta 0.05`. Crossfit gives each fold δ/2 and corrects for the 10 cutoffs tried |
| Row 13, YFCC4k cutoff | One cutoff tuned on all 2,997 Im2GPS3k photos, used unchanged on YFCC4k | Pascal's `calibrate` command on all of Im2GPS3k. YFCC4k results are a transfer test with no guarantee |
| Row 12, photographer split | Pascal's `photographer_folds` with the seed `im2gps3k-split-2026-11-13`, fixed before any real run and not to be changed | Committed in `results/im2gps3k_photographer_split_2026-11-13.json`, written by `analysis/im2gps3k_split.py`: 1,499 photos and 99 photographers in half 0, 1,498 and 99 in half 1, no photographer in both. Crossfit with the same seed on the same 2,997 photos assigns every photo to the same half (checked Nov 13) |
| VLM and compute | Qwen2.5-VL-7B, served with vLLM on PACE ICE | Pascal's client needs the exact served model ID. Serve it in an environment separate from G3's |
| Roles | Zixuan: VLM baseline, then router calibration. Pascal: end-to-end runs, debugging, and starting the report. Jay: cost, systems and ANN measurements, then evaluation | Agreed in a side conversation of Jay's session; Jay confirmed it in the main session. Slides (Nov 30), the demo (Dec 3), finishing the report and repository cleanup have no owner yet |
| Instructor | Not told about the scope change. The team does not expect to send an email | Recorded as a fact, not an open task |

PR #5, listed in Task 1, was merged by Pascal on Nov 13 (`0ebcca0`) before these decisions.

**What the α choice is expected to give, an illustration only.** Worked out in the session from
GeoRanker's released Im2GPS3k files (G3's search and the released VLM guesses, not team runs) with
Pascal's `calibrate`, and a different seed from the one agreed: at α = 0.10 and 95%, both folds
chose cutoff 8 and the index answered 17.6% of photos, with 4.6% of those wrong. Accuracy within
25 km was 34.73%, against 33.90% for always-VLM. One cutoff on all 2,997 photos was 7, answering
20.7%. α = 0.15 would answer about 25%, and α = 0.05 qualifies no cutoff. A hit rate near 18%
means GeoCache saves only if h\* turns out lower than that.

**Checks still owed under row 15.** The decided bound assumes photos are independent. Photos by one
photographer are not, so Pascal's code reports `guarantee_established=false` (framework draft,
"Scoring and calibration choices"). Whoever owns calibration, now Zixuan, should still check that
the method gives the bound row 15 asks for.

## Open decisions

Five questions are open. On Nov 13 the team settled six of the nine listed before; three of
those are still open, and two new items were added. See the section above.

- [x] ~~Confirm rows 11 to 18 with Zixuan, and tell the instructor.~~ Zixuan agreed on Nov 13. The instructor has not been told, and the team does not expect to send an email.
- [x] ~~Commit the list of photographers in each Im2GPS3k half (row 12).~~ Committed Nov 13.
- [x] ~~Confirm which Im2GPS3k cutoff YFCC4k uses (row 13).~~ One cutoff tuned on all 2,997 photos.
- [x] ~~Choose the confidence level for row 15's guarantee.~~ 95%, with α = 0.10. The check of \[25\]'s method is still owed by the calibration owner.
- [x] ~~Confirm the VLM and the compute.~~ Qwen2.5-VL-7B with vLLM on PACE ICE. PACE ICE gives each person 30 GB of home and 300 GB of scratch storage (checked with pace-quota on Nov 4); scratch is not shared between members.
- [x] ~~Name an owner for each role.~~ Split recorded above; see the next item.
- [ ] Name owners for slides (Nov 30), the demo (Dec 3), finishing the report, and repository cleanup.
- [ ] Get Pascal and Zixuan access to `Jia-py/MP16-Pro` on Hugging Face. Jay has access. It is gated with automatic approval, and the ready-built index is unusable without its metadata file.
- [ ] Settle two points in the Oct 8 meeting notes: the dataset written as "gcore/ccore", and which of VLM and router comes first in the right/wrong box.
- [ ] Agree how work is split between the team repository and the project notes folder.
- [ ] Bring the Claude Docs copy of this record up to date. It lacks the Nov 10 rulings and both Nov 13 updates.

**Historical status captured Nov 3 (superseded for repository/search status by the Nov 5 reports and current README):**
The proposal's tasks for the weeks of Oct 5 to Oct 26 were not recorded as done, including the environment, the always-VLM baseline on 500 images, the first index of 100k images and the oracle-gap test. The team repository, `pascalbermeo/GeoCache`, has one commit on main, a README from Oct 8, and PR #1 open without review since Oct 14. Work kept elsewhere by teammates is not visible in these files.

## Sources

Every statement here comes from the files below, unless it is marked as an interpretation. The files are in `courses/CS-6220/project/`.

| Source | Used for |
| --- | --- |
| `group11_project_proposal.pdf`, p1 to p5 | Rows 1 to 8, the schedule and the roles. Page numbers written p1 to p5 are this file's |
| `Proposal_AI_Documentation.pdf` and its `.tex` source | How rows 1 to 8 were reached, and the team's hand revision |
| `Group11_Proposal_GeoCache.docx` | The data the AI draft named (row 8) |
| `PROGRESS.md`, entries for Oct 12 and Oct 13 | Rows 9 to 16, the Oct 8 meeting notes, and every paper claim with its page number |
| `PROGRESS.md`, entry for Nov 7 to 10 | The rulings on rows 12 to 16, and Jay's Nov 7 confirmation of rows 11, 17 and 18 |
| `docs/ai-log/pascal-bermeo.md`, Nov 9 working session | Pascal's confirmation of rows 11, 17 and 18 |
| `PROGRESS.md`, entry for Nov 11 to 13 | Pascal's agreement to rows 12 to 16, as reported by Jay |
| A check of Nov 7, run on G3's released top 20 and MP16-Pro's metadata; its script is not yet in `analysis/` | The photographer figures in the rulings section |
| [`osv5m/osv5m` on Hugging Face](https://huggingface.co/datasets/osv5m/osv5m), read Nov 10 | The OSV-5M download figures |
| `analysis/retrieval_vs_vlm.py`, `analysis/index_test_overlap.py`, `analysis/agreement_router.py` | Every measured number in this record, except the photographer, OSV-5M and PACE search figures |
| `results/g3_search_im2gps3k.txt`, `results/g3_search_yfcc4k.txt` | The searches of `g3.index` on PACE: Im2GPS3k on Nov 5, YFCC4k on Nov 10 with the exclusions of row 13 |
| [GeoRanker's released results](https://github.com/Applied-Machine-Learning-Lab/GeoRanker), commit `2100e9e` | The data those three scripts read |
| [pascalbermeo/GeoCache](https://github.com/pascalbermeo/GeoCache) | State of the team repository, read on Nov 3 |
| G3's checkpoint repository and code repository, linked in the scope decision section | Rows 17 and 18, read on Nov 3 |

- **Measurements.** The three scripts were re-run on Oct 13 against GeoRanker's two files, whose checksums match those in `PROGRESS.md`. Every measured number above matched.
- **Paper claims.** These are carried over from `PROGRESS.md`. The papers were not reopened for this record, and most were searched, not read end to end.
- **Corrections.** `PROGRESS.md` lists 27 corrections to earlier statements in the record, 9 from Oct 12 and 18 from Oct 13. Those that changed a decision are described above.
- **AI use.** This record was drafted with an AI tool, Claude (Opus 5.5, in Claude Code). The prompts are logged word for word in `PROGRESS.md`, because the project must document its AI use (p3).

For what each cited paper says, see `GeoCache-paper-summaries.pdf`. It was not reopened for this record.

## Implementation correction, Nov 9: empirical cutoff selection

`analysis/agreement_router.py::cutoff_for()` previously stopped at the first candidate cutoff
whose accepted-set error exceeded alpha. That error fraction can decrease again when lower-score
correct queries join, so the early exit could miss a qualifying cutoff. It now evaluates every
observed cutoff and keeps the lowest qualifying one, as the original function contract intended.

This changes the empirical analysis helper, not the intended conformal method or the dataset
split. Ten regression tests pass. Both checksum-verified released datasets produce reports
identical to the baseline code and to `results/agreement_router.txt`; no benchmark improvement
is claimed. See [validation record](../../results/cutoff_fix_validation_2026-11-09.txt) and
[Pascal's AI log](../ai-log/pascal-bermeo.md). The reason for the original early exit is not
documented in the inspected sources.
