from pathlib import Path
import tempfile
import unittest

from polymarket_explorer.alpha import AlphaCandidate, ProbabilityEstimate
from polymarket_explorer.lifecycle import StrategyLifecycle, StrategyState
from polymarket_explorer.paper import PaperBroker
from polymarket_explorer.portfolio import PortfolioLimits, PortfolioManager, PortfolioRejected
from polymarket_explorer.shadow import observe


class PortfolioLifecycleShadowTests(unittest.TestCase):
    def test_portfolio_blocks_market_concentration(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            broker = PaperBroker(Path(directory) / "paper.sqlite")
            broker.buy("m1", "Yes", shares=10, price=0.5)
            manager = PortfolioManager(PortfolioLimits(max_market_cost=8, max_total_cost=20))
            with self.assertRaises(PortfolioRejected):
                manager.approve(broker, market_id="m1", proposed_cost=4)

    def test_lifecycle_promotes_only_to_paper(self) -> None:
        lifecycle = StrategyLifecycle()
        lifecycle.register("reference-a", "experiment:001")
        self.assertEqual(lifecycle.promote_to_paper("reference-a", "report:001").state, StrategyState.PAPER)

    def test_shadow_observation_has_no_execution_semantics(self) -> None:
        candidate = AlphaCandidate.from_estimate(ProbabilityEstimate("m1", "Yes", 0.6, "model", 0.8, True), 0.5)
        self.assertIn("no order", observe(candidate).reason)
