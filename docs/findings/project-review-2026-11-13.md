# GeoCache framework and status review — November 13, 2026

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
