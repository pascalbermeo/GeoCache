"""Full ANN evidence audit tests, with optional private-bundle corruption checks.

Set GEO_TASK5_ANN_BUILD_AUDIT_ROOT to a privately extracted bundle. The sibling
workspace audit folder is used when available; portable unit checks always run.
No FAISS index, model or cluster job is loaded or executed.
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
SOURCE = REPO / "analysis/task5_audit_ann_builds.py"
SPEC = importlib.util.spec_from_file_location("ann_build_audit", SOURCE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)
BUNDLE = Path(os.environ.get("GEO_TASK5_ANN_BUILD_AUDIT_ROOT", REPO.parent / "task5_ann_builds_audit"))
HNSW = Path("results/task5/ann-build-full-hnsw-7164448")
IVF = Path("results/task5/ann-build-full-ivfpq-7164449")


class PortableAuditTests(unittest.TestCase):
    def test_python39_grammar_and_no_faiss_import(self):
        tree = ast.parse(SOURCE.read_text(), feature_version=(3, 9))
        imports = [node.names[0].name for node in ast.walk(tree) if isinstance(node, ast.Import)]
        self.assertNotIn("faiss", imports)
        self.assertNotIn("torch", imports)

    def test_memory_counters_are_distinct_but_must_be_positive_integers(self):
        self.assertEqual(AUDIT.memory({"rss_bytes": 2048, "process_peak_rss_bytes": 2000}),
                         {"rss_bytes": 2048, "process_peak_rss_bytes": 2000})
        for bad in (-1, 0, 1.2, True):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                AUDIT.memory({"rss_bytes": bad, "process_peak_rss_bytes": 2000})

    def test_negative_nonfinite_and_failed_phases_rejected(self):
        value = {"status": "passed", "wall_s": 1.0, "process_cpu_s": 2.0,
                 "memory_before": {"rss_bytes": 20, "process_peak_rss_bytes": 19},
                 "memory_after": {"rss_bytes": 30, "process_peak_rss_bytes": 29}}
        self.assertEqual(AUDIT.phase(value)["process_cpu_s"], 2.0)
        for change in ({"wall_s": -1}, {"process_cpu_s": float("nan")},
                       {"wall_s": float("inf")}, {"status": "failed"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                AUDIT.phase(dict(value, **change))

    def test_float_reconciliation_tolerates_roundoff_not_material_changes(self):
        AUDIT.close(3328.531920716001, 3328.5319207160005, "roundoff")
        with self.assertRaises(ValueError):
            AUDIT.close(3328.0, 3329.0, "mismatch")

    def test_cpu_duration_is_not_allocated_core_seconds(self):
        self.assertEqual(AUDIT.cpu_seconds("04:25:16"), 15916)
        self.assertEqual(AUDIT.cpu_seconds("01:06:31.5"), 3991.5)
        with self.assertRaises(ValueError):
            AUDIT.cpu_seconds("01:70:00")

    def test_unsafe_or_symlink_evidence_paths_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "good").write_text("test")
            (root / "link").symlink_to(root / "good")
            self.assertEqual(AUDIT.safe_file(root, "good"), root / "good")
            for name in ("../good", "/etc/passwd", "link", "missing"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    AUDIT.safe_file(root, name)

    def test_array_shape_neighbor_ids_and_order_are_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            q = np.zeros((16, 2304), dtype=np.float32)
            q[:, (0, 768, 1536)] = 1
            np.save(folder / "roundtrip-queries.npy", q)
            scores = np.tile(np.linspace(3, 1, 20, dtype=np.float32), (16, 1))
            rows = np.tile(np.arange(20, dtype=np.int64), (16, 1))
            source_rows = np.linspace(0, 4122118, 16, dtype=np.int64)
            def save():
                np.savez(folder / "roundtrip-reference.npz", scores=scores, rows=rows, source_rows=source_rows)
            save()
            storage = {"training": {"trained": False}}
            AUDIT.validate_arrays(folder, storage, "hnsw")
            rows[0, 0] = rows[0, 1]
            save()
            with self.assertRaises(ValueError):
                AUDIT.validate_arrays(folder, storage, "hnsw")
            rows[0, 0] = 0
            scores[0, 4] = 99
            save()
            with self.assertRaises(ValueError):
                AUDIT.validate_arrays(folder, storage, "hnsw")


@unittest.skipUnless(BUNDLE.is_dir(), "private full ANN build bundle unavailable")
class PrivateBundleAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "bundle"
        shutil.copytree(BUNDLE, self.root)

    def modify(self, name, operation):
        path = self.root / name
        value = json.loads(path.read_text())
        operation(value)
        path.write_text(json.dumps(value) + "\n")
        self.rehash(name)

    def rehash(self, name):
        manifest_path = self.root / "collection/manifest.json"
        manifest = json.loads(manifest_path.read_text())
        data = (self.root / name).read_bytes()
        manifest["files"][str(name)] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        manifest_path.write_text(json.dumps(manifest) + "\n")

    def test_complete_real_bundle_reconciles_and_export_is_allowlisted(self):
        result = AUDIT.audit(self.root)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["verified_payload_hashes"], 39)
        for kind, count in (("hnsw", 831), ("ivfpq", 833)):
            report = result["indexes"][kind]
            self.assertEqual(report["build"]["rows_added"], 4122119)
            self.assertEqual(report["build"]["chunks"], 413)
            self.assertEqual(report["build"]["phase_records"], count)
            self.assertFalse(report["reload"]["source_index_loaded"])
        self.assertTrue(result["indexes"]["ivfpq"]["arrays"]["training"]["selection_reproduced"])
        rendered = json.dumps(result)
        for field in ('"quota"', '"Submit"', '"Start"', '"End"', '"account"', '"hostname"', "/home/", "PRIVATE-EVIDENCE"):
            self.assertNotIn(field, rendered)

    def test_payload_tampering_is_rejected_before_numerical_audit(self):
        with (self.root / HNSW / "roundtrip-queries.npy").open("ab") as stream:
            stream.write(b"tamper")
        with self.assertRaisesRegex(ValueError, "Payload hash"):
            AUDIT.audit(self.root)

    def test_chunk_gap_rejected_even_with_updated_transport_hash(self):
        name = HNSW / "build/chunks.jsonl"
        path = self.root / name
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows[3]["offset"] += 1
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        self.rehash(name)
        with self.assertRaisesRegex(ValueError, "Chunk coverage"):
            AUDIT.audit(self.root)

    def test_aggregate_timing_corruption_rejected(self):
        self.modify(IVF / "build/summary.json", lambda x: x.update(add_wall_s=x["add_wall_s"] + 10))
        with self.assertRaisesRegex(ValueError, "Build aggregate"):
            AUDIT.audit(self.root)

    def test_fresh_reload_source_or_serialization_failure_rejected(self):
        self.modify(HNSW / "reload/summary.json", lambda x: x.update(source_index_loaded=True))
        with self.assertRaisesRegex(ValueError, "Fresh-process"):
            AUDIT.audit(self.root)

    def test_scheduler_failure_is_not_a_passed_audit(self):
        name = Path("collection/sacct.txt")
        path = self.root / name
        path.write_text(path.read_text().replace("7164448|COMPLETED|0:0", "7164448|FAILED|1:0"))
        self.rehash(name)
        with self.assertRaisesRegex(ValueError, "Scheduler failure"):
            AUDIT.audit(self.root)

    def test_unnecessary_private_runtime_fields_are_not_exported(self):
        self.modify(HNSW / "inputs.json", lambda x: x.update(account="PRIVATE_TEST_ONLY", node="PRIVATE_TEST_ONLY"))
        self.assertNotIn("PRIVATE_TEST_ONLY", json.dumps(AUDIT.audit(self.root)))

    def test_cli_refuses_to_overwrite_existing_output(self):
        output = Path(self.temp.name) / "result.json"
        output.write_text("preserve existing output")
        result = subprocess.run([sys.executable, str(SOURCE), str(self.root), "--output", str(output)],
                                capture_output=True, text=True, timeout=20)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output.read_text(), "preserve existing output")


if __name__ == "__main__":
    unittest.main()
