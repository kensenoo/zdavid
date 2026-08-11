import unittest

from polymarket_explorer.runtime import RuntimeMode, RuntimePolicy, RuntimePolicyError


class RuntimePolicyTests(unittest.TestCase):
    def test_research_mode_rejects_paper_write(self) -> None:
        with self.assertRaises(RuntimePolicyError):
            RuntimePolicy().assert_paper_allowed()

    def test_paper_mode_allows_paper_write(self) -> None:
        RuntimePolicy(RuntimeMode.PAPER).assert_paper_allowed()

    def test_live_mode_is_always_rejected(self) -> None:
        with self.assertRaises(RuntimePolicyError):
            RuntimePolicy(RuntimeMode.LIVE).assert_live_allowed()
