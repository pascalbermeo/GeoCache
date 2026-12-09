"""Behavioral checks for the agreement-rule helpers in the router breakdown."""
import importlib.util
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "analysis" / "router_breakdown.py"
SPEC = importlib.util.spec_from_file_location("router_breakdown", SCRIPT)
breakdown = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(breakdown)


def record(agreement, retrieval_km, vlm_km):
    return {"features": {"agreement": agreement},
            "errors_km": {"retrieval": retrieval_km, "vlm": vlm_km}}


class Rule(unittest.TestCase):
    def test_rule_keeps_retrieval_at_or_above_the_cutoff(self):
        self.assertEqual(breakdown.rule(record(1.0, 0, 0), 1), "retrieval")
        self.assertEqual(breakdown.rule(record(0.0, 0, 0), 1), "vlm")

    def test_missing_agreement_goes_to_the_vlm(self):
        self.assertEqual(breakdown.rule(record(None, 0, 0), 0), "vlm")

    def test_missing_error_counts_as_wrong(self):
        recs = [record(0.0, 5, None), record(3.0, 5, 1)]
        self.assertEqual(breakdown.rule_correct(recs, 1), 1)
        self.assertEqual(breakdown.rule_correct(recs, 0), 2)


class BestCutoff(unittest.TestCase):
    def test_picks_the_most_correct(self):
        # Agreement 0: VLM right; agreement 2: retrieval right. Best is t in 1..2.
        recs = [record(0.0, 900, 1), record(2.0, 1, 900)]
        self.assertEqual(breakdown.best_cutoff(recs), 1)

    def test_ties_go_to_the_smaller_cutoff(self):
        recs = [record(5.0, 1, 1)]
        self.assertEqual(breakdown.best_cutoff(recs), 0)


if __name__ == "__main__":
    unittest.main()
