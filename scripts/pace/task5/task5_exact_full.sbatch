#!/usr/bin/env bash
#SBATCH --job-name=geocache-task5-exact-full
#SBATCH --partition=coc-cpu
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#SBATCH --output=task5-exact-full-%j.out
#SBATCH --mail-type=BEGIN,END,FAIL

# CPU-only full-corpus exact references and historical filtering/router timings.
# Supply private account/email through sbatch command-line options.
# 64G/eight hours are unverified budgets, not demonstrated full-run requirements.
# Preserve partial results and inspect any failure before rerunning.
if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    echo "Submit with sbatch; do not source this file."
    return 1
fi
if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "Submit with sbatch and your private account/email options."
    exit 1
fi
set -euo pipefail
umask 077
GEO_T5_ROOT="${GEO_TASK5_ROOT:-$HOME/scratch/geocache}"
GEO_T5_BASE=e491aaf5a466e613f0843c33d5b276bd1029dbb8
# BEGIN TASK5 SOURCE RESOLUTION
# Preserve the historical content reference; a verified HEAD can supply identical
# blobs after branch deletion or a squash merge. Never read mutable working files.
GEO_T5_SOURCE_REFERENCE="$GEO_T5_BASE"
GEO_T5_SOURCE_BLOBS=(
    '27500b39c5a99f18ba11b75ab02cd64ca7e86e71 geocache/__init__.py'
    'a629cd54a373f5141ba208cd8928b2723dc47980 geocache/contracts.py'
    '2a7759d688cc9233341eb3bef2f8ee98f41ac77c geocache/index/__init__.py'
    '72ce1d649a6903847055309de9c982567fc3bde4 geocache/index/g3_search.py'
    '0ffcec622e89214884618fbe32b96afc86e909c9 geocache/index/results.py'
    '5f19c48dbfd9bb468c426a9d0d93f1e2aa8e0a74 geocache/router/__init__.py'
    'ef54b8fd49d506fd5eafde8cf93ad6813337aa11 geocache/router/calibration.py'
    '15dc333f6ea21e6c01549f079872bf5785a77f73 geocache/router/scoring.py'
    '181d78d266722bf0c3713b44529adc15003a30cf geocache/router/signals.py'
)
if ! git -C "$GEO_T5_ROOT/code" cat-file -e "${GEO_T5_BASE}^{commit}" 2>/dev/null; then
    GEO_T5_BASE=HEAD
fi
GEO_T5_BASE=$(git -C "$GEO_T5_ROOT/code" rev-parse --verify "${GEO_T5_BASE}^{commit}")
if [[ ! "$GEO_T5_BASE" =~ ^[0-9a-f]{40}$ ]]; then
    echo "STOP: source materialization requires a full commit SHA." >&2
    exit 1
fi
for GEO_T5_SOURCE_ITEM in "${GEO_T5_SOURCE_BLOBS[@]}"; do
    GEO_T5_SOURCE_BLOB="${GEO_T5_SOURCE_ITEM%% *}"
    GEO_T5_SOURCE_PATH="${GEO_T5_SOURCE_ITEM#* }"
    if ! GEO_T5_SOURCE_ACTUAL=$(git -C "$GEO_T5_ROOT/code" rev-parse --verify "${GEO_T5_BASE}:${GEO_T5_SOURCE_PATH}" 2>/dev/null) ||
            [[ "$GEO_T5_SOURCE_ACTUAL" != "$GEO_T5_SOURCE_BLOB" ]]; then
        echo "STOP: source blob differs or is missing: $GEO_T5_SOURCE_PATH" >&2
        exit 1
    fi
done
# END TASK5 SOURCE RESOLUTION

# BEGIN TASK5 SOURCE RECEIPT
# Historical collectors do not include this supplemental future-run receipt;
# preserve it separately with the private evidence. Never overwrite a prior file.
geocache_task5_source_receipt() (
    set -o noclobber
    {
        printf '{\n  "content_reference_commit": "%s",\n' "$GEO_T5_SOURCE_REFERENCE"
        printf '  "materialization_commit": "%s",\n' "$GEO_T5_BASE"
        printf '  "source_content_equivalent": true,\n  "expected_git_blob_sha1": {\n'
        GEO_T5_SOURCE_SEPARATOR=""
        for GEO_T5_SOURCE_ITEM in "${GEO_T5_SOURCE_BLOBS[@]}"; do
            printf '%s    "%s": "%s"' "$GEO_T5_SOURCE_SEPARATOR" "${GEO_T5_SOURCE_ITEM#* }" "${GEO_T5_SOURCE_ITEM%% *}"
            GEO_T5_SOURCE_SEPARATOR=$',\n'
        done
        printf '\n  }\n}\n'
    } > "$GEO_T5_OUT/source-materialization.json"
)
# END TASK5 SOURCE RECEIPT
GEO_T5_OUT="$GEO_T5_ROOT/results/task5/exact-full-${SLURM_JOB_ID}"
GEO_T5_PYTHON="$GEO_T5_ROOT/env/bin/python"
test -x "$GEO_T5_PYTHON"
test -f "$GEO_T5_ROOT/results/task5/embed-full-7162800/completed.txt"
mkdir "$GEO_T5_OUT"
geocache_task5_source_receipt
trap 'status=$?; echo "FULL EXACT STOPPED: preserve partial outputs and inspect private terminal errors"; exit "$status"' ERR
mkdir -p "$GEO_T5_OUT/code/geocache/index" "$GEO_T5_OUT/code/geocache/router"
cp "$0" "$GEO_T5_OUT/submitted.sbatch"
for file in geocache/__init__.py geocache/contracts.py geocache/index/__init__.py geocache/index/results.py geocache/router/__init__.py geocache/router/calibration.py geocache/router/scoring.py geocache/router/signals.py; do
    git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:$file" > "$GEO_T5_OUT/code/$file"
