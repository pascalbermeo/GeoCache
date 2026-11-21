# Task 5 GPU addendum: source and reproduction

The completed addendum measures exhaustive GPU search and parallel image
preparation. Read the [findings](../../../docs/findings/task5-gpu-addendum-2026-11-20.md)
and [result reproduction guide](../../../results/task5/gpu-addendum/README.md)
first. Regenerating those tables and plots uses the saved private evidence on
CPU; it does not require another PACE allocation or VLM inference.

## Public source and exact executed source

- [task5_gpu_measure.py](task5_gpu_measure.py) exposes the corrected numerical
  search, sampling, filtering/routing calls, parallel embedding measurement,
  telemetry and output logic.
- [task5_gpu_eligibility.py](task5_gpu_eligibility.py) checks matched VLM timing
  eligibility for every measured batch size and repeat using per-image identity
  and routing membership.
- [Source provenance](gpu-addendum-source-provenance.json) distinguishes the
  exact private executed hashes from these public, parameterized files.

The private archive retains the executed batch wrapper, generated Python,
historical CPU helper, source snapshots, private prerequisite manifest and
delivery runner. Those are the authoritative source records for the published
measurements. The public files are a privacy-preserving source representation;
their different hashes must not be described as hashes of the completed run.
Do not replace files inside the immutable private package: its checks would
correctly reject modified contents.

Only operational evidence locations and reference labels change in the public
representation. All 31 measurement functions/classes and seven eligibility
functions match their executed versions after the documented substitutions.
The fixed scientific constants are preserved, including the exact CPU-helper
hash, full corpus, FP32 arithmetic, 18 in-allocation correctness cases, sampling,
seven batch sizes, repeats, exclusion depths, frozen policies and tolerances.
No new GPU execution of the public representation is claimed.

## Private inputs and path bindings

Complete reproduction requires the original intact workspace and private
embedding, CPU-exact, matched-VLM, asset-staging and frozen Task 4 evidence.
It also requires the existing index, metadata, images, G3 checkpoint/source and
offline CLIP cache. Their locations and query records are intentionally not
published. Frozen records contain hash-bound paths: do not rewrite them or assume
an arbitrary moved workspace is equivalent.

For the public source, these locally supplied environment values identify paths
relative to the private workspace root:

| Variable | Private input |
|---|---|
| `GEO_TASK5_EXACT_RESULTS_REL` | Completed CPU-exact evidence directory |
| `GEO_TASK5_EMBED_RESULTS_REL` | Completed full-embedding evidence directory |
| `GEO_TASK5_ASSETS_RESULTS_REL` | Verified offline asset-staging receipts |
| `GEO_TASK5_IMAGES_REL` | Directory containing the two dataset image folders |
| `GEO_TASK5_VLM_RESULTS_REL` | Completed matched-VLM evidence directory |

The embedding binding must equal the unchanged CPU helper's `EMBED_REL`; its
pinned hash and other constants are still checked. Public output dictionary
labels `cpu_exact_reference` and `sequential_reference` replace operational run
suffixes. The archived completed outputs retain their original labels.

These extracted modules are **not a replacement submission/bootstrap package**.
Their executable entry point expects the source snapshots, CPU helper,
checksums and package receipt already staged by the recorded bootstrap, plus
its offline/cache/thread environment. Import resolution also requires the
eligibility companion and staged `code/` directory. The original execution uses
Python `-B` and its explicit `PYTHONPATH`; substituting `-I` would suppress
required import paths. Use the complete preserved runner for an exact historical
measurement reproduction rather than piecing together a new submission.

## Optional future hardware reproduction

No rerun is required to use or audit these completed results. If an independently
justified reproduction is needed, first obtain the verified private archive and
its SHA256 sidecar, verify the archive and payload manifest, and locate the saved
`package/delivery-runner.sh`. Keep operational input values private. For example,
after setting `GEO_TASK5_ROOT` and `GEO_TASK5_REFERENCE_RUN` locally:

```bash
bash "$GEO_TASK5_REFERENCE_RUN/package/delivery-runner.sh" check
```

Only after that check passes, supply the scheduler account and notification
address locally and use the runner's `submit` command:

```bash
bash "$GEO_TASK5_REFERENCE_RUN/package/delivery-runner.sh" submit --account "$GEO_SLURM_ACCOUNT" --mail-user "$GEO_SLURM_EMAIL"
```

The recorded request is one A40, four CPU cores, 64 GiB host RAM and a two-hour
cap, with `BEGIN,END,FAIL` notifications. The verified environment is Python
3.9.23, NumPy 1.26.4, FAISS CPU 1.13.0, Torch 2.1.1+cu121, Transformers 4.42.0,
pandas 2.3.3 and Pillow 11.3.0. Reuse it; do not apply older install instructions.
The runner's duplicate-submission guard intentionally prevents blind reuse of
the same package after a prior submission. A new justified run requires review
of that guard and a separate output location; do not delete prior receipts or
bypass the guard to obtain a repeat.

The search and embedding phases run separately. This does not measure combined
index/model/VLM residency or a live end-to-end serving system. Preserve all
startup/hash/load boundaries and distinguish allocated resource time from active
compute. Reconcile fresh CPU, GPU and frozen Task 4 predictions separately;
matching one comparison cannot establish another's accuracy.

## Checks on the publication source

From the repository root:

```bash
python -m unittest discover -s tests -p 'test_task5_gpu*.py'
```

The suite contains eight NumPy-shim search/loader checks, 15 synthetic
matched-membership checks and two optional private-source AST parity checks.
All 25 passed during preparation with the private source references supplied.
The two parity checks otherwise report skips, not passes. Set
`GEO_TASK5_EXECUTED_MEASUREMENT` and `GEO_TASK5_EXECUTED_ELIGIBILITY` locally to
the retained executed Python files to enable them. These checks do not import
Torch, run CUDA, fit a router or rerun inference. Python 3.9 grammar also passed.

Raw scheduler output, archives, manifests containing private paths, per-photo
records and contact/account values stay private. Publish only the reviewed
scientific aggregates, minimal settings, code and redacted documentation.
