"""Scoped exact evidence audit tests; private corruption fixtures are optional.

Set GEO_TASK5_EXACT_AUDIT_ROOT to the privately extracted exact bundle. Portable
checks always run. No FAISS index, GPU, model or cluster job is used.
"""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "analysis/task5_audit_exact_full.py"
SPEC = importlib.util.spec_from_file_location("exact_audit", SOURCE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)
BUNDLE = Path(os.environ.get("GEO_TASK5_EXACT_AUDIT_ROOT", REPO.parent / "task5_exact_full_audit"))
PREFIX = Path(AUDIT.PREFIX)


class PortableAuditTests(unittest.TestCase):
    def test_python39_grammar_and_no_model_or_index_import(self):
        tree = ast.parse(SOURCE.read_text(), feature_version=(3, 9))
        imports = [name.name.split(".")[0] for node in ast.walk(tree)
                   if isinstance(node, ast.Import) for name in node.names]
        self.assertNotIn("faiss", imports)
        self.assertNotIn("torch", imports)

    def test_plan_and_selection_are_deterministic_and_complete(self):
        plan = AUDIT.plan()
        self.assertEqual(len(plan), 54)
        self.assertEqual([r["condition_id"] for r in plan], list(range(54)))
        for dataset in AUDIT.COUNTS:
            for size, repeats in AUDIT.REPEATS.items():
                self.assertEqual(sorted(r["repeat"] for r in plan
                    if r["dataset"] == dataset and r["batch_size"] == size), list(range(repeats)))
        names = ["synthetic-%04d" % i for i in range(600)]
        a = AUDIT.selection("im2gps3k", names)
        self.assertEqual(len(set(a)), 512)
        self.assertEqual(a, AUDIT.selection("im2gps3k", names))
        self.assertNotEqual(a, AUDIT.selection("yfcc4k", names))
        self.assertEqual(len(AUDIT.expected_members()), 189)

    def test_memory_scopes_and_cpu_day_prefix(self):
        record = {"rss_bytes": 2048, "process_lifetime_peak_rss_bytes": 2000, "process_cpu_s": 3.0}
        self.assertEqual(AUDIT.memory(record)["rss_bytes"], 2048)
        for bad in (-1, 0, 1.2, True):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                AUDIT.memory(dict(record, rss_bytes=bad))
        self.assertEqual(AUDIT.cpu_seconds("1-14:23:29"), 138209)
        self.assertEqual(AUDIT.cpu_seconds("00:01:00.5"), 60.5)
        with self.assertRaises(ValueError):
            AUDIT.cpu_seconds("00:60:00")

    def test_instrumented_boundaries_and_amortization(self):
        record = {k: 1.0 for k in AUDIT.PHASES}
        record.update(count=2, batch_wall_s=7.0, process_cpu_s=12.0,
                      other_instrumented_group_s=1.0, amortized_batch_wall_s_per_query=3.5)
        AUDIT.batch_check(record)
        for change in ({"other_instrumented_group_s": 2.0}, {"amortized_batch_wall_s_per_query": 7.0},
                       {"process_cpu_s": float("nan")}, {"search_s": -1.0}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                AUDIT.batch_check(dict(record, **change))
        pooled = AUDIT.aggregate([record, record])
        self.assertEqual(pooled["queries_per_s"], 4 / 14)
        self.assertEqual(pooled["amortized_batch_wall_s_per_query"], 3.5)
        self.assertEqual(pooled["batch_wall_p95_s"], 7.0)

    def test_paths_cannot_escape_or_follow_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "good").write_text("test")
            (root / "link").symlink_to(root / "good")
            self.assertEqual(AUDIT.safe_file(root, "good"), root / "good")
            for name in ("../good", "/etc/passwd", "link", "missing"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    AUDIT.safe_file(root, name)

    def test_array_pack_checks_dtype_neighbors_and_manifest_order(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "arrays.npz"
            scores = np.tile(np.linspace(3, 1, 20, dtype=np.float32), (2, 1))
            neighbors = np.tile(np.arange(20, dtype=np.int64), (2, 1))
            values = dict(deep_scores=scores, deep_rows=neighbors, scores=scores,
                          rows=neighbors, manifest_rows=np.array([2, 7], dtype=np.int64))
            np.savez(path, **values)
            AUDIT.array_pack(path, 2, 20, [2, 7])
            with self.assertRaisesRegex(ValueError, "manifest row order"):
                AUDIT.array_pack(path, 2, 20, [7, 2])
            neighbors[0, 0] = 1
            np.savez(path, **values)
            with self.assertRaisesRegex(ValueError, "Duplicate neighbor"):
                AUDIT.array_pack(path, 2, 20, [2, 7])


@unittest.skipUnless(BUNDLE.is_dir(), "private full exact bundle unavailable")
class PrivateBundleAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "bundle"
        shutil.copytree(BUNDLE, self.root)

    def rehash(self, name):
        path = self.root / "collection/manifest.json"
        manifest = json.loads(path.read_text())
        payload = (self.root / name).read_bytes()
        manifest["files"][str(name)] = {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        path.write_text(json.dumps(manifest) + "\n")

    def change_jsonl(self, name, operation):
        path = self.root / name
        values = AUDIT.rows(path)
        operation(values)
        path.write_text("".join(json.dumps(r) + "\n" for r in values))
        self.rehash(name)

    def test_actual_bundle_reconciles_differences_without_relaxing_scope(self):
        result = AUDIT.audit(self.root)
        self.assertEqual(result["status"], "passed_with_frozen_output_differences")
        self.assertTrue(result["measurement_complete"])
        self.assertTrue(result["repeated_shape_consistent"])
        self.assertFalse(result["frozen_coverage_applicable"])
        self.assertEqual(result["verified_payload_hashes"], 189)
        self.assertEqual(len(result["pooled_timing"]), 14)
        for dataset, mismatches, retrieval, changes in (("im2gps3k", 2943, 573, 1), ("yfcc4k", 8, 391, 0)):
            report = result["datasets"][dataset]
            self.assertEqual(report["conditions"], 27)
            self.assertEqual(report["measured_batches"], 3104)
            self.assertEqual(report["measured_query_executions"], 13824)
            rec = report["reconciliation"]
            self.assertEqual(rec["mismatch_queries"], mismatches)
            self.assertEqual(rec["fresh_retrieval_count"], retrieval)
            self.assertEqual(rec["route_changes"], changes)
            self.assertEqual(rec["sample_recorded_route_changes_all_conditions"], 0)
            self.assertEqual(rec["seeded_samples"]["256"]["full_reference_route_changes"], 0)
        self.assertEqual(result["scheduler"]["allocated_cpu_core_seconds"], 378800)
        self.assertEqual(result["scheduler"]["reported_total_cpu_s"], 138209)
        rendered = json.dumps(result)
        for field in ('"query_id"', '"query_ids"', '"manifest_row"', '"quota"', '"Submit"',
                      '"Start"', '"End"', '"account"', '"hostname"', "/home/", "PRIVATE-EVIDENCE"):
            self.assertNotIn(field, rendered)
        committed = REPO / "results/task5/exact-full-7164446-audit.json"
        if committed.is_file():
            self.assertEqual(result, json.loads(committed.read_text()))

    def test_payload_tampering_is_rejected(self):
        with (self.root / PREFIX / "im2gps3k/fresh-records.jsonl").open("ab") as stream:
            stream.write(b"tamper")
        with self.assertRaisesRegex(ValueError, "Payload hash"):
            AUDIT.audit(self.root)

    def test_unexpected_manifest_member_rejected(self):
        path = self.root / "collection/manifest.json"
        manifest = json.loads(path.read_text())
        value = manifest["files"].pop("collection/quota.txt")
        manifest["files"]["extra.txt"] = value
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "membership"):
            AUDIT.audit(self.root)

    def test_executed_source_cannot_change_with_transport_rehash(self):
        name = PREFIX / "task5_exact_full.py"
        with (self.root / name).open("a") as stream:
            stream.write("\n# changed\n")
        self.rehash(name)
        with self.assertRaisesRegex(ValueError, "Executed source"):
            AUDIT.audit(self.root)

    def test_chunk_and_full_arrays_must_match(self):
        name = PREFIX / "im2gps3k/reference-batch-00000.npz"
        path = self.root / name
        with np.load(path, allow_pickle=False) as source:
            values = {k: source[k] for k in source.files}
        values["scores"][0, 0] += 0.1
        np.savez(path, **values)
        self.rehash(name)
        with self.assertRaisesRegex(ValueError, "Chunk/full reference"):
            AUDIT.audit(self.root)

    def test_measured_phase_timer_corruption_rejected(self):
        name = PREFIX / "im2gps3k/batches.jsonl"
        self.change_jsonl(name, lambda values: values[0].update(search_s=values[0]["search_s"] + 1))
        with self.assertRaisesRegex(ValueError, "Phase/wall"):
            AUDIT.audit(self.root)

    def test_measured_sample_identity_corruption_rejected(self):
        name = PREFIX / "im2gps3k/batches.jsonl"
        self.change_jsonl(name, lambda values: values[0]["manifest_rows"].__setitem__(0, -1))
        with self.assertRaisesRegex(ValueError, "Measured sample row"):
            AUDIT.audit(self.root)

    def test_fresh_route_arithmetic_corruption_rejected(self):
        name = PREFIX / "im2gps3k/fresh-records.jsonl"
        self.change_jsonl(name, lambda values: values[0].update(route="invalid"))
        with self.assertRaisesRegex(ValueError, "Fresh route arithmetic"):
            AUDIT.audit(self.root)

    def test_scheduler_failure_rejected(self):
        name = Path("collection/sacct.txt")
        path = self.root / name
        path.write_text(path.read_text().replace("COMPLETED", "FAILED", 1))
        self.rehash(name)
        with self.assertRaisesRegex(ValueError, "Scheduler failure"):
            AUDIT.audit(self.root)

    def test_cli_preserves_existing_output(self):
        target = Path(self.temp.name) / "existing.json"
        target.write_text("preserve")
        proc = subprocess.run([sys.executable, str(SOURCE), str(self.root), "--output", str(target)],
                              capture_output=True, text=True, timeout=60)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("FileExistsError", proc.stderr)
        self.assertEqual(target.read_text(), "preserve")


if __name__ == "__main__":
    unittest.main()