done
git -C "$GEO_T5_ROOT/code" show "$GEO_T5_BASE:geocache/index/g3_search.py" > "$GEO_T5_OUT/g3_search_snapshot.py"
export PYTHONPATH="$GEO_T5_OUT/code" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONHOME
export OMP_NUM_THREADS=16 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cat > "$GEO_T5_OUT/task5_exact_full.py" <<'EXACT_PY'
"""Full-corpus CPU exact references and historical filtering/router timings.

Uses saved G3 query vectors, never loads an embedding model, and never fits a
router. Reconciliation with frozen Task 4 evidence is reported independently of
measurement completion. Group amortization is not concurrent request latency.
"""
import ast
from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time

import numpy as np
import pandas as pd

from geocache.contracts import RetrievalSpec, fingerprint
from geocache.index.results import Metadata, load_queries
from geocache.router.calibration import photographer_folds
from geocache.router.scoring import ScoreModel
from geocache.router.signals import trust_signals

SOURCE_COMMIT = "e491aaf5a466e613f0843c33d5b276bd1029dbb8"
INDEX_SHA = "e93b979c68091d1820b3713cc0d6bc842524def6841de7621dea7464258e8861"
METADATA_SHA = "9c53a91992f7d2d25dd079d36e0317d310b51cb475b52e77ad842c30090ea3cb"
INDEX_ROWS, DIMENSION, TOP_K = 4122119, 2304, 20
INDEX_BYTES = 37989448749
THREADS, SEED, SAMPLE_COUNT = 16, 20261118, 512
BATCH_SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}
WARMUPS, REFERENCE_BATCH = 2, 64
ATOL, RTOL = 5e-5, 1e-4
EMBED_REL = "results/task5/embed-full-7162800"
CONFIG = {
    "im2gps3k": {
        "count": 2997, "depth": 20, "author_column": "AUTHOR", "retrieval_count": 574,
        "array_sha256": "aaeb413a12a5f802bd966409203b1232d7fdc53bf5fbd8a85dce68cef0128c64",
        "selection_sha256": "6320e944ad8bb0201edfbc1b49c1c6608815b8342bf844fa19c84ae7f3a1ba3d",
        "query_sha256": "0f243d1e23cbb4ab8f0a83fa045ebae642dac2458fb94a1540db6f5f5588031d",
        "features": "results/task4/prepare-7146768/im2gps3k-features.json",
        "features_sha256": "6d1a6af04d203b4290eab176efe77782d0fcf042842e0b35d8c0b97c8cd39277",
        "binding_sha256": "6318b2af54fe8ae5684b03b5a4be8afa1175e84e815da4a579f498cc608a5525",
        "policy": "results/task4/calibrate-7147078/im2gps3k-crossfit-policy.json",
        "policy_sha256": "41648a008e8854aed8377516d57a9249311054e97eb09d693c14db483a8792ba",
        "records": "results/task4/full-im2gps3k-7152616/results/evaluation/records.jsonl",
        "records_sha256": "8e960f2cdcef5b28dbfb72d807e98d6e1b4f855fb82267b88670dd3948c4fc92",
    },
    "yfcc4k": {
        "count": 4536, "depth": 220, "author_column": "3", "retrieval_count": 391,
        "array_sha256": "6bf74c5a2a32f995c2012531d53f39d9d328a55cfcb83ad086f3b8fa05b3632e",
        "selection_sha256": "5ad259557a27e88adcfb3fab7670e9b1f7c19ae43357932680c733636d1118b1",
        "query_sha256": "7de78c5d013d99eefa2a970707942166d08f96b4f9da403b8c3c5cab33228d32",
        "features": "results/task4/prepare-7146768/yfcc4k_photographer_removed-features.json",
        "features_sha256": "1c2f7c30cdcc97d1db4cb12469a129515a6ed55727275060a58c390541b7671c",
        "binding_sha256": "d8f92e8cd9e21b826e7678eadeedd708f1cc632410ea02895dcc45af2b728bee",
        "policy": "results/task4/calibrate-7147078/yfcc4k-photographer-transfer-policy.json",
        "policy_sha256": "dad85fae29acc5664f393b26067b07364389bc94aae51e5a2cd4e2469a3c910b",
        "records": "results/task4/full-yfcc4k_photographer_removed-7152619/results/evaluation/records.jsonl",
        "records_sha256": "8053570dd2b734bd3539f867037a239a35c03b1ee72275bc80dba46842fa2cb0",
    },
}
PHASES = ("search_s", "exclusion_s", "metadata_s", "signals_s", "score_s", "route_s")


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def append_json(path, value):
    with Path(path).open("a") as stream:
        stream.write(json.dumps(value, allow_nan=False) + "\n")


