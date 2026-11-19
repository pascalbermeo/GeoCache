# Tasks 4–6: clean snapshot and preservation checks

Date: November 19, 2026. Start with the [scientific overview](tasks4-6-overview.md)
for objectives, findings and task-by-task reproduction. This record documents
the publication cleanup; it is not a new PACE experiment or final course report.

## Integration boundary

The snapshot is prepared from main `816f7dcca171b6f2043a965a95cc70d272e59c54`,
using reviewed final files from `f2f6f4e9135091ca54a409c30e7ec4e61456132f`.
All 237 source files were recovered with exact Git blob hashes before edits.
No source file was deleted. The initial snapshot commit's parent is the reviewed main base;
the old task branch's commits are not imported as parents. Publication and
merge readiness are checked against the live branch immediately before handoff.
Main and existing branches are not modified; the user decides whether to merge.

## What changed

| Area | Change | What is preserved |
|---|---|---|
| Presentation | One current overview, objective/evidence matrix, Task 4 result guide, updated root/results navigation and stage guide status | Every scientific report, table, figure, diagnostic variant and limitation |
| Operational examples | Private account/contact/host/path values become local configuration or labeled redactions | Measured hardware, resource requests, versions, timings, environment separation and original source receipts |
| Contributor AI records | Private fragments explicitly redacted; repetitive progress lines summarized; new linked continuation | Interaction structure, contribution/revision history, public team attribution, meaningful outcomes and checks |
| Task 4 audit | Four private run identifiers replaced by SHA-256 fingerprints | Same private run authenticated against summary/completion/records; original archive and payload hashes |
| Pilot metadata | Personal quota figures and private branch/path/header/device details removed or redacted | All measured condition/memory payloads, allocation and scientific settings |
| Current report provenance | Task 6 regenerated to update its evidence-module source hash | All numerical results and CSV/SVG bytes; original executed-source hashes remain original |

The small verification-code change does not relax identity checks: private run
receipts must agree, their fingerprint must match the public audit, every record
must use that same run, and immutable record/summary hashes must still match.
Its new regression rejects changed/missing receipts and wrong fingerprints.

## Execution evidence retained

| Task / stage | Recorded runs | Evidence retained |
|---|---|---|
| 4: four full workloads | 7152616–7152619 | Archive/record/summary hashes; 16,605 valid outcomes; four workloads × four methods × seven radii |
| 5: full embeddings | 7162800 | 7,533 aligned images; batch/component/resource audit |
| 5: exact search | 7164446 | Full-corpus reference, exclusion/routing differences and seven-size timing evidence |
| 5: HNSW / IVF-PQ build | 7164448 / 7164449 | Saved indexes, construction/training/load/storage/resource measurements |
| 5: HNSW / IVF-PQ serving | 7171465 / 7171481 | Reused indexes, recall/search-setting sweeps, timing and resource evidence |
| 5: matched VLM timing | 7163423 | Baseline/escalated sample pairing, cache/settings, all seven concurrency sizes |
| 6: local CPU analysis | No new PACE job | Saved-evidence joins, 112 fractions, cost grids, signals and 1,000 seeded photographer resamples |

The [Task 4 audit](../../results/task4/full-evaluation-audit-2026-11-18.json),
[Task 5 report](../../results/task5/full-study/report.json) and
[Task 6 report](../../results/task6/report.json) retain the original evidence
hashes and detailed scope. Execution-source hashes describe the scripts actually
used at the time; cleaned copies are not claimed to have been executed on PACE.
No completed embedding, build, search or VLM job was repeated.

## Validation actually performed

- **337 tests run: 333 passed, four skipped, zero failures.** Four modules
  require FAISS, absent in this local environment; no dependencies were installed.
  Available private-evidence tests ran, including all 37 Task 6 tests.
- All 30 PACE shell files passed syntax checks. The execution bodies and
  non-private scheduler settings of all ten changed batch files are identical.
- The preservation check compared all **50 Task 4–6 result files** and
  **38,713 numeric/boolean/null scientific entries**, excluding only explicitly
  named personal quota fields. All scientific values match.
- All scientific CSV tables and SVG plots retain their exact original bytes.
  Task 6 independently regenerated its 12 tables and five figures with identical
  bytes. Its report changes only the current evidence-module source hash.
- All 15 inherited Task 2/3 evidence files are byte-identical. All 51 current
  report/input/source hash references resolve to the checked file content.
- The six pilot condition payloads and one memory payload are identical after
  removal of identifying transcript headers. Original executed-source receipts
  are unchanged.
- Historical contributor records retain 1,197 original Markdown headings in
  order. Redacted excerpts and summarized download progress are explicitly
  labeled; originals remain outside this cleaned contribution.

The [machine-readable preservation manifest](../../results/tasks4-6-preservation.json)
lists per-file original/current hashes, numerical fingerprints and the precise
metadata exceptions. Whole-file privacy and link reviews accompany these checks;
their scope does not extend to deletion of existing GitHub history.

## Limits and retained dependencies

This cleans the imported Task 4–6 content and selected inherited operational/
contributor documentation. The existing Task 2/3 public per-photo and photographer
calibration artifacts remain necessary inputs and are not altered. Public author
names and public research/model references are retained for attribution.

The snapshot inherits main's existing history. It does not erase the old task
branch, old commits, pull-request references, forks, clones or caches. Deleting
the old branch later does not by itself guarantee removal of earlier exposure.
No credentials were found by the scoped review; this is not an absolute claim
that every inherited artifact or historical copy is identifier-free.

Private original archives remain intact. No new full end-to-end deployment,
ANN geolocation accuracy, GEV/learned-fusion study, original-truth reconstruction
or formal 95% error guarantee is claimed. Final course packaging remains separate.

AI-use documentation: [interactions](../ai-log/tasks4-6-clean-snapshot-2026-11-19/interactions.md),
[code contributions](../ai-log/tasks4-6-clean-snapshot-2026-11-19/code-contributions.md),
and [revisions](../ai-log/tasks4-6-clean-snapshot-2026-11-19/revisions.md).
