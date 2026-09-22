import unittest

from polymarket_explorer.framework import ResearchFramework
from polymarket_explorer.models import Market, OutcomePrice
from polymarket_explorer.scanner import ScanCriteria
from polymarket_explorer.strategies import ProbabilityGapStrategy
from polymarket_explorer.strategy_registry import StrategyRegistry


class StubMarketSource:
    def __init__(self, markets: list[Market]) -> None:
        self.markets = markets
        self.calls: list[tuple[int, bool, bool]] = []

    def list_markets(self, *, limit: int, active: bool = True, closed: bool = False) -> list[Market]:
        self.calls.append((limit, active, closed))
        return self.markets[:limit]


class ResearchFrameworkTests(unittest.TestCase):
    def test_runs_read_only_data_scan_and_strategy_stages(self) -> None:
        market = Market("m1", "Example", None, True, False, 1_000, 500, (OutcomePrice("Yes", 0.4),))
        source = StubMarketSource([market])
        registry = StrategyRegistry([ProbabilityGapStrategy({("m1", "Yes"): 0.5})])
        run = ResearchFramework(source, registry).run(limit=10, criteria=ScanCriteria(min_volume=100))
        self.assertEqual(source.calls, [(10, True, False)])
        self.assertEqual(run.fetched_market_count, 1)
        self.assertEqual(run.eligible_market_count, 1)
        self.assertEqual(len(run.candidates), 1)
        self.assertEqual(run.candidates[0].outcome, "Yes")
