"""VLM evidence audit checks; no model, HTTP, GPU or cluster job is executed.

Portable tests always run; private-bundle tests use GEO_TASK5_VLM_AUDIT_ROOT or
the sibling task5_vlm_full_audit folder when available. Numerical corruptions
refresh transport hashes to exercise scientific checks beyond file integrity.
"""
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from analysis import task5_audit_vlm_full as audit

REPO = Path(__file__).resolve().parents[1]
BUNDLE = Path(os.environ.get("GEO_TASK5_VLM_AUDIT_ROOT", REPO.parent / "task5_vlm_full_audit"))
EXPORT = REPO / "results/task5/vlm-full-7163423-audit.json"


class PortableTests(unittest.TestCase):
    def test_plan_counts_subsets_and_balanced_caps(self):
        rows = audit.plan()
        self.assertEqual(len(rows), 112)
        self.assertEqual(sum(r["measured_requests_planned"] for r in rows), 26740)
        self.assertEqual(sum(r["warmup_requests_planned"] for r in rows), 4064)
        self.assertEqual(sum(r["measured_groups_planned"] for r in rows), 7600)
        for dataset in audit.COUNTS:
            for workload in ("baseline", "escalated"):
                for cap in audit.CAPS:
                    self.assertEqual(sorted(r["repeat"] for r in rows if
                        (r["dataset"], r["workload"], r["client_group_size"]) == (dataset, workload, cap)), [0,1,2,3])
        self.assertEqual(len(audit.expected_members()), 32)

    def test_percentiles_allocation_and_empty_peak_scopes(self):
        self.assertEqual(audit.percentile([4,1,2,3], .5), 2.5)
        self.assertAlmostEqual(audit.percentile([4,1,2,3], .95), 3.85)
        self.assertIsNone(audit.percentile([], .5))
        self.assertEqual(audit.cpu_seconds("1-02:03:04"), 93784)
        self.assertEqual(audit.peak([])["max_sampled_gpu_device_memory_used_mib"], None)
        with self.assertRaises(ValueError):
            audit.cpu_seconds("00:60:00")
        for value in (-1, float("inf"), float("nan"), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit.finite(value, "test")

    def test_aggregate_distinguishes_request_latency_and_batch_amortization(self):
        requests = [{"client_wall_s": wall, "payload_prepare_s": .1, "valid_response": True,
            "result":{"attempts":1,"prompt_tokens":100,"completion_tokens":12}} for wall in (1,3)]
        groups = [{"group_wall_s":4.0,"full_group":True}]
        got = audit.aggregate(requests, groups)
        self.assertEqual(got["sum_group_wall_s"], 4)
        self.assertEqual(got["requests_per_s_all_outcomes"], .5)
        self.assertEqual(got["amortized_group_wall_s_per_request"], 2)
        self.assertEqual(got["request_client_wall_p95_s"], 2.9)
        self.assertEqual(got["group_wall_p95_s"], 4)
        self.assertEqual(got["total_prompt_tokens"], 200)
        with self.assertRaises(ValueError):
            audit.aggregate([], [])

    def test_path_guards_and_python39_no_execution_imports(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "valid").write_text("ok")
            (root / "link").symlink_to(root / "valid")
            self.assertEqual(audit.safe_file(root,"valid"), root / "valid")
            for path in ("../valid", "/tmp/valid", "link", "missing"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    audit.safe_file(root,path)
        source = Path(audit.__file__).read_text()
        tree = ast.parse(source, feature_version=(3,9))
        imported = {n.name.split('.')[0] for node in ast.walk(tree) if isinstance(node,ast.Import) for n in node.names}
        self.assertFalse(imported & {"torch","faiss","requests","subprocess","importlib"})
        self.assertFalse(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
                             and n.func.id in {"eval","exec","compile"} for n in ast.walk(tree)))


@unittest.skipUnless(BUNDLE.is_dir(), "Private VLM bundle is not available")
class PrivateBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actual = audit.audit(BUNDLE)

    def fixture(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "evidence"
        shutil.copytree(BUNDLE, root)
        return root

    def refresh(self, root, relative):
        path = root / relative
        manifest_path = root / "collection/manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["files"][relative] = {"bytes":path.stat().st_size,
                                      "sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
        manifest_path.write_text(json.dumps(manifest))

    def mutate_json(self, root, name, change):
        relative = audit.PREFIX + "/" + name
        path = root / relative
        value = json.loads(path.read_text())
        change(value)
        path.write_text(json.dumps(value))
        self.refresh(root,relative)

    def mutate_row(self, root, name, change):
        relative = audit.PREFIX + "/" + name
        path = root / relative
        rows = path.read_text().splitlines()
        row = json.loads(rows[0])
        change(row)
        rows[0] = json.dumps(row)
        path.write_text("\n".join(rows) + "\n")
        self.refresh(root,relative)

    def test_actual_bundle_reproduces_committed_export_and_scientific_limits(self):
        self.assertEqual(self.actual, json.loads(EXPORT.read_text()))
        self.assertEqual(self.actual["counts"]["valid_responses_including_warmup"], 30804)
        self.assertEqual(len(self.actual["pooled"]),28)
        self.assertEqual(len(self.actual["paired_workloads"]),14)
        self.assertEqual(self.actual["memory"]["all_samples"]["samples"],12478)
        self.assertEqual(self.actual["memory"]["all_samples"]["max_sampled_gpu_device_memory_used_mib"],41591)
        self.assertEqual(self.actual["allocation"]["allocated_gpu_seconds"],12666)
        self.assertEqual(self.actual["allocation"]["allocated_cpu_core_seconds"],101328)
        self.assertEqual(self.actual["allocation"]["measured_cpu_execution_s"],13039)
        self.assertTrue(all(p["equal_vlm_cost_assumed"] is False for p in self.actual["paired_workloads"]))
        rendered = json.dumps(self.actual)
        selection = json.loads((BUNDLE / audit.PREFIX / "selection.json").read_text())
        for data in selection["datasets"].values():
            for image in data["images"]:
                self.assertNotIn(image["filename"],rendered)
        for key in ('"filename"','"manifest_row"','"gps"','"NodeList"','"Account"','"Submit"'):
            self.assertNotIn(key,rendered)

    def test_payload_tampering_and_unexpected_members_rejected(self):
        root = self.fixture()
        target = root / audit.PREFIX / "groups.jsonl"
        target.write_text(target.read_text()+"\n")
        with self.assertRaisesRegex(ValueError,"Payload checksum"):
            audit.audit(root)
        root = self.fixture()
        p = root / "collection/manifest.json"
        m = json.loads(p.read_text());m["files"]["unlisted.txt"]={"bytes":1,"sha256":"0"*64}
        p.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError,"membership"):
            audit.audit(root)

    def test_source_and_selection_tampering_rejected_even_after_transport_rehash(self):
        for name in ("vlm_client.py","selection.json"):
            with self.subTest(name=name):
                root = self.fixture();relative = audit.PREFIX+"/"+name
                p = root/relative;p.write_bytes(p.read_bytes()+b"\n")
                self.refresh(root,relative)
                with self.assertRaisesRegex(ValueError,"source differs|selection/preflight"):
                    audit.audit(root)

    def test_response_validity_and_timer_arithmetic_are_audited(self):
        changes = (lambda r:r["result"].update(attempts=2),
                   lambda r:r.update(client_remainder_s=r["client_remainder_s"]+1),
                   lambda r:r["result"].update(gps=[91,0]))
        for change in changes:
            root = self.fixture();self.mutate_row(root,"requests.jsonl",change)
            with self.assertRaises(ValueError):
                audit.audit(root)

    def test_group_membership_and_amortization_are_audited(self):
        for change in (lambda r:r.update(query_offset=7),
                       lambda r:r.update(amortized_group_wall_s_per_request=0)):
            root = self.fixture();self.mutate_row(root,"groups.jsonl",change)
            with self.assertRaisesRegex(ValueError,"group identity|amortization"):
                audit.audit(root)

    def test_condition_and_paired_aggregates_are_recomputed(self):
        root = self.fixture()
        self.mutate_row(root,"conditions.jsonl",lambda r:r.update(sum_group_wall_s=r["sum_group_wall_s"]+1))
        with self.assertRaisesRegex(ValueError,"condition aggregate"):
            audit.audit(root)
        root = self.fixture()
        self.mutate_json(root,"summary.json",lambda s:s["paired_workloads"][0].update(equal_vlm_cost_assumed=True))
        with self.assertRaisesRegex(ValueError,"paired summaries"):
            audit.audit(root)

    def test_memory_phase_and_startup_windows_are_checked(self):
        root = self.fixture()
        self.mutate_json(root,"memory-summary.json",lambda s:s["all_samples"].update(samples=1))
        with self.assertRaisesRegex(ValueError,"memory summary"):
            audit.audit(root)
        root = self.fixture()
        self.mutate_json(root,"startup.json",lambda s:s.update(server_ready_wall_s=0))
        with self.assertRaisesRegex(ValueError,"startup windows"):
            audit.audit(root)

    def test_failed_scheduler_accounting_is_not_accepted(self):
        root = self.fixture();relative="collection/sacct.txt"
        p=root/relative;p.write_text(p.read_text().replace("COMPLETED","FAILED",1));self.refresh(root,relative)
        with self.assertRaisesRegex(ValueError,"accounting is not complete"):
            audit.audit(root)

    def test_nested_export_fields_do_not_copy_unnecessary_metadata(self):
        root=self.fixture()
        self.mutate_json(root,"server-runtime.json",lambda s:s["packages"].update(private_account="PRIVATE_SENTINEL"))
        result=audit.audit(root)
        self.assertNotIn("PRIVATE_SENTINEL",json.dumps(result))
        self.assertEqual(result,self.actual)

    def test_cli_does_not_overwrite_existing_output(self):
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"audit.json";output.write_text("preserve")
            result=subprocess.run([sys.executable,"-m","analysis.task5_audit_vlm_full",str(BUNDLE),
                "--output",str(output)],cwd=REPO,capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("Output exists",result.stderr)
            self.assertEqual(output.read_text(),"preserve")


if __name__ == "__main__":
    unittest.main()
