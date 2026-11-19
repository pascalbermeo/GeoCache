# Framework draft for review — November 11, 2026

This branch adds an operational path from fresh G3 search arrays to coordinates,
filtering, a frozen router, a final retrieval/VLM answer, per-query records and
paired evaluation. It also adds approximate-index experiments. It is a first
implementation draft; real-model accuracy, savings and a dataset-level risk
guarantee have not been established.

Baseline: `main` at `c3ba9c321a7be2e86d945a3e057ccd74a4e0cb47`.
Review branch: `draft/framework-components-2026-11-11`.
Every implementation and test file is new. Existing source/configuration and
package `__init__.py` files are unchanged. All added files use existing folders.
The original README status describes the baseline; the appended link identifies
this draft. Pascal's three AI records are appended separately.

## Relationship to existing work

| Evidence | Consequence for this draft |
|---|---|
| Main README, decision record, G3 search and historical results | Reuse G3's embedding functions and MP16-Pro row order; leave prior analyses intact. Fresh D_/I_ arrays supply scores and row IDs. |
| Proposal, sections 3–5, pp. 2–4 | Add signals, fallback, telemetry, cost/accuracy comparisons and ANN measurements. Keep original submissions unchanged. |
| `test-plan-rulings` at `da9ab0b8209ac2e486bab82759baa941a6178710` | Jay has already added deeper filtering and recorded two-fold photographer evaluation, agreement-first calibration and three YFCC4k variants. These changes are unmerged into the inspected main. |
| That branch's decision record, rows 12–16 | Use two-fold agreement scoring as the starting workflow. Optional learned scoring needs separate development data. Final confidence level, transfer cutoff and VLM selection require team decisions. Pascal's/Zixuan's agreement to these newer rulings is not recorded there. |

The draft does not merge, overwrite or reattribute Jay's work. His saved
`_own_removed` and `_photographer_removed` arrays can be bound directly with the
matching `--input-filter`. Applying a filter again is idempotent. A less strict
requested filter is rejected because excluded neighbors cannot be recovered.
With main's raw top-20 YFCC4k arrays, some filtered lists will be too short; those
queries escalate. For comparable top-20 experiments use a sufficiently deep
search or Jay's filtered outputs. The live adapter sizes search depth from global
own-photo/photographer counts, following his conservative exclusion approach.

## Files and responsibilities

| New file | Role |
|---|---|
| `geocache/contracts.py` | Shared query/candidate/specification types, coordinates, hashes and exclusive JSON output |
| `geocache/index/results.py` | MP16-Pro metadata, query CSV loading, array provenance, row validation and leakage filters |
| `geocache/index/live.py` | Optional single-query adapter over existing G3 embedding functions and FAISS search |
| `geocache/router/signals.py` | Top-1 similarity, converted distance margin, geographic agreement, optional GEV feature |
| `geocache/router/scoring.py` | Agreement baseline and optional development-only logistic combination |
| `geocache/router/calibration.py` | Fixed-grid binomial bounds, frozen policies and photographer-disjoint folds |
| `geocache/vlm/client.py` | Image-only vLLM-compatible request, strict coordinate parsing, bounded retries and explicit failures |
| `geocache/telemetry/records.py` | JSONL query records and explicit dollar-rate accounting |
| `geocache/pipeline.py` | Serving API: retrieve, filter, score, accept or invoke the VLM |
| `analysis/framework_draft.py` | Bind → prepare → optional fit → calibrate/crossfit → paired evaluation |
| `geocache/index/ann.py`, `analysis/ann_benchmark.py` | HNSW/IVF-PQ construction and exact-reference recall/latency/storage sweeps |
| `tests/test_framework_draft.py`, `tests/test_ann_draft.py` | Synthetic behavioral tests, HTTP workflow and exact-oracle ANN checks |

## Runtime and quick start

**November 17, 2026 integration update:** `evaluate --vlm-profile task2` selects
the image preparation, prompt, structured JSON and generation/retry settings from
the team's Qwen3-VL Task 2 benchmark. The default `generic` profile preserves the
original draft request below. Resolved settings are recorded in the evaluation
summary. Malformed API envelopes now become explicit failures. The framework
continues to require a completed response and to leave total retry token usage
unknown, so historical Task 2 response acceptance/accounting is not silently
redefined. See [Task 4 operations](../../scripts/pace/task4/README.md) for the small
real-data integration pilot, its branch checks and the remaining runtime limits.
Older open-decision statements in this November 11 draft are historical; use the
subsequent Task 2/3 implementation and the current Task 4 instructions.

