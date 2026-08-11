from __future__ import annotations

import argparse
from collections.abc import Sequence

from .backtest import BacktestError, buy_and_hold
from .history import SnapshotStore


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay a local Polymarket observation history in paper mode")
    parser.add_argument("market_id")
    parser.add_argument("outcome")
    parser.add_argument("--stake", type=float, required=True, help="simulated USD stake")
    parser.add_argument("--snapshot-db", default="data/market_snapshots.sqlite")
    args = parser.parse_args(argv)
    try:
        report = buy_and_hold(SnapshotStore(args.snapshot_db).price_history(args.market_id, args.outcome), market_id=args.market_id, outcome=args.outcome, stake=args.stake)
    except BacktestError as exc:
        parser.error(str(exc))
    print(f"Market: {report.market_id} / {report.outcome}")
    print(f"Window: {report.entry_at} → {report.exit_at}")
    print(f"Price: {report.entry_price:.2%} → {report.exit_price:.2%}")
    print(f"Simulated stake: ${report.stake:,.2f}")
    print(f"Mark-to-market: ${report.mark_to_market_value:,.2f}")
    print(f"P&L: ${report.profit_loss:,.2f} ({report.return_pct:+.2%})")
    print("Note: excludes fees, spread, slippage, fills, and settlement; research only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
