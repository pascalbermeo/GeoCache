# GeoCache project progress: decision record

Nov 3, 2026 · @Jay

**Update recorded Nov 9, 2026:** Pascal confirmed his agreement with the current scope
(rows 11, 17 and 18: MP16-Pro, G3's ready-built index and deferred embedding agent / encoder
comparison). He stated that he had already given agreement; its original date was not supplied.
Zixuan's agreement and notification of the instructor remain unrecorded. This update corrects
Pascal's current approval status; earlier AI-log entries retain the evidence available at their
respective snapshots. Source: [Pascal's Nov 9 working session](../ai-log/pascal-bermeo.md).

> **Snapshot.** Exported on 2026-10-13 from the decision record in Claude Docs (revision 48), then
> updated by hand on 2026-11-03 with the same edits made to that document. AI use:
> drafted with Claude (Opus 5.5). It cites files in the course-notes folder `courses/CS-6220/project/`.
> In this repository, `PROGRESS.md` is `docs/ai-log/joseph-townsend.md`, the three scripts are in
> `analysis/`, the proposal is in `docs/proposal/`, and `GeoCache-paper-summaries.pdf` is
> `docs/findings/paper-summaries.pdf`. `Proposal_AI_Documentation.pdf` and
> `Group11_Proposal_GeoCache.docx` are not in this repository.

GeoCache has a submitted proposal, a researched data plan and a working G3 retrieval stage,
with full-index runs recorded on Nov 5. The calibrated end-to-end pipeline remains unfinished. The Oct 2 proposal settled the design. On Nov 3, Jay replaced Google Landmarks v2 with MP16-Pro and G3's ready-built index, and deferred the embedding agent and the encoder comparison. Pascal's agreement is confirmed (recorded Nov 9); Zixuan's agreement is not recorded, and the test plan is still open. The proposal presentation was set for Oct 15, 2026 and the revised proposal was due Oct 16, 2026.

Each row of the decision log carries a status the team can change when it rules.

## Decision log

Thirteen decisions are settled and five are proposed and waiting for the team.

| # | Decision | Status | Date |
| --- | --- | --- | --- |
| 1 | Answer from a retrieval index and call the VLM only when the match is not trusted | Decided | Oct 2 |
| 2 | Judge a match with several trust signals, not the distance to the nearest image alone | Decided | Oct 2 |
| 3 | Keep an embedding agent in front, as a small classifier, checked first by an oracle-gap test. Row 18 defers this | Decided | Oct 2 |
| 4 | Build the router as a learned score, calibrated per index, plus a cutoff set by conformal risk control | Decided | Oct 2 |
| 5 | Test one hypothesis: GeoCache costs less than always-VLM once the hit rate passes the break-even rate h\* | Decided | Oct 2 |
| 6 | Treat the tool-using VLM agent as a stretch goal | Decided | Oct 2 |
| 7 | Claim novelty against GeoRouter: GeoCache skips the VLM call, GeoRouter runs both paths first | Decided | Oct 2 |
| 8 | Use Google Landmarks v2 as the index, with its test split, an OSV-5M subset and Im2GPS3k as tests. Row 11 replaces the index. Rows 12 to 14 would replace the tests | Decided | Oct 2 |
| 9 | Choose data that the related work shares, so results compare with at least one paper | Decided | Oct 12 |
| 10 | Check any project-wide choice against all four related-work sectors | Decided | Oct 13 |
| 11 | Index: MP16-Pro in place of Google Landmarks v2 | Decided | Nov 3 |
| 12 | Main test: Im2GPS3k, split by photographer into a tuning half and a test half | Proposed | Oct 13 |
| 13 | Second test: YFCC4k, reported as released and with its 467 overlapping photos removed | Proposed | Oct 13 |
| 14 | Hard workload: keep the OSV-5M subset and drop the Google Landmarks v2 test split | Proposed | Oct 13 |
| 15 | Tune the router's cutoff on Im2GPS3k photos, not on MP16-Pro photos held out of the index | Proposed | Oct 13 |
| 16 | Target GeoRouter as the paper to improve on | Proposed | Oct 12 |
| 17 | Use G3's ready-built index and G3's own search model as the only encoder | Decided | Nov 3 |
| 18 | Defer the embedding agent and the encoder comparison, and add them back only if time allows | Decided | Nov 3 |

Rows 1 to 8 are in the proposal submitted on Oct 2. Rows 9 and 10 are the working rules for the data step: row 9 follows the instructor's Oct 8 advice, and row 10 the need for the Oct 15 presentation to cover all four sectors. Rows 11 to 16 come from the Oct 12 and Oct 13 dataset reviews. Jay adopted row 11 on Nov 3 and added rows 17 and 18; Pascal's agreement is confirmed (recorded Nov 9); Zixuan's agreement is not recorded. Rows 12 to 16 have not been ruled on.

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

Im2GPS3k is recommended as the main test because all three target papers report on it and none of its photos is in the index. YFCC4k moves to second place because 467 of its 4,536 photos are in the index.

| Test | Proposed role | Why | Evidence |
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
- **Not yet checked.** The precomputed results have not been reproduced from `g3.index` and `g3.pth`. That needs the test photos and a GPU.

Sources: [Jia-py/G3-checkpoint](https://huggingface.co/Jia-py/G3-checkpoint), [Jia-py/MP16-Pro](https://huggingface.co/datasets/Jia-py/MP16-Pro) and [G3's code](https://github.com/Applied-Machine-Learning-Lab/G3).

## Open decisions

Nine questions are open. The first two decide the team's scope and the test plan.

- [ ] Confirm rows 11, 17 and 18 with Zixuan, and tell the instructor. Pascal has confirmed his agreement (recorded Nov 9). Together these choices change the proposal's Resources table (p3), drop Objective 3 and drop one novelty claim.
- [ ] Rule on rows 12 to 16, which set the tests, the tuning data and the paper to improve on.
- [ ] Say which error the cutoff bounds. The proposal bounds the share of index answers that are wrong. Conformal risk control needs a loss that only falls as the cutoff rises. This concern has not been verified.
- [ ] Choose the index for the OSV-5M subset: MP16-Pro, whose hit rate on street-view photos is unmeasured, or one built from OSV-5M's training photos.
- [ ] Confirm the VLM and the compute. The proposal's example is Qwen2.5-VL-7B on PACE ICE, and the AI documentation says the team had confirmed neither. PACE ICE gives each person 30 GB of home and 300 GB of scratch storage (checked with pace-quota on Nov 4), and a GPU compute node reached Hugging Face in a test on Nov 5. The 40 GB index fits; scratch is not shared between members.
- [ ] Get Pascal and Zixuan access to `Jia-py/MP16-Pro` on Hugging Face. Jay has access. It is gated with automatic approval, and the ready-built index is unusable without its metadata file.
- [ ] Name an owner for each role. The proposal lists four roles (p3) for three members, and no file records who holds which.
- [ ] Settle two points in the Oct 8 meeting notes: the dataset written as "gcore/ccore", and which of VLM and router comes first in the right/wrong box.
- [ ] Agree how work is split between the team repository and the project notes folder.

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
| `analysis/retrieval_vs_vlm.py`, `analysis/index_test_overlap.py`, `analysis/agreement_router.py` | Every measured number in this record |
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
