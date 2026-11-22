# AI-use log: Joseph Townsend

One entry per working session, newest last. Format: `README.md` in this folder.

Three entries (Oct 12; Oct 13; Oct 13, late evening) were written before that format existed.
They are copied unchanged from Joseph's personal progress log and keep its references:

- `group11_project_proposal.pdf#p3` means page 3 of `docs/proposal/group11_project_proposal.pdf`.
- `course.md` is Joseph's course-notes file for CS 6220, and `Proposal_AI_Documentation.tex` is the
  proposal's AI documentation. Neither is in this repository.
- `GeoCache-overview.html` and `GeoCache-dataset-fit.html` are explainer pages that stayed in
  Joseph's personal notes.
- `analysis/` and its scripts are this repository's `analysis/`.

---

# 2026-10-12: choosing a dataset

Written by Claude (Opus 5.5, Claude Code) on Mon Oct 12, 2026, about 22:55 EDT, at the end of the
session it describes. **This entry is AI output.** Nothing in it is from the course materials
except where a file in this vault is cited. Everything else comes from the related papers, their
code repositories and two data files, and §9 says how each source was read.

**Status.** The dataset step is researched and has a recommendation. The team has not decided.
Nothing is built. One measurement was made, from released files.

## 1. What the session was for

The student started project work with the first step, finding a dataset, and brought notes from
the instructor meeting (Oct 8, `course.md` milestones). The questions, in order:

1. Is looking for a dataset shared by our related works the right approach?
2. What is MP16-Pro, how hard is it to use across the related works, and does the professor's
   point about pre-trained, zero-shot testing still hold?
3. Can it test the router and the whole pipeline against leading research?
4. What are Im2GPS3k and YFCC4k, and what do they test?

## 2. The professor's advice

The student's own notes from the meeting, as pasted into the session:

```
suggestions
- data set (good one to possibly use)
    - google dataset (gcore/ccore)

    - look at one set of related work, and try to find a common dataset
    - look for accuracy dump on negative parts to point on failures
        - ex. this paper failed in blank and blank
        - our project is going to look at these challenges and figure out how to optimize them.
        - look to make progress in at least one of the related works, that’s why we focus on the same dataset
- people that open source their code usually have a positive & negative result for reproducibility
    - look for good star and good fork
    - use the most difficult dataset, look specifically for pre-trained data

look at right wrong box for VLM & router
- right, wrong - need fixing (below average)
- right right - average
- wrong right - above average
- wrong wrong - welp
```

The student added in a later message that the professor "mentioned something about using a
pretrained data set in geolocation to avoid addiitonal work since things like router testing can
be zero-shot."

Two parts of the notes are not settled:

- **"gcore/ccore"** was not matched to any dataset. The Google dataset in the proposal is Google
  Landmarks v2.
- **The order of the box.** This entry reads it as VLM first, router second. The student has not
  confirmed that.

## 3. Findings

### 3.1 The approach

The student's plan was right once narrowed. The proposal's related work has four clusters:
geolocation, routing and caching, retrieval at scale, and trust and calibration
(`group11_project_proposal.pdf#p1`–`p2`). They share no dataset. Only the geolocation cluster has
a common one.

### 3.2 What the geolocation papers use

| Paper | Index or training data | Test sets |
|---|---|---|
| Img2Loc [6] | MP-16, 4.72M Flickr images, flat FAISS index over CLIP embeddings | Im2GPS3k, YFCC4k |
| G3 [7] | MP16-Pro | Im2GPS3k, YFCC4k |
| GeoRouter [26] | MP16-Pro | Im2GPS3k, YFCC4k |
| GeoCLIP [3] | MP-16 | Im2GPS3k, YFCC26k, GWS15k |
| PIGEON [4] | About 4.2M Flickr-derived images | IM2GPS, Im2GPS3k, YFCC4k, YFCC26k, GWS15k |

Bracketed numbers are the proposal's bibliography (`#p4`–`p5`). StreetCLIP [2] was not checked.
OSV-5M [5] is its own benchmark.

**The common setup is MP-16 or MP16-Pro as the index, with Im2GPS3k and YFCC4k as the tests.**

### 3.3 Where the proposal differs

§4 lists Google Landmarks v2 as index data, and the GLDv2 test split, an OSV-5M street-level
subset and Im2GPS3k as test data (`#p3`). None of the five papers above uses GLDv2 as an index or
a test set (PIGEON adds 340,579 GLDv2 photos to its training data, p8; corrected Oct 13, Round 14). Only Im2GPS3k
overlaps, and searched against a different index its numbers would not be comparable to theirs.

### 3.4 The related work to target: GeoRouter

GeoRouter (arXiv 2603.24376, March 2026) routes each query to a retrieval answer or a generated
answer.

- **Parts.** Retrieval is GeoRanker. Generation is Gemini-2.5-Flash. The router is
  Qwen2-VL-7B-Instruct with LoRA. It trains on 100K queries sampled from MP16-Pro.
- **Where it falls short.** It needs both predictions before it routes, so it pays for the VLM
  on every image. The proposal already names this (`#p1`). It reports no cost for that, only the
  router's own overhead (Appendix J, p22; corrected Oct 13, Round 14). It also
  trails its own oracle.
- **Release.** No code or routing dataset was found.

Its published results, as read through a page summary. **Check these against the PDF before
quoting them.** The summary noted that the paper's Table 1 and Table 3 disagree in the second
decimal.

| Share within | 1 km | 25 km | 200 km | 750 km | 2,500 km | Average |
|---|---|---|---|---|---|---|
| **Im2GPS3k** retrieval only | 18.42 | 43.14 | 59.29 | 75.31 | 88.36 | 56.90 |
| Im2GPS3k generation only | 17.55 | 47.91 | 63.30 | 78.85 | 88.59 | 59.24 |
| Im2GPS3k GeoRouter | 20.82 | 50.48 | 65.73 | 80.35 | 90.66 | 61.61 |
| Im2GPS3k oracle | 24.29 | 54.55 | 71.37 | 85.09 | 93.89 | 65.84 |
| **YFCC4k** retrieval only | 32.47 | 42.70 | 53.13 | 69.95 | 82.67 | 56.18 |
| YFCC4k generation only | 10.43 | 26.85 | 41.93 | 59.30 | 73.28 | 42.36 |
| YFCC4k GeoRouter | 32.89 | 46.01 | 57.52 | 72.02 | 83.02 | 58.29 |
| YFCC4k oracle | 35.67 | 49.78 | 62.43 | 77.89 | 89.09 | 62.97 |

The same summary gives the share of queries where retrieval is the closer answer as 50.03% on
Im2GPS3k and 71.20% on YFCC4k.

### 3.5 What each related work releases

Star and fork counts are from the GitHub API on Oct 12, 2026.

| Paper | Released | Stars / forks | Effort to run |
|---|---|---|---|
| GeoRouter [26] | Nothing found. GeoRanker, its retrieval half, ships per-query results for both test sets | 23 / 1 (GeoRanker) | Lowest: the files are enough for §4 below |
| G3 [7] | Checkpoint (1.8 GB) and a ready-built index (38 GB) | 46 / 3 | Low |
| GeoCLIP [3] | `pip install geoclip`, pre-trained on MP-16, needs no images | 407 / 51 | Low |
| Img2Loc [6] | Code only. Embeddings on request from the authors | 13 / 3 | High: embed all of MP-16 yourself |
| PIGEON [4] | Code only. The README says weights and datasets are not provided | 283 / 27 | Cannot run. Cite its numbers |

### 3.6 MP16-Pro

- **MP-16** is the MediaEval Placing Tasks 2016 set: 4.72M geotagged Flickr photos.
- **MP16-Pro** is the G3 authors' release of it, with a text description of each location added
  (place names at several levels, from the Nominatim geocoder).
- **On Hugging Face** (`Jia-py/MP16-Pro`): 19 image archives of about 395 GB, and four metadata
  files under 1 GB each. The repository is 398 GB in all.
- **Access is gated**, set to approve automatically. It needs a Hugging Face login and a request.
  The file list is visible without one. The contents are not.
- **For GeoCache** it would be the index data. Coordinates are native, so the Wikidata join in
  §3 item 2 of the proposal goes away (`#p2`).

**The ready-built index** (`Jia-py/G3-checkpoint`, not gated):

- It is an exact flat FAISS index with 2,304 dimensions, three 768-dimension embeddings joined
  (`IndexSearch.py` in the G3 repo).
- The file is 37,989,448,749 bytes. At 9,216 bytes per vector that is 4,122,119 vectors and a
  45-byte header. This is arithmetic on the file size, not a count read from the file.
- It needs about 38 GB of memory to load.
- It returns row numbers. The row to latitude and longitude mapping is in MP16-Pro's
  `metadata/MP16_Pro_filtered.csv` (0.75 GB), which is gated. **The index is not usable without
  that access.**

**Two ways to use it:**

| Path | Download | When it is needed |
|---|---|---|
| Small | Index, checkpoint and one metadata file: about 40 GB | A working retrieval tier with no training |
| Large | The images, about 395 GB | Building your own SigLIP or DINOv2 indexes (§3 item 2, `#p2`) |

The PACE ICE storage quota was not found online. It decides whether the large path is possible.

### 3.7 Im2GPS3k and YFCC4k

Both are small sets of geotagged Flickr photos, used only as test queries. Their construction is
described here from later papers that use them. The original 2017 paper was not read.

| | Im2GPS3k | YFCC4k |
|---|---|---|
| Queries in the released files | 2,997 | 4,536 |
| Drawn from | The Im2GPS Flickr collection | A random sample of YFCC100M |
| Character | Not hand-picked for being recognisable | Everyday uploads |

Other papers quote 4,000 or 4,368 for YFCC4k.

**What they test.** One photo in, one latitude and longitude out. The score is the share of
predictions within 1, 25, 200, 750 and 2,500 km of the true location, conventionally read as
street, city, region, country and continent.

**What they do not test, for GeoCache:**

- **Landmark-heavy load.** They are general photos. See the scene split in §4.
- **Cost or scale.** A few thousand queries say nothing about index build time or memory.
- **Street-level images.** The street-level workload (`#p4`) still needs its own set.

### 3.8 Is zero-shot testing still possible?

Yes. This reads the professor's remark second-hand, from the student's notes.

| Part | Needs training? |
|---|---|
| Retrieval tier | No. Pre-trained checkpoint and ready-built index |
| VLM tier | No. It is prompted |
| Router trust signals (top-1 similarity, ratio test, geographic agreement) | No. They are computed |
| Learned router and conformal cutoff (`#p2`) | Yes, a calibration split |

The calibration labels are free on this data. The truth is each photo's GPS tag, so "label 2,000
calibration queries" (`#p3`) becomes holding images out, not labelling by hand. GeoRanker also
releases 100,000 training queries with their retrieved candidates (`GeoRanking.parquet`, 93 MB,
not opened, so which images they come from is not confirmed).

### 3.9 What can be compared with published work

| Part of GeoCache | Comparable? |
|---|---|
| End-to-end accuracy at the distance thresholds | Yes, directly |
| Router quality | Loosely. GeoRouter picks the closer of two finished answers. GeoCache decides before calling the VLM. The oracle row is a fair upper bound |
| Risk-coverage, error at α (`#p4`) | No published counterpart |
| Cost | No published counterpart |

**The VLM has to be accounted for.** GeoRouter generates with Gemini-2.5-Flash. The proposal
names an open-weight 7B model (`#p3`). Img2Loc's results, read through a page summary, fall from
17.10% to 7.98% within 1 km on Im2GPS3k when GPT-4V is swapped for LLaVA. So the project's own
always-VLM baseline (`#p4`) is the first reference, and published numbers are the second.

## 4. First measurement: the right/wrong box

GeoRanker's repository holds one file per test set. Each row has the true location, the top 20
retrieved locations and 10 zero-shot VLM guesses. That is enough to fill the professor's box
without a GPU, images or an index.

**Method.** "Retrieval" is the first retrieved location. "VLM" is the first guess. An answer is
right when it lies within the distance of the true location.

**Accuracy, share of queries within each distance:**

| | 1 km | 25 km | 200 km | 750 km | 2,500 km |
|---|---|---|---|---|---|
| **Im2GPS3k** retrieval | 13.35 | 34.03 | 45.51 | 61.56 | 78.08 |
| Im2GPS3k VLM | 11.38 | 33.90 | 48.45 | 64.56 | 78.31 |
| Im2GPS3k better of the two | 18.62 | 43.14 | 58.59 | 74.74 | 88.22 |
| **YFCC4k** retrieval | 27.29 | 35.49 | 43.85 | 59.44 | 73.92 |
| YFCC4k VLM | 6.72 | 19.25 | 31.75 | 50.33 | 65.45 |
| YFCC4k better of the two | 29.89 | 41.64 | 53.79 | 70.02 | 83.40 |

**The box, VLM then retrieval:**

| | Im2GPS3k, 25 km | YFCC4k, 25 km | Im2GPS3k, 200 km | YFCC4k, 200 km |
|---|---|---|---|---|
| right / right | 24.8% | 13.1% | 35.4% | 21.8% |
| right / wrong | 9.1% | 6.2% | 13.1% | 9.9% |
| wrong / right | 9.2% | 22.4% | 10.1% | 22.0% |
| wrong / wrong | 56.9% | 58.4% | 41.4% | 46.2% |

**What it says:**

- **Hit-rate ceiling.** Retrieval is right within 25 km on 34.0% of Im2GPS3k queries and 35.5%
  of YFCC4k queries. A router that never errs could answer at most that share from the index.
  This is the number the break-even rate h* will be set against (`#p3`).
- **Neither path helps on more than half.** Both are wrong within 25 km on 56.9% and 58.4%.
- **Which is closer.** Retrieval is closer on 49.8% of Im2GPS3k and 59.5% of YFCC4k.

**Scene split, Im2GPS3k only** (the YFCC4k file has no scene columns), within 25 km:

| Scene | Share of queries | Retrieval right | VLM right | Both wrong |
|---|---|---|---|---|
| Urban | 53.6% | 45.4% | 45.4% | 45.1% |
| Natural | 28.2% | 20.9% | 18.7% | 72.7% |
| Indoor | 18.2% | 20.9% | 23.7% | 67.2% |

The hypothesis rests on well-known places being cheap to retrieve (`#p1`). On this set that
applies mostly to the urban half.

**Where the queries are**, by four coarse boxes on raw coordinates: Im2GPS3k is 37% Europe, 35%
Americas, 23% Asia and Oceania, 5% Africa and Middle East. YFCC4k is 43% Americas, 40% Europe,
15% Asia and Oceania, 3% Africa and Middle East.

**Limits of this measurement:**

- These are computed here. They are not published numbers.
- Retrieval is the raw nearest neighbour, with no re-ranking. A better retrieval tier would
  raise the ceiling.
- The VLM is not named in the GeoRanker README. That the first guess is its best guess is assumed.
- The files carry no similarity scores. Score-based trust signals need the index.
- YFCC4k was not checked for overlap with the index. Both come from Flickr.

**To reproduce:**

```
cd courses/CS-6220/project/analysis
BASE=https://raw.githubusercontent.com/Applied-Machine-Learning-Lab/GeoRanker/2100e9e7c4b95000e16434c7d1fd4e6a4b8424d6/dataset
curl -sLO $BASE/im2gps3k/im2gps3k.csv
curl -sLO $BASE/yfcc4k/yfcc4k.csv
python3 -I retrieval_vs_vlm.py im2gps3k.csv yfcc4k.csv
```

The two files are not kept in the vault (40 MB, third-party). Delete them after the run, or keep
them out of git. Their SHA-256 on Oct 12, 2026:

- `im2gps3k.csv`: `ebe94f6e61c21bb14760a697e860e38720e959272236ad3936223771e4a8faa3`
- `yfcc4k.csv`: `3064409a4e77c9a76972a338c71b80e7057c99f5dd0767fa5b63a7d3e6aaa094`

`analysis/retrieval_vs_vlm.py` was run from the vault against those files and gave every number
in this section.

## 5. Recommendation

Make MP16-Pro with Im2GPS3k and YFCC4k the primary setup. Keep Google Landmarks v2 only as the
landmark-heavy workload (`#p4`), if time allows. This is Claude's recommendation, not a team
decision.

It changes §4 of the proposal. The presentation is Oct 15 and the revision is due Oct 16
(`#p3`, `course.md` milestones).

## 6. Against the proposal's schedule

| Plan (`#p3`) | Status on Oct 12 |
|---|---|
| Week of Oct 5: environment, GLDv2 subset, always-VLM baseline on 500 images | Not seen in this session. Teammates' work is not visible from this vault |
| Week of Oct 12: first index of 100k images, oracle-gap test, go/no-go on the agent | Not started. The ready-built index would cover "first index" |
| Oct 15 presentation, Oct 16 revision | The dataset change belongs in both |

The box in §4 is not the proposal's oracle-gap test. That test is about choosing an encoder per
image (`#p4`). The box is closer to the oracle-router baseline in the same section.

## 7. Open items

- **Decide** whether MP16-Pro replaces Google Landmarks v2 or sits beside it.
- **Request access** to `Jia-py/MP16-Pro` on Hugging Face.
- **Check the PACE ICE storage quota** before planning the 395 GB image download.
- **Confirm "gcore/ccore"** with teammates.
- **Confirm the order of the box** in the notes.
- **Verify GeoRouter's Table 3** and Img2Loc's Table 1 against the PDFs.
- **Find which VLM** made the released guesses (GeoRanker paper, arXiv 2505.13731).
- **Check YFCC4k for overlap** with the index. It needs the gated metadata.
- **Check StreetCLIP's** datasets.
- **Rewrite §4 Resources** for the Oct 16 revision if the team adopts the change.

## 8. Corrections and limits in this session

For the critique part of the AI documentation. Each is something the AI got wrong, could not do,
or left unverified.

1. **Index without images.** The first answer said the ready-built index lets the team start
   without the raw images. The second round found that the index's coordinates sit in a gated
   metadata file. The claim holds only after access is granted.
2. **Gating was missed at first.** The file list for MP16-Pro came back without a login, so it
   looked public. A download attempt showed it is gated.
