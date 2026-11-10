# AI-use log: Pascal Bermeo

One entry per working session, newest last. Format: `README.md` in this folder.

This file is Pascal's **interactions** record. Its two linked companion records are
[code contributions](pascal-bermeo/code-contributions.md) and
[revisions](pascal-bermeo/revisions.md). Keep the same session and task IDs across all three.
Only Pascal's work is recorded here. Joseph (Jay)'s log remains evidence about his documented work;
it is not copied into this record or attributed to Pascal.

## 2026-11-09: repository orientation and personal AI-use records

- **Session:** PB-2026-11-09-01. Date is the session-start date in America/New_York
  (the execution host reported 2026-11-10 UTC).
- **Task:** inspect the current implementation, reconcile it with the supplied project sources,
  establish Pascal's records, and recommend a first coding task. Implementation changes are
  explicitly out of scope.
- **Tool:** ChatGPT Work / Codex, <https://chatgpt.com/>. The assistant is identified as
  GPT-6-based; the exact model identifier and application version are not exposed in this session.
  Supporting tools: GitHub connector, local Python 3, Poppler text extraction and page rendering.
- **Inspected version:** `main` at [`e923f31ed55af0529c3e8093025701e9d885973b`](https://github.com/pascalbermeo/GeoCache/commit/e923f31ed55af0529c3e8093025701e9d885973b).
- **Documentation branch:** `pascal/ai-records-2026-11-09`, created from that exact commit.
- **Record type:** written by AI during this session. The exact task prompt and exact visible
  progress replies are preserved below. All other narrative is a labeled summary, not an exact
  transcript export. Tool outputs are summarized except for the diagnostic output explicitly
  quoted below. A final chat reply sent after the record is saved is not claimed to be reproduced
  verbatim here.
- **Publication:** see [revisions](pascal-bermeo/revisions.md) for verified commit/remote status.
  A branch being created is not evidence that document changes have been committed.

### Context supplied and inspected (summary, not a transcript)

Pascal supplied project instructions requiring source hierarchy, inspection before editing,
separation of implemented/tested/planned work, reconciliation of documents and code, portable
documentation, and three linked personal AI records. They require dated itemized tasks, known
tool/model details, draft 1–5 helpfulness assessments for Pascal to review, and exact text where
available. They prohibit inventing authorship, historical transcripts, decisions, test outcomes
or commit/push status. Pascal also supplied the repository URL and a manifest of 39 uploaded
project sources. No historical shared AI session was requested for backfilling.

Repository evidence was pinned to the inspected commit:

- `README.md`; `docs/ai-log/README.md`; Pascal's existing placeholder log;
  `docs/ai-log/joseph-townsend.md` (all entries); and
  `docs/findings/decision-record-2026-11-03.md`.
- All current Python source under `analysis/` and `geocache/`, plus
  `scripts/pace/extract_photos.py`; all PACE shell/job scripts and dependency/checksum
  configuration; `data/README.md`; `results/README.md`; the seven saved result reports.
- The complete recursive tree, recent commit history, branch list and open issue/PR searches.
  The tree contained no repository `AGENTS.md`, `CLAUDE.md`, dedicated test suite or CI
  workflow. The user-supplied project instructions apply. There was one branch, `main`,
  before this session; the searches returned no open issues or pull requests. This does not
  establish teammates' unpublished work or responsibilities.
- The repository proposal PDF was fetched separately. Its bytes differ from the uploaded
  proposal, but an extracted-text comparison found only spacing/layout differences; this is
  not a pixel-by-pixel equivalence claim.
- All 36 non-PDF repository files were fetched at the fixed commit for inspection. Local
  copies are inspection copies, not evidence of a local Git checkout or local commit.

Uploaded sources used:

| Source | Parts used | Purpose |
|---|---|---|
| `CS6220_PROJECT_GeoCache_Proposal.pdf`, dated Oct 2, 2026 | pp. 1–5, especially pp. 2–4 | Original architecture, objectives, metrics and evaluation plan |
| `CS6220_PROJECT_GeoCache_Proposal_Presentation.pdf`, dated Oct 15, 2026 | Slides 1–15; slides 3, 7 and 13 also rendered and visually inspected | Architecture, dataset change, evaluation and preliminary signal |
| `CS6220_COURSE_L01_Syllabus.pdf` | Slide 25 | Workflow, prompts/context and per-task learning critique requirement |
| `CS6220_COURSE_Final_Report_Instructions.pdf` | p. 1 | At least four measurement results; architecture, reused components, datasets, screenshots and README outline |
| `CS6220_COURSE_Code_Package_Instructions.pdf` | p. 1 | Source code, executable code, README and submission naming |
| `CS6220_COURSE_Proposal_Instructions.pdf` | p. 1 | Historical proposal requirements |
| `CS6220_RECORD_GeoCache_Proposal_AI_Documentation.pdf` | pp. 1–2 | Existing disclosure structure only; no historical interactions attributed to Pascal |

The cloud-resources PDF was available and text-extracted, but its 70 pages were not substantively
reviewed. The other uploaded papers were available; this was an implementation orientation,
not a new literature review. G3, Img2Loc, GeoRouter and GeoRanker remain the core related-work
references for subsequent work. The separate one-page AI rubric named in the repository was
not supplied; its requirements are described in the existing log README and proposal disclosure.
Joseph's private notes and Claude transcript were not accessed.

### Round 1: Pascal's task prompt (verbatim)

```text
Repository: `https://github.com/pascalbermeo/GeoCache`

I’m Pascal. Help me get started with hands-on work on GeoCache. Follow this Project’s instructions and use its uploaded sources.

1. Check that you can access the repository and relevant Project files. Read the repository’s instructions, current code, README, and progress documentation, including Jay’s AI log.
2. Briefly explain what currently works, what remains unfinished, and where the implementation differs from our proposal or presentation. Distinguish documented decisions from changes whose reasons are unclear.
3. Set up my personal AI-use records, following the existing documentation format where appropriate. Start with this working session. Record the assistance provided, any files changed, and why. Keep my records separate from Jay’s contributions, and clearly label summaries rather than presenting them as exact transcripts. Use a separate branch for any repository changes.
4. Recommend one small, useful coding task I can complete first. Explain what I will learn, which files it involves, and how we will check that it works. Flag any overlap with teammates’ work.

Keep the explanation short and teach me as we proceed. For this first step, leave implementation code unchanged. If access is missing, tell me precisely what you need. Finish with the location of my AI records and the recommended first coding task.
```

No further Pascal prompt was received before this record was prepared. The work below is one
AI-assisted session, divided into tasks for documentation, not invented conversation rounds.

### Visible AI progress replies (verbatim, in order)

1. I’ll check the repository and uploaded sources, compare the code with the project plans, and create your separate AI-use records on a new branch. I’ll leave implementation code unchanged.

2. Repository access works, and all 39 uploaded files are available. The history records a move to G3’s ready-built index and a deferral of the embedding agent, but it explicitly leaves team agreement unconfirmed. I’m checking the code and saved results to separate working components from planned ones.

3. The saved PACE reports show full searches of 4.12 million vectors; the top-level README still says only a small sample was tested. The router, VLM fallback, and telemetry remain placeholders. I also spotted a possible cutoff-selection bug in the analysis script and will check it with a tiny synthetic example as a candidate first task.

4. The synthetic check confirmed the bug: the helper returns “no cutoff” even when a lower cutoff meets its stated 10% error limit. That is a useful first fix requiring only Python. I’m recording the example, the review findings, and clearly labeled draft AI-helpfulness ratings in your personal logs.

5. I’ve prepared the three linked records and verified that implementation files are unchanged. I’m now saving them to your separate branch and checking the remote changes.

### What the AI did and produced (summary, not an exact reply transcript)

#### T1: access and implementation inspection

**Date/tool:** 2026-11-09; tool/model details above.

Confirmed GitHub read/write access and local availability of all 39 uploaded PDFs. Read the
repository instructions and relevant current sources, configuration, history, logs and reports.
No PACE connection, Hugging Face login, large data download, VLM call or full benchmark run
was performed in this session. The recommended first task does not require those services.

Current data flow visible in `geocache/index/g3_search.py`:

1. Load query photo names from a test CSV and load G3's checkpoint.
2. Embed photos using G3's model: three normalized 768-dimensional vectors concatenated to
   2,304 dimensions.
3. Search the existing FAISS index on CPU for 20 neighbors; save embeddings, similarity
   scores and row IDs as `E_`, `D_` and `I_` NumPy files.
4. Record aggregate timings and compare row IDs with G3's released results.
5. Mapping index rows to coordinates exists in the separate
   `analysis/g3_row_alignment.py` check. It is not yet connected to a live router and VLM
   escalation pipeline.

| Component | Evidence-based status |
|---|---|
| G3 embedding and exact search | Implemented. Joseph's saved Nov 5 PACE reports cover all 4,122,119 vectors and all 2,997 Im2GPS3k / 4,536 YFCC4k queries. Those runs were not repeated here. |
| Result reproduction | Saved top-1 row-ID agreement with G3 is 99.13% / 99.47%; top-20 overlap is 99.44% / 99.41%. These percentages measure agreement with released search results, not geolocation accuracy. Exact top-20 ordering agrees on only 40.64% / 38.34%. |
| Offline evaluation | Scripts and historical outputs exist for retrieval/VLM comparisons, leakage, geographic agreement, coordinate alignment and a sample index. Earlier VLM guesses come from released files, not a GeoCache VLM run. |
| Geographic-agreement router | An offline single-signal threshold experiment exists in `analysis/agreement_router.py`. It is not the proposed learned/calibrated production router. |
| Learned router, conformal cutoff, VLM escalation, per-query telemetry | `geocache/router/`, `geocache/vlm/` and `geocache/telemetry/` contain descriptive placeholders. Aggregate search timing is implemented, but complete route/component cost telemetry is not. |
| Multi-encoder agent | Placeholder and explicitly deferred in the Nov 3 scope record. |
| ANN construction, end-to-end savings and full evaluation | No ANN build implementation, complete selective pipeline, measured h* or demonstrated full-system savings found at this commit. |

The saved median single-query search timings are about 3 seconds on 16 CPU threads, sampled on
the first 20 photos. Whole-dataset batched search averages about 136 ms/photo. They are different
workloads; neither number is a newly measured end-to-end latency or monetary saving.

**Evidence:** [search implementation](../../geocache/index/g3_search.py),
[PACE instructions](../../scripts/pace/README.md),
[result provenance](../../results/README.md),
[Im2GPS3k report](../../results/g3_search_im2gps3k.txt),
[YFCC4k report](../../results/g3_search_yfcc4k.txt).

#### T2: reconcile plans, documentation and code

**Date/tool:** 2026-11-09; tool/model details above.

| Topic | Proposal / presentation | Inspected implementation and explanation | Classification |
|---|---|---|---|
| Index dataset | Proposal pp. 2–3: GLDv2 with a Wikidata coordinate join. Presentation slide 7: MP16-Pro, labeled “Team decision.” | MP16-Pro + G3. Nov 3 decision record rows 11/17 and Joseph's Round 2 document his choice, motivated by comparability, existing GPS/index and time to a measured break-even result. The same record says Pascal's and Zixuan's agreement is unrecorded. | Documented implementation choice; team-approval chronology conflicts with the presentation and remains unresolved. |
| Encoders and embedding agent | Proposal pp. 1–3 and presentation slide 3 show per-image choice across multiple encoders/indexes. | G3 only. Row 18 explicitly defers the agent and encoder comparison until time permits. This also defers the encoder objective and associated baselines. | Documented scope reduction; do not present it as a fully confirmed team decision. |
| Exact versus approximate search | Proposal p. 3 allows flat search for small subsets and ANN for scale. Presentation slide 8 describes the small setup with the released exact index. | `g3_search.py` searches the released full flat index. Approximate indexes from its raw vectors remain a future step. | Documented staging, not completed ANN experimentation. |
| Four-signal learned/calibrated router | Proposal p. 2 and presentation slide 13 describe four signals and conformal risk control. | Only offline geographic agreement with empirical cutoff selection exists. Joseph's Oct 13 late-evening log explicitly says it is not conformal risk control and has no guarantee. | Partial prototype, not an unexplained replacement of the intended final router. |
| Full search status | Top-level README still says only 32 photos tested and three offline measurements. Parts of the decision record still say no pipeline code / one commit / PR #1 open. | Nov 5 commit `91e91bc`, saved full reports and Joseph's later log rounds show full searches; current branch/PR queries contradict the old repository-status paragraph. | Stale prose; preserve historical records and reconcile in current documentation in a later authorized task. |
| Ranking differences | Reproduction would ideally match released search results. | High row-set/top-1 agreement but much lower full ordering agreement. Joseph's log describes unsuccessful explanations; the cause remains unknown. | Unexplained reproduction discrepancy, not established harmless rounding or a confirmed implementation defect. |

The presentation's dataset-decision label is evidence, but it does not resolve the later record's
explicit uncertainty about agreement. No team decisions or responsibilities were assigned here.

Evaluation caveats:
- Historical Im2GPS3k 26.4% coverage and 36.20% mixed accuracy use a cutoff chosen on the
  same released queries. The photographer-held-out checks are empirical diagnostics, not proof
  of a conformal guarantee. No new benchmark improvement is claimed.
- YFCC4k has 467 self-retrieval cases in the saved files. The agreement analysis removes the
  query's own candidate; the live search currently saves raw neighbors. Leakage handling must
  remain explicit when the pieces are connected.
- Final tuning/calibration/test choices remain proposed in decision-record rows 12–16.
  Choosing a cutoff on final test labels would compromise the evaluation.
- The guarantee's loss definition and exchangeability conditions are unresolved in the record.
  The small coding task below does not settle them.
- The code package and report still need to be assembled against the full supplied requirements.
  Seven result files do not by themselves establish completion of the minimum four appropriately
  specified experimental measurements.

**Evidence:** proposal pp. 2–4; presentation slides 3, 7–9 and 13–14;
[decision record](../findings/decision-record-2026-11-03.md), especially rows 11–18 and Open decisions;
[Joseph's log](joseph-townsend.md), Nov 3 session Rounds 2, 10, 28–34 and Checked and corrected;
[agreement results](../../results/agreement_router.txt);
[full-search commit](https://github.com/pascalbermeo/GeoCache/commit/91e91bcc8425f9d7071c6a20090d271d635088bb).

#### T3: create Pascal's three linked records

**Date/tool:** 2026-11-09; tool/model details above.

Extended the existing personal placeholder `docs/ai-log/pascal-bermeo.md`, preserving its heading
and existing introduction, and added:
- `docs/ai-log/pascal-bermeo/code-contributions.md`
- `docs/ai-log/pascal-bermeo/revisions.md`

These separate interactions, incorporated code/status, and later revisions while retaining the
repository's session/round/checks/own-words structure. They provide exact known text, clearly
labeled summaries, evidence links, a diagnostic, pending work and draft per-task ratings.
Only Pascal's personal records are changed. Joseph's log, other members' records, historical
submissions, operational README, configuration and implementation files are unchanged.

No implementation code was generated for incorporation or modified. The synthetic diagnostic
was executed read-only against the existing function and is preserved as a snippet below.
The proposed fix and regression tests have not been written.

#### T4: diagnose and recommend one small first coding task

**Date/tool:** 2026-11-09; tool/model details above.

**Recommendation (not implemented):** fix `cutoff_for()` in
`analysis/agreement_router.py` so it considers every observed candidate cutoff and returns the
lowest qualifying cutoff promised by its existing docstring.

Why: lines 49–58 stop at the first cutoff whose accepted-set error exceeds alpha. That error
fraction can decrease when more correct queries are accepted at a lower cutoff. The current
early exit can therefore miss a valid cutoff. The earlier rationale for that early exit is not
documented in the inspected history/log; do not invent one.

**Newly executed diagnostic, not a benchmark:** one query has score 9 and retrieval error
100 km; nine have score 8 and error 0 km. At D=25 km and alpha=0.10:
- cutoff 9 accepts one wrong query (100% error);
- cutoff 8 accepts ten queries with one error (10% error);
- the current function returns `None`, although its docstring requires cutoff 8.

Command executed against the unchanged source (diagnostic code, not an implementation edit):

```python
import runpy

m = runpy.run_path("analysis/agreement_router.py",
                  run_name="geocache_orientation_probe")
queries = [{"er": 100.0}] + [{"er": 0.0} for _ in range(9)]
scores = [9] + [8] * 9
actual = m["cutoff_for"](queries, scores, 25, 0.10)
print("Returned cutoff:", actual)
for cutoff in sorted(set(scores), reverse=True):
    coverage, risk = m["apply"](queries, scores, cutoff, 25)
    print(cutoff, coverage, risk, risk <= 0.10)
```

Observed values (exact values from the executed check; surrounding formatting summarized):

```text
Returned cutoff: None
Cutoff 9: coverage=0.10, empirical risk=1.00, qualifies=False
Cutoff 8: coverage=1.00, empirical risk=0.10, qualifies=True
Expected lowest qualifying cutoff per current docstring: 8
```

The diagnostic was executed inline with Python `-B` and did not create or change an executable
repository file.

**What Pascal will learn:** confidence scores versus cutoffs; coverage (fraction accepted) versus
risk (error fraction among accepted answers); why empirical risk need not be monotone; how a
regression test captures the behavioral contract.

**Planned files and checks:**
1. Modify `analysis/agreement_router.py` only around cutoff selection.
2. Add `tests/test_agreement_router.py` using standard-library `unittest`: the failing example
   above, a valid cutoff after an intermediate failure, no valid cutoff, all-correct data,
   ties, the exact alpha boundary and empty input. Define validation of mismatched inputs
   separately if the implementation scope grows.
3. Run `python3 -m unittest discover -s tests -v` after writing the tests.
4. If the two released CSVs are available, verify their SHA-256 against `data/README.md`,
   rerun the analysis, and compare with the recorded outputs. Save new outputs with their own
   provenance rather than silently overwriting historical measurements. No such data replay
   was performed in this orientation.
5. Update the relevant findings/results documentation and all three personal records with
   actual changes and outcomes after the fix.

This is empirical threshold selection, not the promised conformal calibration. No claim that
existing benchmark figures will change follows from the synthetic counterexample.

**Overlap:** this edits analysis already documented in Joseph's log and touches the router /
calibration area. No component owner is recorded, and no open PR was found; unpublished teammate
work is unknown. Coordinate with Jay and the team before implementing. This recommendation is
not an assignment of ownership and does not transfer authorship of the existing function.

### Checked and corrected

- Pin the review to `e923f31ed55af0529c3e8093025701e9d885973b`; a later upload or summary does not supersede code/run evidence.
- Read the later PACE reports instead of repeating the stale top-level README status.
- Treat the presentation/decision-record approval conflict as unresolved.
- Distinguish historical team runs, computations on released predictions, and the one newly
  executed synthetic diagnostic. No full pipeline, PACE or VLM run occurred here.
- Follow the existing personal log format; keep Pascal's own-word critique fields empty.
- Source-file fingerprints, link checks and remote publication verification are recorded in
  [revisions](pascal-bermeo/revisions.md).
- The proposal copies differ in bytes; extracted prose differences were only spacing/layout.
  No submitted PDF was edited.

### AI-drafted helpfulness assessments — for Pascal to review

These are provisional AI self-assessments, not Pascal's opinions or a completed course critique.
All task dates are 2026-11-09 and use the tool/model record above.

| Task | Draft rating (1–5) | Strength | Weakness / limit |
|---|---|---|---|
| T1: access and inspection | 4 | Grounded the implementation in code and saved execution evidence at a specific commit. | Did not reproduce the GPU jobs or inspect teammates' private work. |
| T2: reconciliation | 4 | Separated documented choices, stale prose, partial work and unexplained results. | Cannot resolve team agreement or the ordering discrepancy from available evidence. |
| T3: personal records | 4 | Preserved exact known text and linked portable records without absorbing Jay's work. | Manually assembled log is not a complete machine-exported transcript; Pascal must write the final critique. |
| T4: first coding task | 4 | Ran a minimal counterexample and proposed a narrowly scoped, useful fix. | No fix or regression suite was implemented, and the impact on the real datasets is unmeasured. |

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**
