# AI-use logs

The course requires the project, like every homework, to document how AI was used (syllabus
deck, slide 25):

- the step-wise workflow, with the prompt and the context for each AI input and output;
- for each itemized task, a 1–5 rating of how well the AI helped your learning, with its strong
  and weak points.

The course's template (*CS 6220 AI Documentation and Rubrics*, one page) splits each task into
four steps, weighted:

| Step | What | Weight |
|---|---|---|
| 1 | The AI-generated final answer | 15% |
| 2 | Tool URL (5%), exact prompts and the multi-round workflow (15%), your prompting strategy (30%), your critique of the AI's answer (30%) | 80% |
| 3 | References | 5% |
| 4 | Appendices, optional | Bonus |

The template is written for homework; the team also used it for the proposal's AI documentation.
The strategy and the critique, 60% of each task, must be in your own words.

These logs are the raw material for that document. Prompts have to be word for word, which is
why they are recorded during the session and not reconstructed at the end.

## Clean-snapshot copies and redacted continuations

Pascal's historical records in this snapshot are sanitized copies. Explicit
placeholders and labeled excerpts identify privacy redactions; nonsensitive
original text, interaction structure, scientific outcomes, checks, contribution
and revision history, strengths/weaknesses, and team attribution are retained.
An historical "exact" label does not override a visible redaction notice.
Unmodified originals remain in the prior source history and the private original
snapshot, without links here to the unredacted branch. These public copies do not
purport to replace the preserved original transcripts.

Continue using three linked records for every request. Do not put personal emails,
account identifiers, private hosts/paths, private download links, physical device
identifiers, or raw query records into new logs. Record necessary experimental
settings and scientific outcomes in their place, and label summaries explicitly.
Contributor names remain where needed for accurate attribution. Do not move
teammates' interactions into Pascal's record.

- [Task 5 completion interactions](task5-completion-2026-11-19/interactions.md),
  [code contributions](task5-completion-2026-11-19/code-contributions.md), and
  [revisions](task5-completion-2026-11-19/revisions.md).
- [Task 6 evaluation interactions](task6-evaluation-2026-11-19/interactions.md),
  [code contributions](task6-evaluation-2026-11-19/code-contributions.md), and
  [revisions](task6-evaluation-2026-11-19/revisions.md).

- [Tasks 4–6 cleanup interactions](tasks4-6-clean-snapshot-2026-11-19/interactions.md),
  [code contributions](tasks4-6-clean-snapshot-2026-11-19/code-contributions.md), and
  [revisions](tasks4-6-clean-snapshot-2026-11-19/revisions.md).

## Files

One per member. Add to your own file only, newest entry last.

- `joseph-townsend.md`
- `pascal-bermeo.md`
- `zixuan-weng.md`

## Pascal: record every repository-access request

Pascal's instruction, recorded Nov 9, 2026, applies across Work conversations and other AI
sessions for this project: **every request that involves accessing this repository must be
recorded in his AI log, including read-only reviews, status checks and workflow questions.**

Keep one dated entry per request or clearly identified round within a session. List the repository
reads, searches, writes and verification performed, with the inspected branch/commit and result.
Include the log-maintenance operations in that same entry; they do not require a recursive new
entry. Preserve exact prompts and visible replies when available; label summaries and
retrospective entries. Record failures and access limitations rather than claiming completion.

Pascal's linked records are:
- [Interactions](pascal-bermeo.md)
- [Code contributions](pascal-bermeo/code-contributions.md)
- [Revisions](pascal-bermeo/revisions.md)

Update the appropriate records as part of the request. A read-only request has no implementation
contribution; say so. Keep draft helpfulness ratings separate from Pascal's own-word critique.
If a request was missed, append a labeled retrospective entry from the available conversation
evidence. Do not invent missing transcripts or backfill historical shared sessions without his
request. This rule records assistance to Pascal; teammates' work stays in their own logs.

## One entry per working session

Copy this block for each session:

```markdown
## YYYY-MM-DD: what the session was for

- **Task:** which part of the project it served (dataset choice, router calibration, ...)
- **Tool:** name, model and version; download page or API URL
- **Context:** files, pages or notes the AI was given or opened

### Round 1

> Your prompt, word for word, typos included.

What the AI did and produced: files written, numbers computed, answers given.

### Round 2

...

### Checked and corrected

- What you verified, and what the AI got wrong, missed or could not do.

### In your own words (not written by the AI)

- **Strategy:** why you prompted this way, and why these rounds in this order.
- **Critique:** what the answer missed, oversimplified or got wrong, and your final synthesis.
- **Learning rating, 1–5:** and why.
```

The last section can wait until the documentation is assembled. Leave it empty rather than have
the AI fill it in.