3. **A failed check.** A test for whether retrieved images come from the same Flickr account as
   the query could not run. The retrieved file names carry no account id.
4. **A script error.** The first scene-split script stopped on the YFCC4k file, which has no
   scene columns. The split exists for Im2GPS3k only.
5. **Paper numbers at one remove.** GeoRouter's and Img2Loc's tables were read through an
   automatic page summariser, not from the PDFs.
6. **A gap between two numbers.** GeoRouter reports retrieval closer on 71.20% of YFCC4k. The
   released files give 59.5%. The likely reason is that its retrieval is re-ranked and its VLM
   is different. That explanation was not tested.
7. **Unresolved note.** "gcore/ccore" was not matched to a dataset.
8. **A loose figure.** The answers in the session called the raw images 398 GB. That is the
   whole repository. The images are about 395 GB.
9. **Not read.** The original paper for the two test sets, the G3, GeoCLIP, PIGEON and GeoRanker
   papers themselves, and the PACE documentation.

## 9. Session record

**Tool.** Claude Code (command-line), model Opus 5.5 (`claude-opus-5-5`), in a worktree of this
vault.

**Context.** `CLAUDE.md` and Claude's memory index loaded automatically. In the session Claude
opened `group11_project_proposal.pdf` (all five pages) and `course.md`. It did not open the
lecture decks or `Proposal_AI_Documentation.tex` beyond its section headings.

**Also written.** A memory entry, `cs6220-geocache-project-dataset`, outside the vault. It gives
later sessions the professor's advice and the dataset pointers.

**Not drafted here.** The strategy and critique items of the rubric must be in the student's own
words (`course.md`, `ai_documentation_rubric`). §8 is raw material for them, not a draft.

### Round 1

> review the CS6220 project proposal, I am here to now start on the project. The first step is to find a data set. Here are some notes I took in our meeting with the professor.
>
> *(the notes in §2, pasted)*
>
> Given the advice above, my thought porcess is to look into the related works to see if there is a common dataset used between the related works we have cited. is this a correct path to go down?

Claude read the proposal and `course.md`, then looked up the datasets of five geolocation papers,
GeoRouter's method and results, and repository stars and forks. Answer: §3.1–§3.5 and §5.

### Round 2

> what is MP16-pro, and how hard would it be to use it as a dataset on our other related works? In the talk with the professor she mentioned something about using a pretrained data set in geolocation to avoid addiitonal work since things like router testing can be zero-shot. Is this still the case?

Claude checked what each repository releases, found the gating, read G3's index script,
downloaded GeoRanker's two files and computed the box. Answer: §3.5, §3.6, §3.8 and §4.

### Round 3

> so MP16-pro is a dataset that we can use to test the different performances in our pipeline, specifically the router accuracy as well as the entire pipeline, against current leading research?

No new lookups. Answer: MP16-Pro is the index side and the two test sets are the query side;
§3.9.

### Round 4

> Summarize the findings made in this session, and help me understand the progress I have made in the project.

No new lookups. Answer: the findings so far, §6 and §7.

### Round 5

> What are Im2GPS3k and YFCC4k, and what speicifcally do they test for?

Claude searched for how the two sets were built and computed the scene and region splits.
Answer: §3.7 and the scene table in §4.

### Round 6

> understood. Now given this session document the progress made for the project.

Claude wrote this entry and `analysis/retrieval_vs_vlm.py`, and re-ran the script from the vault
to confirm the numbers.

### Round 7

> using the progress made in this session, help me create a brief project overview guide so I have an better understanding of what we are doing and how to do it.

Claude wrote `GeoCache-overview.html` in this folder: the pipeline in one figure, the
hypothesis and break-even rule, the right/wrong box, the data, and nine steps mapped to the
proposal's schedule. It uses only the proposal and this entry. No new lookups. The page was
rendered in light, dark and narrow layouts before it was opened for review.

## 10. Sources

| Source | How it was read | Used for |
|---|---|---|
| `group11_project_proposal.pdf` p1–p5 | Opened | The plan this entry is measured against |
| `course.md` | Opened | Milestone dates, the AI documentation rubric |
| The student's meeting notes | Pasted by the student | §2 |
| GeoRouter, arXiv 2603.24376 (HTML v1) | Page summary | §3.2, §3.4 |
| Img2Loc, arXiv 2403.19584 (HTML v1) | Page summary | §3.2, §3.9 |
| G3, arXiv 2405.14702 | Search snippets | §3.2, §3.6 |
| GeoCLIP, arXiv 2309.16020 | Search snippets | §3.2 |
| PIGEON, CVPR 2024 | Search snippets | §3.2 |
| GeoRanker, arXiv 2505.13731 | Search snippets | §3.4 |
| `Applied-Machine-Learning-Lab/G3` on GitHub | README by page summary; `IndexSearch.py` opened (first 150 lines); issue titles | §3.5, §3.6 |
| `Applied-Machine-Learning-Lab/GeoRanker` on GitHub, commit `2100e9e` | README lines and file tree opened; both test-set files opened and computed on | §3.5, §4 |
| `VicenteVivan/geo-clip` on GitHub | README lines opened | §3.5 |
| `zhangjielu321/Img2Loc` on GitHub | README opened | §3.5 |
| `LukasHaas/PIGEON` on GitHub | README lines opened | §3.5 |
| `Jia-py/MP16-Pro` on Hugging Face | File list, sizes and gated flag from the API. Contents not opened | §3.6 |
| `Jia-py/G3-checkpoint` on Hugging Face | File list and sizes from the API; README opened | §3.6 |
| GitHub star and fork counts | GitHub API, Oct 12, 2026 | §3.5 |
| Vo, Jacobs and Hays, *Revisiting IM2GPS in the Deep Learning Era*, arXiv 1705.04838 | Abstract page only. It does not describe the test sets | Named as the original source, §3.7 |
| Later papers describing the test sets (arXiv 2601.00388, 2105.07645, 2412.08907) | Search snippets | §3.7 |
| PACE ICE storage | Searched. No quota found | §3.6 |

---

# 2026-10-13: does MP16-Pro cover all four sectors?

Written by Claude (Opus 5.5, Claude Code) on Tue Oct 13, 2026, about 12:15 EDT. **This entry is
AI output.** Nothing in it is from the course materials except where a file in this vault is
cited. `pN` after a paper means a page of the PDF version listed in §8. The readable version of
this entry is `GeoCache-dataset-fit.html` in this folder.

**Status.** The Oct 12 recommendation was challenged by the student and re-checked against all
four related-work sectors. It holds for the index and for Im2GPS3k. It changes for YFCC4k and for
how the router is tuned. The team has still not decided. Nothing is built.

## 1. What the session was for

The student reviewed the overview guide and did not accept the MP16-Pro conclusion. The request:
read the related work in all four sectors of the proposal (`group11_project_proposal.pdf#p1`–`p2`)
and say whether MP16-Pro lets the project address all four. The student stated that the Oct 15
presentation must identify points of failure in all four sectors and hypothesise why GeoCache can
do better. That requirement is the student's statement; no vault document was found that
spells it out.

## 2. The answer

Yes, each sector's claim can be tested on MP16-Pro, but not as a drop-in.

| Sector | Can MP16-Pro carry it? | What it takes |
|---|---|---|
| Geolocation | Yes | It is the index Img2Loc, G3 and GeoRouter use, with Im2GPS3k as the test |
| Routing and caching | Yes, with conditions | The five text papers share no data with any image set. GeoRouter is the only image router and it uses MP16-Pro. The hit rate must be measured without the overlap in §3 |
| Retrieval at scale | Yes for systems measurements. No for landmark matching | 4.12M vectors is GLDv2's scale. Encoder comparison needs the photos or a subset |
| Trust and calibration | Yes, with conditions | Run the search yourselves to get scores. Tune and test on photos from one pool, split by photographer |

No dataset covers all four by sharing data with the cited papers. In three of the four sectors
most of the cited work uses no geolocation data at all.

## 3. New measurement: YFCC4k overlaps the index

Computed from GeoRanker's released files (same files and commit as the Oct 12 entry, §4) with
`analysis/index_test_overlap.py`. A test photo and an index photo count as the same photo when
their file names carry the same Flickr photo id.

| | Im2GPS3k | YFCC4k |
|---|---|---|
| Test photos | 2,997 | 4,536 |
| Test photo is itself in the index and is retrieved first | 0 | 467 (10.30%) |
| First result within 1 m of the truth | 0.00% | 18.61% |
| Same, own photo removed | 0.00% | 9.08% |
| Retrieval within 1 / 25 / 200 / 750 / 2500 km, as released | 13.35 / 34.03 / 45.51 / 61.56 / 78.08 | 27.29 / 35.49 / 43.85 / 59.44 / 73.92 |
| Same, own photo removed | unchanged | 19.05 / 28.51 / 37.81 / 55.00 / 71.05 |
| Box at 25 km, own photo removed (VLM/retrieval): RR / RW / WR / WW | unchanged | 12.3 / 6.9 / 16.2 / 64.6 |

Example: query `2939073272.jpg` is index photo `86_bc_2939073272.jpg`, rank 1, 0.0 m from the
truth. The 9.08% that remain within a metre fit other photos by the same person at the same
spot; the YFCC4k file gives the photographer of each test photo (an unnamed column of Flickr user
ids) but not of the index photos, so that is not confirmed. Im2GPS3k's 2,997 photos come from 198
photographers, and the ten most frequent supply 32.6%. YFCC4k's 4,536 come from 3,481, and the
ten most frequent supply 3.0%.

Img2Loc, G3, GeoRanker and GeoRouter all test on YFCC4k with an MP-16 index. None of their
texts mentions removing test photos from it (searched for overlap, dedup, duplicate, leak,
exclude). IM2GPS (2008) removed the test photos and all photos by the same photographers (p3).
The proposal already commits to deduplicating (`#p4`).

### 3.1 What the overlap is, and what it is not

Added about 13:20 EDT, after the student asked whether the finding meant the VLM was recognising
photos it had been trained on (Round 9).

It does not. The overlap is between the test photos and the **index**, the photos the search step
reads while it answers. For 467 test photos the search finds the photo itself and returns its
saved location. No model is fitted to anything; this is test-set leakage into the index, and it
inflates the search step, not the VLM.

The check: split YFCC4k by whether the test photo is in the index and score both methods on each
group. Share within 1 / 25 / 200 / 750 / 2500 km:

| | 467 photos in the index | 4,069 photos not in it |
|---|---|---|
| Search, first result | 100 / 100 / 100 / 100 / 100 | 18.95 / 28.09 / 37.40 / 54.78 / 70.93 |
| VLM, first guess | 7.92 / 23.55 / 34.69 / 52.25 / 68.95 | 6.59 / 18.75 / 31.41 / 50.11 / 65.05 |

The VLM guesses are the file's `zs_gps_lis` column, which Claude reads as zero-shot. GeoRanker's
paper says its generated candidates come from GPT-4V (p6) and that the prompt holds only the
query photo (Appendix A, p15). The VLM is about 5 points higher at 25 km on the overlapping
photos. These files cannot say why.

Whether any model was **trained** on the test photos is a separate question and was not
measured. G3 uses MP16-Pro "for database construction and model training" (p6). GeoRouter samples
100K MP16-Pro photos to train its router (p6). So some of the 467 may sit in those training
sets. The lookup does not depend on it.

## 4. Points of failure found, by sector

### 4.1 Geolocation

| Paper | Where it falls short |
|---|---|
| IM2GPS [1] | Precise only where the index is dense; "some ordinary streets or even whole cities might be entirely missing" (p2) |
| StreetCLIP [2] | Training sets "geographically sparse … biased towards urban or rural scenes" (p1); "strong domain shift" to the benchmarks (p9). Trained on 1.1M Street View images, tests on IM2GPS and Im2GPS3k (p2) |
| GeoCLIP [3] | Drops the photo index: "not feasible to construct a large gallery of images covering the entire world" (p1). MP-16 for training; Im2GPS3k, GWS15k, YFCC26k for testing (p6) |
| PIGEON [4] | Weights not released (p11). Earlier models depend on train and test data being alike (p2) |
| OSV-5M [5] | Says 35% of Im2GPS3k is non-localizable by visual inspection (p2); lists MP-16, Im2GPS3k, YFCC4k as "biased" (p3). No training image within 1 km of a test image (p4) |
| Img2Loc [6] | VLM on every query (p2, p4). Flat exact index on GPU (p4). 17.10% vs 7.98% within 1 km on Im2GPS3k, GPT-4V vs LLaVA (Table 1, p5) |
| G3 [7] | "The limitation of G3 is mainly about its efficiency" (A.4, p17). Retrieval "only performs well for image queries with many nearby images stored in the database" (p2) |

**The OSV-5M objection, checked (Round 10, about 13:35 EDT).** The student asked what supports
"a third of Im2GPS3k may be unanswerable". The answer: one sentence, and Claude's wording was
stronger than the source.

- **The source.** "a visual inspection suggests that 35% of the images in Im2GPS3k … are
  non-localizable" (OSV-5M p2). Non-localizable images "lack information that connects them to a
  specific location or are of too low quality to properly analyze" (p2). The text searched gives
  no number of photos inspected and no procedure. The authors are arguing for their own dataset.
- **Compatible, not proof.** Search and the VLM are both wrong on 56.9% of Im2GPS3k at 25 km.
- **Agrees in direction.** By the file's scene labels, both miss 67.2% of indoor and 72.7% of
  natural photos at 25 km, against 45.1% of urban ones. Indoor and natural are 46.4% of the set.
- **Cuts against a literal reading.** At 2,500 km both miss 11.8%, and GeoRouter reports 90.66%
  (Table 3, p8).
- **Why coarse scores are high.** One fixed guess, with no photo used, scores at 1 / 25 / 200 /
  750 / 2,500 km: Paris 0.57 / 2.64 / 2.80 / 13.25 / 35.44; London 0.43 / 1.94 / 3.34 / 11.61 /
  34.23; New York 0.37 / 3.70 / 5.17 / 9.78 / 16.98. OSV-5M warns that such photos "promote
  methods that have memorized biases of the training distribution" (p2).

Numbers from `analysis/retrieval_vs_vlm.py im2gps3k.csv --km 25 2500`. How large the share of
photos that cannot be placed precisely really is has not been measured in anything read here.
Labelling a random 100 by eye would settle it; not done.

OSV-5M also states the point behind §3: "Without carefully enforcing the spatial separation
between train and test images, geolocation can reduce to place-recognition" (p4).

### 4.2 Routing and caching

| Paper | Data | Where it falls short |
|---|---|---|
| FrugalGPT [8] | Text (HEADLINES, OVERRULING, COQA; p6) | Needs labelled examples "from the same or similar distribution as the test examples" (p10). Scores the cheap model's answer after generating it (p5) |
| RouteLLM [9] | Text (80k Chatbot Arena battles; MMLU, MT Bench; p2, p4) | "real-world applications may have distributions that differ substantially from these benchmarks"; two models only (p10) |
| GPTCache [10] | Own sentence pairs, 1,000 queries (p5) | Pays off only at a high hit rate (p4). Threshold 0.7 set by hand; 39 negative hits among 876 (Table 1, p5); "further investigation is required to balance cache hits versus false positives" (p5) |
| Adaptive-RAG [11] | Six text QA sets (p6) | No data to train its classifier; automatic labels may be wrong (p9) |
| Self-RAG [12] | Text QA and fact checking (p6) | The generator decides whether to retrieve and must be trained to (p1). A description, not a limit the paper states |
| GeoRouter [26] | 100K MP16-Pro queries; Im2GPS3k, YFCC4k (p5, p6) | Figure 2 runs "Two Paradigm Inference" before the router (p4). Router is Qwen2-VL-7B with LoRA (p6). It reports the router's own overhead, 0.1054 s per photo and about 65 GiB of GPU memory on Im2GPS3k (Appendix J, p22; Table 8, p21), and not the cost of the two runs before it. 61.61 vs oracle 65.84 average on Im2GPS3k (Table 3, p8) |

### 4.3 Retrieval at scale

| Paper | Where it falls short |
|---|---|
| GLDv2 [13] | For landmark recognition and retrieval. The paper text never mentions coordinates (searched). 4.1M train, 762k index, 118k test, of which 99% are out-of-domain (p2, p3). README: about 595 GB (500 × ~1 GB, 100 × ~850 MB, 20 × ~500 MB) |
| DELG [14] | Local-feature re-ranking: 439.4 GB for ROxf+1M against 7.7 GB for a global feature (table, p13) |
| FAISS [15] | SIFT1B at 8 bytes per vector: R@10 = 0.376 (p9). Raw vector benchmarks, no downstream task |
| HNSW [16] | "the loss of the possibility of distributed search" (p11); "excessive memory usage" at larger settings (p6) |
| CLIP [17] | Nearest neighbour over 1M reference images on IM2GPS (237 photos): 13.9% within 1 km (Table 17, p47) |
| SigLIP [18] | No geolocation or landmark test in the text (searched) |
| DINOv2 [19] | Training data includes Google Landmarks v2 train (clean), 1,580,470 images (p4, Table 15) |
| G3 [7], as an index user | Three concatenated vectors raise "storage demand and retrieval latency"; suggests product quantisation without testing it (A.4, p17). Released index is 38 GB, flat |

### 4.4 Trust and calibration

| Paper | Data | What it assumes or leaves open |
|---|---|---|
| Ratio test [22] | 40,000 keypoints (p20) | Threshold 0.8 set by hand: "eliminates 90% of the false matches while discarding less than 5% of the correct matches" (p20). Local keypoints, not whole-image vectors |
| Meta-recognition [23] | Face, fingerprint, SIFT object recognition, image retrieval (p2) | Theory starts from i.i.d. scores (Theorem 2.1, p5) |
| OpenMax [24] | 50K ImageNet + 15K open-set + 15K fooling images (p7) | One mean activation vector per known class (p3, p7); an index has no classes |
| Selective classification [25] | CIFAR-10, CIFAR-100, ImageNet (p2) | Labelled sample drawn i.i.d. from the test distribution (p3) |
| Conformal risk control [20] | Polyp segmentation with n = 1000, and others (p6) | Exchangeable calibration and test data (p2). "if the risk is non-monotone, then this algorithm does not control the risk" (p2; §2.4, p5) |

