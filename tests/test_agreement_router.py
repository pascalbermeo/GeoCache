"""Behavioral checks for empirical geographic-agreement cutoff selection."""
import importlib.util
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "analysis" / "agreement_router.py"
SPEC = importlib.util.spec_from_file_location("agreement_router", SCRIPT)
router = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(router)


class CutoffForTests(unittest.TestCase):
    def choose(self, errors, scores, alpha=0.10, distance=25):
        queries = [{"er": error} for error in errors]
        return router.cutoff_for(queries, scores, distance, alpha)

    def test_lower_cutoff_can_qualify_when_highest_fails(self):
        # One wrong high-score query, then nine correct queries: 1/10 errors.
        self.assertEqual(self.choose([100] + [0] * 9, [9] + [8] * 9), 8)

    def test_risk_can_recover_after_an_intermediate_failure(self):
        # Risk is 0 at 9, 1/2 at 8, then 1/10 at 7.
        self.assertEqual(self.choose([0, 100] + [0] * 8, [9, 8] + [7] * 8), 7)

    def test_lowest_qualifying_cutoff_excludes_later_errors(self):
        self.assertEqual(self.choose([0, 0, 100], [9, 8, 7]), 8)

    def test_no_qualifying_cutoff_returns_none(self):
        self.assertIsNone(self.choose([100, 100, 100], [9, 8, 7]))

    def test_all_correct_returns_lowest_score_including_zero(self):
        self.assertEqual(self.choose([0, 0, 0], [9, 8, 0], alpha=0), 0)

    def test_error_rate_equal_to_alpha_is_accepted(self):
        self.assertEqual(self.choose([100] + [0] * 9, [8] * 10), 8)

    def test_error_equal_to_distance_is_not_wrong(self):
        self.assertEqual(self.choose([25], [8], alpha=0), 8)

    def test_tied_scores_are_accepted_as_a_group(self):
        self.assertIsNone(self.choose([0, 100], [8, 8]))

    def test_empty_input_returns_none(self):
        self.assertIsNone(self.choose([], []))

    def test_query_order_does_not_change_cutoff(self):
        pairs = [(100, 9)] + [(0, 8)] * 9
        for ordered in (pairs[3:] + pairs[:3], list(reversed(pairs))):
            with self.subTest(ordered=ordered):
                errors, scores = zip(*ordered)
                self.assertEqual(self.choose(errors, scores), 8)


if __name__ == "__main__":
    unittest.main()
