# Remaining work and time estimates, Nov 13, 2026

Prepared for Jay on Nov 13, 2026. AI use: drafted with Claude Code (Opus 5.5) from the proposal
(`docs/proposal/group11_project_proposal.pdf`), the decision record, Pascal's framework draft guide
and `results/README.md`. It was checked against `test-plan-rulings` at 81c4f75 and `main` at
5b4c61c. **This is a planning estimate, not a team decision.** Nobody has been assigned work, and
the estimates have not been checked against measured times.

## Where things stand

The test plan is settled: decision-record rows 11 to 18. Search of G3's index is built and
reproduces G3's released results. Pascal's framework draft (PR #6) adds the router, VLM client,
telemetry and ANN code, but has only run on synthetic data. Nothing has measured the hypothesis
yet: GeoCache costing less than always-VLM at comparable accuracy. The VLM figures so far come
from released result files, not from a VLM the team ran.

Deadlines from the proposal (p3): **demo slides Nov 30, demo Dec 3, report Dec 4.**

## Core tasks

Estimates are in focused working days of about 6 hours. They assume a CS master's student who
knows Python and has some cluster experience but is new to vLLM and large FAISS indexes.

| # | Task | What it involves | Days |
|---|---|---|---|
| 1 | Decisions and cleanup | Settle the open decisions in the decision record: the YFCC4k cutoff, α and the confidence level, the VLM, role owners. Get Zixuan's agreement to rows 11 to 18, and tell the instructor about the scope change. Merge PR #5 and commit the Im2GPS3k photographer split | 0.5–1, plus waiting on teammates |
| 2 | VLM and always-VLM baseline | Serve the VLM (the proposal suggests Qwen2.5-VL-7B) with vLLM on PACE, in an environment separate from G3's. Check that answers parse into coordinates. Run all 7,533 test photos (2,997 Im2GPS3k + 4,536 YFCC4k) and record GPU time per photo | 3–5 |
| 3 | Router calibration on real search results | Two-fold photographer split, the agreement score, and the cutoff set with reference [25]'s method. Check the draft's bound code against the paper. Risk-coverage curves, AUROC, the plain top-1 distance router as a baseline, and the oracle router | 2–4 |
| 4 | End-to-end runs | Run Pascal's draft on real data on PACE. It has run only on synthetic data with Python 3.12, and PACE uses 3.9. The code parses under 3.9 (checked Nov 13) but has not been run there. Run four setups (always-VLM, always-index, oracle, GeoCache) on Im2GPS3k and on YFCC4k three ways | 2–4 |
| 5 | Cost model and systems measurements | Time each step (embedding, search, router, VLM) at batch sizes 1 to 64, and measure memory. Compute the break-even hit rate h*. Run ANN sweeps (HNSW, IVF-PQ) on the full 4,122,119-vector index for build time, memory, and recall against latency | 3–5 |
| 6 | Evaluation and analysis | Accuracy at every distance threshold, and the hit rate against h*. Workload mixes made by resampling the per-photo records. A signal-by-signal comparison, and the proposal's failure-diagnosis table (p4) if the hypothesis fails | 3–4 |
| 7 | Deliverables | Slides and demo, 2–3 days. Report, including why the scope changed from the proposal, 4–6 days. Repository cleanup, 1 day. AI documentation, 1–2 days per member; the strategy and critique parts must be in each member's own words | 10–16 |

**Total: about 24 to 39 working days for one student, or about 8 to 13 days each across three.**

## Stretch goals, only if the core work finishes early

- OSV-5M subset (row 14): 2 to 3 days. A 9.43 GB download, sampling, search and a VLM run.
- Learned router: 2 to 4 days. It needs MP16-Pro photos held out for training (row 15).
- Team photos as a generalization test (proposal p4): about 1 day.
- Embedding agent and tool-using VLM: row 18 deferred these, at a week or more each. Skip them.

## Fitting it into the calendar

Tasks 3 and 5 need only the existing search results, so they can run alongside task 2. The
longest chain of dependent steps is decisions → VLM baseline → end-to-end runs → evaluation →
slides. That takes about **10 to 17 working days, against 17 calendar days from Nov 13 to
Nov 30.**

- **Start the VLM work first.** It is the bottleneck, and every real cost or routing result
  depends on it.
- **Treat the ANN sweep as part of the main question, not an extra.** Exact search takes a median
  of about 3.0 s per photo when photos are searched one at a time on 16 CPU threads, and about
  136 ms per photo when all are searched at once (`results/README.md`). If the VLM takes a
  similar time per photo, search alone could cost as much as the VLM, h* would be near or above 1,
  and GeoCache could not save anything. The VLM's time per photo has not been measured; this is a
  risk to check early, not a finding.
- **Run three streams in parallel:** VLM, router, and systems/ANN, then everyone on the report in
  the final week. The proposal's four roles (p3) still have no recorded owners.

The biggest unknowns are PACE queue times and setting up the vLLM environment.

## Update, later on Nov 13: task 1

The team settled most of task 1 the same day. The details are in the decision record's section
"Task 1 decisions, Nov 13":

- Zixuan agreed to rows 11 to 18.
- The router allows at most 10% wrong index answers (α = 0.10, wrong meaning more than 25 km off),
  at 95% confidence.
- YFCC4k reuses one cutoff tuned on all of Im2GPS3k.
- The VLM is Qwen2.5-VL-7B on PACE.
- The photographer split is committed.
- Pascal merged PR #5 before the decisions were made.
- The instructor has not been told about the scope change, and the team does not expect to email.

Roles: Zixuan takes tasks 2 and 3 (VLM, then router), Pascal task 4 plus debugging and starting
the report, and Jay tasks 5 and 6. Slides, the demo, finishing the report and cleanup still need
owners. Hugging Face access to MP16-Pro for Pascal and Zixuan is still open.

The estimates above are unchanged. At α = 0.10 the released data suggest the index answers about
18% of Im2GPS3k, so GeoCache saves compute only if h\* is below about 0.18. That makes the early
check of the VLM's time per photo more pressing.

## Related records

- Open decisions and rulings: `docs/findings/decision-record-2026-11-03.md`
- Framework draft and its own list of remaining work: `docs/findings/framework-draft-2026-11-11.md`
- Measurements so far: `results/README.md`
