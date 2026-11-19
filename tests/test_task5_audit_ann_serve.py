"""ANN evidence audit tests; optional real private bundle, no index/inference run."""
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from analysis import task5_audit_ann_serve as audit

REPO = Path(__file__).resolve().parents[1]
BUNDLE = Path(os.environ.get("GEO_TASK5_ANN_AUDIT_ROOT", REPO.parent / "task5_ann_serve_audit"))
EXACT = Path(os.environ.get("GEO_TASK5_EXACT_AUDIT_ROOT", REPO.parent / "task5_exact_full_audit"))
PUBLISHED = REPO / "results/task5/ann-serve-7171465-7171481-audit.json"


def dump(path, value):
    path.write_text(json.dumps(value) + "\n")


class PortableANNTests(unittest.TestCase):
    def test_source_grammar_no_index_or_model_imports(self):
        source = (REPO / "analysis/task5_audit_ann_serve.py").read_text()
        tree = ast.parse(source, feature_version=(3, 9))
        names = {alias.name.split('.')[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        self.assertFalse(names & {"faiss", "torch", "transformers"})
        self.assertEqual(len(audit.expected_members()), 316)
        self.assertFalse(any(name.endswith((".index", ".faiss", ".pth")) for name in audit.expected_members()))

    def test_recall_missing_and_duplicates_never_gain_credit(self):
        actual = np.array([[4, -1, -1], [2, 2, 8]])
        reference = np.array([[4, 5, 6], [1, 2, 3]])
        metrics = audit.row_recall(actual, reference)
        result = audit.recall_slice(metrics)
        self.assertEqual(result, {"hits": 2, "denominator": 6, "recall": 1 / 3,
                                  "top1_matches": 1, "queries": 2})
        self.assertEqual(audit.recall_slice(metrics, 0, 1)["denominator"], 3)
        with self.assertRaises(ValueError):
            audit.row_recall(actual, np.full_like(reference, -1))

    def test_recall_denominators_and_arithmetic_are_checked(self):
        r = {"hits": 10, "denominator": 20, "recall": 0.5, "top1_matches": 1, "queries": 1}
        audit.recall_check({"raw_deep": r, "filtered_top20": r}, count=1, depth=20)
        for change in ({"denominator": 19}, {"recall": 0.6}, {"hits": True}, {"top1_matches": 2}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit.recall_check({"raw_deep": dict(r, **change), "filtered_top20": r}, count=1, depth=20)

    def arrays(self):
        ids = np.tile(np.arange(23, dtype=np.int64), (2, 1))
        scores = np.tile(np.linspace(3, 1, 23, dtype=np.float32), (2, 1))
        ids[0, -1], scores[0, -1] = -1, np.finfo(np.float32).min
        return {"deep_rows": ids, "deep_scores": scores, "rows": ids[:, :20].copy(),
                "scores": scores[:, :20].copy(), "manifest_rows": np.array([4, 8], dtype=np.int64)}

    def test_array_sentinels_filter_membership_and_sample_alignment(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'arrays.npz'
            a = self.arrays()
            np.savez(p, **a)
            result = audit.array_pack(p, 2, 23, [4, 8])
            self.assertEqual(int((result['deep_rows'] < 0).sum()), 1)
            with self.assertRaisesRegex(ValueError, 'sample order'):
                audit.array_pack(p, 2, 23, [8, 4])
            for mutation in ('duplicate', 'filtered_not_raw', 'score', 'dtype', 'range'):
                b = self.arrays()
                if mutation == 'duplicate': b['deep_rows'][1, 1] = 0
                if mutation == 'filtered_not_raw': b['rows'][1, 0] = 100
                if mutation == 'score': b['scores'][1, 0] = 2.99
                if mutation == 'dtype': b['deep_rows'] = b['deep_rows'].astype(np.int32)
                if mutation == 'range': b['deep_rows'][1, -1] = -2
                np.savez(p, **b)
                with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                    audit.array_pack(p, 2, 23, [4, 8])

    def batch(self):
        return {**{name: 1.0 for name in audit.exact.PHASES}, 'count': 1, 'depth': 20,
                'batch_wall_s': 7.0, 'process_cpu_s': 4.0, 'other_instrumented_group_s': 1.0,
                'amortized_batch_wall_s_per_query': 7.0, 'missing_deep_slots': 1,
                'incomplete_filtered_queries': 1, 'norm_incompatible_queries': 0,
                'sentinel_safe_exclusion_fallback': True}

    def test_component_timing_and_diagnostic_aggregation(self):
        row = self.batch()
        audit.batch_check(row)
        result = audit.aggregate([row, row])
        self.assertEqual(result['queries'], 2)
        self.assertEqual(result['diagnostics']['missing_deep_slots'], 2)
        self.assertEqual(result['diagnostics']['fallback_batches'], 2)
        self.assertEqual(result['other_instrumented_group_s'], 2)
        for change in ({'other_instrumented_group_s': 2}, {'missing_deep_slots': 21},
                       {'sentinel_safe_exclusion_fallback': False}, {'search_s': float('nan')}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit.batch_check(dict(row, **change))

    def test_cpu_duration_short_and_day_forms(self):
        self.assertAlmostEqual(audit.duration('53:16.849'), 3196.849)
        self.assertEqual(audit.duration('01:15:18'), 4518)
        self.assertEqual(audit.duration('1-14:23:29'), 138209)
        for value in ('5', '00:60:00', '-1:00:00'):
            with self.subTest(value=value), self.assertRaises((ValueError, TypeError)):
                audit.duration(value)

    def test_cli_refuses_existing_output_without_auditing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'audit.json'
            p.write_text('keep')
            r = subprocess.run([sys.executable, '-m', 'analysis.task5_audit_ann_serve', 'missing',
                                '--exact-root', 'missing', '--output', str(p)], cwd=REPO,
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('Output already exists', r.stderr)
            self.assertEqual(p.read_text(), 'keep')


@unittest.skipUnless(BUNDLE.is_dir() and EXACT.is_dir(), 'Private ANN and exact bundles not available')
class PrivateANNTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actual = audit.audit(BUNDLE, EXACT)

    def copy(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        target = Path(t.name) / 'bundle'
        shutil.copytree(BUNDLE, target)
        return target

    def rehash(self, root, *names):
        path = root / 'collection/manifest.json'
        m = audit.js(path)
        for name in names:
            p = root / name
            m['files'][name] = {'bytes': p.stat().st_size, 'sha256': audit.digest(p)}
        dump(path, m)

    def test_actual_bundle_and_public_reproduction(self):
        result = self.actual
        self.assertTrue(result['sequential_jobs_verified'])
        self.assertTrue(result['same_recorded_node_as_exact_verified'])
        self.assertFalse(result['frozen_coverage_applicable'])
        self.assertEqual(result['verified_payload_hashes'], 316)
        for kind, seconds in [('hnsw', 431), ('ivfpq', 609)]:
            job = result['jobs'][kind]
            self.assertEqual(job['accounting']['elapsed_s'], seconds)
            self.assertEqual(job['accounting']['allocated_cpu_core_s'], seconds * 16)
            self.assertEqual(len(job['full_population']), 10)
            self.assertEqual(len(job['conditions']), 270)
            self.assertEqual(len(job['pooled_timing']), 70)
            self.assertEqual(len(job['matched256_timing']), 70)
            self.assertEqual(job['timing_totals']['measured_batches'], 31040)
            self.assertEqual(job['timing_totals']['measured_query_executions'], 138240)
            self.assertEqual(job['timing_totals']['full_incomplete_filtered_queries'], 0)
            self.assertEqual(job['timing_totals']['measured_norm_incompatible_queries'], 0)
        self.assertEqual(result['jobs']['hnsw']['timing_totals']['full_missing_deep_slots'], 1102)
        self.assertEqual(result['jobs']['ivfpq']['timing_totals']['full_missing_deep_slots'], 1560)
        if PUBLISHED.exists():
            self.assertEqual(result, audit.js(PUBLISHED))
        text = json.dumps(result)
        self.assertNotIn('query_id', text)
        self.assertNotIn('photographer', text)
        self.assertNotIn('NodeList', text)
        self.assertNotIn(str(BUNDLE.resolve()), text)

    def test_payload_and_unexpected_manifest_members_are_rejected(self):
        root = self.copy()
        p = root / (audit.prefix('hnsw') + 'runtime.json')
        p.write_text(p.read_text() + ' ')
        with self.assertRaisesRegex(ValueError, 'Payload checksum'):
            audit.transport(root)
        self.rehash(root, str(p.relative_to(root)))
        m = audit.js(root / 'collection/manifest.json')
        m['files']['unexpected.txt'] = {'bytes': 0, 'sha256': '0' * 64}
        dump(root / 'collection/manifest.json', m)
        with self.assertRaisesRegex(ValueError, 'membership'):
            audit.transport(root)

    def test_executed_source_change_is_rejected_after_rehash(self):
        root = self.copy()
        name = audit.prefix('hnsw') + 'task5_ann_serve_full.py'
        p = root / name
        p.write_text(p.read_text() + '\n# altered\n')
        self.rehash(root, name)
        with self.assertRaisesRegex(ValueError, 'Executed ANN source'):
            audit.audit(root, EXACT)

    def test_scheduler_failure_and_overlap_are_rejected(self):
        root = self.copy()
        p = root / 'collection/sacct.txt'
        original = p.read_text()
        p.write_text(original.replace('COMPLETED', 'FAILED', 1))
        with self.assertRaisesRegex(ValueError, 'Scheduler failure'):
            audit.accounting(root)
        records = audit.csv.DictReader(audit.io.StringIO(original.split('\nSTDERR:', 1)[0]), delimiter='|')
        by_id = {r['JobIDRaw']: r for r in records}
        p.write_text(original.replace(by_id[audit.JOBS['ivfpq']]['Start'], by_id[audit.JOBS['hnsw']]['Start']))
        with self.assertRaisesRegex(ValueError, 'overlapped'):
            audit.accounting(root)

    def test_full_array_recall_corruption_is_rejected(self):
        root = self.copy()
        name = audit.prefix('hnsw') + 'search-32/im2gps3k/full-batches.jsonl'
        p = root / name
        records = audit.rows(p)
        record = records[0]['recall']['raw_deep']
        record['hits'] -= 1
        record['recall'] = record['hits'] / record['denominator']
        p.write_text(''.join(json.dumps(r) + '\n' for r in records))
        self.rehash(root, name)
        with self.assertRaisesRegex(ValueError, 'Independent array recall'):
            audit.audit(root, EXACT)

    def test_full_record_route_arithmetic_corruption_is_rejected(self):
        root = self.copy()
        name = audit.prefix('hnsw') + 'search-32/im2gps3k/full-records.jsonl'
        p = root / name
        records = audit.rows(p)
        records[0]['route'] = 'vlm' if records[0]['route'] == 'retrieval' else 'retrieval'
        p.write_text(''.join(json.dumps(r) + '\n' for r in records))
        self.rehash(root, name)
        with self.assertRaisesRegex(ValueError, 'route arithmetic'):
            audit.audit(root, EXACT)

    def test_measured_timer_corruption_is_rejected(self):
        root = self.copy()
        name = audit.prefix('hnsw') + 'search-32/im2gps3k/batches.jsonl'
        p = root / name
        records = audit.rows(p)
        records[0]['search_s'] += 1
        p.write_text(''.join(json.dumps(r) + '\n' for r in records))
        self.rehash(root, name)
        with self.assertRaisesRegex(ValueError, 'Phase/wall'):
            audit.audit(root, EXACT)


if __name__ == '__main__':
    unittest.main()
