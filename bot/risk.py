from dataclasses import dataclass


@dataclass(frozen=True)
class RiskLimits:
    max_total_risk_pct: float
    max_symbol_risk_pct: float
    taker_fee_bps: float

    def allow_grid(self, grid_step_pct: float, symbol_risk_pct: float, total_risk_pct: float) -> tuple[bool, str]:
        # Round trip needs a conservative fee buffer, not merely the maker fee.
        minimum_step = (self.taker_fee_bps * 2 + 3) / 10_000
        if grid_step_pct <= minimum_step:
            return False, f"grid step {grid_step_pct:.3%} does not cover fee buffer {minimum_step:.3%}"
        if symbol_risk_pct > self.max_symbol_risk_pct:
            return False, "symbol risk limit exceeded"
        if total_risk_pct > self.max_total_risk_pct:
            return False, "portfolio risk limit exceeded"
        return True, "approved for paper trading"
