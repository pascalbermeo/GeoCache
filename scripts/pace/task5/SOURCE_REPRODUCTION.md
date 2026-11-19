# Task 5 source preservation after clean integration

The completed measurements and CPU reanalysis need no new PACE run. This note
explains how the retained historical wrappers can find their frozen source
files after the old task branch is deleted. Preserve the existing private
archives, saved arrays/indexes and separate verified environments.

## Original evidence and future reproduction

The original wrappers read selected files from commit
`e491aaf5a466e613f0843c33d5b276bd1029dbb8`. That commit is not an ancestor of the
clean snapshot or its main base. A fresh clone after integration therefore
cannot depend on that old Git object remaining available.

All 14 files used by those wrappers have exactly the same Git blob hashes in
the original source and the clean snapshot. The wrappers now use the original
commit when it is present. Otherwise they capture the current checkout's full
commit SHA, verify every required source blob against its frozen hash, and
extract from that immutable commit. A missing or changed required file stops
the wrapper before measurement. Working-directory edits are never substituted.
This works without importing old history, including after a squash merge.

The additional `source-materialization.json` receipt distinguishes:

- `content_reference_commit`: the original commit identifying the frozen source
  bytes; existing `source_commit` fields retain this meaning.
- `materialization_commit`: the actual Git commit from which those bytes were
  extracted in this invocation.
- The verified source-file blob hashes and successful content-equivalence check.

Original published audits, completed-job receipts and execution-source hashes
are unchanged. The added fallback has only local CPU tests; it has not been
executed on PACE and does not create a new accuracy or timing result. The earlier
guides' references to reading the old Git object describe the original execution;
this note governs source resolution for a separately justified future run.

## Future-use boundary

For any later authorized rerun, first install the reviewed current checkout and
use the corresponding reviewed wrapper. Keep the checkout fixed while jobs are
queued or running. No new helper download or environment installation is needed
for the source fallback. A changed required source file needs a new review;
do not bypass the hash checks or silently update the frozen hashes.

Keep the supplemental materialization receipt with the future run's private
evidence. The historical collectors and audits remain tailored to the completed
job IDs/layouts and do not automatically collect or certify a new run. They
must be reviewed for that run before use. The existing CPU audit/report commands
continue to operate on the saved completed evidence without old branch objects.

See the [Task 5 guide](README.md), [full-study results](../../../results/task5/full-study/README.md)
and [clean-snapshot review](../../../docs/findings/tasks4-6-clean-snapshot-2026-11-19.md).
