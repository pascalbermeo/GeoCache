# Task 4: integrated evaluation results

All four PACE saved-retrieval/live-VLM runs completed and were audited. The
evidence contains 16,605 workload records over 7,533 distinct dataset/query
pairs, with no VLM failures, retries or unresolved answers. The consolidated
[Tasks 4–6 overview](../../docs/findings/tasks4-6-overview.md) explains how these
results connect to later systems measurements and analysis.

## Results and code

| Item | Contents |
|---|---|
| [Task 4 findings](../../docs/findings/task4-full-evaluation-2026-11-18.md) | Four workloads, seven-radius accuracy, routing/error counts, runtime scope and audit limitations |
| [Machine-readable audit](full-evaluation-audit-2026-11-18.json) | Exact correct counts, hashes and completed validation checks |
| [Consolidated accuracy table](../task6/accuracy.csv) | The same 112 frozen fractions, with Task 6 photographer sensitivity ranges |
| [Paired differences](../task6/paired-differences.csv) and [routing](../task6/routing.csv) | Gains/losses and frozen coverage/accepted risk |
| [Accuracy figure](../task6/accuracy.svg) and [risk–coverage figure](../task6/risk-coverage.svg) | CPU-generated views of the saved outcomes |
| [Full runner](../../scripts/pace/task4/full.py) and [runner guide](../../scripts/pace/task4/README.md) | Executed evaluation logic, request profile and input/output contracts |
| [Saved-evidence verifier](../../analysis/task6_evidence.py) | Hash, cohort, identity, frozen-policy and aggregate checks without model execution |

## Fixed comparison

The four methods are always-VLM, always-retrieval, GeoCache and the paired
oracle. Im2GPS3k contains 2,997 photos; each YFCC variant contains the same
4,536 photos. Photographer-removed YFCC is the headline transfer test;
unfiltered and own-image-removed variants are diagnostics. The oracle chooses
the lower geographical error using truth and is not a deployable policy.

The executed model is Qwen3-VL-8B-Instruct under the `task2` request profile.
Im2's frozen photographer folds use cutoffs 7/8; YFCC uses cutoff 7. All results
use this experiment's paired VLM predictions, which differ slightly from the
earlier Task 2/3 predictions.

At 25 km, GeoCache achieves 32.30% versus paired VLM's 28.09% on Im2 and 15.17%
versus 12.08% on photographer-removed YFCC. Always-retrieval achieves 34.03%
and 17.13%. Frozen coverage is 574/2,997 and 391/4,536; accepted errors are
34/574 and 31/391. These empirical rates do not establish a formal 95%
guarantee.

## Verify saved evidence locally

Use the existing private `task4-full-7152616-7152619.tar.gz` evidence archive;
the expected archive and record/summary hashes are in the published audit.
Safely extract it outside the repository and retain its relative directories.
The verifier also uses the inherited frozen Task 3 per-query records, split,
checksums and summary. From the repository root:

```bash
TASK4_BUNDLE=EXTRACTED_TASK4_ARCHIVE python - <<'PY'
import json
import os
from analysis.task6_evidence import load_verified_workloads

_, audit = load_verified_workloads(os.environ["TASK4_BUNDLE"], ".")
print(json.dumps(audit, indent=2))
PY
```

This reads private per-photo evidence and prints an aggregate audit. It does
not run the VLM, search the index or refit a policy. The
[Task 6 report runner](../task6/README.md) regenerates the consolidated
tables/figures. Original truth CSVs are absent from this archive, so stored
geographical errors are checked and aggregated rather than independently
derived again from truth coordinates.

## Scope limits

The paired evaluation calls the VLM on every photo, including retrieval-accepted
photos. Coverage therefore does not measure avoided calls or monetary savings
in these runs. Retrieval arrays are saved; fresh embedding/search latency and
full-system cost were outside Task 4's measurement boundary.

Task 5 separately measures systems costs, with different server-cache settings
and some changed fresh retrieval outputs. Task 6 preserves those boundaries
instead of silently joining the results into an accuracy/cost deployment claim.
Successful prior evaluations do not need to be repeated for this audit.

AI assistance is documented separately in the
[AI-use records](../../docs/ai-log/README.md).