Run commands from the repository root using `python -m ...`; do not use `-I`
with these module commands. The existing PACE environment supplies numpy, pandas,
FAISS and the G3 dependencies. The default draft router adds no dependency to it.
Optional GEV fitting needs SciPy; install SciPy in the environment used for this
optional experiment. No existing requirements file was changed. Serve the chosen
VLM separately in a compatible vLLM environment; its dependencies may conflict
with G3's existing PyTorch pins.

The following example assumes the existing PACE download/search layout. Adjust
the two variables to the real data locations. Outputs use the existing `data/`
folder and are ignored by git. Commands refuse existing output filenames; choose
a new run name for subsequent runs. The identifier below is an experiment label;
the binding also hashes metadata and, when supplied, the index and checkpoint.

```bash
GC_DATA="$HOME/scratch/geocache/data"
GC_SEARCH_OUTPUT="$HOME/scratch/geocache/results"
GC_SOURCE=(
  --scores "$GC_SEARCH_OUTPUT/D_g3_im2gps3k.npy"
  --rows "$GC_SEARCH_OUTPUT/I_g3_im2gps3k.npy"
  --query-csv "$GC_DATA/g3/im2gps3k_places365.csv"
  --author-column AUTHOR
  --metadata "$GC_DATA/mp16pro/metadata/MP16_Pro_filtered.csv"
  --index-id g3-mp16pro-original
)
python -m analysis.framework_draft bind "${GC_SOURCE[@]}" \
  --input-filter none \
  --index-file "$GC_DATA/g3/g3.index" \
  --checkpoint-file "$GC_DATA/g3/g3.pth" \
  --source-note 'Team G3 search output; full original test CSV row order verified by the run owner' \
  --out data/draft-im2gps3k-binding.json

python -m analysis.framework_draft prepare "${GC_SOURCE[@]}" \
  --binding data/draft-im2gps3k-binding.json --dataset im2gps3k \
  --filter photographer --out data/draft-im2gps3k-features.json

python -m analysis.framework_draft crossfit \
  --features data/draft-im2gps3k-features.json --seed draft-2026-11-11 \
  --alpha 0.10 --delta 0.05 --error-km 25 \
  --out data/draft-im2gps3k-policy.json
```

The seed, alpha, delta and target distance are example settings for review, not
new team decisions. The policy file contains the complete query-to-fold assignment,
each calibration photographer list, the frozen model, all tested cutoffs and their
counts/bounds. Review and commit the agreed split manifest after a real-data run.
No real photographer manifest has been generated in this session.

`bind` cannot infer the original order of an unlabeled `.npy` array. Its source
note must describe evidence held by the run owner; do not copy the example claim
unless that evidence exists. Hashes protect subsequent integrity, not correctness
of the original association. Binding the 38 GB index reads that entire file.
Index/checkpoint hashes can be omitted for arrays-only work, but later live
evaluation requires them; use consistent binding resources across datasets.

To evaluate, first serve the selected vision model at a vLLM-compatible `/v1`
base URL. The client requires the exact served model ID; it selects no default.
Qwen2.5-VL-7B remains the proposal's example, not a confirmed team selection.
Set `GEOCACHE_VLM_API_KEY` only if the server requires it. This command sends each
image to the explicitly supplied server to obtain a paired always-VLM baseline.

```bash
# Set GC_VLM_URL and GC_VLM_MODEL to the actual server and served model ID first.
python -m analysis.framework_draft evaluate \
  --features data/draft-im2gps3k-features.json \
  --policy data/draft-im2gps3k-policy.json \
  --photos "$GC_DATA/im2gps3k/images" \
  --vlm-url "$GC_VLM_URL" --vlm-model "$GC_VLM_MODEL" \
  --records data/draft-im2gps3k-queries.jsonl \
  --out data/draft-im2gps3k-summary.json
```

This uses team-produced retrieval arrays and fresh VLM calls. Embedding/search
latency and full GeoCache cost stay `null`, because replay does not measure them.
Add `--live --g3-code /actual/G3/checkout --checkpoint "$GC_DATA/g3/g3.pth"
--index "$GC_DATA/g3/g3.index"` for fresh per-query embedding/search. That adapter
uses the existing G3 functions without modifying them. The actual index/checkpoint
must match the binding hashes; G3's external code revision still needs recording
in the source note. Live setup is measured separately and excluded from warm-query
latency. Any change to model/index/filter/features requires fresh calibration.

For serving without running every VLM baseline, construct `GeoCache(search,
metadata, spec, score_model, policy, vlm)` and call `predict(Query(...))`.
Accepted queries call no VLM. A failed fallback returns `answer=None` and
`route="unresolved"`. Malformed input/index configuration raises an error for the
caller to fix. Ground truth exists only in the evaluation layer.

