"""Checks for the saved full-embedding audit; no model or GPU execution.

Small unit fixtures always run. The optional private-bundle checks run when
GEO_TASK5_EMBED_AUDIT_ROOT identifies the extracted evidence, or when the
development workspace has the sibling task5_embed_full_audit directory.
"""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

import numpy as np


REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "analysis/task5_audit_embed_full.py"
SPEC = importlib.util.spec_from_file_location("task5_embed_auditor", SOURCE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)
BUNDLE = Path(os.environ.get("GEO_TASK5_EMBED_AUDIT_ROOT", REPO.parent / "task5_embed_full_audit"))
RUN = Path("results/task5/embed-full-7162800")


def valid_timing():
    return {
        "started_unix_ns": 1000000000, "finished_unix_ns": 2000000000,
        "prepare_s": 0.2, "host_to_device_s": 0.1, "model_s": 0.6,
        "device_to_host_s": 0.1, "batch_wall_s": 1.0,
        "decode_rgb_s": 0.05, "processor_stack_s": 0.14, "prepare_other_s": 0.01,
    }


def valid_memory():
    return {
        "rss_bytes": 1024, "process_peak_rss_bytes": 2048,
        "cuda_allocated_bytes": 256, "cuda_reserved_bytes": 512,
        "cuda_peak_allocated_bytes": 384, "cuda_peak_reserved_bytes": 768,
    }


class EmbeddingAuditUnitTests(unittest.TestCase):
    def test_python39_grammar(self):
        ast.parse(SOURCE.read_text(), feature_version=(3, 9))

    def test_vectors_require_float32_three_finite_unit_blocks(self):
        vectors = np.zeros((2, 2304), dtype=np.float32)
        vectors[:, (0, 768, 1536)] = 1
        AUDIT.validate_vectors(vectors, 2)
        cases = [vectors.astype(np.float64), vectors[:, :-1], vectors[:1]]
        nonfinite = vectors.copy()
        nonfinite[0, 4] = np.nan
        cases.append(nonfinite)
        infinity = vectors.copy()
        infinity[1, 1000] = np.inf
        cases.append(infinity)
        wrong_norm = vectors.copy()
        wrong_norm[0, 768] = 0.5
        cases.append(wrong_norm)
        for values in cases:
            with self.subTest(shape=values.shape, dtype=values.dtype):
                with self.assertRaises((ValueError, AssertionError)):
                    AUDIT.validate_vectors(values, 2)

    def test_valid_timing_keeps_parent_and_child_boundaries(self):
        AUDIT.validate_timing(valid_timing())
        bad_parent = valid_timing()
        bad_parent["batch_wall_s"] += 0.1
        bad_children = valid_timing()
        bad_children["decode_rgb_s"] += 0.05
        for value in (bad_parent, bad_children):
            with self.assertRaises((ValueError, AssertionError)):
                AUDIT.validate_timing(value)

    def test_negative_and_nonfinite_timing_rejected(self):
        for key, number in (("model_s", -0.1), ("batch_wall_s", float("nan")),
                            ("host_to_device_s", float("inf"))):
            value = valid_timing()
            value[key] = number
            with self.subTest(field=key):
                with self.assertRaises((ValueError, AssertionError)):
                    AUDIT.validate_timing(value)

    def test_timestamp_order_rejected(self):
        value = valid_timing()
        value["finished_unix_ns"] = value["started_unix_ns"] - 1
        with self.assertRaises((ValueError, AssertionError)):
            AUDIT.validate_timing(value)

    def test_memory_currents_do_not_exceed_recorded_peaks(self):
        AUDIT.validate_memory(valid_memory())
        for key, number in (("rss_bytes", 4096), ("cuda_allocated_bytes", 1024),
                            ("cuda_reserved_bytes", 1024), ("cuda_peak_allocated_bytes", 1024),
                            ("rss_bytes", -1)):
            value = valid_memory()
            value[key] = number
            with self.subTest(field=key, value=number):
                with self.assertRaises((ValueError, AssertionError)):
                    AUDIT.validate_memory(value)

    def test_close_rejects_nonfinite_or_material_difference(self):
        AUDIT.close(1.0 + 1e-12, 1.0, "fixture")
        for number in (float("nan"), float("inf"), 1.01):
            with self.assertRaises((ValueError, AssertionError)):
                AUDIT.close(number, 1.0, "fixture")


