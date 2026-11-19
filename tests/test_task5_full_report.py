"""Matched workloads, resource accounting and explicitly modeled costs.

Portable tests always run; integration tests use optional audited private bundles.
"""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from analysis.task5_full_report import (
    Bundle, REPEATS, allocation, build_report, cost_model, cpu_seconds,
    digest, matched_rows, memory_bytes, pooled,
)

REPO = Path(__file__).resolve().parents[1]
ROOTS = {name: REPO.parent / folder for name, folder in (
    ("embedding", "task5_embed_full_audit"), ("exact", "task5_exact_full_audit"),
    ("builds", "task5_ann_builds_audit"), ("ann", "task5_ann_serve_audit"),
    ("vlm", "task5_vlm_full_audit"))}


def make_bundle(root, contents):
    files = {}
    for name, data in contents.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files[name] = {"bytes": len(data), "sha256": digest(data)}
    (root / "collection").mkdir(exist_ok=True)
    (root / "collection/manifest.json").write_text(json.dumps({"files": files}))
    return Bundle(root)


def synthetic_rows(size, embedding=False):
    offset, query_rows = ("offset", "query_rows") if embedding else ("sample_offset", "manifest_rows")
    selected = list(range(1000, 1512))
    rows = [{"batch_size": size, "count": size, "repeat": repeat,
             offset: start, query_rows: selected[start:start + size],
             "batch_wall_s": float(size), "search_s": size / 2}
            for repeat in range(REPEATS[size]) for start in range(0, 512, size)]
    return rows, selected