## Scoring and calibration choices

The default score counts neighbors 2–10 within 25 km of the first, preserving the
existing agreement experiment's definition. It uses the filtered fresh arrays.
The complete candidate list is required; a short list escalates before scoring.

Additional features are top-1 similarity and one minus the top-1/top-2 **distance**
ratio. G3 concatenates three unit vectors, so squared Euclidean distance is
`6 - 2 * inner_product`. Dividing signed similarities would give a different and
potentially invalid ratio. Tied exact matches receive zero distance margin.
Scores outside the assumed norm range fail explicitly; approximate PQ scores
may need exact reranking and independent recalibration before serving use.

Optional learned workflow:

```bash
# Prepare a separately collected development dataset with the SAME index/filter
# specification first. Its photos/photographers must not occur in calibration/test.
python -m analysis.framework_draft fit --features data/draft-development-features.json \
  --error-km 25 --out data/draft-score.json
# Add --with-gev only for the optional tail-feature experiment (needs SciPy).
python -m analysis.framework_draft crossfit \
  --features data/draft-im2gps3k-features.json --model data/draft-score.json \
  --seed draft-2026-11-11 --alpha 0.10 --delta 0.05 --error-km 25 \
  --out data/draft-im2gps3k-learned-policy.json
```

Standardization and logistic weights are fitted on development only. Development
IDs and photographers are saved and excluded from later calibration/evaluation.
For MP16-Pro development queries, exclude their own photos and photographers
from retrieval. Obtaining those images and a representative development sample
is still outstanding. No development data or learned model is fabricated here.

The optional GEV fit uses at least 30 varying **incorrect development top-1
scores**. Its CDF is a tail-strength feature, not a correctness probability or
an implementation of OpenMax. Its suitability needs an ablation on real data.

Calibration uses a fixed grid: integer agreement counts, or 0–1 in steps of .05
for logistic scores. Every cutoff gets a one-sided exact binomial upper bound
with `delta / number_of_cutoffs`; both crossfit folds additionally split delta
in half. Choose the greatest coverage whose upper bound is at most alpha.
If none qualifies, escalate all. Empty accepted-set risk is `null`, not zero.
All cutoffs are checked because accepted-set error can recover after a failure.

This is a fixed-grid adaptation of the bound in Geifman and El-Yaniv (2017),
Lemma 3.1, using a union bound. It is not their binary-search SGR algorithm and
does not claim conformal risk control. Its justification requires a frozen score
and grid, IID calibration examples and the same deployment distribution.
Multiple photos by one photographer may violate the IID premise, even with
photographer-disjoint folds. Reports therefore set `guarantee_established=false`.
A cluster-aware bound or an agreed independent sampling design is still needed
before making the proposal's statistical guarantee. Selecting hyperparameters
from the held-out curves would also compromise the held-out evaluation.

## Transfer workloads and evaluation

`calibrate` has the same alpha/delta/error-distance flags as `crossfit` and produces
one policy on an explicitly supplied calibration dataset. This supports a separate
calibration/test split, or the proposed all-Im2GPS3k cutoff for YFCC4k. The latter
is still an open choice in Jay's record; the draft never selects it automatically.
Evaluation rejects calibration query/photographer reuse and requires
`--allow-transfer` when dataset IDs differ. Crossfit policies only apply to their
own frozen full query manifest. Transfer performance carries no risk guarantee.

For YFCC4k, use photographer column `3`; bind each of the three saved variants
with its actual `--input-filter` and prepare with the same desired filter. Each
variant needs an Im2GPS3k policy with matching filtering/specification; do not
rewrite an artifact to bypass the identity check. Evaluate all three with the
same model, distance thresholds and query set. The same-photographer removal is
the newer branch's headline condition. An OSV-5M sample can use this interface
after adapting its table to `IMG_ID`, photographer, `LAT`, `LON`; collection,
at-most-one-photo-per-drive sampling and the workload choice remain outstanding.

Reports contain accuracy at 1/25/100/200/750/1500/2500 km; retrieval coverage and
accepted-set error; unresolved/VLM failures; descriptive held-out risk-coverage
curves; p50/p95/mean latency; and costs for GeoCache, always-index, always-VLM and
the oracle that runs both paths and selects using truth. The oracle is an
evaluation upper bound. Its choice is never available to the serving router.

