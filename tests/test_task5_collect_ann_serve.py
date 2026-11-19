"""Private ANN-serving transport tests; synthetic measurements, no FAISS execution.

Fixtures retain production shapes/counts and real submitted source bytes. NPZ
payloads are opaque transport fixtures, not numerical search evidence.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "scripts/pace/task5"
SCRIPT = SCRIPTS / "task5_collect_ann_serve.sh"
JOBS = {"hnsw": "9999111", "ivfpq": "9999222"}
ARCHIVE = "task5-ann-serve-" + "-".join(JOBS.values()) + ".tar.gz"
SIZES = (1, 2, 4, 8, 16, 32, 64)
REPEATS = {1: 3, 2: 3, 4: 3, 8: 3, 16: 3, 32: 4, 64: 8}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def constant(source, name):
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError("Missing fixture source constant: " + name)


def folder(kind="hnsw"):
    return "results/task5/ann-serve-full-" + kind + "-" + JOBS[kind]


class AnnServeCollectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template_temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.template_temp.cleanup)
        cls.template = Path(cls.template_temp.name) / "project"
        cls.template.mkdir()
        cls.fixture(cls.template)

    @staticmethod
    def fixture(root):
        def write(name, data=b"opaque transport fixture\n"):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            return path

        def js(name, value):
            return write(name, (json.dumps(value) + "\n").encode())

        def rows(name, values):
            return write(name, b"".join((json.dumps(value) + "\n").encode() for value in values))

        helper = (SCRIPTS / "task5_ann_serve_full.py").read_text()
        exact = (SCRIPTS / "task5_exact_full.py").read_text()
        wrapper = (SCRIPTS / "task5_ann_serve_full.sbatch").read_text()
        frozen = wrapper.split("<<'FROZEN_SOURCES_PY'\n", 1)[1].split("\nFROZEN_SOURCES_PY", 1)[0]
        pinned = constant(frozen, "EXPECTED_SOURCES")
        configs = constant(exact, "CONFIG")
        builds = constant(helper, "BUILDS")
        parameters = constant(helper, "SEARCH_VALUES")
        reference_hashes = constant(helper, "REFERENCE_HASHES")
        plan, base = [], [(dataset, size) for size in SIZES for dataset in configs]
        for repeat in range(8):
            ordered = base[repeat % len(base):] + base[:repeat % len(base)]
            if repeat % 2:
                ordered.reverse()
            for dataset, size in ordered:
                if repeat < REPEATS[size]:
                    plan.append({"condition_id": len(plan), "dataset": dataset,
                                 "batch_size": size, "repeat": repeat})
        sources = {}
        for name, expected in pinned.items():
            path = (REPO / name[5:] if name.startswith("code/") else
                    REPO / "geocache/index/g3_search.py" if name == "g3_search_snapshot.py" else SCRIPTS / name)
            data = path.read_bytes()
            # The connector snapshot can add a trailing blank line. Normalize
            # only that suffix, and require the historical pinned checksum.
            if hashlib.sha256(data).hexdigest() != expected:
                data = data.rstrip(b"\n") + b"\n"
            assert hashlib.sha256(data).hexdigest() == expected, name
            sources[name] = data
        for kind, job in JOBS.items():
            prefix = folder(kind) + "/"
            for name, data in sources.items():
                write(prefix + name, data)
            write(prefix + "submitted.sbatch", wrapper.encode())
            write(prefix + "task5_ann_serve_full.py", helper.encode())
            write(prefix + "completed.txt", ("TASK5 FULL ANN SERVING COMPLETE " + kind + "\n").encode())
            write("task5-ann-serve-full-" + job + ".out",
                  ("PRIVATE_LOG_FIXTURE\nTASK5 FULL ANN SERVING COMPLETE " + kind + "\n").encode())
            identities = {}
            reference_files = {}
            for dataset, config in configs.items():
                identities[dataset] = {k: v for k, v in config.items() if k.endswith("_sha256")}
                identities[dataset].update(rows=config["count"], dimension=2304,
                    query_ids=[dataset + "-query-%04d" % i for i in range(config["count"])],
                    timing_rows=list(range(512)), max_block_norm_error=0.0)
                for size in ("full", *SIZES):
                    name = "full-reference.npz" if size == "full" else "sample-reference-b%d.npz" % size
                    key = "full" if size == "full" else "small" if size <= 16 else str(size)
                    reference_files[dataset + "/" + name] = reference_hashes[dataset][key]
            js(prefix + "inputs.json", {"datasets": identities, "embedding_job": "7162800",
                "source_commit": constant(exact, "SOURCE_COMMIT"), "full_index_sha256": constant(exact, "INDEX_SHA"),
                "metadata_sha256": constant(exact, "METADATA_SHA"),
                "measurement_source_sha256": pinned["task5_exact_full.py"]})
            js(prefix + "runtime.json", {"python": "3.9.23", "faiss": "1.13.0", "numpy": "1.26.4",
                "pandas": "2.3.3", "cpu_model": "AMD EPYC 7513 32-Core Processor",
                "faiss_threads": 16, "blas_threads": 1, "allocated_cpu_cores": 16,
                "allocated_host_memory_mib": (96 if kind == "hnsw" else 64) * 1024,
                "gpu_used": False, "exact_source_loaded": False, "exact_cpu_model_matched": True,
                "helper_sha256": sha(SCRIPTS / "task5_ann_serve_full.py"),
                "exact_helper_sha256": pinned["task5_exact_full.py"],
                "source_hashes": {k[5:]: v for k, v in pinned.items() if k.startswith("code/")},
                "submitted_script_sha256": sha(SCRIPTS / "task5_ann_serve_full.sbatch"),
                "search_parameter": "efSearch" if kind == "hnsw" else "nprobe"})
            js(prefix + "saved-index.json", {"filename": "index.faiss", "sha256": builds[kind]["sha256"],
                "serialized_bytes": builds[kind]["bytes"], "source_sha256": constant(helper, "SOURCE_SHA"),
                "config": {"kind": kind, "source_rows": 4122119, "dimension": 2304,
                    "hnsw_m": 32, "ef_construction": 100, "nlist": 4096, "pq_m": 96, "nbits": 8}})
            js(prefix + "index-load.json", {"kind": kind, "sha256": builds[kind]["sha256"],
                "serialized_bytes": builds[kind]["bytes"], "exact_source_loaded": False,
                "hash": {"wall_s": 0.1}, "load": {"wall_s": 0.2},
                "memory_after_load_before_inputs": {"rss_bytes": 1000000}})
            js(prefix + "metadata-load.json", {"sha256": constant(exact, "METADATA_SHA"),
                "rows": 4122119, "memory": {"rss_bytes": 2000000}})
            js(prefix + "run-start.json", {"status": "in_progress", "kind": kind,
                "build_job": builds[kind]["job"], "exact_job": "7164446", "search_values": list(parameters[kind])})
            js(prefix + "exact-reference-identities.json", {"exact_job": "7164446",
                "summary_sha256": constant(helper, "EXACT_SUMMARY_SHA"),
                "reference_files_sha256": reference_files, "frozen_coverage_applicable": False})
            js(prefix + "study-manifest.json", {"kind": kind, "search_values": list(parameters[kind]),
                "batch_sizes": list(SIZES), "condition_plan_per_search_value": plan,
                "full_reference_batch_size": 64, "timing_sample_count_per_dataset": 512,
                "warmup_batches_per_condition": 2, "repeats_by_batch_size": REPEATS,
                "exact_frozen_reconciliation": False, "accuracy_claim": False})
            reports, conditions = [], []
            for value in parameters[kind]:
                for dataset, config in configs.items():
                    directory = prefix + "search-%d/%s/" % (value, dataset)
                    packed = write(directory + "full-results.npz")
                    count, depth = config["count"], config["depth"]
                    full = {"search_value": value, "dataset": dataset, "batch_size": 64,
                        "queries": count, "batches": (count + 63) // 64, "result_sha256": sha(packed),
                        "norm_incompatible_queries": 1 if kind == "ivfpq" else 0}
                    reports.append(full)
                    js(directory + "full-summary.json", full)
                    rows(directory + "full-records.jsonl", ({"manifest_row": i,
                        "query_id": identities[dataset]["query_ids"][i], "route": "vlm",
                        "diagnostic_signal_invalid_reason": "ann_score_outside_g3_norm" if kind == "ivfpq" and i == 0 else None}
                        for i in range(count)))
                    rows(directory + "full-batches.jsonl", ({"offset": i, "count": min(64, count - i),
                        "depth": depth, "full_batch": i + 64 <= count} for i in range(0, count, 64)))
                    selected = [p for p in plan if p["dataset"] == dataset]
                    rows(directory + "batches.jsonl", ({**p, "sample_offset": i,
                        "manifest_rows": list(range(i, i + p["batch_size"])), "count": p["batch_size"],
                        "depth": depth, "full_batch": True} for p in selected for i in range(0, 512, p["batch_size"])))
                    rows(directory + "warmups.jsonl", ({**p, "warmup": warm,
                        "count": p["batch_size"], "depth": depth} for p in selected for warm in range(2)))
                    for size in SIZES:
                        write(directory + "sample-results-b%d.npz" % size)
                for p in plan:
                    conditions.append({**p, "search_value": value, "queries": 512,
                        "batches": 512 // p["batch_size"], "same_shape_repeat_consistent": True,
                        "norm_incompatible_queries": 1 if kind == "ivfpq" else 0})
            rows(prefix + "conditions.jsonl", conditions)
            js(prefix + "summary.json", {"measurement_complete": True, "kind": kind,
                "search_values": list(parameters[kind]), "conditions": conditions, "full_population": reports,
                "conditions_completed": 270, "conditions_planned": 270, "same_shape_repeats_consistent": True})
            js(prefix + "completion.json", {"measurement_complete": True, "kind": kind,
                "conditions_completed": 270, "main_wall_s": 200.0,
                "summary_sha256": sha(root / prefix / "summary.json"), "index_sha256": builds[kind]["sha256"],
                "no_accuracy_claim": True})
            js("results/task5/ann-serve-submit-" + kind + ".json", {"status": "submitted",
                "index_kind": kind, "job_id": job, "exact_reference_job": "7164446",
                "wrapper_sha256": sha(SCRIPTS / "task5_ann_serve_full.sbatch"),
                "dependency_afterany_job_id": None if kind == "hnsw" else JOBS["hnsw"],
                "requested_cpus": 16, "requested_memory": "96G" if kind == "hnsw" else "64G",
                "requested_walltime": "08:00:00"})
            write(prefix + "unexpected.json", b"EXCLUDED")
        # These deliberately unreadable links prove the collector does not open,
        # hash or stat retained indexes, large models/images, or full embeddings.
        for name in ("data/g3/g3.index", "data/g3/g3.pth", "data/images/photo.jpg",
                     "results/task5/embed-full-7162800/E.npy",
                     "results/task5/ann-build-full-hnsw-7164448/index.faiss",
                     "results/task5/ann-build-full-ivfpq-7164449/index.faiss"):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to("/no-such-transport-fixture-payload")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "project"
        shutil.copytree(self.template, self.root, symlinks=True)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.env = dict(os.environ, GEO_TASK5_ROOT=str(self.root), PATH=str(self.bin) + os.pathsep + os.environ["PATH"])
        lines = ["print('JobIDRaw|State|ExitCode|ElapsedRaw')"]
        for job in JOBS.values():
            lines.extend("print('%s%s|COMPLETED|0:0|200')" % (job, suffix) for suffix in ("", ".batch", ".extern"))
        self.command("sacct", "import json,sys\nfrom pathlib import Path\nPath(" + repr(str(self.base / "sacct-args.json")) +
                     ").write_text(json.dumps(sys.argv[1:]))\n" + "\n".join(lines))
        self.command("pace-quota", "print('PRIVATE_QUOTA_FIXTURE')")

    def command(self, name, source):
        path = self.bin / name
        path.write_text("#!" + sys.executable + "\n" + source + "\n")
        path.chmod(0o755)

    def run_collector(self, *args, env=None):
        return subprocess.run(["bash", str(SCRIPT), *(args or tuple(JOBS.values()))],
            env=env or self.env, text=True, capture_output=True, timeout=30)

    def read(self, name, kind="hnsw"):
        return json.loads((self.root / folder(kind) / name).read_text())

    def js(self, name, value, kind="hnsw"):
        (self.root / folder(kind) / name).write_text(json.dumps(value) + "\n")

    def mutate(self, name, change, kind="hnsw"):
        value = self.read(name, kind)
        change(value)
        self.js(name, value, kind)

    def sync(self, kind="hnsw"):
        self.mutate("completion.json", lambda value: value.update(
            summary_sha256=sha(self.root / folder(kind) / "summary.json")), kind)

    def stopped(self):
        result = self.run_collector()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.root / ARCHIVE).exists())
        return result

    def test_complete_archive_hashes_headers_scope_and_preserved_originals(self):
        original = {p.relative_to(self.root): (sha(p), p.stat().st_mtime_ns)
                    for p in self.root.rglob("*") if p.is_file()}
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("PRIVATE_", result.stdout + result.stderr)
        for name, state in original.items():
            self.assertEqual((sha(self.root / name), (self.root / name).stat().st_mtime_ns), state)
        archive = self.root / ARCHIVE
        self.assertEqual((self.root / (ARCHIVE + ".sha256")).read_text(), sha(archive) + "  " + ARCHIVE + "\n")
        with tarfile.open(archive) as bundle:
            manifest = json.load(bundle.extractfile("collection/manifest.json"))
            names = bundle.getnames()
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(set(names), set(manifest["files"]) | {"collection/manifest.json"})
            self.assertEqual(manifest["jobs"], JOBS)
            for member in bundle:
                self.assertTrue(member.isfile())
                self.assertEqual((member.uid, member.gid, member.uname, member.gname, member.mode, member.mtime),
                                 (0, 0, "", "", 0o600, 0))
                self.assertFalse(member.name.startswith("/"))
                self.assertNotIn("..", Path(member.name).parts)
            for name, record in manifest["files"].items():
                data = bundle.extractfile(name).read()
                self.assertEqual(record, {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            for kind in JOBS:
                summary = json.load(bundle.extractfile(folder(kind) + "/summary.json"))
                self.assertEqual(len(summary["conditions"]), 270)
                self.assertEqual(sum(c["queries"] for c in summary["conditions"]), 138240)
                self.assertEqual(sum(c["batches"] for c in summary["conditions"]), 31040)
            for suffix in ("index.faiss", "g3.index", "g3.pth", "photo.jpg", "E.npy", "unexpected.json"):
                self.assertFalse(any(name.endswith(suffix) for name in names))
            self.assertNotIn(str(self.root), json.dumps(manifest))
        args = json.loads((self.base / "sacct-args.json").read_text())
        self.assertEqual(args[args.index("-j") + 1], ",".join(JOBS.values()))

    def test_false_repeat_and_norm_diagnostics_are_retained(self):
        value = self.read("summary.json", "ivfpq")
        value["same_shape_repeats_consistent"] = False
        value["conditions"][0]["same_shape_repeat_consistent"] = False
        self.js("summary.json", value, "ivfpq")
        (self.root / folder("ivfpq") / "conditions.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in value["conditions"]))
        self.sync("ivfpq")
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        with tarfile.open(self.root / ARCHIVE) as bundle:
            saved = json.load(bundle.extractfile(folder("ivfpq") + "/summary.json"))
            self.assertFalse(saved["same_shape_repeats_consistent"])
            self.assertGreater(saved["conditions"][0]["norm_incompatible_queries"], 0)

    def test_missing_required_files_failure_and_completion_markers(self):
        for name in ("search-32/im2gps3k/full-results.npz", "search-32/im2gps3k/sample-results-b64.npz",
                     "completed.txt", "metadata-load.json"):
            path = self.root / folder() / name
            data = path.read_bytes()
            path.unlink()
            self.stopped()
            path.write_bytes(data)
        (self.root / folder() / "failure.json").write_text('{}\n')
        self.stopped()
        (self.root / folder() / "failure.json").unlink()
        (self.root / ("task5-ann-serve-full-" + JOBS["hnsw"] + ".out")).write_text("TASK5 FULL ANN SERVING COMPLETE ivfpq\n")
        self.stopped()

    def test_source_summary_and_full_array_corruption(self):
        for name in ("submitted.sbatch", "task5_ann_serve_full.py", "task5_exact_full.py", "g3_search_snapshot.py",
                     "code/geocache/router/signals.py", "summary.json", "search-32/im2gps3k/full-results.npz"):
            path = self.root / folder() / name
            old = path.read_bytes()
            path.write_bytes(old + b"corrupt")
            self.stopped()
            path.write_bytes(old)

    def test_failed_or_inconsistent_completion(self):
        path = self.root / folder() / "completion.json"
        old = path.read_bytes()
        for change in ({"measurement_complete": False}, {"kind": "ivfpq"}, {"conditions_completed": 269},
                       {"index_sha256": "0" * 64}, {"no_accuracy_claim": False}):
            self.mutate("completion.json", lambda value: value.update(change))
            self.stopped()
            path.write_bytes(old)

    def test_missing_duplicate_or_misordered_records_and_conditions(self):
        for name in ("conditions.jsonl", "search-32/im2gps3k/full-records.jsonl",
                     "search-32/yfcc4k/full-batches.jsonl", "search-32/im2gps3k/batches.jsonl",
                     "search-32/yfcc4k/warmups.jsonl"):
            path = self.root / folder() / name
            old = path.read_bytes()
            lines = old.splitlines(keepends=True)
            path.write_bytes(b"".join(lines[1:]))
            self.stopped()
            path.write_bytes(old)
        path = self.root / folder() / "search-32/im2gps3k/full-records.jsonl"
        old = path.read_bytes()
        lines = old.splitlines(keepends=True)
        for first_two in ([lines[0], lines[0]], [lines[1], lines[0]]):
            path.write_bytes(b"".join(first_two + lines[2:]))
            self.stopped()
        path.write_bytes(old)
        self.mutate("study-manifest.json", lambda value: value["condition_plan_per_search_value"].reverse())
        self.stopped()

    def test_input_reference_and_source_path_binding(self):
        for name, change in (("inputs.json", lambda value: value["datasets"]["im2gps3k"].update(array_sha256="0" * 64)),
            ("inputs.json", lambda value: value["datasets"]["im2gps3k"].update(timing_rows=[0] * 512)),
            ("exact-reference-identities.json", lambda value: value["reference_files_sha256"].update({"../secret": "a" * 64})),
            ("runtime.json", lambda value: value["source_hashes"].update({"../secret": "a" * 64})),
            ("saved-index.json", lambda value: value.update(filename="../other.index"))):
            path = self.root / folder() / name
            old = path.read_bytes()
            self.mutate(name, change)
            self.stopped()
            path.write_bytes(old)

    def test_submission_receipts_and_dependency_chain(self):
        path = self.root / "results/task5/ann-serve-submit-ivfpq.json"
        old = path.read_bytes()
        for change in ({"job_id": "9999333"}, {"status": "submitting"}, {"dependency_afterany_job_id": None}):
            data = json.loads(old)
            data.update(change)
            path.write_text(json.dumps(data))
            self.stopped()
        path.write_bytes(old)
        path.unlink()
        self.stopped()

    def test_no_overwrite_root_alias_and_output_symlink(self):
        for suffix in ("", ".sha256"):
            path = self.root / (ARCHIVE + suffix)
            path.write_bytes(b"preserve")
            self.assertNotEqual(self.run_collector().returncode, 0)
            self.assertEqual(path.read_bytes(), b"preserve")
            path.unlink()
        target = self.base / "outside"
        target.write_bytes(b"preserve")
        output = self.root / ARCHIVE
        output.symlink_to(target)
        self.assertNotEqual(self.run_collector().returncode, 0)
        self.assertEqual(target.read_bytes(), b"preserve")
        output.unlink()
        alias = self.base / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        result = self.run_collector(env=dict(self.env, GEO_TASK5_ROOT=str(alias)))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_file_and_ancestor_symlinks_and_nonregular_files(self):
        for name in ("runtime.json", "search-32"):
            path = self.root / folder() / name
            target = self.base / name
            path.rename(target)
            path.symlink_to(target, target_is_directory=target.is_dir())
            self.stopped()
            path.unlink()
            target.rename(path)
        path = self.root / folder() / "runtime.json"
        path.unlink()
        path.mkdir()
        self.stopped()

    def test_oversized_evidence_rejected_before_archive(self):
        limit = 128 * 1024 * 1024
        path = self.root / folder() / "runtime.json"
        with path.open("wb") as stream:
            stream.truncate(limit + 1)
        self.stopped()

    def test_failed_or_incomplete_scoped_accounting_is_not_success(self):
        for state, code in (("RUNNING", "0:0"), ("FAILED", "1:0"), ("COMPLETED", "0:9")):
            lines = ["print('JobIDRaw|State|ExitCode')"]
            for job in JOBS.values():
                lines.extend(["print('%s|COMPLETED|0:0')" % job,
                    "print('%s.batch|%s|%s')" % (job, state, code)])
            self.command("sacct", "\n".join(lines))
            self.stopped()
            diagnostic = self.root / (ARCHIVE.removesuffix(".tar.gz") + "-collection-failed-private.txt")
            self.assertIn(("9999111.batch|" + state + "|" + code).encode(), diagnostic.read_bytes())
            diagnostic.unlink()
        self.command("sacct", "print('JobIDRaw|State|ExitCode')\nprint('9999111|COMPLETED|0:0')")
        self.stopped()

    def test_unavailable_diagnostics_retained_without_private_stdout(self):
        self.command("sacct", "import sys\nprint('PRIVATE_SACCT_FAILURE')\nsys.exit(2)")
        self.command("pace-quota", "import sys\nprint('PRIVATE_QUOTA_FAILURE')\nsys.exit(2)")
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("PRIVATE_", result.stdout + result.stderr)
        with tarfile.open(self.root / ARCHIVE) as bundle:
            manifest = json.load(bundle.extractfile("collection/manifest.json"))
            self.assertEqual(manifest["diagnostics"]["sacct"]["status"], "failed")
            self.assertIn(b"PRIVATE_QUOTA_FAILURE", bundle.extractfile("collection/quota.txt").read())

    def test_argument_guards_bash_python39_and_stdlib_only(self):
        for args in (("../1", "2"), ("0", "2"), ("one", "2"), ("1", "1"), ("1",)):
            self.assertNotEqual(self.run_collector(*args).returncode, 0)
        result = subprocess.run(["bash", "-c", 'source "$1" 1 2', "bash", str(SCRIPT)],
                                env=self.env, capture_output=True)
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
