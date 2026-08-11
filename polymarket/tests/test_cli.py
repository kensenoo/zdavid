import unittest

from polymarket_explorer.cli import render
from polymarket_explorer.models import Market, OutcomePrice


class CliTests(unittest.TestCase):
    def test_render_includes_market_details(self) -> None:
        text = render([Market("1", "Test market", None, True, False, 1000, 500, (OutcomePrice("Yes", 0.4),))])
        self.assertIn("Test market", text)
        self.assertIn("Yes: 40.0%", text)
        self.assertIn("$1,000", text)