**Flag, Claude's reading, unverified.** The proposal bounds the error of "answers given without
a VLM" (`#p2`). That is a rate among accepted answers. "Wrong and answered from the index",
counted over all queries, falls as the cutoff rises. The share wrong among index answers is a
ratio and may not. [25] is the cited paper built for a guarantee of that kind. The owner of
calibration should confirm which loss is used.

## 5. Recommendation, revised

- **Index:** MP16-Pro.
- **Main test:** Im2GPS3k, split by photographer into tuning and test halves (about 1,500 each).
  The proposal's 2,000 calibration queries (`#p3`) do not fit inside it.
- **Second test:** YFCC4k, reported as released and with overlapping photos removed.
- **Hard workload:** an OSV-5M test subset, already in the proposal (`#p3`).
- **GLDv2:** the weakest fit on three of the four sectors. No geolocation paper read uses it as an index or a test set, it
  ships no coordinates, it is larger, and DINOv2 was trained on part of it.

This is Claude's recommendation, not a team decision.

## 6. Open items, updated

Closed since Oct 12:

- GeoRouter's Table 3 and Img2Loc's Table 1 were read from the PDFs. The Oct 12 numbers match.
- StreetCLIP's data: 1.1M Street View images for training; IM2GPS and Im2GPS3k for testing.
- YFCC4k overlap: measured for identical photos (§3).

Still open:

- Whether other photos by the same photographers are in the index. Needs the gated metadata.
- Whether Img2Loc's and G3's own runs had the overlap.
- Which VLM made GeoRanker's released guesses. Narrowed in Round 9: the paper says GPT-4V
  generates its candidates (p6) and Qwen2-VL-7B is the ranker's backbone. The released file does
  not label `zs_gps_lis`, so the link to GPT-4V is the paper's statement plus the column name.
- Whether any model was trained on the test photos (§3.1).
- OSV-5M's download size and whether it ships an index.
- Which index OSV-5M test photos are searched against, and how often an MP16-Pro index hits on
  street-view photos (Round 11).
- Whether the embedding agent and the two or three search models in the proposal (`#p2`) stay in
  scope. G3's ready-built index serves G3's own search model only (Round 11).
- The Oct 12 items on Hugging Face access, the PACE quota, "gcore/ccore" and the box order.

## 7. Corrections and limits in this session

1. **The Oct 12 recommendation was checked against one sector.** The student caught this.
2. **YFCC4k was recommended as a main test without an overlap check.** The Oct 12 entry listed the
   check as open and said it needed gated metadata. Identical photos could be found without it,
   from photo ids in the file names.
3. **The Oct 12 tuning plan was wrong.** It suggested tuning the router on MP16-Pro photos held
   out of the index. [20] and [25] assume tuning and test data from one distribution.
4. **The Oct 12 gap is better explained, still not tested.** GeoRouter's retrieval is GeoRanker
   (p6), which scores 18.42 / 43.14 on Im2GPS3k at 1 / 25 km against 13.35 / 34.03 for the raw
   first result. The YFCC4k overlap adds to it.
5. **Papers were searched, not read end to end.** For each paper Claude read the abstract and
   the passages on data, limits and assumptions that keyword searches returned. Quotes come
   from text extracted from the PDFs and should be checked against the page before use.
6. **Cut-off quote.** StreetCLIP's own limitation sentence (p9) was truncated by the search.
7. **First version of a claim was too weak, then fixed.** The page first said DINOv2's training
   data "contains Google Landmarks". Table 15 names GLDv2 train (clean), 1.58M images.
8. **A script error.** The first overlap script assumed an `AUTHOR` column in both files. YFCC4k
   has none.
9. **Not checked.** OSV-5M's size and artefacts, a ready-made GLDv2 index, PACE storage.
10. **The page did not say what the overlap was.** Section 3 of `GeoCache-dataset-fit.html` gave
    the counts without stating the mechanism. The student read it as the VLM recalling training
    photos. The section was rewritten in Round 9 to state the finding first (§3.1).
11. **A wrong statement about YFCC4k.** Item 8 and the page said the YFCC4k file has no
    photographer column. It has one without a header: Flickr user ids for all 4,536 rows. The
    script now finds it. The index photos still carry no photographer in these files.
12. **A claim stated more strongly than its source.** The page said a third of Im2GPS3k "may be
    unanswerable by any method" and that this "matches" the Oct 12 box. The source is one
    sentence in OSV-5M about photos that cannot be located precisely, and the box is only
    compatible with it (§4.1). The page now says so.
13. **"All four trust signals need scores" was wrong.** The proposal's four signals are top-1
    similarity, a ratio test, geographic agreement of the top-k coordinates, and a GEV match
    probability (`group11_project_proposal.pdf#p2`). Three need similarity scores. Geographic
    agreement needs only the retrieved coordinates, which the released files hold. Found in
    Round 11; the page is corrected. The signal has not been tried.
14. **Two side-thread answers left out parts of the proposal.** Claude told the student that no
    VLM had been confirmed from the proposal, and that GeoCache has three models of which the
    team fits one. The proposal names an open-weight VLM, e.g. Qwen2.5-VL-7B (`#p3`), and has an
    embedding agent and two or three search models, each with its own index (`#p2`). Claude had
    answered from the session's notes without re-reading the proposal. Recorded under Round 11.
15. **"GeoRouter reports no cost" was wrong.** The Round 8 search looked for latency, inference
    time and API cost and found none. The paper has an "Inference Overhead Analysis" (Appendix J,
    p22; Table 8, p21) for the router itself: 0.1054 s per photo and about 65 GiB of GPU memory
    on Im2GPS3k. What it leaves out is the cost of running search and the VLM on every photo
    first. Found in Round 14 with a wider search (cost, runtime, overhead). §4.2, the Oct 12
    entry, the page and the team brief are corrected.
16. **A wrong page number.** G3's limitations section (A.4) is on p17 of the v2 PDF, not p16.
    Corrected in §4.1, §4.3, the page and the team brief (Round 14).
17. **"No geolocation paper read uses GLDv2" was too broad.** PIGEON's second model, PIGEOTTO,
    adds 340,579 GLDv2 photos to its training data (p8). None of the papers read uses GLDv2 as
    an index or a test set. Corrected in §5, the Oct 12 entry, both pages and the team brief
    (Round 14).
18. **The team brief named the wrong index.** It said the 467 overlapping YFCC4k photos are in
    "the MP-16 index". GeoRanker's database is MP16-Pro (p3). Corrected in the brief (Round 14).

## 8. Session record

**Tool.** Claude Code (command-line), model Opus 5.5 (`claude-opus-5-5`), same worktree. The
session continued from Oct 12 after its context was compacted.

**Context.** `CLAUDE.md`, Claude's memory index, a summary of the Oct 12 rounds, this file, and
`analysis/retrieval_vs_vlm.py`. Claude re-read the proposal's text (all five pages).

### Round 8

> After reviewing your guideline, I do not believe the conclusion reached for MP16-pro was properly considered. Read through all of the related works in the 4 sections in the project proposal: geolocation, routing & caching, retrival at scale, and trust and calibaration. The presentation that will occur in 2 days requires our group to identify points of failure in all 4 sectors, and to hypothesis why our created pipeline can perform better. Will the MP16-pro database allow us to tackle all 4 of these sectors?

*(The message contained this text twice.)*

Claude confirmed 22 arXiv ids against the arXiv API, downloaded the 25 papers cited in the four
sectors and the GeoRanker paper as PDFs, extracted their text, and searched each for its data, limits and
assumptions. It then measured the YFCC4k overlap from the files already downloaded on Oct 12,
wrote `analysis/index_test_overlap.py` and `GeoCache-dataset-fit.html`, corrected the data
section of `GeoCache-overview.html`, and wrote this entry. The page was rendered at desktop and
phone widths before it was opened for review.

### Round 9

Sent as a comment on the heading "3. The overlap in YFCC4k" of `GeoCache-dataset-fit.html`, about
13:00 EDT:

> I'm not sure I understand the finding you expressed in this section. Is it that YFCC4k tests are bloated because many accurate findings are just the vlm recognizing a past picture it used to train with, and as a result overfitting it to the exposed pictures?

Claude answered no: the scores are inflated, but by the search step looking up a stored copy of
the test photo, not by the VLM and not through training. It split YFCC4k by whether the test
photo is in the index and scored search and the VLM on each group (§3.1), checked three passages
in the G3, GeoRouter and GeoRanker PDFs, added the split to `analysis/index_test_overlap.py`,
rewrote section 3 of the page, and corrected the photographer statement (§7, item 11).

### Round 10

Sent as a comment on the note "Expect the OSV-5M objection" in section 4 of the page, about
13:25 EDT:

> Elaborate on this point for me. What is Im2GPS3k, what is OSV-5M, and why might a third of Im2GPS3k be unanswerable? what supports your claim.

Claude re-read the OSV-5M passages (p1, p2, p4), found that the figure rests on one sentence,
and tested it against the released Im2GPS3k file: the scene split, the box at 2,500 km, and a
fixed-guess baseline added to `analysis/retrieval_vs_vlm.py`. It replaced the note with a
sub-section that defines both datasets, lists the evidence for and against, and corrects its own
wording (§4.1 and §7, item 12).

### Round 11

Five questions asked in a side thread (`/btw`), 13:42 to 14:30 EDT. Answers were given in the
terminal only; no page was written.

> is both Im2GPS3k and OSV-5M a test that can be used to benchmark GeoCache?

> Here then is my understanding. We use MP16-pro to train and test for Im2GPS3k for comparisons on other papers, but then separate we should train and test on OSV-5M since it may be a more fruitful dataset and can help us understand the performance of our router better?

> I'm confused. so MP16-pro is not a dataset that the model trains on?

> what is the difference between the search model and the VLM we will need to use.

> is the search model then what we are using in combination to the accuracy signals in our router?

A sixth message, about 14:33 EDT, asked for this record:

> I understand the process now. Can you consolodate the progress made in this fork and add it to the main session's progress log.

What Claude answered, in short:

- **Both tests are usable and do different jobs.** Im2GPS3k is the comparison test (Img2Loc, G3
  and GeoRouter report on it). An OSV-5M subset is the hard workload. OSV-5M has 4,894,685
  training and 210,122 test images (p3) and reports its own nearest-neighbour baseline with
  FAISS (Table 7, p8; values not read).
- **Roles.** MP16-Pro is the index, and also what G3's authors trained their search model on
  (p6); the team trains nothing on it. The VLM is only prompted. The router is the one part the
  team fits, on the tuning half of Im2GPS3k.
- **OSV-5M forces a choice of index:** keep the MP16-Pro index (hit rate on street-view photos
  not checked) or build one from OSV-5M's training photos (none within 1 km of a test photo, p4).
  A cutoff tuned on Im2GPS3k carries no guarantee over to OSV-5M.
- **Search model against VLM.** The search model turns a photo into a vector and returns the
  saved locations of the closest index photos. The VLM writes coordinates itself and needs no
  index. On Im2GPS3k at 25 km, search alone is right on 9.2% of photos and the VLM alone on 9.1%.
- **Router.** Its trust signals are computed from the search result, before any VLM call
  (`group11_project_proposal.pdf#p2`). This is where §7, item 13 was found.

**Two of those answers were incomplete.** Found about 14:40 EDT, when the side thread re-read the
proposal to write this record (§7, item 14):

- **The proposal does name a VLM.** The side thread said none had been confirmed. The resources
  table lists "An open-weight VLM (e.g. Qwen2.5-VL-7B) served with vLLM" (`#p3`).
- **The proposal has a fourth component, and more than one search model.** The side thread said
  GeoCache has three models and the team fits only the router. The proposal also has an
  embedding agent, "a small classifier over a cheap embedding" that "proposes the best index for
  each image" (`#p2`), and a store with "One FAISS index per embedding (two or three of SigLIP,
  DINOv2, and StreetCLIP)" (`#p2`). So the team would fit the agent as well as the router. G3's
  ready-built index covers G3's own search model only, which is not one of those three. Each of
  the proposal's search models needs its own index built from the photos, or from a subset.

