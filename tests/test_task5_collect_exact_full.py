"""Private exact evidence transport tests; synthetic records, no FAISS/index load."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/pace/task5/task5_collect_exact_full.sh"
JOB = "7164446"
FOLDER = "results/task5/exact-full-" + JOB
ARCHIVE = "task5-exact-full-" + JOB + ".tar.gz"
CODE = ("geocache/__init__.py", "geocache/contracts.py", "geocache/index/__init__.py",
        "geocache/index/results.py", "geocache/router/__init__.py", "geocache/router/calibration.py",
        "geocache/router/scoring.py", "geocache/router/signals.py")
FIXED = {
    "im2gps3k": {"features": "results/task4/prepare-7146768/im2gps3k-features.json",
        "policy": "results/task4/calibrate-7147078/im2gps3k-crossfit-policy.json",
        "records": "results/task4/full-im2gps3k-7152616/results/evaluation/records.jsonl"},
    "yfcc4k": {"features": "results/task4/prepare-7146768/yfcc4k_photographer_removed-features.json",
        "policy": "results/task4/calibrate-7147078/yfcc4k-photographer-transfer-policy.json",
        "records": "results/task4/full-yfcc4k_photographer_removed-7152619/results/evaluation/records.jsonl"}}
SIZES = (1, 2, 4, 8, 16, 32, 64)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ExactCollectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root = self.base / "project"
        self.root.mkdir()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.env = dict(os.environ, GEO_TASK5_ROOT=str(self.root),
                        PATH=str(self.bin) + os.pathsep + os.environ["PATH"])
        self.command("sacct", "print('JobIDRaw|State|ExitCode|ElapsedRaw')\n"
                     "print('7164446|COMPLETED|0:0|23675')\n"
                     "print('7164446.batch|COMPLETED|0:0|23675')\n"
                     "print('7164446.extern|COMPLETED|0:0|23675')")
        self.command("pace-quota", "print('PRIVATE_QUOTA_FIXTURE')")
        self.fixture()

    def command(self, name, code):
        path = self.bin / name
        path.write_text("#!" + sys.executable + "\n" + code + "\n")
        path.chmod(0o755)

    def write(self, name, value=b"fixture\n", outside=False):
        path = self.root / ("" if outside else FOLDER) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        return path

    def js(self, name, value, outside=False):
        return self.write(name, (json.dumps(value) + "\n").encode(), outside)

    def rows(self, name, values):
        return self.write(name, b"".join((json.dumps(v) + "\n").encode() for v in values))

    def read(self, name):
        return json.loads((self.root / FOLDER / name).read_text())

    def mutate(self, name, **fields):
        value = self.read(name)
        value.update(fields)
        self.js(name, value)

    def sync_completion(self):
        summary = self.read("summary.json")
        self.js("completion.json", {k: summary[k] for k in
            ("measurement_complete", "frozen_coverage_applicable", "repeated_shape_consistent")} |
            {"main_wall_s": 23648.6, "summary_sha256": sha(self.root / FOLDER / "summary.json")})

    def fixture(self):
        # Minimal transport fixtures with production record counts; opaque array
        # bytes are intentionally not scientific NPY/NPZ data. This collector
        # verifies recorded hashes and transport, not numerical array semantics.
        self.write("submitted.sbatch")
        helper = self.write("task5_exact_full.py")
        snapshot = self.write("g3_search_snapshot.py")
        hashes = {name: sha(self.write("code/" + name)) for name in CODE}
        self.js("runtime.json", {"source_hashes": hashes, "exclusion_source_sha256": sha(snapshot),
                                 "source_commit": "fixture", "gpu_used": False})
        self.js("index-load.json", {"fixture": "load"})
        self.js("metadata-load.json", {"fixture": "metadata"})
        self.write("completed.txt", b"TASK5 FULL EXACT MEASUREMENTS COMPLETE\n")
        self.write("task5-exact-full-" + JOB + ".out",
                   b"PRIVATE_LOG_FIXTURE\nTASK5 FULL EXACT MEASUREMENTS COMPLETE\n", True)
        plan = []
        for dataset in FIXED:
            for size in SIZES:
                for repeat in range({32: 4, 64: 8}.get(size, 3)):
                    plan.append({"condition_id": len(plan), "dataset": dataset, "batch_size": size, "repeat": repeat})
        self.plan = plan
        conditions = [{**p, "repeated_shape_mismatch_batches": 0,
                       "frozen_mismatch_queries": int(p["condition_id"] == 0)} for p in plan]
        self.rows("conditions.jsonl", conditions)
        self.js("study-manifest.json", {"batch_sizes": list(SIZES), "condition_plan": plan,
            "timing_sample_count_per_dataset": 512, "warmup_batches_per_condition": 2,
            "reference_batch_size": 64})
        identities, reconciliations = {}, {}
        for dataset, (count, depth) in {"im2gps3k": (2997, 20), "yfcc4k": (4536, 220)}.items():
            ids = [dataset + "-" + str(i) for i in range(count)]
            files = {}
            for name in ("full-reference.npz", "full-filter-variants.npz"):
                path = self.write(dataset + "/" + name, b"opaque array fixture\n")
                files[name] = {"sha256": sha(path), "bytes": path.stat().st_size}
            for size in SIZES:
                self.write(dataset + "/sample-reference-b%d.npz" % size)
            for offset in range(0, count, 64):
                self.write(dataset + "/reference-batch-%05d.npz" % offset)
            self.js(dataset + "/reference.json", {"query_ids": ids, "depth": depth,
                    "reference_generation_batch": 64, "files": files})
            self.rows(dataset + "/reference-batches.jsonl", ({"offset": i, "count": min(64, count-i)}
                                                            for i in range(0, count, 64)))
            self.rows(dataset + "/fresh-records.jsonl", ({"manifest_row": i, "query_id": q} for i, q in enumerate(ids)))
            mismatch = [{"manifest_row": 0, "query_id": ids[0], "reasons": ["ordered_neighbor_ids"]}] if dataset == "im2gps3k" else []
            reconciliation = {"queries": count, "mismatch_queries": len(mismatch),
                              "status": "mismatch" if mismatch else "matched", "mismatches": mismatch}
            self.js(dataset + "/reconciliation.json", reconciliation)
            reconciliations[dataset] = {k: v for k, v in reconciliation.items() if k != "mismatches"}
            if mismatch:
                self.rows(dataset + "/sample-reconciliation-mismatches.jsonl", [{"fixture": "mismatch"}])
            selected = [p for p in plan if p["dataset"] == dataset]
            self.rows(dataset + "/batches.jsonl", ({"count": p["batch_size"]}
                       for p in selected for _ in range(512 // p["batch_size"])))
            self.rows(dataset + "/warmups.jsonl", ({"fixture": "warmup"} for p in selected for _ in range(2)))
            sources = {}
            binding_hashes = {}
            for role, suffix, label in (("scores", ".npy", "scores"), ("rows", ".npy", "rows"),
                                        ("query_csv", ".csv", "queries")):
                relative = "data/fixture/" + dataset + "/" + role + suffix
                path = self.write(relative, ("old " + role).encode(), True)
                sources[role] = relative
                binding_hashes[label] = sha(path)
            binding_path = "data/fixture/" + dataset + "/binding.json"
            binding = self.js(binding_path, {"query_ids": ids, "sha256": binding_hashes}, True)
            sources["binding"] = str(binding)  # Absolute physical-root paths are supported.
            sources["metadata"] = str(self.base / "NEVER_READ_LARGE_METADATA")
            feature = self.js(FIXED[dataset]["features"], {"dataset": dataset, "source": sources}, True)
            policy = self.js(FIXED[dataset]["policy"], {"fixture": "policy"}, True)
            old = self.write(FIXED[dataset]["records"], b'{"fixture":"old record"}\n', True)
            identities[dataset] = {"rows": count, "dimension": 2304, "query_ids": ids,
                "features_sha256": sha(feature), "policy_sha256": sha(policy), "records_sha256": sha(old),
                "binding_sha256": sha(binding), "query_sha256": binding_hashes["queries"]}
        self.js("inputs.json", {"source_commit": "fixture", "measurement_source_sha256": sha(helper), "datasets": identities})
        self.js("summary.json", {"measurement_complete": True, "frozen_coverage_applicable": False,
                                 "repeated_shape_consistent": True, "conditions": conditions, "reconciliation": reconciliations})
        self.sync_completion()
        self.write("unexpected.json", b"EXCLUDED")
        for name in ("data/g3/g3.index", "data/mp16pro/metadata/MP16_Pro_filtered.csv",
                     "task4-vlm/model/weights.safetensors", "data/images/photo.jpg",
                     "results/task5/embed-full-7162800/E.npy"):
            self.write(name, b"EXCLUDED", True)

    def run_collector(self, *args, env=None):
        return subprocess.run(["bash", str(SCRIPT), *(args or (JOB,))], env=env or self.env,
                              text=True, capture_output=True, timeout=20)

    def stopped(self):
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / ARCHIVE).exists())
        return result

    def manifest(self):
        with tarfile.open(self.root / ARCHIVE) as bundle:
            return json.load(bundle.extractfile("collection/manifest.json"))

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns, sha(p))
                for p in self.root.rglob("*") if p.is_file() and not p.name.startswith(ARCHIVE)}

    def test_success_false_frozen_preserved_hashes_allowlist_and_originals(self):
        before = self.snapshot()
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, self.snapshot())
        self.assertNotIn("PRIVATE_LOG_FIXTURE", result.stdout + result.stderr)
        self.assertNotIn("PRIVATE_QUOTA_FIXTURE", result.stdout + result.stderr)
        archive = self.root / ARCHIVE
        self.assertEqual((self.root / (ARCHIVE + ".sha256")).read_text(), sha(archive) + "  " + ARCHIVE + "\n")
        with tarfile.open(archive) as bundle:
            m = json.load(bundle.extractfile("collection/manifest.json"))
            names = bundle.getnames()
            self.assertEqual(len(names), 189)
            self.assertEqual(set(names), set(m["files"]) | {"collection/manifest.json"})
            self.assertFalse(m["completion_flags"]["frozen_coverage_applicable"])
            self.assertTrue(m["completion_flags"]["repeated_shape_consistent"])
            self.assertEqual(m["record_counts"]["im2gps3k"]["timing_batches"], 3104)
            self.assertEqual(len(m["optional_missing"]), 1)
            self.assertEqual(len(m["frozen_comparison"]["yfcc4k"]), 7)
            for member in bundle:
                self.assertTrue(member.isfile())
                self.assertEqual((member.uid, member.gid, member.uname, member.gname, member.mode, member.mtime), (0, 0, "", "", 0o600, 0))
                self.assertFalse(member.name.startswith("/"))
                self.assertNotIn("..", Path(member.name).parts)
            for name, expected in m["files"].items():
                value = bundle.extractfile(name).read()
                self.assertEqual(expected, {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()})
            self.assertFalse(any(n.endswith(("g3.index", "E.npy", "weights.safetensors", "photo.jpg", "MP16_Pro_filtered.csv", "unexpected.json")) for n in names))
            self.assertNotIn(str(self.root), json.dumps(m))

    def test_repeated_shape_false_retained(self):
        s = self.read("summary.json")
        s["repeated_shape_consistent"] = False
        s["conditions"][0]["repeated_shape_mismatch_batches"] = 1
        self.js("summary.json", s)
        self.rows("conditions.jsonl", s["conditions"])
        self.sync_completion()
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.manifest()["completion_flags"]["repeated_shape_consistent"])

    def test_completion_false_flag_disagreement_and_failure_receipt_rejected(self):
        original = (self.root / FOLDER / "completion.json").read_bytes()
        for changes in ({"measurement_complete": False}, {"frozen_coverage_applicable": True}, {"repeated_shape_consistent": False}):
            self.mutate("completion.json", **changes)
            self.stopped()
            self.write("completion.json", original)
        self.write("failure.json")
        self.stopped()

    def test_source_summary_reference_and_frozen_checksum_corruption_rejected(self):
        names = ["task5_exact_full.py", "code/geocache/router/signals.py", "g3_search_snapshot.py",
                 "summary.json", "yfcc4k/full-reference.npz"]
        for name in names:
            with self.subTest(name=name):
                p = self.root / FOLDER / name
                old = p.read_bytes()
                p.write_bytes(old + b"changed")
                self.stopped()
                p.write_bytes(old)
        p = self.root / FIXED["im2gps3k"]["features"]
        p.write_bytes(p.read_bytes() + b"changed")
        self.stopped()

    def test_missing_chunk_marker_or_required_mismatch_file_rejected(self):
        for name in ("im2gps3k/reference-batch-00000.npz", "completed.txt", "im2gps3k/sample-reconciliation-mismatches.jsonl"):
            p = self.root / FOLDER / name
            old = p.read_bytes()
            p.unlink()
            self.stopped()
            p.write_bytes(old)
        self.write("task5-exact-full-" + JOB + ".out", b"no completion\n", True)
        self.stopped()

    def test_record_count_order_and_reconciliation_corruption_rejected(self):
        for name in ("im2gps3k/fresh-records.jsonl", "yfcc4k/reference-batches.jsonl", "im2gps3k/batches.jsonl", "yfcc4k/warmups.jsonl"):
            p = self.root / FOLDER / name
            old = p.read_bytes()
            p.write_bytes(old.split(b"\n", 1)[1])
            self.stopped()
            p.write_bytes(old)
        self.mutate("im2gps3k/reconciliation.json", mismatch_queries=9)
        self.stopped()

    def test_condition_and_plan_corruption_rejected(self):
        p = self.root / FOLDER / "conditions.jsonl"
        p.write_bytes(p.read_bytes().split(b"\n", 1)[1])
        self.stopped()

    def rewrite_feature(self, change):
        p = self.root / FIXED["im2gps3k"]["features"]
        feature = json.loads(p.read_text())
        change(feature)
        p.write_text(json.dumps(feature) + "\n")
        inputs = self.read("inputs.json")
        inputs["datasets"]["im2gps3k"]["features_sha256"] = sha(p)
        self.js("inputs.json", inputs)

    def test_frozen_absolute_outside_traversal_and_wrong_suffix_rejected(self):
        original = (self.root / FIXED["im2gps3k"]["features"]).read_bytes()
        for value in (str(self.base / "secret.npy"), "data/../secret.npy", "data/g3/g3.index"):
            self.rewrite_feature(lambda f: f["source"].update(scores=value))
            self.stopped()
            (self.root / FIXED["im2gps3k"]["features"]).write_bytes(original)

    def test_frozen_binding_array_hash_and_query_order_guard(self):
        array = self.root / "data/fixture/im2gps3k/scores.npy"
        old = array.read_bytes()
        array.write_bytes(old + b"changed")
        self.stopped()
        array.write_bytes(old)
        binding = self.root / "data/fixture/im2gps3k/binding.json"
        value = json.loads(binding.read_text())
        value["query_ids"].reverse()
        binding.write_text(json.dumps(value))
        inputs = self.read("inputs.json")
        inputs["datasets"]["im2gps3k"]["binding_sha256"] = sha(binding)
        self.js("inputs.json", inputs)
        self.stopped()

    def test_evidence_and_frozen_ancestor_symlinks_rejected(self):
        for relative in (FOLDER + "/summary.json", "data/fixture/im2gps3k"):
            p = self.root / relative
            target = self.base / p.name
            p.rename(target)
            p.symlink_to(target, target_is_directory=target.is_dir())
            self.stopped()
            p.unlink()
            target.rename(p)

    def test_no_overwrite_root_alias_and_output_symlink(self):
        alias = self.base / "root-alias"
        alias.symlink_to(self.root, target_is_directory=True)
        for suffix in ("", ".sha256"):
            p = self.root / (ARCHIVE + suffix)
            p.write_bytes(b"preserve")
            self.assertNotEqual(self.run_collector().returncode, 0)
            self.assertEqual(p.read_bytes(), b"preserve")
            p.unlink()
        target = self.base / "outside"
        target.write_bytes(b"preserve")
        p = self.root / ARCHIVE
        p.symlink_to(target)
        self.assertNotEqual(self.run_collector().returncode, 0)
        self.assertEqual(target.read_bytes(), b"preserve")
        p.unlink()
        self.rewrite_feature(lambda f: f["source"].update(
            binding=str(alias / "data/fixture/im2gps3k/binding.json"),
            scores=str(alias / "data/fixture/im2gps3k/scores.npy")))
        result = self.run_collector(env=dict(self.env, GEO_TASK5_ROOT=str(alias)))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_size_and_nonregular_guards(self):
        p = self.root / FOLDER / "submitted.sbatch"
        with p.open("wb") as f:
            f.truncate(128 * 1024 * 1024 + 1)
        self.stopped()
        p.unlink()
        p.mkdir()
        self.stopped()

    def test_comparison_size_guard(self):
        p = self.root / "data/fixture/im2gps3k/scores.npy"
        with p.open("wb") as f:
            f.truncate(32 * 1024 * 1024 + 1)
        self.stopped()

    def test_accounting_failed_incomplete_or_missing_rows_rejected(self):
        for state, code in (("RUNNING", "0:0"), ("FAILED", "1:0"), ("COMPLETED", "0:9")):
            self.command("sacct", "print('JobIDRaw|State|ExitCode')\nprint('7164446|COMPLETED|0:0')\n"
                         + "print('7164446.batch|" + state + "|" + code + "')")
            self.stopped()
        self.command("sacct", "print('JobIDRaw|State|ExitCode')\nprint('7164446|COMPLETED|0:0')")
        self.stopped()

    def test_diagnostic_failures_retained_privately(self):
        self.command("sacct", "import sys\nprint('PRIVATE_SACCT_FAILURE')\nsys.exit(2)")
        self.command("pace-quota", "import sys\nprint('PRIVATE_QUOTA_FAILURE')\nsys.exit(2)")
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("PRIVATE_SACCT_FAILURE", result.stdout + result.stderr)
        m = self.manifest()
        self.assertEqual(m["accounting_check"], "unavailable")
        self.assertEqual(m["diagnostics"]["sacct"]["status"], "failed")

    def test_argument_source_guard_and_bash_python39_stdlib_syntax(self):
        for args in (("../7164446",), ("0",), ("abc",), ("7164446", "7164447")):
            self.assertNotEqual(self.run_collector(*args).returncode, 0)
        result = subprocess.run(["bash", "-c", 'source "$1" 7164446', "bash", str(SCRIPT)], env=self.env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True).returncode, 0)
        source = SCRIPT.read_text()
        delimiter = re.search(r"<<'([A-Z_]+)'\n", source).group(1)
        body = source.split("<<'" + delimiter + "'\n", 1)[1].split("\n" + delimiter + "\n", 1)[0]
        tree = ast.parse(body, feature_version=(3, 9))
        imports = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        self.assertFalse(imports & {"numpy", "torch", "faiss", "vllm", "requests"})
        self.assertNotIn("urlopen", body)


if __name__ == "__main__":
    unittest.main()
