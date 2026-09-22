import unittest

from polymarket_explorer.models import Market, OutcomePrice
from polymarket_explorer.strategies import ProbabilityGapStrategy
from polymarket_explorer.strategy_registry import StrategyRegistry


class StrategyRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.market = Market("m1", "Example", None, True, False, 100, 50, (OutcomePrice("Yes", 0.40),))

    def test_evaluates_registered_strategy(self) -> None:
        strategy = ProbabilityGapStrategy({("m1", "Yes"): 0.50}, name="reference-a")
        registry = StrategyRegistry([strategy])
        candidates = registry.evaluate_all([self.market])
        self.assertEqual(registry.names, ("reference-a",))
        self.assertEqual([(candidate.strategy, candidate.outcome) for candidate in candidates], [("reference-a", "Yes")])

    def test_rejects_duplicate_names(self) -> None:
        first = ProbabilityGapStrategy({}, name="duplicate")
        second = ProbabilityGapStrategy({}, name="duplicate")
        registry = StrategyRegistry([first])
        with self.assertRaisesRegex(ValueError, "already registered"):
            registry.register(second)