The one-line description of the GEV signal given in the side thread ("does the best score stand
out from the rest of the scores") is Claude's gloss. The proposal only names the signal.

**Pages after this round.** `GeoCache-overview.html` already covered the agent under the heading
"Choosing an encoder per photo". The main session added the proposal's own name for it
(embedding agent), the one-index-per-model requirement, and the proposal's example VLM to that
page, about 14:45 EDT. `GeoCache-dataset-fit.html` got the trust-signal correction (§7, item 13).

### Round 12

> push everything and pull into local main

Housekeeping, no project content. Claude committed this file, the two pages and the two scripts
in `analysis/`, pushed the commit to `main` on GitHub, and moved the local `main` branch up to
it. The working copies of the pages in `.lavish/` are ignored by git and were not committed.

### Round 13

About 16:10 EDT:

> condense the information made in the progress file into valuable points that are nessecary for my teammates to know, include emphasis on topics in dataset selection, test selection (why we chose Im2GPS3k over YFCC4k), and what the next steps are.

Claude wrote a team brief as a shared Claude Docs document, "GeoCache team brief: dataset and
tests" (<https://claude.ai/artifact/JmroDMKHsQFeQKxcFYTpi9>). It is private until the student
shares it, and it is not a file in this vault. Its six sections are the dataset, the tests, the
first numbers, what changes in the build, next steps, and sources and caveats.

Everything in it is condensed from the two entries above. No new measurement was made. Claude
checked that the ten links it cites resolve, and re-checked three proposal page numbers with
`bin/find.py`: the 2,000 calibration queries (`#p3`), deduplication (`#p4`) and the break-even
rate (`#p3`).

Where the brief's wording differs from the prompt:

- **"Why we chose".** This file records Im2GPS3k as Claude's recommendation, with the team
  undecided (§5). The brief says "proposed" and lists the decision first under next steps.
- **YFCC4k is not dropped.** It stays as a second test, reported as released and with the 467
  overlapping photos removed.

One sentence was softened after a re-read: the brief first said the released VLM guesses come
from a model that "is stronger than ours will be". That has not been measured. It now says
"probably stronger".

### Round 14

About 22:15 EDT:

> Generate a pdf for me that provides a summary of every single paper the team brief referenced. Ensure that the summary has enough information for me to properly understand the reason for a paper's reference in the team brief.

Claude wrote `GeoCache-paper-summaries.pdf` (15 pages; its print source is
`GeoCache-paper-summaries.html`, printed with headless Chrome). It has one card for each of the
21 papers the brief cites, grouped by the proposal's four sectors: what the paper does, what the
brief takes from it, why that matters for GeoCache, and what to keep in mind. GeoRanker is
included although it is not in the proposal. The two papers behind the GEV signal ([23], [24])
are included although the brief names only the signal.

**How it was checked.** For each paper Claude re-read the abstract and re-ran keyword searches
on the text extracted in Round 8, and checked every quote and number in the PDF against that
text. Venues are copied from the proposal's bibliography (`group11_project_proposal.pdf#p4`–`p5`).
The Google Landmarks v2 README was read for its metadata fields: photo ids, links, landmark ids,
attribution and categories, and no coordinates. No paper was read end to end.

**What the check found.** Four details in the team brief and in this file were wrong or loose
(§7, items 15–18): GeoRouter does report its router's own overhead; G3's limitations are on p17;
PIGEON trains on some GLDv2 photos; and the 467 overlapping photos are in the MP16-Pro index. The
brief, both pages and this file are corrected.

**A caveat added to the brief.** GeoRouter's ablation "w/o g_gen" leaves the VLM's prediction out
of the router's prompt and averages 60.25 on Im2GPS3k, against 61.60 for the full router, 59.24
for generation only and 56.90 for retrieval only (Table 2, p7). So routing before the VLM
answers is not untested in that paper. What GeoCache adds is using the decision to skip the
call, with a cost target and an error bound; that framing is Claude's. One sentence on this was
added to the brief's build section.

**New, and not in the brief.** GeoRanker's limitations section says its ranking stage adds
inference cost and suggests that "if the top-k candidates are already geographically
concentrated, the ranking step can be skipped" (K, p20). That is the idea behind the proposal's
geographic-agreement signal (`#p2`), proposed by those authors and not tested by them. Reading it
as support for that signal is Claude's.

**Other facts first recorded here.** G3 reports 16.65 / 40.94 / 55.56 / 71.24 / 84.68 on Im2GPS3k
(Table 7, p17) and says 4.12 million of MP-16's 4.72 million photos are still available (p6).
GeoRanker reports 18.79 / 45.05 / 61.49 / 76.31 / 89.29 on Im2GPS3k (Table 1, p7) and uses 12
retrieved and 3 generated candidates there (p6). GeoCLIP reports 14.11 / 34.47 / 50.65 / 69.67 /
83.82 (p7). PIGEOTTO reports 11.3 / 36.7 / 53.8 / 72.4 / 85.3 (Table 3, p10) and trains on
4,166,186 MP-16 photos plus 340,579 GLDv2 photos (p8). GeoRouter's prompt holds both
predictions (p4). G3 gives its VLM token use for Im2GPS3k as 5.1M input ($51) and 2.16M output
($64.80) (Table 6, p15); about 4 cents a photo is Claude's arithmetic on those figures.

**From a separate session.** Claude's saved notes show that another session on Oct 13 read G3
and GeoRouter end to end and tried the geographic-agreement signal on the released files. That
session did not write to this file. The ablation and the two cost facts above were first noted
there; Claude re-checked each against the PDF text before using it. The agreement-signal numbers
from that session were not re-run here and are not recorded in this entry.

**During this round** the review window of `GeoCache-overview.html` was closed or disconnected.
Claude did not reopen it.

### Round 15

About 22:45 EDT:

> push these changes and pull them into the local main

Housekeeping, no project content. Claude committed this file, the two corrected pages, and the
paper-summaries PDF with its print source, pushed the commit to `main` on GitHub, and moved the
local `main` branch up to it.

**Sources.** arXiv PDFs: 2302.00275v1, 2309.16020v2, 2307.05845v6, 2404.18873v1, 2403.19584v1,
2405.14702v2, 2305.05176v1, 2406.18665v4, 2403.14403v2, 2310.11511v1, 2004.01804v2,
2001.05027v4, 1702.08734v1, 1603.09320v4, 2103.00020v1, 2303.15343v4, 2304.07193v2,
2208.02814v4, 1511.06233v1, 1705.08500v2, 2603.24376v1, 2505.13731v4. Others: IM2GPS from the
CMU project page; GPTCache from the ACL Anthology (2023.nlposs-1.24); Lowe 2004 from the
author's UBC page; meta-recognition as the author's preprint. GLDv2 archive sizes from the
`cvdfoundation/google-landmark` README. Reference [21] is a baseline and belongs to no sector;
it was not read.

**Not drafted here.** Which failure points to present and how to word the hypothesis are the
team's. §4 is evidence for them, not slide text.

---

# 2026-10-13, afternoon: G3 and GeoRouter read in full; agreement signal tried

Backfilled late on Oct 13. **Prompts not recorded.** This session ran apart from the Oct 13 entry
above and did not write to the log. Its prompts are in the Claude Code transcript of session
`f0899141-48b5-40a8-9edb-764b5878578f`, which only Joseph can read out. Recover them before the
AI documentation is assembled.

What is known comes from Claude's saved notes, not the transcript. Joseph asked whether routing
before the VLM is "that much" cheaper and whether the proposal is justified; that is a paraphrase,
not the prompt. The session read G3 and GeoRouter end to end and tried the geographic-agreement
signal. Its findings on the two papers were re-checked against the PDFs in Round 14. Its script,
left in a temporary folder, was recovered and re-run in the next entry (§2).

---

# 2026-10-13, late evening: the decision record

Written by Claude (Opus 5.5, Claude Code) on Tue Oct 13, 2026, about 23:00 EDT, in a new session
and a different worktree from the two entries above. **This entry is AI output.**

**Status.** The decisions so far are collected in one document. One measurement that an earlier
session made and did not record is recorded here for the first time (§2). The team has still not
decided on the data plan. No pipeline code is recorded in this vault or in the team repository.

## 1. What was made

A Claude Docs document, "GeoCache project progress: decision record"
(<https://claude.ai/artifact/3LSTuthCtDuZobKpuszoMd>). It is private until the student shares
it, and it is not a file in this vault. The student asked for a document without naming a
format; Claude chose the same form as the team brief (Round 13). Its sections:

- a decision log of 16 rows, each with a status the team can change;
- how the design was decided (rows 1–8), from `Proposal_AI_Documentation.tex` and the proposal;
- how the data plan, the tests and the router plan were reached (rows 9–16), from the two
  entries above;
- nine open decisions;
- sources.

**How a status was assigned.** "Decided" is used for what the submitted proposal states (rows
1–8) and for two working rules the student set: choose data the related work shares (Round 1),
and check a project-wide choice against all four sectors (Round 8). "Proposed" is used for the
recommendations in §5 of the Oct 13 entry and §3.4 of the Oct 12 entry (rows 11–16). The prompt
asked for "all major decisions made". This file records rows 11–16 as Claude's recommendations
with the team undecided, so the document does not call them decided.

## 2. The geographic-agreement signal, recorded

Round 14 noted that a separate session on Oct 13 had tried the proposal's geographic-agreement
signal (`group11_project_proposal.pdf#p2`) and had not written to this file. Its script was found
in that session's temporary folder, copied to `analysis/agreement_router.py` unchanged, and
re-run here. The numbers below are from this re-run.

**Method.** The score of a photo is how many of the retrieved locations ranked 2 to 10 lie within
25 km of the first one. The photo is answered from the index when its score is at or above a
cutoff, and by the VLM's first guess otherwise. "Wrong" means more than 25 km from the truth. On
YFCC4k the test photo's own copy is removed from its results first (467 photos). The data are
GeoRanker's two released files, as in §4 of the Oct 12 entry.

**The score separates right from wrong index answers:**

| Score | Im2GPS3k photos | Index right | VLM right | YFCC4k photos | Index right | VLM right |
|---|---|---|---|---|---|---|
| 9 | 374 | 96.5% | 93.0% | 270 | 98.5% | 80.0% |
| 8 | 152 | 92.8% | 84.9% | 124 | 92.7% | 69.4% |
| 7 | 95 | 86.3% | 69.5% | 96 | 92.7% | 47.9% |
| 6 | 85 | 78.8% | 63.5% | 116 | 79.3% | 40.5% |
| 5 | 84 | 75.0% | 57.1% | 109 | 74.3% | 37.6% |
| 4 | 90 | 62.2% | 45.6% | 120 | 59.2% | 32.5% |
| 3 | 128 | 46.9% | 36.7% | 188 | 60.1% | 25.0% |
| 2 | 171 | 43.3% | 26.9% | 267 | 39.0% | 16.5% |
| 1 | 357 | 18.8% | 18.5% | 543 | 27.1% | 12.3% |
| 0 | 1,461 | 3.4% | 11.7% | 2,703 | 8.0% | 8.9% |

**Lowest cutoff whose index answers are wrong at most α of the time,** chosen on all photos of
the set (in-sample):

| | α = 5% | α = 10% | α = 20% |
|---|---|---|---|
| Im2GPS3k, answered from the index (their error) | 17.6% (4.6%) | 26.4% (9.6%) | 33.6% (17.7%) |
| Im2GPS3k, mixed accuracy within 25 km | 34.73 | 36.20 | 37.14 |
| YFCC4k, answered from the index (their error) | 10.8% (4.1%) | 13.4% (7.3%) | 22.6% (19.2%) |
| YFCC4k, mixed accuracy within 25 km | 21.94 | 22.93 | 25.97 |

Always-VLM is 33.90 within 25 km on Im2GPS3k and 19.25 on YFCC4k. Always-index is 34.03 and
28.51 (own photo removed).

**Cutoff chosen on half the photographers and applied to the other half,** both directions,
share answered from the index (their error):

| | α = 5% | α = 10% | α = 20% |
|---|---|---|---|
| Im2GPS3k, halves of 1,590 and 1,407 | 11.2% (2.5%), 19.1% (5.3%) | 24.4% (9.3%), 28.1% (9.8%) | 31.3% (18.1%), 35.7% (17.3%) |
| YFCC4k, halves of 2,277 and 2,259 | 8.4% (2.1%), 10.9% (5.2%) | 15.6% (10.2%), 13.6% (8.1%) | 22.1% (19.2%), 23.0% (19.1%) |

The error went above α in three of the twelve cases: 5.3% and 5.2% at α = 5%, and 10.2% at
α = 10%.

**Limits:**

- The cutoff is a plain threshold on one signal. It is not conformal risk control and carries no
  guarantee.
- The search results and the VLM guesses are GeoRanker's, not the team's.
- The break-even rate h* is not measured, so this says nothing yet about cost.
- Claude's saved notes from the other session also give a result at 1 km and a split by scene.
  The saved script does not print them and they were not re-run, so they are not recorded here.

**To reproduce,** with the two files from §4 of the Oct 12 entry:

```
python3 -I agreement_router.py im2gps3k.csv yfcc4k.csv
```

## 3. Checks made for the document

- `analysis/retrieval_vs_vlm.py` and `analysis/index_test_overlap.py` were re-run against the two
  data files. Every number in §4 of the Oct 12 entry and §3 of the Oct 13 entry matched. The
  files' SHA-256 values match those in the Oct 12 entry.
- The team repository, `pascalbermeo/GeoCache` on GitHub (private), was read through the GitHub
  API: one commit, `2031694`, 2026-10-08, "Initial commit".
- The AI draft `Group11_Proposal_GeoCache.docx` was searched for the data it names: Google
  Landmarks v2 as index data; the GLDv2 test split, an OSV-5M street-level subset, Im2GPS3k and
  team photos as test data.

## 4. Corrections and limits in this session

1. **Papers were not reopened.** Every paper claim and page number in the document is carried
   over from the two entries above.
2. **Not reopened either:** the team brief, `GeoCache-overview.html`,
   `GeoCache-dataset-fit.html` and `GeoCache-paper-summaries.pdf`.
3. **A reading, not a quote.** The document says the AI documentation "records no check of which
   data the geolocation papers use". `Proposal_AI_Documentation.tex` says the AI used no web
   search in any round and named papers from memory. That no such check happened is Claude's
   reading of it.
4. **Who asked is not recorded.** The AI documentation's Appendix B says Round 7 of the proposal
   session moved the tool-using VLM agent to a stretch goal. It does not say who asked for that.
5. **The name in the document.** "Joseph" is taken from the student name in
   `Proposal_AI_Documentation.tex`.
6. **A fact from another session.** That the team repository exists came from a note Claude
   saved in a parallel session the same evening. It was checked against GitHub before use (§3).
7. **A loose statement.** In Round 16 Claude told the student that "nothing is built". The vault
   and the team repository show no pipeline code; teammates' work kept elsewhere is not visible
   from here. The document says "no pipeline code is recorded".

## 5. Session record

**Tool.** Claude Code (command-line), model Opus 5.5 (`claude-opus-5-5`), in a worktree of this
vault; the Claude Docs connector for the document.

**Context.** `CLAUDE.md` and Claude's memory index loaded automatically. Claude opened this file
(all of it), its saved note on the project, `group11_project_proposal.pdf` (all five pages),
`Proposal_AI_Documentation.tex` (all of it), and the project milestones in `course.md`.

### Round 16

> update yourself on the current progress made on GeoCache, the CS6220 project,

Claude read this file, its saved note and the milestones, checked that the worktree matched
`main`, and gave a summary in the terminal: the recommendation, the findings behind it, what is
in the vault, and loose ends. It found the agreement-signal script still on disk in another
session's temporary folder.

### Round 17

> Using the materials at hand, let's create an official project progress document. This document should hold all major decisions made, and a summary of how the decisions were made.

Claude wrote the document in §1, section by section, re-ran the three scripts (§2, §3), copied
`agreement_router.py` into `analysis/`, and wrote this entry. Nothing was committed or pushed.

### Round 18

> remove individual citations in the project progress record. There is no need to say Joseph did this or that. Be objective about the actions and progress made instead.

Claude edited the document only; this file keeps its attributions because it is the project's
AI-use record. In the document:

- The decision log's "By" column (Team, Joseph, Claude) was removed. The note under the table
  now gives each group of rows its basis: the proposal (rows 1–8), the instructor's Oct 8 advice
  and the presentation's four-sector scope (rows 9–10), and the Oct 12 and Oct 13 dataset
  reviews (rows 11–16). The status dropdowns were left as they were.
- Sentences naming who asked, proposed, found or recommended something were reworded in the
  passive or as plain statements of what happened, in the lead and in the design, data, router,
  open-decision and source sections.
- Statements marked "Claude's reading" are now marked "Interpretation", so judgments are still
  told apart from sourced facts.
- One line still names the AI tool, the "AI use" note under Sources, because the project must
  document its AI use (`group11_project_proposal.pdf#p3`). That is a disclosure, not credit for
  an action.

A search of the document for "Joseph" finds nothing, and "Claude" appears only in the "AI use"
note. Item 5 of §4 above no longer applies to the document: it no longer uses the name.

**Not drafted here.** Whether rows 11–16 are adopted is the team's decision. The document lists
them as proposed until a teammate changes the status.

---

# 2026-10-13, late evening, second session: the team repository

Written by Claude (Opus 5.5, Claude Code) on Tue Oct 13, 2026, about 23:30 EDT. **This entry is
AI output.** This session ran at the same time as the one above, from a different worktree, and
opened with the same prompt. Its rounds are numbered 19–22 to follow on from Round 18.

- **Task:** organising the team repository.
- **Tool:** Claude Code (command line), model Opus 5.5 (`claude-opus-5-5`), from
  <https://claude.com/claude-code>. It used the Claude Docs connector to export the team brief,
  and the GitHub CLI (`gh`) to find and clone this repository.
- **Context:** Claude Code's instructions and saved notes for Joseph's notes folder, which load
  automatically; the Oct 12 and Oct 13 entries above; `course.md`; proposal p1–p3 and syllabus
  slides 16–25 (text extracted); the course's AI documentation template; this repository.

### Round 19

> update yourself on the current progress made on GeoCache, the CS6220 project,

Claude read the progress log, the course milestones and its saved notes, and checked the other
copies of Joseph's notes folder for unrecorded work. It found the agreement-signal script still
in a temporary folder. Answer: a status summary. Nothing was written.

### Round 20

> Let's begin actually making progress for the project. I have a project github shared with my teammates, how should I organize the work done from here on out?

Claude found this repository (`pascalbermeo/GeoCache`: one commit, a two-line README), read
proposal p1–p3 and syllabus slides 16–23, and recommended:

- the repository holds code, results, findings and AI logs; personal notes stay outside it;
- a clone beside the notes folder, not inside it;
- a layout with one package per component of the proposal;
- a routine of one GitHub issue per task, branches merged by pull request, and one AI log per
  member.

### Round 21

> remove the issues routine from your actionable items, that is not something we as a team as discussed yet.

Claude dropped the issues routine. For the same reason it also narrowed the branch-and-pull-request
rule and the AI log to Joseph's own work, and asked whether to restore either.

### Round 22

> extend the AI log for all team members, keep the branches and pr rule to just me.

Claude cloned the repository and, on the branch `project-layout`, wrote:

- the layout: `geocache/` with one package per component, `.gitignore`, the README;
- `data/README.md`, with sources, sizes and checksums;
- the three analysis scripts in `analysis/`, re-run, with their outputs in `results/`;
- the team brief, exported from Claude Docs at revision 18, and the paper-summaries PDF, in
  `docs/findings/`;
- the proposal PDF in `docs/proposal/`;
- this folder: the format, and one file per member.

Midway, Claude found that the parallel session had added the late-evening entry above to the
progress log in its own worktree, uncommitted. This file copies the progress log as it stood at
23:06 on Oct 13, that entry included, so the entries above it are unchanged copies. Claude also
updated its saved notes outside the repository.

### Round 23

> I believe the team brief and the new document generated, which is the official project progress sheet, tracks the same things. Retract the team brief and the use project progress sheet instead.

Claude retracted the team brief and put the decision record in its place:

- **Repository:** the brief's export was removed from `docs/findings/`. The decision record,
  exported at revision 48, is now `docs/findings/decision-record-2026-10-13.md`, and the README
  and `data/README.md` point to it.
- **The brief in Claude Docs:** a notice at the top says it was retracted on Oct 13 and replaced
  by the decision record. It was not deleted.
- **The decision record in Claude Docs:** its last line linked to the brief. The link was
  removed.

### Round 24

> update the framing around the paper summaries, then push the changes to project-layout.

Claude rewrote the framing of the paper summaries around the decision record, in their print
source (`GeoCache-paper-summaries.html`, in Joseph's notes), and reprinted the PDF:

- The title, subtitle and "Companion to" line name the decision record. On every card, "What
  the brief takes from it" is now "What the project takes from it".
- Each sentence that cited the brief now points to the decision record, with a row number,
  where the record states the point; to the Oct 13 review of failure points where only that
  has it; or states the point directly. Phrases quoted from the brief were removed.
- The authorship line and the "My reading" labels are neutral, as in the decision record: one
  AI-use line, and "Interpretation" for inferences.

The new PDF replaced `docs/findings/paper-summaries.pdf`, and Claude pushed the branch
`project-layout` to the team repository. No pull request was opened.

### Checked and corrected

- **A team rule proposed without asking.** Round 20 recommended a GitHub-issue routine for the
  whole team. Joseph removed it because the team had not discussed it.
- **The repository was missed at first.** Listing Joseph's own repositories did not show it,
  because a teammate owns it. Listing the repositories Joseph collaborates on found it.
- **Numbers reproduced.** The three scripts were re-run on files whose SHA-256 matched the Oct 12
  record. Every number matched the Oct 12 and Oct 13 entries and §2 of the late-evening entry.
- **A summary stated too broadly.** Claude's saved notes said the split by photographer "held at
  10%". One YFCC4k half reached 10.2%, as §2 of the late-evening entry also records.
- **Two sessions on one task.** Both sessions re-ran the same scripts and recorded the agreement
  signal; only the late-evening entry keeps the tables.
- **A tool failure.** Claude's PDF viewer could not open the proposal because a system library is
  missing. The text was extracted with `pypdf` instead.
- **An edit kept a stale link.** The first edit to the decision record's last line left the words
  ". It was not" linked to the brief. A second edit replaced the paragraph and removed the link.
- **A reprint overflowed.** The first reprint ran to 17 pages, against 15: the new "Topic"
  column was narrower than the old one, and the Google Landmarks v2 card was longer. The column
  was widened and two labels shortened; the PDF is back to 15 pages with the old page breaks.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

---

# 2026-11-03: project status, and the scope decision

- **Task:** where the project stands, and choosing the index and scope for the remaining weeks
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>,
  with the Claude Docs connector
- **Context:** this repository; the course notes in `courses/CS-6220/` (`course.md`, the syllabus
  deck, saved Canvas pages); the decision record in Claude Docs; the G3 repositories on Hugging Face
  and GitHub

### Round 1

> look through the code base, what was the most recent change, where is this project at currently, what are the deliverables that still need to be done.

Claude read the repository, the remote, the proposal and the course notes, and reported:

- **Most recent change:** commit `3c05718`. PR #1 is open with no reviews, and `main` has only the
  initial README.
- **State:** no pipeline code. Nothing is recorded as done for the proposal's weeks of Oct 5 to
  Oct 26.
- **Deliverables:** the course deliverables with dates, the build work and the team decisions that
  block it. It could not find a revised proposal or a workshop and demo signup, and said to confirm
  both.
- **Recommendation:** adopt MP16-Pro with G3's ready-built index, and cut the embedding agent and
  encoder comparison.

### Round 2

> let's adopt MP16-pro with G3's ready built index and ignore the embedding agent and the encoder comparision at the moment, and add in that aspect if there is more time.

Claude checked the G3 files, then recorded the decision:

- **Decision record, Claude Docs:** row 11 marked decided, rows 17 and 18 added, a section added on
  the scope decision, and the open decisions and status lines updated.
- **Repository:** the same edits in the exported record, renamed
  `docs/findings/decision-record-2026-11-03.md`. `README.md`, `data/README.md` and the docstrings in
  `geocache/agent/` and `geocache/index/` were updated.

### Round 3

> commit it now

Claude committed these changes and pushed them to the branch `project-layout`, which adds them to
PR #1.

### Round 4

> I now have MP16-pro access, what should I do?

Claude found no Hugging Face token on this machine and the coordinates file still returning 401. It
gave the steps to log in, described the check it would run, and said PACE access and storage would
be the next blocker.

### Round 5

> hugging face is logged into this machine

Claude downloaded the coordinates file and G3's precomputed results to `data/`, wrote
`analysis/g3_row_alignment.py`, and saved its output to `results/g3_row_alignment.txt`. It updated
the decision record, in Claude Docs and in the repository, plus `README.md`, `data/README.md` and
`results/README.md`.

### Round 6

> commit and push this into PR #1. I do have PACE access, but I'm not sure how to actually use PACE, would you be able to provide any guidance?

Claude committed these changes and pushed them to `project-layout`, then looked up how to use PACE
ICE in the official documentation.

### Round 7

> [pasted terminal output from `pace-quota`, `ls -la ~`, `salloc` and `nvidia-smi`, cut off partway through the `nvidia-smi` table]
>
> I don't understand what any of this means, can you explain it to me?

> retry the query above

Claude explained the output line by line, and noted that the paste stopped before the result of the
`curl` test.

### Round 8

> I've already scrolled away. what commands should I run

Claude gave the commands to repeat the test.

### Round 9

> start from the opening of my terminal

Claude rewrote them as a sequence starting from the VPN and login.

### Round 10

> HTTP/2 200

Claude wrote `geocache/index/g3_search.py`, `analysis/g3_sample_index.py` and the job scripts in
`scripts/pace/`, tried them on a Mac, saved `results/g3_sample_check.txt`, and updated the READMEs and
the decision record, in Claude Docs and in the repository.

### Round 11

> [pasted terminal output: `tail` failing to open the setup log, `sbatch` submitting the setup job, `ls`, and `tail` failing again]

> what is this job that is currently being run?

> what is the scratch space?

> what is different between the job ran for sbatch and the job I will run after requesting a gpu?

> check my understanding, two scripts have been created for the project that needs to be run. One of the set up, that allows for G3's model to be run, and one is the actual model. These scripts are stored in scratch, and upon being called will request the resources nessecary from pace to complete their tasks.

> would i be notiified in the terminal when my job goes from PD to R?

> what is squeue and sbatch?

Claude explained the setup job, scratch storage, and the difference between the CPU setup job and the
GPU search job. It answered the check of understanding, and explained the two Slurm commands.

### Round 12

> [pasted terminal output from running `squeue` several times, each showing the one waiting setup job]
>
> why are there so many queue's with my name?

> [pasted terminal output from `squeue -u $USER --start`, with the setup job waiting]
>
> what does this mean

> [pasted terminal output from `pace-check-queue ice-cpu`]
>
> help me make sense of this

> what is the difference between ice-cpu and coc-cpu

Claude explained the queue output and the state of the `ice-cpu` nodes, and the difference between
the two partitions.

### Round 13

> you mentioned gpu's not having load because they are reserved. what is the reservation process?

> would it be wise to preemptively reserve cores on ice or coc? should I queue the second adn third scripts as well right now?

> [pasted terminal output from `squeue -u $USER`, with the setup job waiting]
>
> what is Nodes(nodelist(reason))?

> what specifcially did my script ask for? I know its less than the compute of a full node

> does there exist an queue estimate?

> [pasted terminal output from `squeue -u $USER --start`, with the setup job waiting]
>
> why does slurm have N/A for the start time?

Claude explained how Slurm reserves what a job requests, advised against cancelling the waiting job,
and gave the order for the later jobs. It listed what `setup.sbatch` asks for, and explained that
`N/A` means Slurm has not yet planned a start time, without being able to see PACE's settings to say
why.

### Round 14

> push the changes made in this session to main

Claude added these rounds to the log, committed the changes to `project-layout`, and pushed that
branch to `main`. The push also carries the earlier commits on the branch, which `main` did not have.

### Round 15

> it looks like the task has been run already. How do I check that the task is complete?

> [pasted terminal output from `squeue -u $USER` and `tail -5` of the setup log, showing no job and PACE's job summary]

> [pasted terminal output: the same `grep` for memory errors, run twice, with no matches]

> [pasted terminal output from `tail -25` of the setup log, ending in `ModuleNotFoundError: No module named 'faiss'`]

Claude gave the commands to check the job and read the log. It traced the error to the order of two
lines in `setup.sbatch`, swapped them, and corrected `scripts/pace/README.md`.

### Round 16

> everything looks right, what are my next steps?

Claude gave the steps for the Hugging Face login and for submitting the download and search jobs.

### Round 17

> how do I log out?

> what is source line that I wrote previously?

> why is it not nessecary before sbatch?

Claude explained how to leave PACE without stopping the jobs, what `common.sh` sets, and that each
job script runs it itself.

### Round 18

> push the setup fix to main

Claude committed the `setup.sbatch` fix, the README correction and this log, and pushed them to
`main`.

### Round 19

> [pasted terminal output from `squeue -u $USER` and two `grep -c` checks: the search job waiting
> with `DependencyNeverSatisfied`, no `DOWNLOAD DONE` in the download log, and no search log]

Claude explained that the download job had ended without finishing, so the search job could never
start. It gave the commands to cancel the search job and to find why the download job stopped.

### Round 20

> [pasted terminal output from `sacct`, showing the download job `FAILED` with exit code 23 after
> 36 minutes, and the last 40 lines of its log: every Hugging Face file downloaded, then
> `curl: (23) Failure writing output to destination`]

Claude traced the error to its own code in `download.sbatch`, reproduced it on a Mac, fixed it and
tested the fix against both MediaFire pages.

### Round 21

> [pasted terminal output: the `rsync` command run as two separate lines, so it listed the local files
> and then zsh reported `no such file or directory` for the destination]

Claude explained that nothing had been copied or changed, and gave the command in a form that cannot
be split.

### Round 22

> if the script was updated in a terminal not signed into pace, would the one previously signed into pace have the updated changes?

Claude explained that `rsync` writes the files onto PACE's storage, which every PACE session reads,
and gave a command to confirm the new version arrived.

### Round 23

> push the download fix to main

Claude committed the `download.sbatch` fix and this log, and pushed them to `main`.

### Round 24

> rsync has been performed, and the grep returns 1

Claude gave the commands to clear the stuck search job and submit the download and search jobs
again.

### Round 25

> both jobs are queued, i am waiting for completion

Claude listed what to check when each job finishes.

### Round 26

> where are the pace and coc servers located

Claude searched the web and answered that PACE's ICE cluster, including the College of Computing's
nodes, is in the Coda building's data center in Midtown Atlanta. Its most direct source was a 2020
news article, so it suggested confirming the current location with PACE.

### Round 27

> both sbatch has been run, what is my next step

Claude gave the commands to confirm that both jobs finished, find the `DONE` lines in their logs,
read the search report and copy it to the Mac.

### Round 28

> both jobs completed, here is the report
>
> [pasted `results/g3_search_im2gps3k.txt` from PACE: a Quadro RTX 6000 node, 2,997 photos, search
> 408.8 s for all photos at once and a median 3,040.5 ms for one photo at a time; compared with G3's
> released results, same top 20 in the same order 40.64%, same first result 99.13%, top-20 overlap
> 99.44%]

Claude compared the report with the 32-photo check from Round 10 and judged that the search
reproduces G3's released results, with the same unexplained difference in order. It pointed out that
searching for one photo takes about 3 seconds, and gave the next steps: copy the report to the Mac
and search YFCC4k.

### Round 29

> [pasted output of `squeue -u $USER`: the YFCC4k search job 6828448 waiting, partitions
> `coc-gpu,i…`, reason `BadConstraints`]

Claude explained that the job asks for the same resources as the Im2GPS3k search that ran, so the
reason most likely comes from one of the two partitions PACE offered it, not from the request
itself. It said not to cancel the job yet and gave commands to see which GPUs match the request
and whether any are available.

### Round 30

> [pasted `SEARCH DONE` in both search logs and `results/g3_search_yfcc4k.txt` from PACE: a Tesla
> V100 node, 4,536 photos; compared with G3's released results, same top 20 in the same order
> 38.34%, same first result 99.47%, top-20 overlap 99.41%]

Claude saved the pasted report as `results/g3_search_yfcc4k.txt`, added both reports to
`results/README.md`, and replaced the 32-photo figures in `scripts/pace/README.md` with the full
runs. It added a note that a search job showing `BadConstraints` can still start.

### Round 31

> push results to main

Claude committed both search reports, the two README updates and this log, and pushed them to
`main`.

### Round 32

> delete the project-layout branch

Claude checked that every commit on the branch, on the Mac and on GitHub, was already in `main` and
that no pull request was open from it. It then switched the Mac to `main` and deleted the branch in
both places.

### Round 33

> commit the changes

Claude committed this log on the Mac, without pushing it.

### Round 34

> push to main

Claude added this round to the commit from Round 33, which had not left the Mac, and pushed it to
`main`.

### Checked and corrected

- **Index file.** The first 256 bytes of `g3.index` give `IndexFlatIP`, 2,304 dimensions and
  4,122,119 vectors. The vector count had been arithmetic on the file size until now.
- **Scores still need a search.** `I_g3_im2gps3k.npy` has shape (2997, 20) and holds row numbers
  only. So the checkpoint repository does not remove the need to embed the test photos.
- **Row order.** G3's `im2gps3k_places365.csv` and `data/im2gps3k.csv` have the same `IMG_ID` in all
  2,997 rows. That the `.npy` rows follow this order is assumed, not checked.
- **Access.** The gated metadata file returned 401 without a login, and no Hugging Face token is
  saved on this machine.
- **Not checked.** The MediaFire links for the test photos respond, but the files were not
  downloaded. The search was not run, and approximate indexes were not built from `g3.index`.
- **Rows line up (Round 5).** `MP16_Pro_filtered.csv` has 4,122,119 rows and no missing coordinates.
  G3's first result is right within 25 km on 34.03% of Im2GPS3k; with the coordinates shifted by
  1,000,003 rows as a control, 0.23%. G3's `.npy` rows follow the test files' order, the point Round
  2 had assumed.
- **A finding Claude had not predicted (Round 5).** G3's results and GeoRanker's name the same top 20
  index photos for all 2,997 Im2GPS3k and 4,536 YFCC4k photos. Round 4 had said only that accuracy
  should be "in the same range". So the earlier measurements apply to the adopted index.
- **PACE (Rounds 7 and 10).** `pace-quota` shows 30 GB of home and 300 GB of scratch, matching the
  documentation. A GPU compute node reached Hugging Face (`HTTP/2 200`). Round 6's "not checked" about
  compute-node internet access is settled for that one GPU node, not for CPU nodes.
- **G3's search script (Round 10).** Claude's reading of `IndexSearch.py` is that it would fail on a
  GPU, because it never moves the model there. That was read from the code, not run. Claude wrote a
  replacement rather than patching it.
- **A bug the test caught (Round 10).** `hf auth whoami` exits 0 even when logged out, so Claude's
  first login check would have passed without a login. The script now reads the command's output.
- **Partial reproduction (Round 10).** For 32 photos of each test set, against real `g3.index` rows, the
  script found the same 20 rows for all of them and the same first result for 31 of 32. Exact order
  matched for only 50% and 34%, and Claude's first guess at the cause, Pillow's version, was wrong
  (identical embeddings). The cause was not found.
- **Test photos (Round 10).** Both MediaFire archives were downloaded and hold every photo in their test
  tables. MediaFire publishes no checksums, so `data/README.md` records this copy's.
- **A bug the first PACE run caught (Round 15).** The setup job installed every package and then
  stopped at its last check, with `No module named 'faiss'`. Claude's script loaded anaconda after
  putting the new environment first on `PATH`, so the check most likely ran on anaconda's Python.
  Swapping the two lines gave the right Python in a simulation with stub programs on a Mac, not on PACE.
  Joseph then ran the same check with the environment's Python on PACE, and it passed (Round 16), so
  setup did not need to be run again.
- **CPU nodes reach the internet (Round 15).** The setup job ran on an `ice-cpu` node and downloaded
  its packages from PyPI and G3's code from GitHub, which settles Round 10's open question for CPU
  nodes. Hugging Face from a CPU node is checked at the start of the download job.
- **Two wrong statements about the log (Round 15).** Claude said `SETUP DONE` would be the last line,
  and its README said the same; PACE adds a job summary after it. Claude also raised memory use, 99.7%
  of the 8 GB requested, as a possible cause. The log showed no sign of that.
- **The job dependency works on PACE (Round 19).** The search job, submitted with
  `--dependency=afterok`, did not start when the download job ended without finishing. Slurm marked
  it `DependencyNeverSatisfied` and left it in the queue.
- **A bug in the download job (Round 20).** Claude's script read MediaFire's page with
  `curl | grep -m1`. The page is about 330 KB and the link sits about 138 KB in, so grep stopped
  reading while curl was still writing, curl failed, and the job's error settings stopped it. On a Mac
  this failed 5 times out of 5. The fix reads the whole page first; it found both links 3 times out
  of 3 under the job's settings, without downloading the archives. The same change makes the "no
  download link" message reachable, which the old version would have skipped. No earlier test had
  caught either problem.
- **Hugging Face from a compute node (Round 20).** The download job, on a `coc-cpu` node, fetched
  every Hugging Face file, including the gated MP16-Pro metadata. So the login carries into jobs, and
  Joseph's account has access.
- **The download fix works on PACE (Round 28).** The second download job finished, so the photo step
  that failed in Round 20 now runs, and both MediaFire archives passed their checksums on PACE.
- **G3's results reproduced on the whole index (Round 28).** On PACE, the search over all 4,122,119
  vectors found the same first result as G3 for 99.13% of the 2,997 Im2GPS3k photos (2,971), and
  99.44% of the top-20 rows overlap. The same 20 in the same order: 40.64%, inside the 34–50% range
  of the 32-photo check. So the ordering difference from Round 10 holds across the whole test set,
  and its cause is still not found. The figures were not checked against another run.
- **GPU (Round 28).** G3's pinned PyTorch (2.1.1, CUDA 12.1) ran on a Quadro RTX 6000 that the CUDA 12
  request selected. This settles Round 10's question for that GPU only.
- **Search speed, not predicted (Round 28).** Searching for one photo at a time took a median 3.0
  seconds on 16 CPU threads, against 136 ms per photo when all 2,997 are searched together. The
  index is searched on the CPU and compares a photo against every vector.
- **YFCC4k reproduced too (Round 30).** Same first result for 99.47% of 4,536 photos (4,512), 99.41%
  top-20 overlap, and the same order for 38.34%. It ran on a Tesla V100, so G3's PyTorch also works
  on that GPU, and single-photo search again took a median 3.0 seconds.
- **`BadConstraints` (Rounds 29 and 30).** The YFCC4k job showed this reason and then ran without any
  change. Claude's explanation, a reason from one of two partitions, was never checked: the commands
  it gave were not needed.
- **Still not checked.** The ordering difference is still unexplained. It is about the same on a Mac
  CPU, a Quadro RTX 6000 and a V100, which suggests the hardware is not the cause. But the three
  runs did not search the same photos against the same index, so this is not a test. Only Joseph has run the jobs, so the README steps are untested
  for teammates' accounts.
- **Who decided.** Round 2 is Joseph's decision. The record says Pascal's and Zixuan's agreement is
  not recorded, and it leaves rows 12 to 16 proposed.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

# 2026-11-07 to 11-10: the test-plan rulings, and the same-photographer exclusion

- **Task:** ruling on decision-record rows 12 to 16 (tests, tuning data, the paper to improve on),
  and changing the search to remove the test photographer's own photos
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** this repository; Claude's saved memory note on the rulings; G3's released results and
  MP16-Pro's metadata in `data/`; the `osv5m/osv5m` dataset page and files on Hugging Face. The
  conversation was compacted once, on Nov 10 before Round 6, and Claude carried on from its summary.

### Round 1

> brief me on the progress made in this project, and the next steps

Claude read the repository, the decision record, `results/` and this log, and gave a summary in the
terminal:

- **Done:** the data plan; the measurements from released files; the Nov 5 PACE search, which finds
  G3's first result for 99.13% and 99.47% of photos and saves the similarity scores.
- **Not started:** the router, the VLM step and telemetry. No VLM has been run, so h\* cannot be
  measured.
- **Next steps, in order:** team sign-off on rows 11 to 18, run the VLM, build the router, build
  approximate indexes. One-photo search takes a median 3 seconds, which could cancel the saving;
  Claude marked that as its inference, not measured.

### Round 2

> the nov3 changes have been confirmed, give me the breakdown for the test plans so I can finalize our decisions (row 12-16)

Claude first ran a new check: whether test photographers also have photos in the index, using G3's
released top 20 and MP16-Pro's photographer column. Im2GPS3k shares none (0 of 198). YFCC4k shares
2,437 of 3,481 photographers, who took 68.6% of its photos. With their photos removed, search within
25 km falls from 35.49% to 17.00%, below the VLM's 19.25%.

It then gave, for each of rows 12 to 16, what the row commits to, the catch, and a recommendation:

- **Row 12:** a two-fold photographer split, with results over all 2,997 photos.
- **Row 13:** report YFCC4k three ways, with same-photographer-removed as the headline. Exclude
  inside the search, by searching deeper or with FAISS's ID selector. Use the Im2GPS3k cutoff
  unchanged.
- **Row 14:** search the OSV-5M subset against `g3.index`, as a stretch goal.
- **Row 15:** adopt it. Start with the untrained agreement score; keep the proposal's limit, using
  reference [25]'s method.
- **Row 16:** adopt it, but claim cost at matched accuracy, not accuracy.

### Round 3

> in your mentioning of half A and B in row 12, what is A and B. Why is tuning nessecary?

Asked as a side question (`/btw`), answered without tools. A and B are the two photographer halves
of Im2GPS3k, 1,590 and 1,407 photos in `analysis/agreement_router.py`. Tuning picks the cutoff, the
number of results 2 to 10 that must agree with result 1, on photos with known locations. A separate
test half is needed because error measured on the tuning photos looks smaller than it is. The split
is by photographer because one person's photos are near-copies.

### Round 4

> your recommendation for row 12 is approved. Allow me to review the rest of the rows.

Claude saved the ruling to its memory note. No repository change.

### Round 5

> recommendation for row 13 approved. Apply the deeper search and filtering option for removing same photographer photos. Apply the Im2GPS3k cutoff for the sub decision.

Claude changed three files, not committed:

- **`geocache/index/g3_search.py`:** searches deep enough to keep 20 results after removing a test
  photo's own copy and its photographer's photos. That is 220 for YFCC4k, because MP16-Pro has at
  most 199 photos per photographer, and 20 for Im2GPS3k. It saves the top 20 three ways (as
  returned, own photo removed, same photographer removed), each with its scores, and reports
  accuracy within 1 to 2,500 km for each.
- **`scripts/pace/search.sbatch`:** passes MP16-Pro's metadata file.
- **`scripts/pace/README.md`:** describes the new files and how to rerun YFCC4k.

It tested the change on a Mac, with G3's model replaced by a stand-in (see below), and noted the
cutoff ruling in its memory.

### Round 6

> remind me the next decision i need to make, as well as your recommendation

Claude restated row 14 and its recommendation, (a): search the OSV-5M subset against `g3.index`.
It asked again which Im2GPS3k cutoff YFCC4k uses.

### Round 7

> recommendation a is approved.

Claude read OSV-5M's file list, dataset card and test table header from Hugging Face. It counted
the photos in each test zip from the zip's end record, without downloading the zips. It saved the
ruling to memory, then laid out row 15 and its two open questions.

### Round 8

> approve row 15, start with the current score, kep the limit, and switch to the method in reference [25].

Claude saved the ruling to memory. It noted that `analysis/agreement_router.py` sets the cutoff
with no confidence margin, so [25]'s method will answer fewer photos from the index. It then laid
out row 16.

### Round 9

> approve row 16

Claude updated `docs/findings/decision-record-2026-11-03.md` (rows 12 to 16 decided, a section on
the rulings, the open decisions and sources), the status section of `README.md`, and this log.
Nothing was committed.

### Checked and corrected

- **Photographer check (Round 2).** It filtered the released top 20, so the 17.00% is slightly low:
  for 48 YFCC4k photos all 20 results were by the same photographer and counted as wrong. Its script
  is in a temporary folder, not in `analysis/`.
- **The exclusion is exact (Round 5).** In a synthetic index where each photographer's photos
  cluster together, the filtered top 20 matched a search of an index built without the excluded
  photos for all 400 test photos. One near-tie came back in a different order, with scores equal to
  within 0.000001. Some photos needed 204 of the 220 results to keep 20. A search too shallow for
  the exclusion stops with an error.
- **Real file names (Round 5).** MP16-Pro's file names give 467 own copies in YFCC4k and 0 in
  Im2GPS3k, the counts `index_test_overlap.txt` found. `main()` ran end to end on synthetic data in
  YFCC4k's file format. Loading the real metadata took 3.6 seconds and 1.08 GB of memory.
- **A wrong number (Round 5).** Claude first said the search would be 219 deep. The script gives
  220, because it counts a photo's own copy on top of its photographer's 199 photos.
- **Not run on PACE in this session.** A separate session on Nov 10 checked the YFCC4k run and
  copied its report into `results/`; see the next entry.
- **OSV-5M (Round 7, rechecked in Round 9).** The smallest zip's directory lists one folder and
  10,122 photos. The other four were assumed to have the same layout, giving 4 × 50,000 + 10,122 =
  210,122 photos. Whether a single zip is a random sample was not checked.
- **Not settled.** Which Im2GPS3k cutoff YFCC4k uses was asked twice and not answered; the record
  takes it to be one cutoff tuned on all 2,997 photos. That [25]'s method gives the bound row 15
  asks for is Claude's reading, not checked. Whether Pascal and Zixuan agree to rows 12 to 16, and
  whether the instructor knows about rows 11, 17 and 18, is not recorded.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

# 2026-11-10: the YFCC4k search with the same-photographer exclusion, run on PACE

- **Task:** checking the PACE run of the changed search on YFCC4k and recording its figures
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** this repository; Claude's saved memory note on the rulings; the job log and the
  result files from PACE; G3's released results and MP16-Pro's metadata in `data/`. Joseph ran
  every PACE and copy command; Claude did not connect to PACE.

### Round 1

> I have completed running the new search script on pace. What is my next step in that action?

Claude read `scripts/pace/README.md` and the uncommitted changes. It said to check the job log for
`SEARCH DONE`, copy the report into `results/`, and check four figures against what was expected:
search depth about 220, the same first result as G3 for about 99.47%, 467 own copies, and about
35.5 / 28.5 / 17% within 25 km.

### Round 2

Joseph pasted three shell lines (the GT username is replaced here by `<gt-username>`):

```
[<gt-username>@login-ice-gnr-2 ~]$ cd scratch/geocache
[<gt-username>@login-ice-gnr-2 geocache]$ ~/scratch/geocache/geocache-search-<jobid>.out
-bash: jobid: No such file or directory
```

> what am i doing wrong here

Claude said `<jobid>` was a placeholder that the shell read as input from a file, and that a path
on its own is run, not shown. It gave `ls -t geocache-search-*.out` and `tail -n 30`.

### Round 3

Joseph pasted the end of the job log, with no other text.

Claude found all four figures as expected (220; 99.47%; 467; 35.52 / 28.53 / 17.13%). It pointed out
that top-20 overlap with G3 had fallen from 99.41% on Nov 5 to 99.04%. It gave the commands to copy
the report into `results/` and the result files into `data/pace-2026-11-10/`, away from G3's
released file of the same name.

### Round 4

> report is in results/

Claude checked the copied report against the log, then checked the result files on the Mac. It
updated `results/README.md`, `README.md`, the decision record and `scripts/pace/README.md`, and
added this entry. Nothing was committed.

### Checked and corrected

- **The exclusion, checked apart from the job.** A separate script compared the three saved top-20
  files with MP16-Pro's metadata and YFCC4k's photographer column. The photographer-removed file
  has no result by the test photo's photographer and no copy of the photo itself. Every photo has
  20 distinct results with scores in order. Within 25 km came out 35.52%, 28.53% and 17.13%, as in
  the report. The script is in Claude's temporary folder, not in `analysis/`.
- **The overlap change, partly explained.** Of the 871 entries of G3's top 20 that the new search
  lacks, 857 are at G3's ranks 18 to 20 and none are in its first 8. The run differed from Nov 5 in
  two ways, a 220-deep search and an RTX 6000 node instead of a V100; which one moved results at the
  edge of the list is not known, because the job saved over the Nov 5 result files.
- **A placeholder that misled (Round 1).** Claude wrote the log path with `<jobid>` in it and
  without a command to show it, which led to the error in Round 2.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

# 2026-11-11: review and commit (continues the Nov 7 to 10 session)

- **Task:** reviewing the uncommitted changes from both Nov 7 to 10 sessions, and committing them
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** this repository's uncommitted changes, and the other session's transcript, to see
  which files it had edited

### Round 10

> review the newest changes, and commit all the changes made to the project.

Claude found that the Nov 10 PACE session had also edited `README.md`, the decision record,
`scripts/pace/README.md`, `results/` and this log. It reviewed the whole diff:

- **Search code:** the Im2GPS3k and YFCC4k test tables have no missing photographer or
  coordinates (2,997 and 4,536 rows), so the changed search will not stop on Im2GPS3k, which has not
  been rerun with it. The Mac tests still pass. The YFCC4k report shows the expected 220 depth and
  467 own copies.
- **Documents:** the two sessions' edits agree. One line in the Nov 7 to 10 entry still said the
  report was not in `results/`; it now points to the Nov 10 entry.
- **Privacy:** no GT username or email address in the diff.

It found no defect to fix. On a new branch, `test-plan-rulings`, it made two commits, not pushed:
the search change with the YFCC4k run, then the decision record, `README.md` and this log.

### Round 11

> push the branch instead

Claude added this round to the second commit, which had not left the Mac, and pushed
`test-plan-rulings` to GitHub. It did not open a pull request.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

# 2026-11-11 to 13: merging `main` into `test-plan-rulings`, and who agreed to rows 11 to 18

- **Task:** bringing Pascal's work on `main` into the rulings branch, and correcting the record of
  who agreed to the scope and test-plan decisions
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** this repository, `origin/main` at `d3e3f17`, and Claude's saved memory note on the
  rulings

### Round 1 (Nov 11)

> I wish to pull the changes made in main into the branch I recently worked on. What are the differences that need to be consolodated.

Claude fetched GitHub and found 25 new commits on `main` since the branch point `e923f31`, all
Pascal's, and 2 on the branch. A trial merge, made without touching the files, showed ten files
that merge cleanly and conflicts in `README.md`, `results/README.md` and the decision record.
Claude pointed out one contradiction that is not a line conflict: the branch said that on Nov 7
Joseph reported the team had confirmed rows 11, 17 and 18, while `main` said Pascal confirmed on
Nov 9 and Zixuan's agreement was not recorded.

### Round 2 (Nov 13)

> revise the ruling to Jay's confirmation on nov7, and pascal's on nov9. Also, update the rulings for rows 12-16 to pascal's agreement as well.

Claude merged `origin/main` without committing and resolved the three conflicts. In both READMEs
it kept the branch's text and added `main`'s cutoff-fix row and bullet. In the decision record:
Joseph confirmed rows 11, 17 and 18 on Nov 7 and Pascal on Nov 9; Pascal has agreed to the
rulings on rows 12 to 16; Zixuan's agreement is not recorded. A dated Nov 13 note was added under
Pascal's Nov 9 note, which was left as written. The open-questions list keeps the branch's
version, which the rulings had settled, with confirming rows 11 to 18 with Zixuan added back.

### Checked and corrected

- **Pascal's agreement to rows 12 to 16 has no date.** Pascal's own log on `main` still lists rows
  12 to 16 as proposed. The record says Joseph reported the agreement on Nov 13, and that the date
  was not supplied.
- **Where the "team confirmed" wording came from.** Joseph's Nov 7 prompt said "the nov3 changes
  have been confirmed". The earlier session wrote that as the whole team's confirmation. Earlier
  entries in this log are left as written.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

## 2026-11-13: Jay's responsibilities, the ANN idea, and a PACE job for the ANN sweep

- **Task:** cost, systems and ANN measurements (Task 5 of `docs/findings/remaining-work-2026-11-13.md`)
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** this repository, `origin/main` at `603f210`, with branch `task1-decisions-2026-11-13`
  (PR #8, open) read for the roles; Claude's saved memory note on the Task 1 decisions

### Round 1

> This is Jay, reference the task split sheet. What are my responsibilities.

No file called a task split sheet was found. Claude used the roles row of the "Task 1 decisions,
Nov 13" table in the decision record, on the PR #8 branch, not yet on `main`: Jay owns cost,
systems and ANN measurements (Task 5), then evaluation (Task 6). It listed both tasks from the
remaining-work plan, the other members' roles, and the unowned items (slides, demo, finishing
the report, cleanup).

### Round 2

> what can i do currently with tasks 2, 3, and 4 not completed yet?

Claude read `results/README.md` and listed the `analysis/` scripts. It suggested starting the ANN
sweeps with `analysis/ann_benchmark.py`, timing the steps other than the VLM at batch sizes 1 to
64, writing the h\* cost model with the VLM time as an input, and building the evaluation
pipeline on the released files, labelled as illustration. It listed what must wait for Tasks
2 to 4.

### Round 3

> I"m not too knowledgable in the ANN routing idea. what is this about? what does it accomplish? what should I hope to see?

Claude explained that ANN speeds up the search step, not the router; that GeoCache saves only
when the hit rate exceeds h\* = (search + router) / VLM; how HNSW (`efSearch`) and IVF-PQ
(`nprobe`) trade recall for speed; and what a good result looks like: milliseconds per photo at
high recall, with the first result and agreement score unchanged. The thresholds it gave
(recall@20 of 0.95 or more, about 99% top-1 agreement) are suggestions, not team decisions.

### Round 4

> draft the sbatch job for the ANN sweep

Claude made branch `ann-sweep-sbatch-2026-11-13` from `origin/main` (`603f210`) and wrote
`scripts/pace/ann.sbatch`: `sbatch ann.sbatch <hnsw|ivfpq> <smoke|full> [test]`, CPU only,
16 CPUs, 128 GB, 8 hours, running `analysis/ann_benchmark.py` unchanged on `g3.index` with the
saved test-photo embeddings `E_g3_<test>.npy` as queries. Smoke runs use the first 200,000
vectors and 200 queries. It added a row and an "ANN sweep" section to `scripts/pace/README.md`.

### Round 5

> yes, add the log entry and commit and push

Claude added this entry, committed the three files and pushed the branch.

### Checked and corrected

- **Checked:** `bash -n` on the script; the three Python files it runs parse under Python 3.9.
  A dry run on a Mac, in a scratch environment with faiss-cpu 1.13.0 (the version PACE pins), on a
  fake flat index of 210,000 random 96-dimension vectors: the HNSW and IVF-PQ smoke runs finished
  and wrote reports, and missing inputs or a bad mode stop with a message. The first dry run failed
  because of how the test environment was mocked, not because of the script. Recall on random
  vectors is not meaningful.
- **Not checked:** nothing has run on PACE. Memory (128 GB) and time (8 hours) for the full
  index are estimates; build time on 4,122,119 vectors of 2,304 dimensions is unmeasured.
- **Gap:** `ann_benchmark.py` does not save the ANN search results, so the reports cannot show
  whether ANN changes the first result or the agreement score. Not changed, because it is
  Pascal's code.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

## 2026-11-13: adversarial review of the ANN sweep job, and the smoke-memory fix

- **Task:** cost, systems and ANN measurements (Task 5 of `docs/findings/remaining-work-2026-11-13.md`)
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** branch `ann-sweep-sbatch-2026-11-13` at `77acccd`: `scripts/pace/ann.sbatch`,
  `analysis/ann_benchmark.py`, `geocache/index/ann.py`, `geocache/contracts.py`,
  `scripts/pace/common.sh`, `search.sbatch`, `setup.sbatch`, `requirements.txt`, `README.md`,
  `geocache/index/g3_search.py`, and the previous entry of this log

### Round 1

> generate an adversarial review for scripts/pace/ann.sbatch. critiuqe the inefficiencies and identify any problems with running the script.

Claude read the files above (read only, nothing run on PACE, no faiss on the Mac) and reported:

- **Will fail:** the README's smoke command (`--mem=32G`) runs out of memory, because
  `ann_benchmark.py` reads the whole 38 GB `g3.index` before taking the 200,000-vector prefix;
  estimated peak about 42 GB.
- **Could lose a full run:** results are held until the end, and the 40 GB `.faiss` is written
  before the JSON report, so a timeout (8 hours is unmeasured) or a failed index write leaves no
  report; no progress is logged. Each full HNSW job also writes about 40 GB to scratch.
- **Smaller:** `set -e` comes after `source common.sh` with no `-u`, so a missing `common.sh`
  gives a misleading STOP; BLAS thread variables were not set.
- **Inefficiencies:** a built index cannot be reloaded for a new sweep; ANN rows are not saved;
  IVF-PQ keeps the 8-hour limit and HNSW asks for 128 GB against an estimated 77 GB peak.
- **Interpretation:** for YFCC4k, recall@20 is on the results as returned (own photo and
  photographer included), not the photographer-removed top 20 of decision-record row 13;
  IVF-PQ has no exact re-ranking; `efSearch` 16 is probably raised to k = 20 by faiss (not
  checked); p95 from 20 samples; no code version or CPU model in the JSON.

The memory figures are arithmetic from the index size; the build-time and faiss-behaviour
points are estimates or recollection, not measurements.

### Round 2

> apply step1 to the branch and add the changes to the AI log.

Step 1 of the review's suggested order: change the smoke runs to 48 GB and pin the BLAS
threads. Claude changed two files on `ann-sweep-sbatch-2026-11-13`:

- `scripts/pace/ann.sbatch`: the smoke example now says `--mem=48G`, with the reason; exports
  `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` from the job's CPU count.
- `scripts/pace/README.md`: both smoke commands now use `--mem=48G`, with a dated note that
  32 GB would have run out of memory.

Not changed: `ann_benchmark.py` (Pascal's code; the report-before-index order, saving ANN rows
and reloading an index are for agreement with him), the full-run memory and time limits, and
the YFCC4k depth question, which needs a team decision.

Claude committed the three files as `9d8f5c1` in its own worktree and fast-forwarded the branch
in the main checkout, which had only untracked files. It did not push.

### Round 3

> push it

Claude pushed the branch: `origin/ann-sweep-sbatch-2026-11-13` went from `77acccd` to `9d8f5c1`,
confirmed by fetching. It noted that this entry did not yet record the commit or the push.

> yes, add round 3 and push

Claude added this round and the commit note above, committed the log, and pushed the branch.

### Round 4

> open a PR for the branch

Claude opened PR #9, <https://github.com/pascalbermeo/GeoCache/pull/9>, from
`ann-sweep-sbatch-2026-11-13` into `main`, with no reviewers or labels. The description gives the
usage, the three commits, the dry-run checks, and the open gaps: nothing run on PACE, the
`ann_benchmark.py` changes left to Pascal, and the YFCC4k recall question for the team.

> yes, add the round and push

Claude added this round, committed the log and pushed the branch, which adds the commit to PR #9.

### Round 5

> yes, update the PR description

Claude added `d854548` to the commit list in PR #9's description, leaving the rest unchanged,
and checked on GitHub that the description listed all four commits and the PR head was `d854548`.

> add the description edit to the log and push

Claude added this round, committed the log and pushed the branch. The PR description's commit
list stops at `d854548`; this log-only commit is not listed there.

### Round 6

> update the PR description with the new commit

Claude added `71f44e3` to the commit list in PR #9's description and checked on GitHub that it
was listed and the PR head was `71f44e3`.

> add a dated correction to the log and push

Claude added this round and the correction below, committed the log and pushed the branch.

**Correction, 2026-11-13:** Round 5 says `71f44e3` is not listed in PR #9's description. That
was true when written; Round 6 added it. This correction's own commit is not listed in the
description.

### Round 7

> yes, close the loop in the PR description

Claude replaced the AI-log commits in PR #9's commit list with one line: "The other commits only
add to `docs/ai-log/joseph-townsend.md`, the AI-use record of this work, and change no other
file." Only the code commits `77acccd` and `9d8f5c1` are still listed by hash, so later log-only
commits need no description edit. Its first wording, "change no code or docs", was wrong (the
log is documentation) and was corrected at once. Claude checked on GitHub that the corrected
line was there, and in git that `d451f0c`, `d854548`, `71f44e3` and `55b397a` each change only
this file.

> add the description edit to the log and push

Claude added this round, committed the log and pushed the branch. This commit is covered by the
description's summary line.

### Checked and corrected

- **Checked:** `bash -n` on the script. A dry run on the Mac with a stub `common.sh` and a stub
  `python` that prints its environment: with `SLURM_CPUS_PER_TASK=7`, the three thread variables
  reached Python as 7, the smoke arguments were unchanged, and the log ended with `ANN DONE`.
- **Not checked:** nothing has run on PACE. The 48 GB figure is an estimate (38 GB index plus
  about 4 GB built), not a measured peak; the smoke report's `process_peak_rss_bytes` will show it.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

## 2026-11-19 to 2026-11-20: pulling Tasks 2–6, explaining the findings, and a GPU exact-search job

- **Task:** cost, systems and ANN measurements and evaluation (Tasks 5–6); the last PACE changes
  before the final deliverables
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** this repository, `main` fast-forwarded to `6b8e7b7` (PRs #8–#13 merged).
  Claude read the following:
  - `AGENTS.md` and `docs/ai-log/README.md`
  - `docs/findings/tasks4-6-overview.md` and the Task 4, 5 and 6 findings documents
  - `results/README.md`, plus `results/task2/README.md` and `results/task3/README.md`
  - the Task 5 full-study CSVs (`matched-service.csv`, `component-timing.csv`)
  - the Task 6 CSVs, and the Task 3 per-query files
  - `scripts/pace/task5/task5_embed_full.sbatch`, `task5_exact_full.sbatch`,
    `task5_exact_full.py` and `geocache/index/g3_search.py`
  - Claude's own saved memory notes, kept outside the repository

The conversation ran out of context after Round 3 and was summarized. Rounds 1–3 below are
summaries of what Claude did; the prompts are word for word.

### Round 1

> look into the progress made in the git, pull it into local

Claude fetched and fast-forwarded the local `main` from the Nov 13 state to `origin/main` at
`6b8e7b7`. Merged since Nov 13:
- **Nov 17:** #8 Task 1 decisions, #9 the ANN sweep job, #10 Zixuan's Task 2 VLM baseline,
  #11 Zixuan's Task 3 router calibration
- **Nov 19:** #12 Pascal's Tasks 4–6 clean snapshot, #13 Pascal's AI-log clarifications

An untracked local copy of `docs/findings/remaining-work-2026-11-13.md` blocked the switch.
Claude diffed it against `main`, found it was an older subset, and moved it to a backup outside
the repository instead of deleting it. It then summarized the merged work. It noted:
- The VLM actually run is Qwen3-VL-8B-Instruct, not the Qwen2.5-VL-7B chosen on Nov 13.
- PR #12 was committed by Pascal, although Tasks 5–6 were Jay's role.

It offered two things, both still unanswered:
- deleting the three merged local branches (`ann-sweep-sbatch-2026-11-13`, `test-plan-rulings`,
  `task1-decisions-2026-11-13`) and the last one's worktree
- logging the session

### Round 2

> explain to me how the ANN and cpu-free options were only modeled scenarios.

Claude explained:
- **CPU-free** is the price scenario rho = 0 in the Task 5 cost formula, not a measurement.
- **ANN cost rows** keep the exact-search routing and the measured VLM work, and swap in only
  the ANN search time.
- No ANN-routed VLM run or ANN accuracy evaluation was done, and recall@20 measures agreement
  with exact search, not geolocation accuracy.

### Round 3

> explain all the current findings to me that have resulted from the progress made.

Claude explained the findings task by task:
- **Historical:** YFCC self-retrieval, and why YFCC is scored three ways.
- **Task 2:** the VLM baseline, 27.83% (Im2GPS3k) and 11.88% (YFCC) within 25 km.
- **Task 3:** router coverage 19.15% and 8.62%, with 5.92% and 7.93% accepted error, and no
  formal guarantee.
- **Task 4 accuracy:** GeoCache 32.30% versus VLM 28.09% and retrieval 34.03% on Im2GPS3k, and
  15.17% / 12.08% / 17.13% on photographer-removed YFCC.
- **Task 5 costs:** negative at every positive CPU price.
- **Task 6:** mixtures, signals and the failure diagnosis, plus the remaining limits.

Claude checked one cost cell by hand against `matched-service.csv`. For Im2GPS3k at batch 64
and rho = 0.01, the baseline is 0.2792 and GeoCache 0.2916, a −4.44% saving, matching the
Task 5 document. It recomputed nothing else.

### Round 4

> I have tonight  to make any changings or revisions to the experimentations on pace. Given the results identified may there be any fruit to trying to decrease cost or increase accruacy?

Claude's recommendation, based on the Task 5 stage timings:

- **Cost: two changes that leave routing and accuracy unchanged**
  - Exact search on 16 CPU cores is the largest overhead.
  - Half of the embedding time is CPU image decoding while the GPU waits. The script decodes
    serially, with zero loader workers.
- **Modeled effect of exact search on the GPU, plus background decoding** (rho = 0.01):

  | Case | Now | With both changes |
  |---|---:|---:|
  | Im2GPS3k, one at a time | −19.4% | +10 to +13% |
  | Im2GPS3k, batch 64 | −4.4% | about +13% |
  | YFCC, one at a time | −31.4% | +4 to +7% |
  | YFCC, batch 64 | −27.3% | about +2% |

  The GPU search times in these figures were Claude's estimates from A40 memory bandwidth,
  not measurements.
- **Router cutoff replay** (a uniform cutoff, using the Task 3 per-query files and the Task 2
  VLM predictions):
  - On Im2GPS3k, cutoff 5 answers 26.4% of photos from retrieval with 9.6% wrong, and scores
    34.83% at 25 km.
  - On YFCC, cutoff 6 already has 13.2% wrong, so the extra coverage does not transfer.
  - Claude advised against using this, since the cutoff is chosen after seeing the true
    locations, and noted it needs no PACE time.
- **Optional exploratory accuracy run:** give the VLM the retrieved neighbors' coordinates.
- **Not worth PACE time:** ANN tuning, VLM image-size changes, and GEV or learned routers.
- **Proposed job 1:** GPU exact search plus pipelined embedding, with an FP16 index as a
  possible second variant.

### Round 5

> write the job1 sbatch script now on a new branch, adapted from teh task 5 embedding and exact-search scripts.

On branch `task5-gpu-exact-addendum-2026-11-20`, Claude wrote two files, committed in Round 6
as `40e811d`:
- `scripts/pace/task5/task5_gpu_exact.sbatch`
- `scripts/pace/task5/GPU_EXACT_ADDENDUM.md`, the run guide

The job requests one A40, 4 CPUs, 64 GB and a two-hour cap. It has two phases:
- **Search phase:**
  - Loads the full 4,122,119 × 2,304 FP32 index onto the GPU.
  - Reruns the Task 5 exact search sweep by importing CPU job 7164446's measurement module
    unchanged, after checking its hash. Only `index.search` is replaced.
  - Compares every route, agreement score and retrieval coordinate against job 7164446 and the
    frozen Task 4 records.
- **Embedding phase:**
  - Re-times the unchanged FP32 G3 model with three background decode workers.
  - Requires every vector to match job 7162800's saved arrays.

A `preflight` mode lists missing prerequisites on a login node. Claude flagged that the Task 5
inputs were produced under Pascal's PACE account, so Jay's account may not have them.

### Round 6

> commit and push the branch, and add the AI log entry

Claude committed the two files as `40e811d`. It then added this entry, committed the log
separately, and pushed the branch to `origin`. No pull request was opened.

### Checked and corrected

- **Checked locally, on CPU only:**
  - `bash -n`, and Python 3.9 grammar
  - the index-header parser and loader against a real FAISS-written `IndexFlatIP`
  - GPU-search code against FAISS search at depths 20 and 220 and batches 1, 7 and 64:
    identical ordered results
  - the loader pipeline against sequential processing
  - the summary and reconciliation helpers on synthetic records
  - preflight on an empty root (exit 1, missing items listed) and on a complete mock root (exit 0)
- **Corrected during the session:**
  - **Tie order:** the first version ordered exact ties by ascending row. Testing against FAISS
    showed that FAISS 1.13 keeps the smallest rows among ties at the cutoff and lists them by
    descending row. The code now does the same. It keeps 64 extra candidates and pads the last
    chunk so all chunks share one shape, and a 30-duplicate test then matched FAISS exactly.
  - **FP16 variant dropped:** Round 4 proposed an FP16 index as a second variant, but the job
    does not include it. Torch 2.1 offers no FP16-input, FP32-output matrix product, so scores
    would be rounded to about 0.002 near 2.5, which would reorder neighbors.
- **Not checked:**
  - nothing has run on PACE
  - the CUDA path, A40 timings and G3 model loading
  - whether Jay's account can read the Task 5 inputs
  - the 30–45 minute runtime, which is an estimate
  - Round 4's modeled savings, which rest on estimated GPU search times until this job measures them

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

## 2026-11-20: running the GPU job on PACE, a standalone smoke test and its results

- **Task:** cost, systems and ANN measurements and evaluation (Tasks 5–6); the addendum from
  the previous entry
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** branch `task5-gpu-exact-addendum-2026-11-20` at `2c34ef7`. Claude read the
  following:
  - `scripts/pace/task5/task5_gpu_exact.sbatch` and `GPU_EXACT_ADDENDUM.md`
  - CPU job 7164446's measurement design, as recorded in the script and in
    `docs/findings/task5-full-exact-audit-2026-11-19.md`
  - `results/task5/full-study/matched-service.csv`, `component-timing.csv` and
    `exact-cost-sensitivity.csv`
  - `analysis/task5_full_report.py` (`cost_model`) and `analysis/task6_cost.py`
  - `tests/test_task5_source_materialization.py`
  - the smoke-test job's output files, which Jay copied to his laptop; they are kept private
  - Claude's own saved memory notes, kept outside the repository

The conversation was summarized twice during this entry: after the previous entry's Round 6,
and after Round 9 below. The prompts are word for word except where marked. The replies are
summaries. Jay's PACE username, the PACE login host, a private page link and index row
numbers are omitted.

*Redaction, 2026-11-21:* the smoke-test job's Slurm ID was removed from this entry before the
branch was merged into main. It appears as `[STANDALONE_GPU_JOB_ID]` in Round 13's prompt and
is omitted from the heading and lists. The original text is in the branch's commit history.

### Round 1

> provide a step by step for me to run the script on pace

Claude gave the steps:
1. Copy the script to the project root on PACE.
2. Run `preflight`.
3. Submit it with `sbatch`.
4. Watch the queue.
5. Copy the small aggregate files back.

It flagged that the run guide's line about `GEO_TASK5_ROOT` said "readable", which was wrong:
outputs go under that root, so it must also be writable.

### Round 2

*Prompt not in the saved transcript (summary):* Jay reported that ssh to PACE failed with
"Permission denied".

Claude looked into it in a background side thread and reported:
- The reply meant the server was reached and refused the login. The Mac has no SSH keys, so
  only a password can sign in.
- Likely causes: ssh run where it cannot show a password prompt, a lockout after failed tries,
  an expired GT password, or lapsed ICE access.
- Alternatives: PACE OnDemand's web shell, or having Pascal submit the job.

### Round 3

> git -C code fetch origin && git -C code checkout --detach origin/main

The saved transcript has no reply to this before the next prompt.

### Round 4

> the preflight failed with fils MISSING, what do I need pascal to send over in order to run this myself? Is there a way to run this myself currently

Claude answered: not tonight, unless Pascal acts first.
- The search phase reuses job 7164446's checks unchanged.
- Those checks read hash-pinned Task 4 feature files. These very likely record absolute paths
  into Pascal's scratch, so a copy under another root would fail with "Frozen source path is
  outside the project root". Claude had not seen the files and gave Pascal a one-line command
  to confirm.
- It recommended that Pascal submit the job himself.

### Round 5

> would there be any issue if I ran all the scripts that pascal ran tonight so I have everything up to date in my scratch for tomorrow?

Claude advised against rerunning the measurement jobs. Rerunning setup and download is safe.
- **New outputs would not connect:** later scripts find inputs by Pascal's job IDs and pinned
  hashes, so reruns would get new IDs and different hashes.
- **Two sets of results:** the VLM reruns would give a second, slightly different set of
  accuracy and timing results just before the deliverables. The repo docs say to reuse
  completed jobs.
- **Time:** the chain of jobs cannot finish in one night.

### Round 6

*Pasted content (summary):* the preflight's 26 `MISSING:` lines.

Claude sorted the 32 prerequisites:
- **Six are already in Jay's scratch:** the environment, `g3-code`, the index, the checkpoint,
  the MP16 metadata and the CLIP cache. Claude gave commands to check their package versions
  and the G3 commit.
- **Jay can fix one himself:** `code/.git`, by copying his local `.git` folder.
- **The other 25 are Pascal's finished Task 4–5 outputs.**

### Round 7

> tell me exactly what I need pascal to do for me to have all the information avaialable to run modifications and revisions on the work we have

Claude wrote a request Jay could forward:
1. Send the six private evidence archives and their `.sha256` files, through the private
   channel used before.
2. Give Jay's account read access to the PACE project folder with `setfacl`.
3. Send the output of two commands that show the real root path and the paths recorded in
   the feature files.

There was also a fallback in case access control lists don't work on ICE.

### Round 8

> make it a shareable page I can send pascal

Claude published the request as a private page in Jay's voice, with a copy button on each
command. *Link omitted.* The page includes Jay's PACE username, because the `setfacl`
commands need it. It has no email and none of Pascal's paths.

### Round 9

> consider the case where I cannot reach pascal. Would it be okay to run the scripts myself, generate the results, and then use them to compare with the revision scripts I made for the router? What would be the issue for something like this?

Claude said a rerun would mix two kinds of change: the router change and run-to-run noise of
about the same size. The VLM scored 27.83% in Task 2 and 28.09% in Task 4 on Im2GPS3k.
- **A clean paired comparison needs no PACE:** run old and new routers on the public
  `results/task3/per-query-*.jsonl.gz` files, with `results/task2/full-predictions.jsonl.gz`
  as needed.
- **Check of those files:** from them the frozen router scores 32.23% and 15.01%, within 0.2
  points of Task 4.
- **Missing scripts:** Jay's router revision scripts are not in the repository.

### Round 10

> help me understand why is it that I need all of the results that pascal has accomplished to test out the script on this branch?

Claude explained that the full job answers whether GPU search is cheaper *and gives exactly
the same answers*. Timing needs only the index. Checking for the same answers needs Pascal's
saved query vectors, measuring code and answer key. Claude offered an index-only standalone
mode.

### Round 11

> yes add the standalone mode

Claude added `standalone-preflight` and `standalone` modes to `task5_gpu_exact.sbatch`. They
need only `env/` and `data/g3/g3.index`.
- **Same Python:** the mode runs the same Python file as the full job, extracted byte for byte
  from the script's heredoc. The full job's own path is unchanged.
- **Measurement:** it uses 512 index rows as queries and job 7164446's batch sizes, repeats,
  warmups, condition rotation and depths (20 and 220). It compares 128 queries per depth with
  FAISS 1.13, run in a separate process without torch.
- **Docs:** Claude documented the mode in `GPU_EXACT_ADDENDUM.md` and fixed the "readable"
  line.

### Round 12

> commit this after the job is ran and the results are gathered. Give me the exact step by step to executing this gpu smoke test

Claude held the commit and gave nine steps:
1. Copy the script to PACE.
2. Log in.
3. Check the package versions.
4. Run the standalone preflight.
5. Submit the job.
6. Watch the queue.
7. Read the log's success lines.
8. Copy the result files back.
9. Report back.

### Round 13

> the job id is [STANDALONE_GPU_JOB_ID], put that into step 8 and give me the command to copy to terminal

Claude gave a single `scp` command that copies the job's `.json` and `.csv` files and its log
into a private folder on Jay's laptop, outside the repository.

### Round 14

> the files are there, analyze the results first and then commit the changes

Claude read the results. The full figures are in `GPU_EXACT_ADDENDUM.md`, under "Results:
standalone smoke test".
- **Run:** it completed in 11 min 8 s, and the index hash matches Task 5's.
- **Search time:** GPU search takes 2.39 ms per query at batch 64 and 66 ms at batch 1. The
  16-core CPU took 232 ms and 2.6–2.8 s, so the GPU is 40–113× faster.
- **Exactness:** at depth 20 the ordered results match FAISS for 128 of 128 queries. At depth
  220 the neighbour sets and top-1 rows match, but 36 of 128 ordered lists differ.
  - The swaps are between neighbours whose scores are within a few millionths of each other,
    deep in the list.
  - Route equivalence for YFCC4k is still unknown.
- **Cost what-if** at ρ = 0.01, replacing the 16-core search with the measured GPU search:
  - Im2GPS3k goes from −19.4% to −1.7% (depending on batch size) to +5.0% to +9.4%.
  - YFCC4k improves but stays negative at batch sizes above 1. For example, batch 64 goes
    from −27.3% to −3.4%.
  - YFCC4k at batch 64 would need embedding to fall from 17.6 to 12.9 ms. That requires
    pipelining to hide at least 81% of its 5.9 ms of preparation time.

Claude then committed the standalone mode, the results section and the test fix, added this
entry, and pushed the branch. No pull request was opened.

### Checked and corrected

- **Checked locally, on CPU only** (macOS, Python 3.13, torch 2.15, FAISS 1.16):
  - **Build checks:** `bash -n`; the extracted Python is byte-identical to the heredoc; Python
    3.9 grammar, including the FAISS child script.
  - **Synthetic index:** a 5,003-row FAISS-written index with exact duplicates passed. Both
    phases matched FAISS exactly, including tie order, and matched float64 brute-force
    neighbour sets at every batch size.
  - **Failure handling:** a wrong expected hash is labelled; a misread loader is caught by the
    FAISS comparison; a GPU failure skips the FAISS phase; a header mismatch stops the run.
  - **CLI modes:** each was run, including the job flow up to the environment check.
- **Checked on PACE (the smoke-test job):**
  - The Python that ran has the same SHA-256 as the committed heredoc (`74f89d2c…`).
  - Both phases completed.
  - Package versions, the A40 and the TF32 setting were as pinned.
- **Checked in the analysis:** the cost script reproduced all 56 published exact-search cells
  without amortization exactly before substituting the GPU times.
- **Corrected during the session:**
  - **OpenMP clash:** torch and FAISS bundle separate OpenMP runtimes. In one process they
    crashed (on macOS), so FAISS runs in a child process, as in job 7164446.
  - **Test count:** `tests/test_task5_source_materialization.py` expected 10 PACE wrappers. It
    had failed since `40e811d` added this script, and the count is now 11.
  - **Run guide:** the "readable" line now says "can write to".
  - **Claude's own test commands:** a broken grammar-check one-liner and a wrong assertion on
    the CSV's query counts were fixed.
- **Not as expected:**
  - **Depth 220:** ordered results are not identical to FAISS, and they also vary with batch
    size on the GPU. The local synthetic test had not shown this.
  - **Runtime:** 11 minutes, against the 20–30 minute estimate.
  - **Log:** the completion line prints twice.
- **Correction to the previous entry's Round 4:** those modeled savings combined estimated GPU
  search times with pipelined embedding. The measured GPU search alone, without pipelining,
  gives +7.9% (Im2GPS3k) and −3.4% (YFCC4k) at batch 64 and ρ = 0.01. Round 4 had about
  +13% and +2% with both changes.
- **Not checked:**
  - route equivalence on the real photos, and YFCC4k reorderings after photographer exclusion
  - downstream time on four cores
  - pipelined embedding
  - search time with real photo queries
  - GPU memory left over for co-resident embedding
  - Jay's router revision scripts, which are not in the repository

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

## 2026-11-21: Pascal's GPU results, and merging the addendum branch into main

- **Task:** cost, systems and ANN measurements and evaluation (Tasks 5–6); the GPU addendum
  from the previous two entries
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** branch `task5-gpu-exact-addendum-2026-11-20` at `8ca56f6`; local `main` at
  `6b8e7b7`, then `3a6be09` after the pull. Claude read the following:
  - Pascal's commits `6b8e7b7..3a6be09` (PR #14), in particular
    `docs/findings/task5-gpu-addendum-2026-11-20.md` and
    `docs/findings/task6-gpu-addendum-2026-11-20.md`
  - `results/task5/gpu-addendum/cost-sensitivity.csv` and `matched-service.csv`, and
    `results/task6/gpu-addendum/review-validation.json`
  - the changes to `README.md`, `docs/findings/tasks4-6-overview.md` and
    `results/task5/full-study/README.md`
  - Rounds 18 and 24–26 of Pascal's record
    `docs/ai-log/tasks4-6-clean-snapshot-2026-11-19/interactions.md`, and
    `docs/ai-log/README.md`
  - Claude's own saved memory notes, kept outside the repository

The prompts are word for word. The replies are summaries.

### Round 1

> pull the newest changes made by pascal, what progress did he make?

Claude fetched and fast-forwarded local `main` from `6b8e7b7` to `3a6be09` without switching
branches, then reported:
- **PR #14, merged 2026-11-20:** 43 commits by Pascal, made with ChatGPT/Codex according to
  his records. He reviewed Jay's draft job at `2c34ef7`, corrected it outside the repository
  and ran it as one A40 job (1,761 s). He then published the Task 5 GPU addendum and a Task 6
  follow-up. His records credit the draft to Jay.
- **His corrections to the draft:**
  - GPU results compared separately with fresh CPU and with frozen Task 4
  - a fuller preflight
  - handling of tied scores
  - a per-batch check that the matched VLM sample is unchanged
- **Results:**
  - GPU exact retrieval is 38–81× faster than the 16-core CPU run.
  - GPU and fresh CPU give the same final prediction for all 7,533 queries.
  - Im2GPS3k is 967/2,997 within 25 km, against frozen Task 4's 968. That change was
    already in the CPU replay.
- **Costs, large-session limit, ρ = 0.01:**
  - Im2GPS3k saves 5.8% to 9.0% at every batch size.
  - YFCC4k saves only at batch 1; batch 64 is −9.3%.
  - Pipelined embedding was slower than sequential (YFCC4k batch 64: 25.0 vs 17.6 ms per
    query). With sequential embedding, YFCC4k batch 64 is −3.95%, close to the −3.4%
    projected in the previous entry.
- **Jay's branch:** not in main. It merges cleanly and holds his Nov 19–20 log entries.

### Round 2

> open the PR and get the branch into main

Claude:
- merged `origin/main` into the branch, with no conflicts
- added a dated status note to the top of `GPU_EXACT_ADDENDUM.md` that points to Pascal's
  published addendum
- added a dated correction under the guide's claim that matching CPU exact search means Task 4
  accuracy carries over unchanged; Pascal's review had found it
- replaced the smoke-test job's Slurm ID with `[STANDALONE_GPU_JOB_ID]` in the guide and the
  previous entry, following the redaction rule for new records in `AGENTS.md`
- added this entry, pushed the branch and opened a pull request to squash-merge, so that
  main's history holds only the redacted text

### Checked and corrected

- **Tests:** `python3 -m unittest discover -s tests` on the merged tree (macOS, Python 3.13,
  NumPy 2.4, no FAISS): 394 run, 15 failures or errors, 52 skipped.
  - A detached copy of `origin/main` gives the same 15, so the merge adds none.
  - They come from this Mac: some tests read Linux `/proc` files, and macOS reports `/var`
    temporary paths as `/private/var`.
  - `test_task5_source_materialization`, which expects 11 wrappers, passes.
  - Pascal's receipt records 390 passed on his setup. That was not reproduced here.
- **Not checked:** Pascal's private evidence and GPU job outputs, beyond the published files
  listed above.
- **Merge:** done after this entry was written, so its result is not recorded here.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

## 2026-11-21 to 2026-11-22: first draft of the workshop slides

- **Task:** Task 7 deliverables, the workshop presentation (15 minutes plus 3 minutes of questions)
- **Tool:** Claude (Opus 5.5, `claude-opus-5-5`) in Claude Code, <https://claude.com/claude-code>
- **Context:** `main` at `aea4714`, read only; the log branch `workshop-slides-2026-11-21` was
  made from it for this entry. Claude read the following:
  - the Canvas post "cs6220: Demo Preparation Instructions", saved by Jay as an MHTML file
    outside the repository; Claude extracted its text
  - `README.md`, `data/README.md` (first 80 lines), `docs/ai-log/README.md`, the proposal PDF
    and `docs/findings/remaining-work-2026-11-13.md`; `AGENTS.md` was loaded into the session
    automatically
  - the findings `tasks4-6-overview.md`, `task4-full-evaluation-2026-11-18.md`,
    `task5-full-study-2026-11-19.md`, `task5-gpu-addendum-2026-11-20.md`,
    `task6-evaluation-2026-11-19.md` and the first 120 lines of `task6-gpu-addendum-2026-11-20.md`
  - `results/task6/accuracy.csv`, `paired-differences.csv` and `agreement-risk-coverage.csv`,
    and the first rows of the other Task 6 tables, including `routing.csv`;
    `results/task6/gpu-addendum/cost-comparison.csv`; `results/task5/gpu-addendum/matched-service.csv`
    and the column headers of the Task 5 timing tables
  - `geocache/pipeline.py`, `contracts.py`, `router/signals.py`, `router/scoring.py`,
    `router/calibration.py` and the first 60 lines of `index/g3_search.py`
  - the headers of the Task 5 and Task 6 interaction records, `zixuan-weng.md` and the
    previous entry in this file
  - Claude's own saved memory notes, kept outside the repository
  - for Round 8: `geocache/index/live.py`, the first 60 lines of `scripts/pace/task4/full.sbatch`,
    the first 40 lines of `scripts/pace/README.md`, part of `geocache/vlm/client.py`, and
    searches of `scripts/pace/task4/`

The prompts are word for word, except the one redaction marked in Round 1. The replies are
summaries.

### Round 1

> using '[local Downloads path omitted]/Topic_ cs6220_ Demo Preparation Instructions.mhtml' and the resources available to you in the geocache project, draft the first version of our worshop slides. if there are any questions, allow me to provide an answer.

(Redaction: the local folder path is replaced, following `AGENTS.md`.)

Claude read the demo instructions and the files above. The instructions describe the demo
deck: due Nov 29 (grace period to 9am Nov 30) for a 15-minute demo meeting on Dec 1 or 3. They
mention a separate workshop presentation. Claude asked four questions: which deck, how to show
easy, average and hard examples without the private per-photo records, which format, and
whether to log the session. Jay closed the questions to clarify instead.

### Round 2

> use the demo presentation instructions as a rough guideline, the instructions for the workshop presentation was as followed:
>
> Each group will prepare 15 minutes in-class presentation with 3 minutes additional QA session. Total 18 minutes.
>
> The groups presenting at the workshop in the earlier days will likely have not finished your project. In that case, you are encouraged to present the ideas and in what aspects your project is novel in the context of existing literature. You are also asked to present the system architecture, including the functional components of your project and the division of labor. Then each member of the group should present the design and the novelty and the lessons learned in your part and how your part contribute to the overall project of your group. If you are using the open source code and dataset, you need to present the URL to the open source and to the datasets and also the statistics to the datasets used in your project (training and testing).
>
> For groups that present in the later days of the workshop, you are encouraged to showcase your highlight of the project, including experimental measurement and the live demo made in video, in addition to those components for the groups presenting in earlier days.
>
> The group presentation file is due 2 days before your scheduled workshop presentation day.
>
> in addition, here were some notes on what the professor said last thursday
>
> - professor harsh on other presenters
>     - cutting people off and what not, want the presenters to have split presentation times
>     - wants to emphasize 3 points
>         - where the innovation is, where is the novelty
>         - results results results
>             - should be easily interpretable (graphs, visual aids)
>         - approach (summarized and intuitive)
>             - pipeline, main ideas
>             - next steps
>             - where we made some assumptions, what went wrong
>         - 15 - 20 minutes

Claude saved these requirements to its memory notes and asked four questions again: how to
split the presenter sections, how to show the examples, which format, and whether to log the
session.

### Round 3

Jay's answers, chosen from the options Claude offered:

> Presenters: "Unassigned placeholders"; Examples: "Counts only, no photos"; Format: "Claude Slides artifact"; AI log: "Yes, new branch, commit"

Claude built a 26-slide deck as a private Claude Slides artifact (link omitted under
`AGENTS.md`), with speaker notes and a time budget on each slide:
- **Opening (6 slides):** cover, the idea and hypothesis, novelty against Img2Loc/G3,
  GeoRouter, FrugalGPT/RouteLLM/GPTCache and selective prediction, an architecture diagram that
  marks open-source parts and our code, datasets with statistics and open-source links, and a
  division-of-labor table with `[Presenter]` placeholders
- **Part 1, router and calibration (4):** the agreement signal, a coverage/error chart over
  cutoffs 0–9, the AUROC comparison of signals, lessons
- **Part 2, pipeline and accuracy (4):** 25 km accuracy, accuracy by distance, easy/average/hard
  cases as counts, lessons
- **Part 3, systems and cost (4):** retrieval time as a share of a VLM call on CPU and GPU, CPU
  vs GPU modeled savings at ρ = 0.01, the proposal's five failure causes, lessons
- **Wrap-up (4):** assumptions and changes from the proposal, takeaways and next steps, a demo
  video placeholder, questions
- **Appendix (4):** module map, code excerpts, accuracy at all seven distances, ANN recall and
  memory

The case counts at 25 km, recomputed from `accuracy.csv` and `paired-differences.csv`:

| Case | Im2GPS3k | YFCC4k, photographer removed | GeoCache right |
|---|---:|---:|---|
| Both baselines right | 587 | 318 | all |
| Only retrieval right | 433 | 459 | 134 / 141 |
| Only the VLM right | 255 | 230 | 247 / 229 |
| Both wrong | 1,722 | 3,529 | none |

### Round 4

> resend your message to try again

Claude finished the remaining slides and wrote this entry. While Claude worked, the deck was
edited in the browser from Jay's account, the only account that can open it. Claude compared
the live slides with its own copies on 2026-11-22 and kept every change it found:
- the `[Presenter]` tag was removed from the header line of 11 slides (problem, novelty,
  architecture, data, all four Part 1 slides, the first and last Part 2 slides, and the first
  Part 3 slide)
- the architecture title was cut to "Architecture:", and its note "Every photo pays for steps
  1–5." was removed
- one line was removed from each of the novelty slide ("Plus a systems answer…"), the agenda
  (the subtitle) and the data slide ("We train no models.")

### Round 5 (a comment on the novelty slide, sent to Claude)

> recenter with the information remaining

Claude centered the novelty slide's header, title and table vertically. Nothing else on the
slide changed. Claude replied in the comment thread, offering to center only the table
instead so the title stays level with the other slides, and resolved the thread.

### Round 6

> remove all the [presenter] in the slides.

Claude checked that its local copies matched the live deck, then removed all 35 `[Presenter]`
placeholders across 21 slides:
- 8 from slide header lines
- 5 from the agenda's Presenter column, which now has blank cells for names
- 22 from the start of the speaker notes; the agenda notes now say to fill in names in the
  Presenter column

A search afterward found none left. Nothing else changed.

### Round 7

> for a 15-20 minute presentation, 22 slides seem a bit long given how dense each slide is. summarize the information into 15 slides. Drop the least meaningful pieces of information if nessecary

Claude cut the talk from 22 slides to 15. The four backup slides after Questions did not
change.
- **Merged:** the idea slide into the novelty slide; the agreement signal and the calibration
  chart into one Part 1 slide; the failure diagnosis and the assumptions into one wrap-up slide
  on what went wrong
- **Moved onto other slides:** the CPU and GPU timing result onto the savings slide; the easy,
  average and hard case counts onto the accuracy slide and its notes
- **Dropped:** the signal-comparison chart (its AUROC numbers stay on the Part 1 lessons slide
  and in the notes), the accuracy-by-distance chart (appendix C has every distance), the
  "≈1 s" and "4.1 M" headline numbers, and the proposal's break-even formula
- **Re-timed:** 3:00 per member part and 3:30 for the wrap-up, so the demo video fits in
  15 minutes

Claude kept copies of the removed slides outside the repository. The slides were not rendered,
so Claude estimated by hand whether the merged slides fit.

### Round 8

> how am I supposed to record a video for the demo?

Claude found no mention of video in the Canvas demo post. The workshop instructions only
encourage a video for groups presenting on the later days. The repository has the live
single-photo path (`GeoCache.predict` with `LiveG3Search` and the VLM client) but no demo
command, and the frozen cutoffs, index and model servers are on PACE, not in the repository.
Claude suggested:
- an interactive A40 session on PACE ICE, recorded with the Mac's screen recorder
- two photos the team took: one landmark and one generic scene
- cutting the index and vLLM start-up from the recording
- narrating live over a silent clip
- putting a link and a still frame on the slide, since a PDF or .pptx export may drop an
  embedded video

Claude offered to write a short demo script. It has not been written or tested, and no files
other than this log changed.

### Checked and corrected

- **Numbers:** every figure on the slides comes from the files listed above.
  - The case counts were checked by adding them up: both right + kept retrieval wins + kept VLM
    wins = 968 and 688, GeoCache's frozen correct counts.
  - Percentages were rounded from the counts, not from rounded percentages.
- **Claude's own errors, corrected during the session:**
  - GPU savings on Im2GPS3k at ρ = 0.01 are 5.7–9.0%, not the 5.8–9.0% in Claude's first draft
    of the savings slide's speaker notes; the low end is 5.746%.
  - A first draft of this entry wrongly said the 5.8% figure came from the previous log entry,
    listed `routing.csv` as fully read, and described the browser edits too narrowly. Claude
    checked the entry against the session transcript and the live deck, and fixed all three
    in this commit.
  - CPU retrieval time is 0.8–2.8× a VLM call across batch sizes 1–64, not 0.9–2.8×; the first
    draft looked only at batch sizes 1 and 64.
  - Serial CPU retrieval is 2.6–2.8 s per photo across the two datasets, not 2.6 s.
- **Not checked:**
  - **Layout:** the slides were not rendered. There is no Playwright or Chromium install on
    this Mac, so text fit was estimated by hand and some slides may overflow.
  - **Possible lost edit:** one publish replaced the shared stylesheet and the savings slide less
    than a minute after the page saved a version. Any edit Jay made to those two files in that
    minute would be gone.
- **Left open:** presenter names, the workshop date, the demo video (Round 8), and whether the
  repository link on the last slides should stay (it only helps if the repository is public).
- **Repository:** only this file changed. No tests were run; the change is to the log only.

### Draft helpfulness assessment (written by the AI, for Jay to review)

- **Draft rating: 4 of 5.**
- **Strengths:** it covers both sets of course instructions and the professor's three points,
  every number traces to a file in the repository, and the speaker notes give each presenter a
  script and a time budget.
- **Limits:** the slides were not rendered. The first questions missed that the request was for
  the workshop talk, not the demo deck. Twenty-two main slides in 15 minutes is a fast pace.

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**