The paired evaluator invokes the VLM once per query (plus explicit retries).
An escalated call is reused as that query's always-VLM answer. For accepted queries,
the baseline call happens after the route decision. Failure cases stay in all
denominators and count as wrong; there is no fallback to a convenient zero coordinate.
Retry count and usage are retained. After a failed network attempt, full billed
token usage is unknown even if a retry succeeds.

Dollar rates are explicit options: `--cpu-rate`, `--embed-rate` and either
`--vlm-rate` (allocated-resource dollars per wall second) or both `--input-rate`
and `--output-rate` (dollars per million tokens). No current vendor price is
assumed. Wall timing is not active GPU-seconds. `--setup-cost-per-query` adds an
explicit amortized incremental retrieval/setup cost; its default zero is visible
in the report. Always-index excludes router cost. Oracle charges both paths.

Savings use paired cost sums, which handle query-dependent VLM cost. The reported
`h_star_constant_vlm_cost_reference` is overhead divided by always-VLM cost and
is only the constant-cost reference formula. Full-index build amortization,
server warm-up, queueing, shared GPU capacity, concurrency and batching need a
controlled PACE experiment. This draft measures a single-query workload and does
not claim that its paired timings equal separate fully isolated service runs.

## ANN experiments

```bash
python -m analysis.ann_benchmark \
  --index "$GC_DATA/g3/g3.index" --queries "$GC_SEARCH_OUTPUT/E_g3_im2gps3k.npy" \
  --kind hnsw --limit 100000 --hnsw-m 32 --ef-construction 100 \
  --search-values 32 64 128 --threads 16 \
  --out-index data/draft-hnsw-100k.index --out data/draft-hnsw-100k.json

python -m analysis.ann_benchmark \
  --index "$GC_DATA/g3/g3.index" --queries "$GC_SEARCH_OUTPUT/E_g3_im2gps3k.npy" \
  --kind ivfpq --limit 100000 --nlist 256 --pq-m 48 --nbits 8 \
  --train-size 50000 --search-values 4 16 64 --threads 16 \
  --out-index data/draft-ivfpq-100k.index --out data/draft-ivfpq-100k.json
```

Sweep 100k, 1M and full scale by changing/omitting `--limit`, using new output
names. A limit uses a **prefix** of the original index; this preserves row IDs but
is not representative sampling. Exact and ANN references use exactly the same
corpus and query vectors. IVF/PQ trains on sampled index vectors only. HNSW/IVF
seeds are recorded; threaded builds may still vary. An exact IndexFlatIP source
is required. The full source index remains resident even for a prefix experiment,
so PACE memory must cover it, the new index and training data.

The report records build/train time, recall@k, batch-amortized and single-query
latencies, serialized index bytes, exact-vector bytes and process peak RSS. The
RSS includes source/baseline indexes and training memory; it is not isolated ANN
resident memory. Serialized size is a storage proxy, not a claim about RSS. Near
ties can change set-overlap recall. These experiments do not establish geolocation
accuracy or calibrate the router for an approximate index.

## Validation and remaining work

Run `python -m unittest discover -s tests -v`. Existing ten cutoff tests remain
unchanged. New tests cover filtering, missing FAISS rows, signal calculations,
calibration against an independent beta-quantile oracle, split/leakage guards,
learned/GEV fitting, failure handling, costs, a full synthetic HTTP workflow and
small exact-reference ANN builds. See
`results/framework_draft_validation_2026-11-11.txt` for actual execution evidence.
The live adapter's exclusion-depth setup is tested with a substituted model loader;
no actual G3 model inference is claimed.

Remaining decisions/execution: approve the newer test-plan rulings and split
manifest; select confidence/sampling assumptions and transfer cutoff; select and
serve a VLM; collect independent learned-router development data if desired; run
real PACE baselines and workload/ANN sweeps; profile isolated memory and cost.
The encoder-selection agent remains deferred. No team ownership is assigned here.

Sources checked for implementation: existing repository files above; supplied
proposal pp. 2–4 and selective-classification paper section 3; [Geifman and
El-Yaniv, 2017](https://proceedings.neurips.cc/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html);
[FAISS HNSW](https://faiss.ai/cpp_api/struct/structfaiss_1_1IndexHNSWFlat.html),
[IVF-PQ](https://faiss.ai/cpp_api/struct/structfaiss_1_1IndexIVFPQ.html) and
[metric conventions](https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances);
[vLLM chat serving](https://docs.vllm.ai/en/latest/serving/online_serving/openai_compatible_server/)
and [multimodal inputs](https://docs.vllm.ai/en/stable/features/multimodal_inputs/).
No code from those libraries is reattributed to Pascal; the new adapter/workflow
code is AI-generated assistance requested by Pascal, using existing team components.
