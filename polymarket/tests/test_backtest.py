import unittest

from polymarket_explorer.backtest import BacktestError, buy_and_hold


class BacktestTests(unittest.TestCase):
    def test_calculates_mark_to_market_return(self) -> None:
        report = buy_and_hold(
            [("2026-01-01T00:00:00+00:00", 0.25), ("2026-01-02T00:00:00+00:00", 0.50)],
            market_id="m1",
            outcome="Yes",
            stake=100,
        )
        self.assertEqual(report.shares, 400)
        self.assertEqual(report.mark_to_market_value, 200)
        self.assertEqual(report.profit_loss, 100)
        self.assertEqual(report.return_pct, 1)

    def test_rejects_single_observation(self) -> None:
        with self.assertRaises(BacktestError):
            buy_and_hold([("2026-01-01T00:00:00+00:00", 0.5)], market_id="m1", outcome="Yes", stake=100)

    def test_rejects_invalid_stake(self) -> None:
        with self.assertRaises(BacktestError):
            buy_and_hold([("a", 0.5), ("b", 0.6)], market_id="m1", outcome="Yes", stake=0)
