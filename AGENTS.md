# Instructions for AI assistants

## Clean snapshot and private evidence

This checkout contains explicitly redacted copies of Pascal's historical AI-use
records. Unmodified originals remain in the prior source history and the private
original snapshot. The cleanup changes neither the recorded scientific results
nor the attribution of anyone's work. Historical links to unredacted log branches
are omitted or replaced by local clean-snapshot paths.

Keep new public records in the redacted continuation format: retain the request,
assistance, checks, limitations, contribution/revision status, and draft helpfulness
assessment, while replacing personal contacts, account identifiers, private hosts
and paths, private artifact links, physical device/run identifiers, and raw query
records with labeled omissions. Preserve nonsensitive exact text and identify
every excerpt or summary as such. Public contributor names may remain for accurate
attribution. Required calibration artifacts are separate scientific evidence;
the redaction of logs does not make the whole repository identifier-free.

Read the repository README, the relevant component code/configuration and current progress
documentation before making changes. For AI-use records, follow `docs/ai-log/README.md`.

## When assisting Pascal

- Record **every request involving access to this repository** in
  `docs/ai-log/pascal-bermeo.md`, including read-only questions, reviews and status checks.
  This applies across Work conversations and other AI sessions for GeoCache.
- List the reads/searches, writes and verification performed, the inspected branch/commit,
  date, tool/model when known and outcomes. Record exact prompts and visible replies when
  available; clearly label summaries, excerpts and retrospective entries.
- Keep the linked code-contribution and revision records under `docs/ai-log/pascal-bermeo/`
  consistent with what actually changed and was tested, committed or published. Log-maintenance
  and final verification accesses belong to the same request entry; do not recursively create
  entries for updating the log itself.
- Use a separate branch for repository changes. Do not infer permission to merge from a
  request only to review or explain repository state.
- Preserve historical submissions and prior log entries; append dated corrections. Update
  current documentation when new evidence or Pascal's explicit decisions supersede it.
- Keep Pascal's assistance separate from Joseph (Jay)'s and Zixuan's work. Do not infer
  authorship, overall contributions or team approval from commit volume.
- Include draft 1–5 helpfulness assessments with strengths/limits for Pascal to review;
  leave the sections requiring his own words for him.
- If repository writes are unavailable, provide a clearly labeled unsaved entry ready to append.

These Pascal-specific instructions do not reattribute another team member's AI sessions to him.

## Source review notes

When asked to record a source-file review or debugging cues, use one searchable comment block
headed `REVIEW NOTES` and closed by `END REVIEW NOTES`. In Python, put it immediately after the
module docstring and before imports. Keep it outside the docstring so `__doc__`-based CLI help
does not change. For other languages, use the same labels with that language's comment syntax.

Follow this format (the fields are illustrative, not claims that checks were performed):

```text
# REVIEW NOTES
# Reviewed: YYYY-MM-DD (timezone); baseline <inspected commit/ref>.
# Status: <scoped review conclusion; not a blanket correctness guarantee>.
# Scope: <supported use and input assumptions>.
# Evidence: <checks actually performed, their dates and material limits>.
# Record: <repository-relative record path and session/task ID>.
# Cue <FILE>-001 (<known limitation / unverified assumption / confirmed defect / resolved>): <topic>
#   Concern: <what could fail or make the result misleading>.
#   Start here: <functions, expressions or related code paths to inspect>.
#   Check: <a focused diagnostic or evidence to obtain; not a claim it was run>.
# END REVIEW NOTES
```

- Reuse stable, file-specific cue IDs; `retrieval_vs_vlm.py` uses `RVV-001` and `RVV-002`.
  Refer to functions/expressions rather than line numbers, which move during edits.
- Separate execution problems from evaluation assumptions. Describe a possible issue as a cue,
  not a confirmed defect, unless evidence supports that classification. `Evaluation caveat`
  may group related interpretation concerns, as in `RVV-002`.
- Record previous checks with their actual dates. Do not imply a benchmark replay, full test
  coverage, team approval or current rerun that did not occur.
- Update the block after a relevant change or new evidence; reassess whether its status/scope
  still holds. Preserve cue IDs and record the previous/new note and evidence in the applicable
  change/AI records. Do not silently carry a reviewed status across changed behavior.
- Keep notes concise and actionable. Do not alter runtime behavior just to add review cues,
  or mark unreviewed files as reviewed. Record any separately requested fix with its checks.