@unittest.skipUnless((BUNDLE / "collection/manifest.json").is_file(), "Private evidence bundle not supplied")
class EmbeddingAuditEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = AUDIT.audit(BUNDLE)

    def copied_bundle(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        target = Path(temporary.name) / "evidence"
        shutil.copytree(BUNDLE, target)
        return target

    def test_actual_complete_bundle_passes_and_remains_unchanged(self):
        self.assertEqual(self.report["status"], "passed")
        self.assertEqual(sum(item["rows"] for item in self.report["datasets"].values()), 7533)
        counts = self.report["measurement_counts"]
        self.assertEqual(counts["conditions"], 54)
        self.assertEqual(counts["measured_batches"], 6208)
        self.assertEqual(counts["warmup_batches"], 108)
        self.assertEqual(counts["measured_image_executions"], 27648)
        self.assertEqual(counts["warmup_image_executions"], 2932)
        self.assertEqual(counts["timing_unique_images"], 1024)
        self.assertEqual(self.report["datasets"]["im2gps3k"]["array_sha256"],
                         "aaeb413a12a5f802bd966409203b1232d7fdc53bf5fbd8a85dce68cef0128c64")
        self.assertEqual(self.report["datasets"]["yfcc4k"]["array_sha256"],
                         "6bf74c5a2a32f995c2012531d53f39d9d328a55cfcb83ad086f3b8fa05b3632e")
        manifest = json.loads((BUNDLE / "collection/manifest.json").read_text())
        for relative, expected in manifest["files"].items():
            data = (BUNDLE / relative).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), expected["sha256"])

    def test_result_excludes_private_operational_fields(self):
        serialized = json.dumps(self.report)
        self.assertNotIn(str(BUNDLE), serialized)
        for marker in ("/home/", "/workspace/", '"account"', '"hostname"',
                       '"username"', '"node"', '"quota"', '"uuid"'):
            self.assertNotIn(marker, serialized)

    def test_transport_corruption_is_detected_without_modifying_original(self):
        target = self.copied_bundle()
        changed = target / RUN / "im2gps3k/selection.json"
        changed.write_bytes(changed.read_bytes() + b" ")
        with self.assertRaises((ValueError, AssertionError)):
            AUDIT.audit(target)

    def test_incorrect_outer_archive_checksum_is_rejected(self):
        archive = BUNDLE.parent / "upload/task5-embed-full-7162800.tar.gz"
        if not archive.is_file():
            self.skipTest("Original private archive not supplied")
        with tempfile.TemporaryDirectory() as temporary:
            sidecar = Path(temporary) / "invalid.sha256"
            sidecar.write_text("0" * 64 + "  " + archive.name + "\n")
            with self.assertRaises((ValueError, AssertionError)):
                AUDIT.audit(BUNDLE, archive=archive, sidecar=sidecar)

    def test_rehashed_measurement_corruption_fails_semantic_audit(self):
        target = self.copied_bundle()
        relative = RUN / "im2gps3k/batches.jsonl"
        path = target / relative
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows[0]["model_s"] += 0.01
        rows[0]["batch_wall_s"] += 0.01
        rows[0]["finished_unix_ns"] += 10000000
        data = ("\n".join(json.dumps(row) for row in rows) + "\n").encode()
        path.write_bytes(data)
        manifest_path = target / "collection/manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["files"][relative.as_posix()] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises((ValueError, AssertionError)):
            AUDIT.audit(target)


if __name__ == "__main__":
    unittest.main()
