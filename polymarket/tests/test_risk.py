from pathlib import Path
import tempfile
import unittest

from polymarket_explorer.paper import PaperBroker
from polymarket_explorer.risk import RiskGate, RiskLimits, RiskRejected


class RiskGateTests(unittest.TestCase):
    def test_rejects_excessive_order(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            broker = PaperBroker(Path(directory) / "paper.sqlite")
            gate = RiskGate(RiskLimits(max_order_cost=10, max_total_cost=20))
            with self.assertRaises(RiskRejected):
                gate.approve_paper_buy(broker, shares=30, price=0.5)

    def test_rejects_excessive_total_exposure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            broker = PaperBroker(Path(directory) / "paper.sqlite")
            broker.buy("m1", "Yes", shares=10, price=0.5)
            gate = RiskGate(RiskLimits(max_order_cost=5, max_total_cost=8))
            with self.assertRaises(RiskRejected):
                gate.approve_paper_buy(broker, shares=8, price=0.5)
