import unittest

from polymarket_explorer.models import Market, OutcomePrice
from polymarket_explorer.strategies import ProbabilityGapStrategy


class StrategyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.market = Market("m1", "Example", None, True, False, 100, 50, (OutcomePrice("Yes", 0.40), OutcomePrice("No", 0.60)))

    def test_emits_research_candidate_when_gap_exceeds_threshold(self) -> None:
        candidates = ProbabilityGapStrategy({("m1", "Yes"): 0.50}, minimum_absolute_gap=0.05).evaluate([self.market])
        self.assertEqual(len(candidates), 1)
        self.assertAlmostEqual(candidates[0].gap, 0.10)
        self.assertIn("validate", candidates[0].rationale)

    def test_ignores_small_gap(self) -> None:
        candidates = ProbabilityGapStrategy({("m1", "Yes"): 0.43}, minimum_absolute_gap=0.05).evaluate([self.market])
        self.assertEqual(candidates, [])
