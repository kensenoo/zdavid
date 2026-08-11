from __future__ import annotations

import argparse
from collections.abc import Sequence
from datetime import datetime, timezone

from .client import GammaApiError, GammaClient
from .history import SnapshotStore
from .models import Market
from .scanner import ScanCriteria, scan
from .signals import PriceChange, observe_price_changes


def _money(value: float | None) -> str:
    return "—" if value is None else f"${value:,.0f}"


def _outcomes(market: Market) -> str:
    return ", ".join(f"{item.name}: {item.price:.1%}" if item.price is not None else item.name for item in market.outcomes) or "—"


def render(markets: Sequence[Market]) -> str:
    if not markets:
        return "No markets returned."
    rows = [(market.question, _outcomes(market), _money(market.volume), _money(market.liquidity)) for market in markets]
    headers = ("Market", "Outcomes", "Volume", "Liquidity")
    widths = [max(len(headers[i]), *(len(row[i]) for row in rows)) for i in range(len(headers))]
    line = " | ".join(headers[i].ljust(widths[i]) for i in range(len(headers)))
    divider = "-+-".join("-" * width for width in widths)
    body = [" | ".join(row[i].ljust(widths[i]) for i in range(len(headers))) for row in rows]
    return "\n".join([line, divider, *body])


def render_changes(changes: Sequence[PriceChange]) -> str:
    if not changes:
        return "No prior comparable snapshot or no price change matching the threshold."
    rows = [(change.question, change.outcome, f"{change.previous:.1%}", f"{change.current:.1%}", f"{change.change:+.1%}") for change in changes]
    headers = ("Market", "Outcome", "Previous", "Current", "Change")
    widths = [max(len(headers[i]), *(len(row[i]) for row in rows)) for i in range(len(headers))]
    line = " | ".join(headers[i].ljust(widths[i]) for i in range(len(headers)))
    divider = "-+-".join("-" * width for width in widths)
    body = [" | ".join(row[i].ljust(widths[i]) for i in range(len(headers))) for row in rows]
    return "\n".join([line, divider, *body])


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only Polymarket market explorer")
    parser.add_argument("--limit", type=int, default=10, help="number of active markets to fetch and show (1–100)")
    parser.add_argument("--sort-by", choices=("volume", "liquidity"), default="volume", help="ranking metric")
    parser.add_argument("--min-volume", type=float, default=0.0, help="minimum all-time market volume in USD")
    parser.add_argument("--min-liquidity", type=float, default=0.0, help="minimum market liquidity in USD")
    parser.add_argument("--snapshot-db", default="data/market_snapshots.sqlite", help="local SQLite observation database")
    parser.add_argument("--record-snapshot", action="store_true", help="append the scanned market outcomes to the local database")
    parser.add_argument("--show-changes", action="store_true", help="show price changes versus the preceding local snapshot")
    parser.add_argument("--min-change", type=float, default=0.0, help="minimum absolute probability change, e.g. 0.02 for 2 percentage points")
    args = parser.parse_args(argv)
    try:
        criteria = ScanCriteria(min_volume=args.min_volume, min_liquidity=args.min_liquidity, sort_by=args.sort_by)
        markets = scan(GammaClient().list_markets(limit=args.limit), criteria)
        store = SnapshotStore(args.snapshot_db)
        if args.show_changes:
            # Capture changes against the preceding observation, then append this one.
            boundary = datetime.now(timezone.utc).isoformat()
            print(render_changes(observe_price_changes(markets, store, before=boundary, minimum_absolute_change=args.min_change)))
        else:
            print(render(markets))
        if args.record_snapshot or args.show_changes:
            store.record(markets)
    except (GammaApiError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
