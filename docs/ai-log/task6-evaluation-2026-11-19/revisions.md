# Task 6 evaluation: revision record

Date: 2026-11-19 (America/New_York). ChatGPT Work/Codex, GPT-6 family; exact
variant unavailable. Linked [interactions](interactions.md) and
[code contributions](code-contributions.md). Contributor and private system
identifiers are redacted. This is a new continuation, not historical cleanup.

## Round 1 — from completed Task 5 evidence to supported Task 6 analysis

Before: Task 4 already contained all 112 accuracy fractions; Task 5 supplied
complete systems measurements and matched cost sensitivity; Task 3 compared
agreement/top-1 policies. Consolidated Task 6 workload analysis, the saved margin
signal comparison and explicit five-cause diagnosis were absent in inspected work.

After: new CPU-only modules verify the earlier experiments and produce 12
aggregate tables, five plots, provenance, reproduction instructions and findings.
They preserve paired experiment baselines, the Im2 photographer split and cutoffs
7/8, YFCC cutoff 7, matched256 cost coverage, conditional VLM work and distinct
CPU/GPU/time boundaries. No previous implementation behavior or historical
result is replaced. Changes are additions under `analysis/`, `tests/`,
`results/task6/`, the new findings file and this redacted documentation directory.

The new margin comparator uses the opposite Im2 photographer fold for cutoff
selection and a full-Im2 transfer fit, with a fixed 0.01 grid. It is exploratory,
not a modification of frozen agreement. Top-1 and margin have no qualifying
threshold. The two oracle definitions are separated: paired minimum-error
accuracy versus hindsight maximum acceptance at empirical retrieval error<=10%.
This avoids treating the latter as a feasible learned policy or confidence bound.

Synthetic mixes weight benchmark photo shares; no missing landmark/street labels
are invented. Photographer Poisson multipliers preserve grouped and paired
outcomes; all timing repeats are averaged within photo before cost resampling.
Concurrent group timing is excluded from additive per-photo resampling. GEV and
learned fusion remain unevaluated without independent development inputs.

Checks and corrections actually performed:

- Restored exact source bytes after a local import added trailing newlines;
  no remote historical text changed.
- Verified five Task 5 sidecars and 621 manifested payloads, plus Task 4 archive
  and record/summary hashes; no new raw data was published.
- Passed 36 new tests and actual full-evidence reaggregation; the report
  regenerates all scientific output bytes deterministically in the tested
  environment. Source grammar passes Python 3.9.
- Reviewed all prior/new figures. Changed AUROC display from a truncated .5–1
  scale to 0–1 with an explicit chance line; reran all four report tests successfully.
- Independent review corrected the README's inaccurate "high-recall settings"
  wording to "largest tested search settings" because IVF-PQ recall is low.
  Clarified that the displayed cost equations are steady-state, with finite-
  horizon additions described next. Updated all final source/output hashes.
- Corrected a draft README runtime statement after querying the actual environment:
  Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, Matplotlib 3.10.8. No dependencies
  or verified PACE environments were altered.

The conclusion retains negative savings where observed/modelled; no accuracy,
savings, author contribution or formal guarantee is invented. Task 7 and
historical privacy cleanup remain outside this task. Draft helpfulness 4/5 for
each analysis/documentation component: reusable evidence and limits are clear,
but missing truth/scene/development inputs limit stronger claims.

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


## Round 2 — completion clarification

Date: 2026-11-19 (America/New_York). ChatGPT Work/Codex, GPT-6 family;
exact variant unavailable. Inspected existing branch at
`f40fd36125dd9252a6460721cd96e8006cba5023` (branch identifier redacted).

Linked [interaction](interactions.md#round-2--completion-clarification) and
[code contribution](code-contributions.md#round-2--completion-clarification).

Before: Task 6's supported evaluation and three AI records were published and
verified. After: a brief user-facing confirmation explains that this agreed scope
is complete, while documented limitations and Task 7 remain separate.
No scientific result, policy, scope assignment or historical entry changes.
Only these three records are appended; no new tests or PACE runs are claimed.
Draft helpfulness 4/5: resolves the completion question without expanding scope.
Whole-file privacy, no-reply commit metadata, exact readback and branch-scope
checks accompany the documentation-only publication.


## Round 3 — conversation access and existing branches

Date: 2026-11-19 (America/New_York). ChatGPT Work/Codex, GPT-6 family;
exact variant unavailable. Inspected existing branch at
`b33d8b1d6cdf7cd24590a9cbf83fc07236d0248f` (branch identifier redacted).

Linked [interaction](interactions.md#round-3--conversation-access-and-existing-branches)
and [code contribution](code-contributions.md#round-3--conversation-access-and-existing-branches).

Before: the user asked about other Work conversations and editing existing
branches. After: the answer distinguishes supplied project/prior-chat context
from automatic full-transcript access and confirms the demonstrated ability to
update an existing branch. No conversation, scientific implementation or team
responsibility changes. Only these linked records are appended.
Draft helpfulness 4/5: concise clarification; no new experimental claim.

Publication is documentation-only on the same branch, using an expected-head
update, no-reply commit contact metadata and exact remote readback/scope checks.


## Round 4 — privacy cleanup and presentation planning only

Date: 2026-11-19 (America/New_York). ChatGPT Work/Codex, GPT-6 family;
exact variant unavailable. Inspected existing branch at
`139f961252cfc609a0c986efad1e4f056f7ee7c3` (branch identifier redacted).
The user expressly withholds authorization for cleanup/consolidation until a
later green light, and for any merge into main until separately instructed.

Linked [interaction](interactions.md#round-4--privacy-cleanup-and-presentation-planning-only)
and [code contribution](code-contributions.md#round-4--privacy-cleanup-and-presentation-planning-only).

Before: the user requested a location explanation and a plan before authorizing
cleanup. After: the reviewed plan maps existing outputs and proposes consistent
presentation, redacted evidence provenance and preservation checks. It makes
clear that current-file edits cannot remove older Git-history contents.
Only these three records are appended; no requested cleanup has begun.
No new tests or PACE runs are claimed. Existing branch heads were inspected;
the scientific files and main remain outside this log-only change.
Draft helpfulness 4/5: makes the work reviewable without treating planning as
authorization to execute it. Expected-head, metadata, readback and scope checks
accompany publication of this round.


## Round 5 — sensitive information versus scientific evidence

Date: 2026-11-19 (America/New_York). ChatGPT Work/Codex, GPT-6 family;
exact variant unavailable. Inspected existing branch at
`b2da9bbbecfaa07b36d0b73d7ffb8d2a3aa33b5f` (branch identifier redacted).

Linked [interaction](interactions.md#round-5--sensitive-information-versus-scientific-evidence)
and [code contribution](code-contributions.md#round-5--sensitive-information-versus-scientific-evidence).

Before: the user agreed with the proposed approach and asked what information
would be treated as sensitive and whether removal affects results.
After: the clarification gives concrete privacy categories, distinguishes
scientific settings that must be retained, and preserves private originals.
Only these three records are appended. Cleanup/consolidation has not started;
scientific content, main and historical entries are unchanged.
Draft helpfulness 4/5: avoids equating all metadata with private information.
Expected-head, full outgoing-file privacy, commit-contact, scope and readback
checks accompany publication; no tests or PACE operations were performed.
