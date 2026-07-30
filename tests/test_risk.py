from bot.risk import RiskLimits


def test_rejects_grid_that_does_not_cover_fees():
    limits = RiskLimits(0.10, 0.05, 10)
    allowed, _ = limits.allow_grid(0.001, 0.01, 0.01)
    assert not allowed


def test_accepts_conservative_paper_grid():
    limits = RiskLimits(0.10, 0.05, 10)
    allowed, _ = limits.allow_grid(0.006, 0.05, 0.10)
    assert allowed
