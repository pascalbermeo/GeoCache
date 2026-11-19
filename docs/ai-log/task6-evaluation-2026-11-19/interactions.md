# Task 6 evaluation: interaction record

Date: 2026-11-19 (America/New_York). Tool: ChatGPT Work/Codex, GPT-6 family;
exact variant unavailable. [Code contributions](code-contributions.md) and
[revisions](revisions.md) are the linked records. This redacted continuation
records AI assistance to the requesting contributor only. Historical shared/team
sessions and responsibilities are not reattributed. Existing logs remain intact.
Names, repository account/branch identifiers, private runtime paths and raw
archive contents are withheld under the current privacy instruction.

## Round 1 — complete supported Task 6 analysis

Inspected source commit: `c885d2f5647b89606b2b7878a0412462e742680d` on the
user-selected existing Task 4/5 branch (identifier redacted). Task 5 scientific
publication: `63cb58c63efdc0fa8a569d2aeadd55813fc69999`.

Supplied context, summary: the project instructions require evidence-based
interpretation, accurate chronology, team attribution, all-interaction records,
linked code/revision histories and itemized 1–5 helpfulness assessments. Current
source PDFs include the proposal, presentation, course instructions and related
work. The user explicitly excludes Task 7 and historical privacy cleanup.

User request, exact except the marked privacy redactions (the supplied continuation
matches the prior session's prepared handoff):

```text
I’m continuing GeoCache in the same ChatGPT Project. Help me complete Task #6: evaluation and analysis. Task #5 is complete; reuse its finished work. Task #7 deliverables and historical privacy cleanup are outside this session’s scope.

REPOSITORY AND FIRST READS
Repository: [repository URL redacted]
Reuse branch: [existing branch name redacted]
Refresh the branch and read AGENTS.md before changes. Do not merge into main.
Task #5’s scientific publication is commit 63cb58c63efdc0fa8a569d2aeadd55813fc69999; refresh for later commits.

Read:
- docs/findings/remaining-work-2026-11-13.md — original Task #6 definition; old estimates/status are historical.
- docs/findings/task4-full-evaluation-2026-11-18.md
- docs/findings/task5-full-study-2026-11-19.md
- docs/findings/task5-full-exact-audit-2026-11-19.md
- results/task2/README.md and results/task3/README.md
- results/task5/full-study/README.md and its tables/plots
- docs/ai-log/README.md and docs/ai-log/task5-completion-2026-11-19/
- Relevant current evaluation/router code, team progress and AI records.
Consult the project proposal and applicable course requirements when interpreting the evaluation requirements.

[Teammate name redacted] historically owned Tasks #5–6; I am helping. Check for newer work to avoid duplication without assuming reassignment or contacting him.

TASK #6 GOALS
1. Consolidate and verify accuracy at 1, 25, 100, 200, 750, 1,500 and 2,500 km for always-VLM, always-retrieval, GeoCache and the paired oracle.
2. Compare retrieval coverage with break-even coverage h*, retaining explicit CPU/GPU price assumptions and startup/build amortization.
3. Evaluate different workload mixes by reproducibly resampling saved per-photo records. Label synthetic scenarios and respect photographer dependence.
4. Compare individual routing signals/ablations. First inventory existing Task #3 comparisons and saved features; identify what is actually missing.
5. Explain where the accuracy/cost hypothesis succeeds or fails, including the proposal’s failure-diagnosis table.
Produce tested analysis code, reproducible aggregate tables/plots and a concise findings report with clear limitations.

COMPLETED EVIDENCE — PRESERVE AND REUSE
Tasks #2–3: evidence and frozen calibration are under results/task2/ and results/task3/.

Task #4: jobs 7152616–7152619 completed and passed audit. There are 2,997 Im2GPS3k records and 4,536 records for each of three YFCC variants: 16,605 total, all valid, no failures/retries. All 112 accuracy fractions already exist; reuse or verify them rather than rerunning inference. Photographer-removed YFCC is the headline transfer test; preserve the other variants as diagnostics.

Task #5 completed jobs:
- Embeddings: 7162800 — aligned full E arrays for all 7,533 images.
- Exact search: 7164446.
- Full HNSW / IVF-PQ construction: 7164448 / 7164449.
- HNSW / IVF-PQ serving: 7171465 / 7171481.
- Matched VLM timing: 7163423.
The corpus has 4,122,119 vectors, dimension 2,304. Saved indexes were built once and reused. All seven batch/concurrency sizes, component timings, memory, allocation, cost sensitivity and h* are reported. Final audit/report modules passed 38 tests.

Private evidence archives are in ChatGPT Library:
- task4-full-7152616-7152619.tar.gz
- task5-embed-full-7162800.tar.gz
- task5-exact-full-7164446.tar.gz
- task5-ann-builds-7164448-7164449.tar.gz
- task5-ann-serve-7171465-7171481.tar.gz
- task5-vlm-full-7163423.tar.gz
Use their available SHA256 sidecars and internal manifests. Search for these existing files before asking me to upload them again. GitHub has scientific summaries; raw records stay private.

ESSENTIAL COMPARABILITY RULES
- Join per-photo evidence by (dataset, query_id), verifying uniqueness and alignment rather than assuming identical row order.
- Preserve the Im2 photographer split and frozen cutoffs 7/8; YFCC uses cutoff 7. No test-label retuning. New signal policies require appropriate calibration and held-out evaluation, separately labeled.
- Task #4’s paired VLM predictions differ slightly from Task #2/3. Use the paired baseline belonging to each experiment.
- Fresh Task #5 exact Im2 retrieval changes one route and 26 retrieval coordinates relative to frozen results. The 512-query timing samples and nested 256-query VLM samples retain routing membership, but this does not establish unchanged fresh accuracy. Do not silently substitute fresh outputs into frozen Task #4 claims.
- Task #5’s primary cost model uses matched256 samples, with retrieval fractions 44/256 and 25/256. Historical full-population coverage 19.15%/8.62% is not measured savings or a substitute for matched sample coverage. Label any extrapolation beyond the measured timing samples.
- Use measured baseline versus escalated VLM costs. A changed workload mix may change conditional VLM cost; recompute where supported and label assumptions where not.
- Task #5 VLM timing disabled prefix/multimodal caches and kept max-num-seqs=12; Task #4 used different server-cache settings.
- ANN neighbor recall is not geolocation accuracy. ANN cost rows are hypothetical substitutions; ANN routing has not been recalibrated/evaluated for new accuracy claims.
- Keep serial latency, concurrent throughput, amortized time and allocation distinct. Allocated GPU time is not active GPU time. Do not combine CPU/GPU seconds without explicit rates or invent PACE fees.
- Preserve empirical results without claiming a new formal 95% guarantee. Positive savings are not required for a valid evaluation.

PACE AND PRIVACY
You have no direct PACE access. Root: [private runtime path redacted]; checkout: [private runtime path redacted]. The last verified runtime checkout was detached at e491aaf5a466e613f0843c33d5b276bd1029dbb8; GitHub updates do not automatically update it.

Start with local/CPU analysis of saved evidence. Do not repeat completed GPU, embedding, index-build or search jobs by default. If a specific missing input justifies another run, explain the gap and provide a short command or saved script. Preserve the verified separate environments; do not reinstall/downgrade from older README instructions.

Publish only necessary scientific aggregates, minimal experimental settings, relevant code and redacted AI documentation on the existing branch. Keep raw archives/logs, query identities and personal/account/system details out of new GitHub content. Review whole outgoing files and commit contact metadata. Do not copy historical private details while updating old guides/logs, and do not delete files or rewrite history.

Maintain my three linked interaction, code-contribution and revision records, including small questions, actual checks and accurate commit status. Use the redacted continuation format.

START HERE
Inspect the current sources and saved per-query schemas. Briefly identify which Task #6 requirements are already satisfied, which analyses remain and any specific missing inputs. Then proceed with the supported analysis and implementation. Do not stop at a plan or launch new PACE jobs without establishing why they are needed.
```

Visible progress replies, exact and in order:

> I’ll refresh the requested branch, review the completed studies and private evidence schemas, then build the remaining Task #6 analyses from saved results.

> The repository is accessible through the GitHub connection. I’m checking the latest branch state and recovering the saved evidence; no new PACE run is needed at this stage.

> The branch is now at `c885d2f`, with Task #5’s publication followed by completion and handoff records. The proposal adds an important distinction: its failure diagnosis uses a risk-constrained coverage oracle, which is different from the paired accuracy oracle requested here. I’ll keep both definitions explicit.

> The saved evidence already covers all 112 accuracy results, Task #5’s break-even grid, and Task #3’s agreement-versus-top-1 comparison. The remaining work is consolidation, photographer-aware workload resampling, a margin-signal ablation, and the failure diagnosis.
>
> The required per-photo records are available. Margin scores are saved; fitted GEV scores and scene labels are not, so those limits will be explicit. No new PACE computation is currently justified.

> The archive checks pass, including all available sidecars and internal payload hashes. I found no newer Task #6 implementation in the inspected branch histories and team records; unpublished work remains unknown.
>
> The analysis will keep frozen full-dataset accuracy separate from matched-sample cost estimates. Synthetic cost mixtures will use serial timings, where per-photo work can be combined defensibly.

> The new margin-only ablation found no qualifying cutoff on the fixed grid, matching the earlier top-1 policy’s decision to escalate every photo. Agreement remains the strongest tested signal by AUROC. The original agreement cutoffs are unchanged.
>
> The accuracy audit also reproduces all 112 published fractions exactly. GeoCache improves on its paired VLM baseline, while retrieval alone remains more accurate at 25 km on both headline workloads.

> The analysis and 36 tests pass. Every exact-search scenario with a positive tested CPU price has negative modeled savings. In the synthetic 50:50 serial mix, the model estimates 24.97% higher cost at ρ=.01.
>
> I’m completing the findings, reproduction guide and privacy review before publishing to the existing branch.

> Independent review confirms the calculations and interpretation. The final package has 12 tables, five plots, tested analysis code and linked AI records. The privacy check is finishing; then I’ll publish the additions to the requested branch and verify that `main` is unchanged.

> The scientific files are published in commit `bce3c55`. Their remote hashes match the reviewed files, and `main` is unchanged. I’m finishing the three redacted AI records and the final branch check.

### Work and checks — summary, not a transcript of private evidence

Refreshed the selected branch and visible branch heads. Read AGENTS.md, README,
the dated remaining-work definition, Task 2/3 READMEs and evidence, Task 4 full
findings/audit, Task 5 full/exact findings, tables and rendered plots, current
router/evaluation code, relevant team progress/AI logs, and the Task 5 completion
continuation. Reviewed the attached proposal/presentation and applicable course
instructions. Main and the visible systems/calibration branch trees contained no
newer Task 6 analysis; unpublished work remains unknown. No teammate contact or
responsibility reassignment occurred.

Direct git clone authentication was unavailable; the existing GitHub connection
provided an exact source snapshot by immutable commit. An initial resource URL
with an encoded branch slash was rejected; commit/tree SHA reads succeeded.
The file-import helper added a trailing blank line to local text snapshots; exact
original API bytes were restored before hash checks and analysis. No remote
source changed. A first SVG renderer was unavailable; the installed renderer
successfully rendered the prior/new figures. These are local tooling issues,
not scientific evidence defects or PACE failures.

Located all six existing evidence archives without requesting new uploads.
Task 4's transport hash matches its published audit; no separate sidecar was
found. Five Task 5 sidecars and all 621 internal payload hashes passed. Safely
extracted evidence remained private. The analysis does not execute archived
scripts, load model/index payloads or contact PACE. Current PACE checkout state
was not re-verified or changed.

New CPU analysis verifies all 112 accuracy fractions, 16,605 outcomes, unique
keys, route/coordinate/error consistency, frozen photographer split/cutoffs,
Task 3 retrieval joins and common YFCC paired VLM outcomes. Raw ground-truth
CSV distances cannot be re-derived because those inputs are absent. Task 4's
paired VLM remains distinct from Task 2/3; fresh Task 5 retrieval is not silently
substituted into frozen accuracy.

Recomputed all 224 exact and 2,240 hypothetical ANN cost cells, preserving
conditional VLM costs, rate assumptions, startup/build amortization and resource
boundaries. Implemented five synthetic benchmark photo mixes and 1,000 globally
shared photographer Poisson-multiplier draws. Accuracy uses full Task 4 outcomes;
serial costs use Task 5 matched256 and collapse timing repeats within photo.
Conditional VLM cost is recomputed in each cost mix/draw. Concurrent timings are
not allocated additively to photos. These ranges are fixed-policy observed-cluster
sensitivity, not formal confidence/calibration guarantees or scene-class results.

Task 3 agreement/top-1 diagnostics reproduce. New margin-only calibration uses
fixed grid 0,.01,...,1 on the opposite Im2 photographer fold, with full-Im2
calibration for YFCC transfer. It finds no qualifying threshold; no test-label
retuning or frozen policy change occurs. GEV/learned fusion lack independent
development data. All five proposal failure diagnoses are mapped to evidence,
including the distinction between paired accuracy oracle and hindsight
empirical-risk-constrained coverage ceiling.

Local validation: 36 new Task 6 tests passed, including actual private-evidence
replay, synthetic corruption rejection, published-table corruption rejection,
identity/order checks, calibration separation, conditional cost and startup
accounting, aggregate privacy, Python 3.9 grammar, overwrite protection, and
byte-identical regeneration of 12 CSVs, five SVGs and provenance JSON. Runtime:
Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, Matplotlib 3.10.8. No dependency or PACE
environment was installed or changed. Independent review checked scientific
requirements, signal/evidence modules and grouped resampling. Final review found no scientific defect; the README search-setting wording and
AUROC display were refined. All four report tests passed again after the plot
change. Final provenance was regenerated against the exact sources. Publication
checks are recorded below once completed.

### Draft helpfulness assessments — for human review

| Itemized task | Rating | Strength | Limitation |
|---|---:|---|---|
| Source/evidence orientation | 4/5 | Found existing private inputs and avoided duplicate expensive work | Cannot establish unpublished teammate work or current PACE state |
| Accuracy and dependent resampling | 4/5 | Exact counts, paired outcomes and photographer blocks preserved | Original truth absent; fixed-policy ranges are not formal guarantees |
| Cost and workload analysis | 4/5 | Matched samples, conditional costs and amortization retained | Elastic stage model; no measured production deployment or concurrent mix costs |
| Signal comparison | 4/5 | Reused existing ablations and calibrated only the missing margin comparator | Margin grid exploratory; GEV/learned development inputs unavailable |
| Findings and documentation | 4/5 | Honest negative results and explicit five-cause diagnosis | Final course deliverables and historical privacy cleanup remain separate |

## Publication status

Scientific publication is verified in commit `bce3c555f683f613b7b14d7db71b39c4230b85de`
on the user-selected existing branch. The remote tree matches all 31 reviewed
new scientific/code/test/document files exactly; every pre-existing file hash is
unchanged. The commit comparison contains exactly 31 additions, zero deletions
and no old-file modifications. Findings text readback is exact. The expected-head
branch update succeeded; main and all seven other visible branch heads retain
their earlier values except the intended working branch. Commit author/committer
use the existing public-account attribution and GitHub no-reply contact, checked
before updating the branch; no personal email is included.

These three redacted continuation records accompany that verified scientific
commit in a subsequent documentation-only commit. Their own expected-head update,
exact remote hash/readback and three-file scope checks follow the write as part
of this same request; no new experiment or code change is performed. No history
rewrite, merge, raw archive/log publication or historical cleanup occurs.


### Final reply prepared for delivery

Prepared text, not a claim of an already displayed reply. Repository URLs are
redacted in this public record:

> Completed and published Task #6’s supported evaluation on the requested branch.
>
> - 36 tests passed; 12 tables and five plots produced.
> - All 112 accuracy results verified; Task #5 reused without new PACE jobs.
> - Main unchanged; three redacted AI records updated.
>
> Main finding: GeoCache improves paired VLM accuracy, but exact search shows no modeled savings at the tested positive CPU/GPU price ratios. Scene-labeled workloads and GEV/learned fusion remain unevaluated.
>
> Findings and reproducible outputs: [repository links redacted].

## In the contributor's own words — not written by AI

- Strategy:
- Critique:
- Learning rating, 1–5:


## Round 2 — completion clarification

Date: 2026-11-19 (America/New_York). ChatGPT Work/Codex, GPT-6 family;
exact variant unavailable. Inspected existing branch at
`f40fd36125dd9252a6460721cd96e8006cba5023` (branch identifier redacted).

The prior round's scientific commit `bce3c555f683f613b7b14d7db71b39c4230b85de`
and documentation commit `f40fd36125dd9252a6460721cd96e8006cba5023` were
published and verified. The three record readbacks matched exactly, the final
comparison contained three record additions, and main/other branches were unchanged.

Prior round final reply, exact except marked repository/branch redactions:

> Completed and published Task #6’s supported evaluation on [branch identifier redacted].
>
> - **36 tests passed; 12 tables and five plots produced.**
> - All 112 accuracy results verified; no new PACE jobs.
> - `main` unchanged; three redacted AI records updated.
>
> GeoCache improves paired VLM accuracy, but exact search shows **no modeled savings at the tested positive CPU/GPU price ratios**. Scene-labeled workloads and GEV/learned fusion remain unevaluated.
>
> [Findings and reproducible-output repository links redacted.]

User prompt, exact:

> Are we done with Task #6? Please be brief and clear in your response...

Visible progress reply, exact:

> I’ll record this completion clarification in your AI log.

Work summary: reused the already verified completion evidence, refreshed the
branch and these three records, and appended this clarification. No new scientific
analysis, implementation, tests or PACE operation. The completion statement is
limited to the agreed supported scope; the documented missing scene/development
inputs and Task 7 boundary remain unchanged.

Final reply prepared for delivery, exact:

> Yes—Task #6 is complete for the agreed scope. The tested analysis and results are published on your branch, with limitations documented. Task #7 is separate.

Draft helpfulness 4/5: gives a direct completion answer while retaining the scope
qualification; does not claim deferred extensions or final deliverables are done.
These three linked records are the only changes. Expected-head publication,
no-reply contact metadata and exact readback checks accompany this write.


## Round 3 — conversation access and existing branches

Date: 2026-11-19 (America/New_York). ChatGPT Work/Codex, GPT-6 family;
exact variant unavailable. Inspected existing branch at
`b33d8b1d6cdf7cd24590a9cbf83fc07236d0248f` (branch identifier redacted).

User prompt, exact:

> I am just curious do you have access to other Work Conversations in the ChatGPT Project "GeoCache - CS 6220". Is it possible to edit existing branches in the repository? Be brief and clear in your response.

Visible progress reply, exact:

> I’ll add this clarification to your AI records.

Final reply prepared for delivery, exact:

- **Other Work conversations:** I can use shared project files and available prior-chat context, but I don’t automatically see every conversation’s full transcript.
- **Existing branches:** Yes. I can edit and commit to an existing branch—as we did for Task #6—without merging into `main`.

Work summary: explained the distinction between available shared project files/
prior-chat context and automatic access to complete conversations. Confirmed that
existing repository branches can be edited, as demonstrated by this session's
verified Task 6 publication. Did not open or edit another conversation, contact
a teammate, or infer authorization for a new scientific change. Refreshed the
working branch and appended only these three linked records; no test or PACE run.
The prior completion-clarification commit was published and its exact record
readbacks and three-file scope verified, with main and scientific files unchanged.
Draft helpfulness 4/5: concise capability boundaries and a concrete branch example;
does not promise complete cross-conversation access.

Publication is documentation-only on the same branch, using an expected-head
update, no-reply commit contact metadata and exact remote readback/scope checks.


## Round 4 — privacy cleanup and presentation planning only

Date: 2026-11-19 (America/New_York). ChatGPT Work/Codex, GPT-6 family;
exact variant unavailable. Inspected existing branch at
`139f961252cfc609a0c986efad1e4f056f7ee7c3` (branch identifier redacted).
The user expressly withholds authorization for cleanup/consolidation until a
later green light, and for any merge into main until separately instructed.

User prompt, exact:

```text
We are not going to merge into main until I say so. Given that we have finished implementing Task #4, Task #5, and Task #6 we are now going to go over what we have done in the branches to cleanup any sensitive and private information (without interefering with the evaluation results, etc.). Can this be done?

Also, before we undertake this task of cleaning up and consolidating, please answer the following question: where did we place all of the work for Task #4, Task #5, and Task #6? I am just wondering and confused on one aspect because I believe you may have mentioned multiple times adding information related to the tasks results to my ai-log, please confirm whether I am right or wrong...

Be brief, clear, targeted, simple, and intuitive in your response. Wait for my green light to start the cleanup and consolidation task, provide a plan to tackle this that I can review, add suggestions, and add comments if needed before we work on it.

My idea is to present the tasks in a clear, clean, simple, and intuitive way without leaving any of the results we found out. I am unsure if we need to provide files, etc: what do you think about this? How should we approach this such that it shows we have ran all the experiments and evaluations on PACE and how should work be presented so that it is consistent among tasks andorganized?
```

Visible progress replies, exact:

> I’ll check where Tasks #4–6 are stored and outline a cleanup plan. I’ll wait for your green light before cleanup or consolidation, and I won’t merge into `main`.

> Tasks #4–6 are together on the existing Task #4 branch. Their scientific reports and results are separate from the AI records, which also contain summaries and references. Tasks #4–5 ran on PACE; Task #6 reused that evidence for local CPU analysis. I’m only recording this planning discussion; cleanup has not started.

Read-only findings: refreshed visible branch heads, inspected the current commit
and recursive tree, reread repository/AI-record instructions and the three
current continuation records, and checked local paths. All current Task 4–6
publications are on the same existing user-selected branch. Main retains its
prior head. Scientific findings live in docs/findings/, aggregates in
results/task4/, results/task5/ (including full-study/) and results/task6/,
execution/analysis code in scripts/pace/ and analysis/, and checks in tests/.
Private evidence archives are available locally from earlier retrieval;
raw evidence is not proposed for new publication. This is a location check,
not a comprehensive privacy audit of historical repository contents.

Proposed answer/plan, summary (not an already delivered final transcript):
confirm that presentation/privacy cleanup can preserve scientific content;
explain that AI records contain assistance, checks and result summaries but do
not replace scientific reports; recommend one overview linking consistent task
reports, aggregate CSVs/plots, reproduction code and a sanitized execution/evidence
record. Distinguish PACE measurements for Tasks 4–5 from Task 6 local reanalysis.
Inventory dependencies and sensitive fields before approved edits; preserve
all numerical results, caveats, frozen policies and experiment-specific baselines.
Verify relevant tests, aggregate regeneration, links, whole outgoing files and
commit metadata after approved changes. Existing Git history is not erased by
current-file edits; history rewriting would require a separate decision.
No extra PDF or new experiment is needed for this organization plan.

A read-only independent reviewer confirmed the plan and emphasized dependency
mapping, measured/modelled/synthetic/hypothetical distinctions and preservation
checks. No cleanup, consolidation, code/result edit, test run, PACE operation,
history rewrite, branch deletion, teammate contact or merge was performed.
Only the three linked AI records are appended under the standing recording
instruction. The previous capability-clarification commit is verified present.

Draft helpfulness 4/5: gives a concrete location map and reviewable plan while
respecting the requested pause; a full sensitive-content inventory remains
pending approval. The contributor's own assessment remains unwritten.

Publication of this log-only round will use an expected-head update, checked
public no-reply contact metadata, exact remote record readbacks and a three-file
scope check; those are post-write verification steps, not scientific tests.


## Round 5 — sensitive information versus scientific evidence

Date: 2026-11-19 (America/New_York). ChatGPT Work/Codex, GPT-6 family;
exact variant unavailable. Inspected existing branch at
`b2da9bbbecfaa07b36d0b73d7ffb8d2a3aa33b5f` (branch identifier redacted).

User prompt, exact:

> I agree with your proposed approach. I just want clarification on one thing: what are we considering 'sensitive information'? If we take this information out are we harming the results, or are these totally independent? Answer briefly, clearly, and in an intuitive/simple way.

Visible progress reply, exact:

> I’ll record this clarification in your AI records; the cleanup itself has not started.

Final reply prepared for delivery, exact:

By **sensitive information**, I mean personal emails, PACE login/account identifiers, private file paths or server addresses, credentials, and identifying details in raw logs or per-photo records.

**Removing these from public files should not change the results.** For example, replacing a personal directory path with `<DATA_DIR>` changes no accuracy or cost calculation.

However, **scientific details are essential**: datasets, models, hardware, experimental settings, sample sizes, calibration rules, timing methods, and cost assumptions. We will preserve these, together with all results and limitations.

The original private evidence stays intact; we clean what is publicly presented and verify that the scientific outputs remain unchanged.

Work summary: the user agreed with the proposed approach and requested this
clarification. This turn answers that question and updates only the three linked
records. It does not start the cleanup, classify individual files as sensitive,
or claim a completed privacy audit. The distinction preserves scientific
metadata and private source evidence while redacting identifying public details.
No experiment, test, code/result edit, PACE operation, merge or history rewrite.

Checks: refreshed visible branch heads, inspected the current commit and three
records, and confirmed the prior planning publication. The prior log-only write
had exact remote readbacks, exactly three record modifications, and unchanged
other branch heads. Current record publication uses an expected-head update,
whole-file privacy review, no-reply contact checks, exact readbacks and scope
verification after the write. No new scientific test result is claimed.

Draft helpfulness 4/5: concrete examples clarify privacy versus reproducibility;
the actual sensitive-content inventory remains future work. Human critique and
final rating remain for the contributor.
