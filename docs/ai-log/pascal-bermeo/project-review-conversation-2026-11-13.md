# PB-2026-11-13-01: comprehensive framework and project-status review

> Clean-snapshot redaction notice — November 19, 2026: This is a sanitized copy of the historical AI-use record. Explicit `[REDACTED_…]` placeholders replace personal contact, account, host, private path, private artifact-link, and raw-query details. Affected terminal excerpts are labeled; omitted repetitive download output is identified as a summary. Historical interaction headings, attribution, contributions, revisions, checks, limitations, and assessments are retained. An “exact” label applies to the remaining nonsensitive text; it does not make a redacted excerpt a verbatim transcript. Unmodified originals remain in the prior source history and the private original snapshot. Historical command excerpts are evidence, not current setup instructions.

- **Session:** PB-2026-11-13-01; November 13, 2026 (America/New_York).
- **Tool/model:** ChatGPT Work / Codex, GPT-6-based assistant; exact deployed model/version not exposed. Three delegated review agents used the inherited configuration; their analyses support Pascal's review and do not reattribute teammate work.
- **Inspected versions:** main `5b4c61cd9c675481fd1294fa297c97f0d9ed741c`; test-plan-rulings `81c4f75365a2124dbfe9b822978ae3cd2f0c5314` (4 ahead / 0 behind; open PR #5).
- **Scope:** explain framework/pipeline, distinguish implementation from recorded experiments, identify gaps and prioritize review findings. No implementation edit requested or performed.
- **Saved review:** [framework/status review](../findings/project-review-2026-11-13.md).
- **Transcript/evidence:** [request, supplied context, visible responses, checks and assessments](pascal-bermeo/project-review-conversation-2026-11-13.md).
- **Checks:** initial 45 test entries with ANN module skipped; after isolated FAISS 1.13.0 installation, all 50 tests passed; compilation and CLI help passed; synthetic candidate-completeness and malformed-VLM probes reproduced scoped concerns. No real benchmark/model/PACE rerun.
- **Findings:** current framework exists despite stale placeholder prose; latest unmerged YFCC4k run reports 35.52/28.53/17.13% at 25 km across exclusions; integrated cost/accuracy hypothesis and statistical guarantee remain unestablished. Concrete failure/measurement/reproducibility issues are documented, not fixed.
- **Changes:** five documentation/record files only, on separate `docs/project-review-2026-11-13` based on inspected main. No merge, implementation change or new PR. Branch publication/verification is recorded separately after it occurs.

## Exact task prompt

> It seems like most of the code has been pushed to the repository. Most of the code probably has bugs and needs cleaning. Your task now is to provide me with a comprehensive framework and pipeline of how everything connects (if you could provide a simple and intuitive diagram that would be of great assistance). Also update me on where we stand with the project: what has been completed and what still needs to be completed (if anything) with respect to the code and results.

## Supplied project instructions (verbatim contents of INSTRUCTIONS)

~~~~markdown
You are operating in the context of a wider project called GeoCache - CS 6220 Project. This project uses custom instructions, capabilities and data to optimize ChatGPT for a more narrow set of tasks.
Here are instructions from the user outlining how you should respond:
You are helping Pascal with GeoCache, the CS 6220 Big Data Systems & Analytics Group 11 project. Help him understand the existing work, complete his tasks, evaluate results, and document his contributions and AI use accurately.

1. **Project context and teamwork**

GeoCache investigates whether image retrieval and calibrated escalation to a vision-language model can reduce geolocation costs while preserving accuracy. Specific datasets, models, indexes, routing methods, and implementation choices may evolve.

Pascal helped develop the proposal in person with a teammate using AI, which was disclosed when the proposal was submitted. Jay has subsequently contributed substantial code and documentation. Do not infer overall contribution or ownership from commit volume, or assign responsibilities unless the team has confirmed them.

Keep records understandable and portable for teammates who may use other AI tools.

2. **Understand the role of each source**

Use the filename prefixes as organizational cues:

- `COURSE`: instructor requirements, assignment instructions, and syllabus.
- `PROJECT`: team proposals, presentations, plans, and design documents.
- `REF`: supporting literature and lecture material. `REF_PAPER` identifies research papers; `REF_Lxx` identifies lectures.
- `SETUP`: computing resources and environment guidance.
- `RECORD`: AI disclosures and other historical records.

Current, applicable instructor requirements govern deliverables. Confirmed team decisions establish the intended design. Code and configuration establish the implementation visible in the inspected version. Execution results establish what has actually been tested.

Use document dates, explicit decisions, and repository history to establish chronology. A filename, recent upload, or recent commit alone does not establish correctness or approval. Flag conflicting or outdated information.

Prioritize G3, Img2Loc, GeoRouter, and GeoRanker as core related work. Use other papers and lectures when relevant. Their presence does not make every technique they describe a project requirement.

3. **Establish the current implementation before changing it**

The presentation may differ from the progress and it is suggested consulting everyone's `ai_log` or proposal documentation. Treat this as a reason to inspect those sources; do not assume which changes occurred.

When first reviewing the repository, or beginning work in an unfamiliar component, inspect the relevant README, repository instructions, code, configuration, tests, progress documentation, change records, and AI logs. Identify the branch and commit inspected when available.

Explain the current architecture, relevant implemented components, known limitations, and differences from the submitted materials. Distinguish implemented, tested, partially implemented, and planned work.

If repository access or necessary files are unavailable, state that limitation and request only what is needed. Never claim to have inspected inaccessible code or documents.

4. **Reconcile plans, documentation, and code**

When sources disagree, explain:

- What the proposal or presentation describes.
- What the inspected implementation does.
- What documentation or history explains the difference.
- Whether the difference is a confirmed decision, a documented implementation choice, an unexplained deviation, or a possible defect.

Do not automatically restore an older design or assume existing code is the intended final design. Preserve legitimate progress. Surface changes affecting the project’s hypothesis, evaluation, requirements, or team responsibilities before treating them as settled.

An orientation or review request calls for analysis and recommendations. Implement changes when an implementation task is requested, staying within its scope.

5. **Document implementation changes**

Before editing, understand the affected component and existing documentation conventions. After a substantive implementation change, update the relevant project documentation using its established structure and level of detail.

Record the previous and new behavior, affected files or components, reason for the change, implications for the design or evaluation, checks performed and their results, and remaining limitations. Include commit or pull-request references when available.

Keep operational documentation, such as setup instructions and the README, consistent with changes that affect it. Preserve historical submissions and prior log entries; record subsequent decisions in the appropriate current documentation.

If the reason for an earlier change is undocumented, say so rather than inventing an explanation.

6. **Maintain Pascal’s personal AI-use records**

Document AI assistance attributable to Pascal’s work in these three linked records:

- **Interactions:** actual prompts, supplied context, and visible AI replies. Preserve exact text where available; clearly label summaries, excerpts, and retrospective accounts. ALL AI interactions (including small prompts, no matter their size or nature of their contribution) throughout all Work conversations and other tools (Codex) must be documented.
- **Code contributions:** AI-generated or AI-modified code incorporated into his work, affected files, and verified implementation, commit, or push status.
- **Revisions:** subsequent edits, what changed, why, and the checks actually performed.

For each itemized task, include the date, tool/model when known, and a draft 1–5 assessment of AI helpfulness with strengths and weaknesses for Pascal to review.

Use everyone's AI log as evidence about their documented work. Do not copy it into Pascal’s personal record or attribute AI interactions to Pascal that don't belong to Pascal. Record historical shared AI sessions only when Pascal explicitly requests it, preserving their shared attribution.

Follow the agreed record formats and locations. When write access is available, update the appropriate records as part of the task. Otherwise, provide clearly labeled entries ready to append and state that they have not been saved. Never fabricate transcripts, model names, test results, authorship, or commit/push status.

7. **Maintain evidence and evaluation discipline**

Distinguish published paper results, historical team results, newly executed experiments, and proposed experiments. Do not report a planned check as completed or claim improved performance or statistical guarantees without supporting evidence.

For implementation work, run checks appropriate to the change and report their outcomes and limitations. Consider data leakage, calibration/test separation, baseline comparability, and computation costs when relevant.

Support substantive claims with the relevant document and page, paper section, code path, or recorded experiment.

8. **Prepare accurate deliverables and communicate clearly**

Use the current course instructions when preparing reports, presentations, and the code package. Describe the system actually implemented, distinguish original team code from reused or extended open-source components, and support experimental claims with recorded results.

The supplied final-report instructions call for at least four experimental measurement results. The code-package instructions require source code, executable code, and a README; check the full instructions when assembling the submission.

The `CS6220_...` naming convention organizes Project sources. Use instructor-prescribed filenames for submitted deliverables.

Explain findings and next steps clearly and concisely. Resolve routine implementation choices within the requested scope. Ask focused questions when missing information materially affects correctness, scope, attribution, or a team decision.
~~~~

## Other supplied context (summary, not transcript)

The session supplied a project-source snapshot with available PDFs and local paths, prior-conversation/memory context, and the current workspace/date. Current repository sources and versioned records were prioritized over remembered status. The attached proposal/presentation and course code/final-report instructions were examined locally; the remaining reference PDFs were not comprehensively reviewed. This review does not certify every supplied source as correct or current.

## Exact visible progress replies

### Reply 1

I’ll inspect the current repository, compare it with the proposal and project records, and map how the components connect. I’ll distinguish implemented code from tested behavior and recorded results, then identify the remaining gaps and likely problem areas.

### Reply 2

The merged framework now includes routing, VLM fallback, telemetry, and evaluation code. The README’s older “placeholders” status is therefore stale. I also found an unmerged branch with changes to test-data filtering; I’m checking how those affect which results can be trusted.

### Reply 3

The newer branch contains a consequential result: YFCC4k retrieval accuracy within 25 km drops from 35.52% to 17.13% when all photos by the test photographer are excluded. That makes the filtering policy central to the evaluation. So far, the evidence supports a working framework and real retrieval experiments, but not yet a demonstrated end-to-end accuracy/cost benefit.

### Reply 4

All 50 existing tests pass in this environment. Focused checks still found gaps those tests miss: certain malformed VLM responses can crash evaluation, and calibration from shallow saved results can differ from deeper live retrieval. I’m finishing the pipeline map, prioritized remaining work, and your AI-use records.

## Reads, workflow and delegation (summary)

- Discovered GitHub tools, read repository metadata, AGENTS.md and README. Listed branches, recent commits, open PRs and main's complete tree. Fetched all 59 non-PDF blobs at the pinned main snapshot for local inspection; fetching a snapshot is not a claim that every historical log line was read.
- Inspected AI-log conventions and relevant Pascal interaction/code/revision entries, Joseph's documented evolution and later branch entries, and Zixuan's placeholder log. Other members' prompts and AI work remain in their records; they are not copied here or attributed to Pascal.
- Compared main with test-plan-rulings and fetched its eight changed files: README, Joseph log, decision record, g3_search.py, results README, YFCC4k search report, PACE README and search.sbatch. Main's framework is an ancestor of that branch. No PROGRESS.md was present in the inspected trees despite references to an external project-notes copy; its contents were not independently inspected.
- Read pipeline/contracts/index/router/VLM/telemetry modules, framework/ANN CLI, tests, data sources/checksums, PACE configuration, findings, and result reports. Main `data/` contains documentation, not the large benchmark resources.
- Delegated three parallel reviews: pipeline and integration risks; result provenance and experiment completeness; proposal/presentation/course requirements versus current scope. Follow-up supplied newer-branch evidence to the reviewers. A later request asked the pipeline reviewer to preserve and rerun its exact synthetic probes; the primary agent inspected and reran them. These are assistant subtasks within this request, not new user requests.
- The proposal reviewer read supplied `CS6220_PROJECT_GeoCache_Proposal.pdf` (especially pp.1–4), `CS6220_PROJECT_GeoCache_Proposal_Presentation.pdf`, `CS6220_COURSE_Code_Package_Instructions.pdf` p.1 and `CS6220_COURSE_Final_Report_Instructions.pdf` p.1. The reference-paper collection was not re-reviewed. No new external paper-result claims or vendor prices were asserted.
- Newer decision record documents Pascal's agreement to rows 12–16 as reported by Joseph November 13; agreement date unspecified. Zixuan's agreement/instructor notification are unrecorded, not asserted absent.
- Read artifact/library/PDF handling guidance while considering output; final output is repository-backed Markdown documentation, not a new PDF. No library file was changed.
- Verification and diagnostic code are preserved in the linked review. Dependency installation was isolated to scratch; repository requirements and existing source/test files remain unchanged.
- Writes authorized by standing AI-record instructions: append three linked personal records and create review/transcript documentation on a separate branch. Publication uses a GitHub API commit and non-force expected-head ref update, not a local git push. Remote tree/content read-back belongs to this same request.

## Authored final response (exact text staged for delivery)

Prepared before branch publication. The final paragraph is to be delivered only after publication/read-back succeeds.

~~~~markdown
GeoCache’s **core software framework is now present, and retrieval has been run at full scale. The project is not yet experimentally complete:** the integrated system has not demonstrated lower cost at comparable accuracy.

I inspected `main` at [`5b4c61c`](https://github.com/pascalbermeo/GeoCache/commit/5b4c61cd9c675481fd1294fa297c97f0d9ed741c) and `test-plan-rulings` at [`81c4f753`](https://github.com/pascalbermeo/GeoCache/commit/81c4f75365a2124dbfe9b822978ae3cd2f0c5314), as of November 13. The latter contains four additional commits and remains unmerged in [PR #5](https://github.com/pascalbermeo/GeoCache/pull/5).

The README is misleading as a current status report: its statements that routing, VLM, and telemetry are empty were overtaken by the merged framework. I also would not conclude that “most code has bugs”: **all 50 existing tests passed today**, although focused checks found several important gaps.

The system answers a photograph by first looking for similar geotagged images, then asking the VLM only when retrieval is not trusted:

```mermaid
flowchart TD
    A["Input photo"] --> B["G3 image embedding"]
    B --> C["Search MP16-Pro index"]
    C --> D["Look up coordinates and filter matches"]
    D --> E["Compute retrieval trust score"]
    E --> F{"Pass frozen cutoff?"}
    P["Previously calibrated policy"] --> F
    F -->|Yes| G["Return best match coordinates"]
    F -->|No or insufficient matches| H["Ask VLM"]
    H --> I["Coordinates or unresolved"]
    G --> J["Record route, timing and outcome"]
    I --> J
```

**The important distinction is between preparing the policy and answering a photo.** Calibration uses labeled photographs beforehand. The serving router does not receive the true location.

| Component | What it does and connects to | Current status |
|---|---|---|
| Data and index | G3’s pretrained model and 4,122,119-vector MP16-Pro index provide embeddings and searchable references. Metadata maps each index row to coordinates and photographer. | Acquired and used in full PACE retrieval runs. |
| Retrieval | `index/g3_search.py` writes embeddings (`E_`), similarity scores (`D_`), and neighbor row IDs (`I_`). `index/live.py` supports fresh single-photo retrieval. | Batch search demonstrated on real data; the integrated live adapter still needs real-model validation. |
| Coordinate lookup and filtering | `index/results.py` converts neighbor rows into candidate locations and removes the query’s own photo or all photos by its photographer. | Implemented. Newer branch searches deeply enough to retain 20 candidates after exclusions. |
| Trust signals and score | `router/signals.py` and `scoring.py` measure geographic agreement, similarity, distance margin, and optional GEV features. | Default agreement score implemented. Optional learned score needs independent development data and evaluation. |
| Calibration | `router/calibration.py` chooses a cutoff using calibration errors and supports photographer-disjoint folds. | Implemented and synthetically tested; no dataset-level statistical guarantee established. |
| Orchestration | `pipeline.py` connects retrieval, filtering, scoring, cutoff, and fallback. | Implemented. Accepted queries skip the VLM; failed fallback returns unresolved. |
| VLM | `vlm/client.py` sends an image to a configured model server and parses coordinates. | Client exists; actual model/server selection and real baseline runs remain outstanding. |
| Telemetry and evaluation | `telemetry/records.py` and `analysis/framework_draft.py` record routes, errors, latency, costs, and baseline comparisons. | Implemented and tested with synthetic data/mock responses; real integrated results remain missing. |
| Approximate search | `index/ann.py` and `analysis/ann_benchmark.py` build and benchmark HNSW/IVF-PQ indexes. | Small synthetic checks pass; real scale experiments remain. |

Paths above are under `geocache/` unless stated otherwise. The [framework guide](https://github.com/pascalbermeo/GeoCache/blob/5b4c61cd9c675481fd1294fa297c97f0d9ed741c/docs/findings/framework-draft-2026-11-11.md) documents the commands and interfaces.

For intuition, the default trust score asks: **“How many of neighbors 2–10 lie within 25 km of neighbor 1?”** It ranges from 0 to 9. It is an agreement count, not a probability. When accepted, the system returns neighbor 1’s coordinates.

The experiment pipeline is:

1. **Search:** generate current retrieval arrays and preserve their query order.
2. **Bind:** associate arrays with query CSV, metadata, index/checkpoint identities, and filtering provenance.
3. **Prepare:** apply the chosen exclusions and calculate retrieval features and errors.
4. **Optionally fit:** train the learned score on independent development data. The default agreement score skips this.
5. **Calibrate/crossfit:** for Im2GPS3k, tune on photographer group A and evaluate B, then reverse. Freeze the policies.
6. **Evaluate:** compare GeoCache, always-retrieval, always-VLM, and an oracle that runs both and selects the better answer using ground truth.

The evaluator deliberately calls the VLM for every query to obtain the always-VLM comparison. **Ordinary serving skips those baseline-only calls.** Saved-array evaluation can establish prediction results, but cannot measure the embedding/search time it replayed; those costs correctly remain unknown.

The recorded results show meaningful progress, with important qualifications:

| Evidence | Recorded result | What it establishes |
|---|---|---|
| Full Im2GPS3k retrieval, Nov. 5 | 2,997 photos; same first neighbor as released G3 for **99.13%** | Real embedding/search execution and close reproduction, rather than complete system performance. |
| Full YFCC4k retrieval, Nov. 10 | Accuracy within 25 km: **35.52% raw → 28.53% own photo removed → 17.13% photographer removed** | Exclusion policy materially changes the result. This newer evidence is on `test-plan-rulings`. |
| Historical Im2GPS3k routing replay | **36.20%** mixed accuracy versus **33.90%** always-VLM; **26.4%** answered from retrieval | Promising preliminary signal, but this headline cutoff was chosen on the same data. |
| Historical photographer-held-out Im2GPS3k replay | Accepted-answer error **9.3% / 9.8%** across the two directions | Useful preliminary held-out evidence; not validation of the new calibration method or live system. |
| Today’s software checks | **50 tests passed**, plus compilation and CLI checks | Existing tested behaviors work here; no real GPU/VLM experiment was rerun. |

Sources: [Im2GPS3k search report](https://github.com/pascalbermeo/GeoCache/blob/5b4c61cd9c675481fd1294fa297c97f0d9ed741c/results/g3_search_im2gps3k.txt), [newer YFCC4k report](https://github.com/pascalbermeo/GeoCache/blob/81c4f75365a2124dbfe9b822978ae3cd2f0c5314/results/g3_search_yfcc4k.txt), and [historical routing analysis](https://github.com/pascalbermeo/GeoCache/blob/5b4c61cd9c675481fd1294fa297c97f0d9ed741c/results/agreement_router.txt).

The YFCC4k VLM figure of **19.25%** is still a historical released prediction result, not a newly run team VLM. Also, the old own-photo-filtered router’s **22.93%** accuracy exceeded that VLM but fell below always-retrieval’s **28.51%**. Routing does not automatically improve accuracy.

Several concrete issues deserve attention before large experiments:

| Priority | Finding | Required action |
|---|---|---|
| High | Certain malformed VLM responses raise an uncaught `AttributeError`, aborting evaluation. Reproduced with a JSON list response and null message content. | Validate response structure and return an explicit failure; add focused regression coverage. |
| High | Shallow saved arrays used for calibration can have incomplete filtered candidates, while deeper live retrieval supplies complete candidates and a different routing decision. Demonstrated synthetically. | Match calibration and evaluation retrieval behavior; verify saved/live candidate and score agreement. |
| High | Calibration uses fixed-grid binomial bounds, **not conformal risk control**. Photographer-disjoint folds do not remove dependence among photos within each fold. | Resolve the statistical assumptions and report empirical risk honestly until a guarantee is justified. |
| Medium | The newer batch search retrieves 220 candidates, but its single-query timing still searches only 20. | Measure the actual filtered serving path before claiming latency or cost savings. |
| Medium | Search outputs reuse filenames; earlier arrays were overwritten. Status documentation and some audit scripts are also incomplete. | Preserve unique runs/manifests, track verification scripts, and reconcile current documentation. |

Evidence: [VLM client](https://github.com/pascalbermeo/GeoCache/blob/5b4c61cd9c675481fd1294fa297c97f0d9ed741c/geocache/vlm/client.py#L106), [live evaluation switch](https://github.com/pascalbermeo/GeoCache/blob/5b4c61cd9c675481fd1294fa297c97f0d9ed741c/analysis/framework_draft.py#L239), and [newer search timing](https://github.com/pascalbermeo/GeoCache/blob/81c4f75365a2124dbfe9b822978ae3cd2f0c5314/geocache/index/g3_search.py#L219). These were review findings; implementation fixes were not made.

**The remaining work is primarily integration, validation, and experiments.** I would proceed in this order:

1. **Consolidate the current version:** review PR #5, retain its photographer exclusions/results, and correct stale status descriptions.
2. **Freeze the evaluation setup:** commit the actual photographer split; select the VLM and compute setup; settle the confidence settings, acceptable accuracy loss, and which Im2GPS3k cutoff transfers to YFCC4k.
3. **Fix the high-priority integration issues**, then complete a small real-image run through retrieval, routing, VLM, and telemetry.
4. **Run the main experiments:** held-out Im2GPS3k and all three YFCC4k conditions with matching baselines, risk/coverage, failures, latency, and measured costs.
5. **Complete systems experiments and deliverables:** ANN scale sweeps and recalibration if ANN is used; reproducible commands, preserved outputs, report figures, and the code package.

The encoder-selection agent and encoder comparison are **deliberately deferred**. OSV-5M is a **stretch goal**. Learned scoring/GEV is optional work requiring additional development data—not a prerequisite for evaluating the agreement-first system. The newer [decision record](https://github.com/pascalbermeo/GeoCache/blob/81c4f75365a2124dbfe9b822978ae3cd2f0c5314/docs/findings/decision-record-2026-11-03.md#L173) records Pascal’s agreement to the test plan; it still leaves the precise transfer cutoff and other settings open.

I saved this review and your linked AI-use records on the separate [review branch](https://github.com/pascalbermeo/GeoCache/tree/docs/project-review-2026-11-13). No implementation code was changed or merged.
~~~~

## Verification performed on November 13, 2026

- Inspected main `5b4c61cd9c675481fd1294fa297c97f0d9ed741c` and test-plan-rulings `81c4f75365a2124dbfe9b822978ae3cd2f0c5314`. GitHub compare reported four commits ahead and zero behind; PR #5 was open.
- Initial `python3 -m unittest discover -s tests -v`: 45 test entries, OK with one skipped module (ANN dependency FAISS absent). This was not a complete 50-test pass.
- Installed repository-pinned `faiss-cpu==1.13.0` into an isolated scratch dependency directory, without changing repository requirements.
- Reran with that directory on PYTHONPATH: **50 tests in 2.351 seconds, OK, no skips**. This includes synthetic/mock pipeline, HTTP, calibration and ANN checks. It does not run real G3 inference.
- `python3 -m compileall -q geocache analysis tests`: exit 0.
- `python3 -m analysis.framework_draft --help`: exit 0, six expected commands displayed.
- Focused probes below were run by the delegated pipeline reviewer and reproduced by the primary agent: exit 0; the script catches and prints the two expected exceptions.
- No real image corpus, 38 GB index, G3 checkpoint, PACE account, deployed VLM, current vendor price, or real cost/performance experiment was accessed/run. Recorded team experiments are historical evidence inspected in git, not independently rerun here.
- No implementation changes, new production tests, merge, PR comment, or message to a teammate was made.

### Synthetic probe output

```text
synthetic completeness drift: {'depth': 3, 'filtering': {'returned': 3, 'excluded': 1, 'surviving': 2, 'complete': False}, 'score': None, 'route': 'unresolved'}
synthetic completeness drift: {'depth': 4, 'filtering': {'returned': 4, 'excluded': 1, 'surviving': 3, 'complete': True}, 'score': 2.0, 'route': 'retrieval'}
malformed API uncaught: AttributeError 'list' object has no attribute 'get'
malformed API uncaught: AttributeError 'NoneType' object has no attribute 'strip'
```

The first probe uses a smaller top-k to expose the same completeness condition. It is a controlled illustration of the allowed saved/live mismatch, not proof that any recorded historical run suffered it. No VLM is provided for that probe, hence the incomplete case is unresolved rather than producing a real fallback prediction. The VLM probe substitutes an in-memory transport and sends no request.

### Reproducible probe source

Save the following to a temporary Python file and run it from the inspected repository with that repository on PYTHONPATH. It intentionally documents existing behavior; it is not a patch or a passing assertion of desired failure handling.

```python
"""Synthetic review probes for GeoCache main at 5b4c61cd9c675481fd1294fa297c97f0d9ed741c.

Run from the inspected repository root with that root on PYTHONPATH.
These probes use no real images, external service, model, or GPU.
"""
import io
import json
import tempfile
from pathlib import Path

import numpy as np

from geocache.contracts import Query, RetrievalSpec
from geocache.index.results import Metadata
from geocache.pipeline import GeoCache
from geocache.router.scoring import ScoreModel
from geocache.vlm.client import VisionClient


# Probe 1: same retrieval specification, shallow versus deeper candidate arrays.
spec = RetrievalSpec("same-index", "photographer", 3, 3)
meta = Metadata(
    ["10", "20", "30", "40"],
    ["query-author", "a", "b", "c"],
    [[80, 100], [0, 0], [0.01, 0], [0.02, 0]],
)
model = ScoreModel.agreement(spec)
policy = {"spec_id": spec.identity, "model_id": model.identity, "threshold": 2}
query = Query("new.jpg", "query-author")


class Search:
    def __init__(self, depth):
        self.depth = depth

    def search(self, query):
        return (
            np.array([2.9, 2.8, 2.7, 2.6])[:self.depth],
            np.arange(self.depth),
            {"embed_s": None, "search_s": None, "retrieval_mode": "saved_arrays"},
        )


for depth in (3, 4):
    result = GeoCache(Search(depth), meta, spec, model, policy, None).predict(query)
    print("synthetic completeness drift:", {
        "depth": depth,
        "filtering": result["filtering"],
        "score": result["score"],
        "route": result["route"],
    })


# Probe 2: malformed API envelopes escape the normal VLMResult failure path.
with tempfile.TemporaryDirectory() as temp:
    image = Path(temp) / "test.jpg"
    image.write_bytes(b"synthetic")
    query = Query("test.jpg", "synthetic", str(image))
    envelopes = [
        [],
        {"choices": [{"finish_reason": "stop", "message": {"content": None}}]},
    ]
    for envelope in envelopes:
        client = VisionClient(
            "http://localhost/v1",
            "synthetic",
            transport=lambda *args, body=envelope, **kwargs: io.BytesIO(json.dumps(body).encode()),
        )
        try:
            result = client.predict(query)
            print("malformed API:", result)
        except Exception as exc:
            print("malformed API uncaught:", type(exc).__name__, str(exc))
```


### AI-drafted helpfulness assessments — Pascal to review

All tasks: November 13, 2026; tool/model as above. These are drafts, not Pascal's assessment.

| Task | Rating | Strength | Limitation |
|---|---|---|---|
| T1: repository/branch orientation | 4/5 | Pins both current branches and identifies merged framework versus unmerged leakage work. | No access to uncommitted work or PACE files; fetched historical logs were read selectively. |
| T2: architecture and intuitive diagram | 4/5 | Connects search, metadata, filtering, calibration, routing and measurement with file paths. | Diagram omits low-level setup and is not a real deployment demonstration. |
| T3: result/evaluation assessment | 4/5 | Separates new branch retrieval, historical replay and synthetic tests; surfaces photographer leakage. | Historical metrics were not independently rerun on full datasets. |
| T4: targeted verification | 4/5 | Runs all 50 existing tests and reproduces two gaps outside current coverage. | Scoped probes and static review are not a complete bug audit or a statistical proof. |
| T5: record maintenance | 4/5 | Preserves exact user prompt/context and visible replies with linked records and branch provenance. | Pascal must supply his own strategy, critique and final helpfulness ratings. |

### In your own words (not written by the AI)

- **Strategy:**
- **Critique:**
- **Learning rating, 1–5:**