def save_npz(path, **arrays):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **arrays)


def memory():
    rss = next(int(line.split()[1]) * 1024 for line in
               Path("/proc/self/status").read_text().splitlines() if line.startswith("VmRSS:"))
    return {"rss_bytes": rss, "process_lifetime_peak_rss_bytes":
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "process_cpu_s": time.process_time()}


def checked(root, value):
    path = Path(value)
    path = (root / path if not path.is_absolute() else path).resolve(strict=True)
    try:
        path.relative_to(root.resolve())
    except ValueError:
        raise ValueError("Frozen source path is outside the project root") from None
    return path


def verify_hash(path, expected, label):
    if digest(path) != expected:
        raise ValueError("Frozen input checksum differs: " + label)


def validate_vectors(vectors, rows):
    if vectors.shape != (rows, DIMENSION) or vectors.dtype != np.float32 or not np.isfinite(vectors).all():
        raise ValueError("Full E shape, dtype or finite-value check failed")
    norms = np.linalg.norm(vectors.reshape(rows, 3, DIMENSION // 3), axis=2)
    error = float(np.max(np.abs(norms - 1)))
    if error > ATOL:
        raise ValueError("Full E three-block unit norms differ")
    return error


def timing_rows(dataset, names, count=None):
    count = SAMPLE_COUNT if count is None else count
    if not 0 < count <= len(names):
        raise ValueError("Invalid timing sample size")
    def key(row):
        value = str(SEED) + "\n" + dataset + "\n" + names[row]
        return hashlib.sha256(value.encode()).hexdigest(), names[row]
    return sorted(range(len(names)), key=key)[:count]


def condition_plan():
    plan = []
    base = [(dataset, size) for size in BATCH_SIZES for dataset in CONFIG]
    for repeat in range(max(REPEATS.values())):
        rotated = base[repeat % len(base):] + base[:repeat % len(base)]
        if repeat % 2:
            rotated.reverse()
        for dataset, size in rotated:
            if repeat < REPEATS[size]:
                plan.append({"condition_id": len(plan), "dataset": dataset,
                             "batch_size": size, "repeat": repeat})
    return plan


def load_historical(path):
    """Compile only four pinned pure helpers; no Torch/G3 import or model load."""
    wanted = {"photo_id", "exclusion_depth", "keep_first", "exclude"}
    parsed = ast.parse(Path(path).read_text())
    nodes = [node for node in parsed.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    if {node.name for node in nodes} != wanted:
        raise ValueError("Pinned exclusion helpers are incomplete")
    module = ast.Module(body=nodes, type_ignores=[])
    namespace = {"np": np, "pd": pd, "os": os, "TOP_K": TOP_K}
    exec(compile(ast.fix_missing_locations(module), "pinned_g3_exclusion", "exec"), namespace)
    return {name: namespace[name] for name in wanted}


def prepare_inputs(root, out, config=None):
    config = CONFIG if config is None else config
    embed = root / EMBED_REL
    summary = read_json(embed / "summary.json")
    if summary.get("status") != "passed" or not (embed / "completed.txt").is_file():
        raise ValueError("Full embedding completion evidence is missing")
    datasets, identities, calibration_artifact = {}, {}, None
    for dataset, source in config.items():
        base = embed / dataset
        for name, path in (("array", base / ("E_g3_" + dataset + ".npy")),
                           ("selection", base / "selection.json"),
                           ("features", root / source["features"]),
                           ("policy", root / source["policy"]),
                           ("records", root / source["records"])):
            verify_hash(path, source[name + "_sha256"], dataset + ":" + name)
        generation, selection = read_json(base / "generation.json"), read_json(base / "selection.json")
        if (generation != summary["generation"][dataset] or generation.get("status") != "passed"
                or generation["array_sha256"] != source["array_sha256"]
                or generation["selection_sha256"] != source["selection_sha256"]
                or generation["array"] != "E_g3_" + dataset + ".npy"
                or generation["rows"] != source["count"] or generation["dimension"] != DIMENSION
                or generation["dtype"] != "float32"
                or generation["array_bytes"] != (base / ("E_g3_" + dataset + ".npy")).stat().st_size):
            raise ValueError("Embedding generation receipt differs from audited summary")
        vectors = np.load(base / ("E_g3_" + dataset + ".npy"), mmap_mode="r", allow_pickle=False)
        norm_error = validate_vectors(vectors, source["count"])
        feature = read_json(root / source["features"])
        artifact_id = feature.pop("artifact_id")
        if fingerprint(feature) != artifact_id or feature["dataset"] != dataset:
            raise ValueError("Frozen feature artifact fingerprint differs")
        if dataset == "im2gps3k":
            calibration_artifact = artifact_id
        spec = RetrievalSpec(**feature["spec"])
        if (spec.filter_policy, spec.top_k, spec.agreement_k, spec.radius_km, spec.norm_squared) != ("photographer", 20, 10, 25, 3):
            raise ValueError("Frozen primary retrieval specification changed")
        paths = {name: checked(root, feature["source"][name]) for name in
                 ("binding", "metadata", "scores", "rows", "query_csv")}
        verify_hash(paths["binding"], source["binding_sha256"], dataset + ":binding")
        binding = read_json(paths["binding"])
        if (binding["sha256"]["metadata"] != METADATA_SHA
                or binding["sha256"]["queries"] != source["query_sha256"]
                or paths["metadata"] != (root / "data/mp16pro/metadata/MP16_Pro_filtered.csv").resolve()):
            raise ValueError("Frozen metadata/query binding changed")
        if fingerprint({"declared_index": binding["index_id"], **{key: binding["sha256"].get(key)
                        for key in ("metadata", "index", "checkpoint")}}) != spec.index_id:
            raise ValueError("Frozen resource identity changed")
        for label, name in (("scores", "scores"), ("rows", "rows"), ("queries", "query_csv")):
            verify_hash(paths[name], binding["sha256"][label], dataset + ":" + label)
        queries, _ = load_queries(paths["query_csv"], source["author_column"])
        names = [query.query_id for query in queries]
        if (len(names) != source["count"] or binding["query_ids"] != names
                or selection["query_ids"] != names
                or selection["manifest_sha256"] != source["query_sha256"]):
            raise ValueError("Full E/query/frozen binding order differs")
        selected = timing_rows(dataset, names)
        if selection["timing_rows"] != selected or selection["seed"] != SEED:
            raise ValueError("Embedding timing sample differs")
        policy = read_json(root / source["policy"])
        if policy["spec"] != asdict(spec) or policy["source_artifact"] != calibration_artifact:
            raise ValueError("Frozen policy and feature artifact differ")
        model = ScoreModel(policy["model"])
        if model.payload["kind"] != "agreement" or model.payload["spec_id"] != spec.identity:
            raise ValueError("Frozen score model differs")
        if dataset == "im2gps3k":
            assignments = photographer_folds(queries, policy["seed"])
            if policy["mode"] != "crossfit" or assignments != policy["assignments"] or policy["seed"] != "im2gps3k-split-2026-11-13":
                raise ValueError("Frozen crossfit assignment differs")
            policies = [policy["policies"][str(assignments[q.query_id])] for q in queries]
            if [policy["policies"][str(i)]["threshold"] for i in (0, 1)] != [7.0, 8.0]:
                raise ValueError("Frozen crossfit cutoffs differ")
        else:
            if policy["mode"] != "single" or policy["policy"]["threshold"] != 7.0:
                raise ValueError("Frozen transfer cutoff differs")
            policies = [policy["policy"]] * len(queries)
        frozen = [json.loads(line) for line in (root / source["records"]).read_text().splitlines()]
        if len(frozen) != len(queries):
            raise ValueError("Frozen record count differs")
        for query, cutoff, record in zip(queries, policies, frozen):
            if (record["query_id"] != query.query_id or record["photographer"] != query.photographer
                    or record["dataset"] != dataset or record["policy_id"] != fingerprint(cutoff)
                    or record["spec_id"] != spec.identity or record["model_id"] != model.identity
                    or record["threshold"] != cutoff["threshold"]):
                raise ValueError("Frozen routing identity/order differs")
        if sum(r["route"] == "retrieval" for r in frozen) != source["retrieval_count"]:
            raise ValueError("Frozen full-dataset route count differs")
        old_scores = np.load(paths["scores"], mmap_mode="r", allow_pickle=False)
        old_rows = np.load(paths["rows"], mmap_mode="r", allow_pickle=False)
        if old_scores.shape != (len(queries), TOP_K) or old_rows.shape != old_scores.shape:
            raise ValueError("Frozen D/I shape differs")
        datasets[dataset] = {"dataset": dataset, "queries": queries, "vectors": vectors,
            "depth": source["depth"], "spec": spec, "model": model,
            "thresholds": [p["threshold"] for p in policies], "timing_rows": selected,
            "frozen_scores": old_scores, "frozen_rows": old_rows, "frozen_records": frozen}
        identities[dataset] = {"array_sha256": source["array_sha256"],
            "selection_sha256": source["selection_sha256"], "query_sha256": source["query_sha256"],
            "features_sha256": source["features_sha256"], "policy_sha256": source["policy_sha256"],
            "records_sha256": source["records_sha256"], "binding_sha256": source["binding_sha256"],
            "rows": len(queries), "dimension": DIMENSION, "max_block_norm_error": norm_error,
            "query_ids": names, "timing_rows": selected, "spec": asdict(spec),
            "scope": "Frozen identity retained only for reconciliation; fresh index/E provenance recorded separately"}
    write_json(out / "inputs.json", {"datasets": identities, "source_commit": SOURCE_COMMIT,
        "full_index_sha256": INDEX_SHA, "metadata_sha256": METADATA_SHA,
        "embedding_job": "7162800", "measurement_source_sha256": digest(__file__)})
    return datasets


def measure_batch(index, metadata, data, positions, historical):
    queries = [data["queries"][i] for i in positions]
    vectors = np.ascontiguousarray(data["vectors"][positions], dtype=np.float32)
    ids = np.asarray([q.photo_id for q in queries], dtype=object)
    authors = np.asarray([q.photographer for q in queries], dtype=object)
    phases = {key: 0.0 for key in PHASES}
    cpu_start, start = time.process_time(), time.perf_counter()
    deep_scores, deep_rows = index.search(vectors, data["depth"])
    phases["search_s"] = time.perf_counter() - start
    # Exact IndexFlatIP on a complete corpus must not produce sentinel rows.
    if (deep_rows.shape != (len(positions), data["depth"]) or np.any(deep_rows < 0)
            or np.any(deep_rows >= len(metadata)) or not np.isfinite(deep_scores).all()):
        raise ValueError("Invalid exact neighbors; do not index metadata with sentinel IDs")
    before = time.perf_counter()
    variants, own, same = historical["exclude"](deep_scores, deep_rows, ids, authors,
                                               metadata.photo_ids, metadata.photographers)
    phases["exclusion_s"] = time.perf_counter() - before
    scores, rows = variants["same photographer removed"]
    records = []
    for local, (position, query) in enumerate(zip(positions, queries)):
        before = time.perf_counter()
        candidates, filtering = metadata.candidates(scores[local], rows[local], query, data["spec"])
        phases["metadata_s"] += time.perf_counter() - before
        before = time.perf_counter()
        signals = trust_signals(candidates, data["spec"], data["model"].gev) if filtering["complete"] else None
        phases["signals_s"] += time.perf_counter() - before
        before = time.perf_counter()
        score = data["model"].score(signals) if signals is not None else None
        phases["score_s"] += time.perf_counter() - before
        before = time.perf_counter()
        cutoff = data["thresholds"][position]
        route = "retrieval" if score is not None and cutoff is not None and score >= cutoff else "vlm"
        phases["route_s"] += time.perf_counter() - before
        records.append({"manifest_row": int(position), "query_id": query.query_id,
            "score": score, "threshold": cutoff, "route": route, "signals": signals,
            "retrieval": list(candidates[0].gps) if candidates else None,
            "filtering": filtering, "deep_own_exclusions": int(own[local].sum()),
            "deep_photographer_exclusions": int((own[local] | same[local]).sum())})
    wall = time.perf_counter() - start
    record = {"count": len(positions), "depth": data["depth"], **phases,
        "batch_wall_s": wall, "process_cpu_s": time.process_time() - cpu_start,
        "other_instrumented_group_s": wall - sum(phases.values()),
        "amortized_batch_wall_s_per_query": wall / len(positions)}
    return record, {"deep_scores": deep_scores, "deep_rows": deep_rows,
                    "scores": scores, "rows": rows, "variants": variants, "records": records}


def compare_frozen(data, outputs):
    mismatches, max_score_difference = [], 0.0
    for i, record in enumerate(outputs["records"]):
        position = record["manifest_row"]
        old = data["frozen_records"][position]
        difference = float(np.max(np.abs(outputs["scores"][i] - data["frozen_scores"][position])))
        max_score_difference = max(max_score_difference, difference)
        reasons = []
        if not np.array_equal(outputs["rows"][i], data["frozen_rows"][position]):
            reasons.append("ordered_neighbor_ids")
        if not np.allclose(outputs["scores"][i], data["frozen_scores"][position], atol=ATOL, rtol=RTOL):
            reasons.append("neighbor_scores")
        for key in ("score", "threshold", "route"):
            if record[key] != old[key]:
                reasons.append(key)
        if record["retrieval"] != old["predictions"]["retrieval"]:
            reasons.append("retrieval_coordinates")
        old_signals = old["features"]
        if (record["signals"] is None) != (old_signals is None):
            reasons.append("signals_missing")
        elif old_signals is not None:
            for key, value in record["signals"].items():
                expected = old_signals[key]
                if ((value is None) != (expected is None) or (value is not None and
                        not math.isclose(value, expected, abs_tol=ATOL, rel_tol=RTOL))):
                    reasons.append("signal_" + key)
        if reasons:
            mismatches.append({"manifest_row": position, "query_id": record["query_id"],
                "reasons": reasons, "neighbor_score_max_abs_difference": difference,
                "fresh_score": record["score"], "frozen_score": old["score"],
                "fresh_route": record["route"], "frozen_route": old["route"],
                "fresh_last_kept_gap": float(outputs["scores"][i, -2] - outputs["scores"][i, -1]),
                "fresh_adjacent_near_ties_within_kept": int(np.sum(np.abs(np.diff(outputs["scores"][i])) <= ATOL))})
    return {"queries": len(outputs["records"]), "mismatch_queries": len(mismatches),
            "max_neighbor_score_abs_difference": max_score_difference, "mismatches": mismatches,
            "status": "matched" if not mismatches else "mismatch",
            "note": "Ordered IDs are strict; floating scores/features use recorded tolerance. Ties are not silently waived."}


def summarize(rows):
    n = sum(r["count"] for r in rows)
    wall = sum(r["batch_wall_s"] for r in rows)
    return {"batches": len(rows), "queries": n, "sum_batch_wall_s": wall,
        "queries_per_s": n / wall, "amortized_batch_wall_s_per_query": wall / n,
        "batch_wall_p50_s": float(np.percentile([r["batch_wall_s"] for r in rows], 50)),
        "batch_wall_p95_s": float(np.percentile([r["batch_wall_s"] for r in rows], 95)),
        "phase_sums": {key: sum(r[key] for r in rows) for key in PHASES},
        "process_cpu_s": sum(r["process_cpu_s"] for r in rows)}


def run_measurements(index, metadata, datasets, historical, out):
    reconciliations = {}
    for name, data in datasets.items():
        folder = out / name
        folder.mkdir()
        references = {key: [] for key in ("deep_scores", "deep_rows", "scores", "rows", "records")}
        variant_chunks = {name: ([], []) for name in ("as returned", "own photo removed", "same photographer removed")}
        for first in range(0, len(data["queries"]), REFERENCE_BATCH):
            positions = list(range(first, min(first + REFERENCE_BATCH, len(data["queries"]))))
            record, output = measure_batch(index, metadata, data, positions, historical)
            append_json(folder / "reference-batches.jsonl", {"offset": first, **record})
            save_npz(folder / ("reference-batch-%05d.npz" % first),
                     manifest_rows=np.asarray(positions), **{key: output[key]
                         for key in ("deep_scores", "deep_rows", "scores", "rows")})
            for key in references:
                references[key].extend(output[key])
            for variant, (scores, rows) in output["variants"].items():
                variant_chunks[variant][0].extend(scores)
                variant_chunks[variant][1].extend(rows)
        packed = {key: np.asarray(value) for key, value in references.items() if key != "records"}
        save_npz(folder / "full-reference.npz", **packed)
        save_npz(folder / "full-filter-variants.npz", **{
            ("unfiltered", "own", "photographer")[i] + "_" + kind: np.asarray(values[j])
            for i, (name, values) in enumerate(variant_chunks.items()) for j, kind in enumerate(("scores", "rows"))})
        for record in references["records"]:
            append_json(folder / "fresh-records.jsonl", record)
        reconciliation = compare_frozen(data, {**packed, "records": references["records"]})
        write_json(folder / "reconciliation.json", reconciliation)
        reconciliations[name] = {k: v for k, v in reconciliation.items() if k != "mismatches"}
        write_json(folder / "reference.json", {"query_ids": [q.query_id for q in data["queries"]],
            "depth": data["depth"], "reference_generation_batch": REFERENCE_BATCH,
            "files": {p.name: {"sha256": digest(p), "bytes": p.stat().st_size}
                      for p in (folder / "full-reference.npz", folder / "full-filter-variants.npz")}})
    reports, shape_refs = [], {}
    for condition in condition_plan():
        data = datasets[condition["dataset"]]
        folder, size = out / data["dataset"], condition["batch_size"]
        selected = data["timing_rows"]
        for warm in range(WARMUPS):
            positions = selected[warm * size:(warm + 1) * size]
            if not positions:
                positions = selected[:size]
            record, _ = measure_batch(index, metadata, data, positions, historical)
            append_json(folder / "warmups.jsonl", {**condition, "warmup": warm, **record})
        rows, shapes = [], {key: [] for key in ("deep_scores", "deep_rows", "scores", "rows")}
        discrepancies, frozen_mismatches = 0, 0
        key = (data["dataset"], size)
        for first in range(0, len(selected), size):
            positions = selected[first:first + size]
            record, output = measure_batch(index, metadata, data, positions, historical)
            if key in shape_refs:
                prior = shape_refs[key]
                if (not np.array_equal(output["deep_rows"], prior["deep_rows"][first:first + len(positions)])
                        or not np.allclose(output["deep_scores"], prior["deep_scores"][first:first + len(positions)], atol=ATOL, rtol=RTOL)):
                    discrepancies += 1
            for field in shapes:
                shapes[field].extend(output[field])
            reconciliation = compare_frozen(data, output)
            frozen_mismatches += reconciliation["mismatch_queries"]
            if reconciliation["mismatches"]:
                append_json(folder / "sample-reconciliation-mismatches.jsonl", {
                    **condition, "sample_offset": first, **reconciliation})
            append_json(folder / "batches.jsonl", {**condition, "sample_offset": first,
                "manifest_rows": positions, "full_batch": len(positions) == size, **record})
            rows.append(record)
        arrays = {key: np.asarray(value) for key, value in shapes.items()}
        if key not in shape_refs:
            shape_refs[key] = arrays
            save_npz(folder / ("sample-reference-b%d.npz" % size), manifest_rows=np.asarray(selected), **arrays)
        result = {**condition, **summarize(rows), "repeated_shape_mismatch_batches": discrepancies,
                  "frozen_mismatch_queries": frozen_mismatches,
                  "memory": memory()}
        append_json(out / "conditions.jsonl", result)
        reports.append(result)
        print("EXACT CONDITION", condition["condition_id"], data["dataset"], size,
              "queries", result["queries"], flush=True)
    summary = {"measurement_complete": True, "conditions": reports,
        "reconciliation": reconciliations,
        "frozen_coverage_applicable": (all(r["status"] == "matched" for r in reconciliations.values())
            and not any(r["frozen_mismatch_queries"] or r["repeated_shape_mismatch_batches"] for r in reports)),
        "reconciliation_scope": "All queries at reference batch64; every measured batch shape/repeat on the fixed512-query sample per dataset only",
        "repeated_shape_consistent": not any(r["repeated_shape_mismatch_batches"] for r in reports),
        "memory_end": memory(), "limits": [
            "Full corpus exact references; no ANN or new calibrated geolocation accuracy claim",
            "Group timings include sequential per-query Python work; amortization is not concurrent request latency",
            "Query slicing/preparation, record writes, preflight/provenance validation, full hashes and startup are outside group timers",
            "Historical exclusion computes unfiltered, own-removed and photographer-removed outputs; downstream uses primary photographer-removed top20",
            "Metadata candidates receives already-filtered top20, matching Task4 downstream; deep exclusion is timed separately",
            "The group wall includes output assembly/validation and instrumentation overhead not assigned to inner phase timers",
            "Full references use batch64; selected shape-specific exact references retain batch-related arithmetic/tie differences",
            "Frozen identity is retained for comparison, not a recalibration or authorization to transfer guarantees",
            "RSS is current/process lifetime peak and includes exact index, metadata, inputs and outputs; sampled before metadata separately",
            "CPU process time and wall/allocation time remain distinct; no unspecified mixed CPU/GPU cost"]}
    write_json(out / "summary.json", summary)
    return summary


def main(root, out):
    import faiss
    if (sys.version_info[:2] != (3, 9) or Path(sys.prefix).resolve() != (root / "env").resolve()
            or faiss.__version__ != "1.13.0" or np.__version__ != "1.26.4" or pd.__version__ != "2.3.3"):
        raise ValueError("Use the verified Python3.9 FAISS1.13.0 NumPy1.26.4 environment")
    allocated_cpus, allocated_memory_mib = int(os.environ.get("SLURM_CPUS_PER_TASK", "0")), int(os.environ.get("SLURM_MEM_PER_NODE", "0"))
    if allocated_cpus != THREADS or allocated_memory_mib < 64 * 1024:
        raise ValueError("Expected 16 allocated CPUs and at least64GiB host memory")
    if (out / "inputs.json").exists() or (out / "summary.json").exists():
        raise FileExistsError("Existing full exact output; preserve before retrying")
    started = time.perf_counter()
    datasets = prepare_inputs(root, out)
    verify_hash(out / "g3_search_snapshot.py", "595caada21d5b7b4e6d0cea7b59f8ab232713b1d80a84880a918720f5d7124d2", "historical exclusion source")
    historical = load_historical(out / "g3_search_snapshot.py")
    faiss.omp_set_num_threads(THREADS)
    write_json(out / "runtime.json", {"python": sys.version.split()[0], "faiss": faiss.__version__,
        "numpy": np.__version__, "pandas": pd.__version__, "faiss_threads": faiss.omp_get_max_threads(),
        "cpu_model": next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                           if line.startswith("model name")), "unknown"), "architecture": platform.machine(),
        "requested_cpu_cores": THREADS, "available_cpu_count": len(os.sched_getaffinity(0)),
        "allocated_cpu_cores": allocated_cpus, "allocated_host_memory_mib": allocated_memory_mib,
        "blas_threads": 1, "gpu_used": False, "source_commit": SOURCE_COMMIT,
        "exclusion_source_sha256": digest(out / "g3_search_snapshot.py"),
        "source_hashes": {str(p.relative_to(out / "code")): digest(p) for p in sorted((out / "code").rglob("*.py"))}})
    index_path = root / "data/g3/g3.index"
    if index_path.stat().st_size != INDEX_BYTES:
        raise ValueError("Unexpected full exact index size")
    metadata_path = root / "data/mp16pro/metadata/MP16_Pro_filtered.csv"
    before = time.perf_counter()
    verify_hash(metadata_path, METADATA_SHA, "full index metadata")
    metadata_hash_s = time.perf_counter() - before
    before = time.perf_counter()
    verify_hash(index_path, INDEX_SHA, "full exact index")
    hash_wall = time.perf_counter() - before
    before_memory, before = memory(), time.perf_counter()
    index = faiss.read_index(str(index_path))
    load_wall = time.perf_counter() - before
    if not isinstance(index, faiss.IndexFlatIP) or index.ntotal != INDEX_ROWS or index.d != DIMENSION or index.metric_type != faiss.METRIC_INNER_PRODUCT:
        raise ValueError("Expected full original IndexFlatIP corpus")
    write_json(out / "index-load.json", {"sha256": INDEX_SHA, "serialized_bytes": index_path.stat().st_size,
        "index_hash_wall_s": hash_wall, "load_wall_s": load_wall,
        "memory_before_load": before_memory, "memory_after_load_before_metadata": memory(),
        "load_cache_state": "Full index hash scan precedes timed read; not a cold-storage load",
        "memory_scope": "Process includes imports, small E/frozen inputs and one exact index; no metadata or second source copy"})
    before = time.perf_counter()
    metadata = Metadata.from_csv(metadata_path)
    metadata_load_s = time.perf_counter() - before
    if len(metadata) != INDEX_ROWS:
        raise ValueError("Metadata count differs from exact corpus")
    for dataset, data in datasets.items():
        depth = historical["exclusion_depth"](
            [q.photo_id for q in data["queries"]], [q.photographer for q in data["queries"]],
            metadata.photo_ids, metadata.photographers)
        if depth != data["depth"]:
            raise ValueError("Historical dataset-wide search depth differs: " + dataset)
    write_json(out / "metadata-load.json", {"sha256": METADATA_SHA, "rows": len(metadata),
        "hash_wall_s": metadata_hash_s, "load_wall_s": metadata_load_s, "memory": memory(),
        "dataset_depths": {name: data["depth"] for name, data in datasets.items()},
        "memory_scope": "Combined exact index + metadata + input process; includes depth-check temporary allocation history"})
    write_json(out / "study-manifest.json", {"seed": SEED, "timing_sample_count_per_dataset": SAMPLE_COUNT,
        "concurrency": "Sequential batches; no concurrent request experiment", "condition_plan": condition_plan(),
        "batch_sizes": list(BATCH_SIZES), "repeats_by_batch_size": REPEATS,
        "warmup_batches_per_condition": WARMUPS, "reference_batch_size": REFERENCE_BATCH,
        "atol": ATOL, "rtol": RTOL})
    result = run_measurements(index, metadata, datasets, historical, out)
    write_json(out / "completion.json", {"measurement_complete": True,
        "frozen_coverage_applicable": result["frozen_coverage_applicable"],
        "repeated_shape_consistent": result["repeated_shape_consistent"],
        "main_wall_s": time.perf_counter() - started, "summary_sha256": digest(out / "summary.json")})
    print("TASK5 FULL EXACT MEASUREMENTS COMPLETE", flush=True)
    print("FROZEN RECONCILIATION:", "MATCHED" if result["frozen_coverage_applicable"] else "MISMATCH; REVIEW BEFORE USING COVERAGE", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: task5_exact_full.py ROOT OUT")
    root, out = map(Path, sys.argv[1:])
    try:
        main(root.resolve(), out.resolve())
    except Exception as error:
        if out.is_dir() and not (out / "failure.json").exists():
            write_json(out / "failure.json", {"status": "failed", "error_class": type(error).__name__,
                "instruction": "Preserve partial references and records; inspect private terminal errors before retrying"})
        raise
EXACT_PY
"$GEO_T5_PYTHON" -B "$GEO_T5_OUT/task5_exact_full.py" "$GEO_T5_ROOT" "$GEO_T5_OUT"
printf '%s\n' 'TASK5 FULL EXACT MEASUREMENTS COMPLETE' > "$GEO_T5_OUT/completed.txt"