class PortableTests(unittest.TestCase):
    def test_matched_prefix_identity_and_pooling_all_shapes(self):
        for size in (1, 2, 4, 8, 16, 32, 64):
            for embedding in (False, True):
                with self.subTest(size=size, embedding=embedding):
                    rows, selected = synthetic_rows(size, embedding)
                    matched = matched_rows(list(reversed(rows)), selected, size, embedding)
                    self.assertEqual(len(matched), 256 // size * REPEATS[size])
                    self.assertEqual(sum(row["count"] for row in matched), 256 * REPEATS[size])
                    stats = pooled(matched, ("search_s",))
                    self.assertEqual(stats["amortized_batch_wall_s_per_query"], 1)
                    self.assertEqual(stats["queries_per_s"], 1)
                    self.assertEqual(stats["search_s_per_query"], .5)
                    self.assertEqual(stats["instrumentation_other_s_per_query"], .5)

    def test_matched_prefix_rejects_misalignment(self):
        for fault in ("duplicate", "identity", "offset", "missing", "repeat", "count"):
            rows, selected = synthetic_rows(64)
            if fault == "duplicate":
                rows[-1] = copy.deepcopy(rows[0])
            elif fault == "identity":
                rows[0]["manifest_rows"][0] = -1
            elif fault == "offset":
                rows[0]["sample_offset"] = 1
            elif fault == "missing":
                rows.pop()
            elif fault == "repeat":
                rows[0]["repeat"] = 8
            else:
                rows[0]["count"] = 63
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                matched_rows(rows, selected, 64)

    def test_actual_cost_uses_unequal_conditional_vlm_cost(self):
        result = cost_model(.024689713848829342, .23277287860378237,
                            .25852125760388844, .21173187122985837, .171875, .01)
        self.assertAlmostEqual(result["modeled_saving_fraction"], -.044370682083)
        self.assertAlmostEqual(result["formal_h_star"], .2167394166)
        self.assertFalse(result["equal_vlm_cost_assumed"])
        self.assertNotAlmostEqual(result["conditional_to_baseline_vlm_time_ratio"], 1)
        self.assertEqual(result["baseline_gpu_slot_s_per_query"], .25852125760388844)
        self.assertAlmostEqual(result["geocache_gpu_slot_s_per_query"], .024689713848829342 + .21173187122985837)

    def test_shared_startup_cancellation_and_distinct_rebuild_horizon(self):
        args = dict(e=.1, r=.2, vb=1., vs=.6, h=.3, rho=.05,
                    startup_e=20, startup_cpu=10, build_core_s=500,
                    session_queries=1000, rebuild_queries=5000)
        no_shared = cost_model(**args)
        shared = cost_model(**args, startup_vlm=100)
        self.assertAlmostEqual(shared["baseline_normalized_cost"] - no_shared["baseline_normalized_cost"], .14)
        self.assertAlmostEqual(shared["geocache_normalized_cost"] - no_shared["geocache_normalized_cost"], .14)
        self.assertEqual(shared["formal_h_star"], no_shared["formal_h_star"])
        self.assertNotEqual(shared["modeled_saving_fraction"], no_shared["modeled_saving_fraction"])
        rebuilt = cost_model(**{**args, "rebuild_queries": 1000})
        self.assertAlmostEqual(rebuilt["geocache_normalized_cost"] - no_shared["geocache_normalized_cost"], .02)
        ve = (1 + 8 * args["rho"]) * args["vs"] / (1 - args["h"])
        fixed = no_shared["geocache_normalized_cost"] - (1 + 8 * args["rho"]) * args["vs"]
        self.assertAlmostEqual(fixed + (1 - no_shared["formal_h_star"]) * ve, no_shared["baseline_normalized_cost"])

    def test_formal_thresholds_not_clamped(self):
        negative = cost_model(.01, 0, 2, .5, .1, 0)
        impossible = cost_model(3, 0, 1, .5, .1, 0)
        self.assertLess(negative["formal_h_star"], 0)
        self.assertEqual(negative["h_star_interpretation"], "nonpositive_formal_threshold")
        self.assertGreater(impossible["formal_h_star"], 1)
        self.assertEqual(impossible["h_star_interpretation"], "unattainable_under_fixed_conditional_cost")

    def test_invalid_cost_inputs_rejected(self):
        for changes in ({"e": float("nan")}, {"rho": -.01}, {"h": 1}, {"h": float("nan")},
                        {"session_queries": 0}, {"rebuild_queries": 1.5}, {"vb": 0}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                cost_model(**{**dict(e=.1, r=.2, vb=1., vs=.5, h=.2, rho=.01), **changes})

    def test_allocation_counted_once_and_execution_scope_preserved(self):
        accounting = (
            "JobIDRaw|State|ExitCode|ElapsedRaw|AllocCPUS|AllocTRES|CPUTimeRAW|TotalCPU|MaxRSS\n"
            "10|COMPLETED|0:0|100|4|cpu=4,gres/gpu:a40=1,gres/gpu=1,mem=32G|400|01:30.5|\n"
            "10.batch|COMPLETED|0:0|100|4|cpu=4,gres/gpu=1,mem=32G|400|01:30.5|1024K\n"
            "10.extern|COMPLETED|0:0|100|4|cpu=4,gres/gpu=1,mem=32G|400|00:00|0\n"
        ).encode()
        with tempfile.TemporaryDirectory() as tmp:
            bundle = make_bundle(Path(tmp), {"collection/sacct.txt": accounting})
            row = allocation(bundle, "10", "example")
        self.assertEqual(row["allocated_gpu_s"], 100)
        self.assertEqual(row["allocated_cpu_core_s"], 400)
        self.assertEqual(row["reported_cpu_execution_s"], 90.5)
        self.assertEqual(row["slurm_batch_maxrss_bytes"], 1024 ** 2)
        self.assertEqual(row["requested_host_memory_bytes"], 32 * 1024 ** 3)
        self.assertIsNone(row["active_gpu_s"])
        self.assertEqual(cpu_seconds("1-01:02:03.5"), 90123.5)
        self.assertEqual(memory_bytes("1.5G"), 1610612736)

    def test_manifest_hash_and_path_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = make_bundle(root, {"data.json": b"{}"})
            self.assertEqual(bundle.js("data.json"), {})
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                bundle.read("../data.json")
            (root / "data.json").write_bytes(b"[]")
            with self.assertRaisesRegex(ValueError, "hash"):
                bundle.js("data.json")
            (root / "alias.json").symlink_to(root / "data.json")
            with self.assertRaisesRegex(ValueError, "symlinks"):
                bundle.js("alias.json")

    def test_existing_output_preserved_before_reading_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            sentinel = Path(tmp) / "keep.txt"
            sentinel.write_text("existing output")
            with self.assertRaises(FileExistsError):
                build_report({}, Path("nonexistent"), tmp)
            self.assertEqual(sentinel.read_text(), "existing output")


@unittest.skipUnless(all((p / "collection/manifest.json").exists() for p in ROOTS.values()),
                     "Private bundles are optional and never committed")
class EvidenceIntegrationTests(unittest.TestCase):
    def test_actual_evidence_reproduces_tables_figures_and_costs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "one"
            tables, report = build_report(ROOTS, REPO / "results/task5", out)
            _, again = build_report(ROOTS, REPO / "results/task5", Path(tmp) / "two")
            self.assertEqual(report, again)
            self.assertEqual(report["table_rows"]["component-timing.csv"], 168)
            self.assertEqual(report["table_rows"]["matched-service.csv"], 154)
            self.assertEqual(len(report["files_sha256"]), 16)
            self.assertEqual(report["observed_ledger_totals"]["allocated_gpu_s"], 13860)
            self.assertEqual(report["observed_ledger_totals"]["allocated_cpu_core_s"], 547560)
            for dataset, expected in (("im2gps3k", -.044370682083), ("yfcc4k", -.272533219675)):
                row = next(r for r in tables["exact-cost-sensitivity.csv"] if r["dataset"] == dataset
                    and r["batch_and_concurrency"] == 64 and r["rho_cpu_core_price_per_gpu_price"] == .01
                    and r["session_queries"] is None)
                self.assertAlmostEqual(row["modeled_saving_fraction"], expected)
            for path in out.iterdir():
                text = path.read_text()
                for marker in ("/home/", "/storage/", "/workspace/", "@gatech.edu", '"query_ids"', '"filename"'):
                    self.assertNotIn(marker, text)


if __name__ == "__main__":
    unittest.main()
