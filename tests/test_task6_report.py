"""Task 6 integrated reproduction, privacy and output-preservation checks."""
import ast
import csv
import json
import os
from pathlib import Path
import tempfile
import unittest

from analysis.task6_report import build_report

REPO=Path(__file__).resolve().parents[1]
EVIDENCE=Path(os.environ.get("GEO_TASK6_EVIDENCE_ROOT",REPO.parent/"private_extracted"))
TASK4=EVIDENCE/"task4-full-7152616-7152619"
ROOTS={"embedding":EVIDENCE/"task5-embed-full-7162800",
       "exact":EVIDENCE/"task5-exact-full-7164446",
       "vlm":EVIDENCE/"task5-vlm-full-7163423"}


class PortableReportTests(unittest.TestCase):
    def test_existing_outputs_are_preserved_before_any_read(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"keep.txt";path.write_text("original")
            with self.assertRaises(ValueError):build_report("absent",{},REPO,Path(temp))
            self.assertEqual(path.read_text(),"original")

    def test_analysis_parses_on_python39_without_model_or_network_imports(self):
        for path in (REPO/"analysis").glob("task6_*.py"):
            tree=ast.parse(path.read_text(),feature_version=(3,9))
            names={a.name.split('.')[0] for node in ast.walk(tree) if isinstance(node,ast.Import) for a in node.names}
            self.assertFalse(names & {"torch","faiss","transformers","requests","subprocess"},path.name)


@unittest.skipUnless(TASK4.is_dir() and all(p.is_dir() for p in ROOTS.values()),"Private Task 4/5 inputs unavailable")
class PrivateReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.first=Path(cls.temp.name)/"first"
        cls.second=Path(cls.temp.name)/"second"
        cls.report=build_report(TASK4,ROOTS,REPO,cls.first)
        build_report(TASK4,ROOTS,REPO,cls.second)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_full_artifact_reproduction(self):
        self.assertEqual({p.name for p in self.first.iterdir()},{p.name for p in self.second.iterdir()})
        for path in self.first.iterdir():
            self.assertEqual(path.read_bytes(),(self.second/path.name).read_bytes(),path.name)
        self.assertEqual(self.report["evidence_audit"]["accuracy_fractions_verified"],112)
        self.assertEqual(self.report["evidence_audit"]["records"],16605)
        self.assertEqual(self.report["table_rows"]["cost-coverage"],224)
        self.assertEqual(self.report["cost_settings"]["verified_grid_rows"]["ann-hypothetical-cost-sensitivity.csv"],2240)

    def test_aggregate_exports_exclude_source_identities_and_runtime_metadata(self):
        text="\n".join(p.read_text() for p in self.first.iterdir())
        identities=set()
        for path in TASK4.rglob("records.jsonl"):
            for line in path.read_text().splitlines():
                row=json.loads(line)
                identities.update((row["query_id"],row["photographer"],row["run_id"],row["policy_id"]))
        for value in identities:
            self.assertNotIn(json.dumps(value),text)
            if '@' in value or '.jpg' in value:self.assertNotIn(value,text)
        for forbidden in ("/workspace/","/home/","users.noreply.github.com","CUDA_VISIBLE_DEVICES"):
            self.assertNotIn(forbidden,text)
        for path in self.first.glob("*.csv"):
            with path.open() as stream:fields=csv.DictReader(stream).fieldnames
            self.assertFalse(set(fields)&{"query_id","photographer","run_id","policy_id","node","user","hostname"})


if __name__=="__main__":unittest.main()
