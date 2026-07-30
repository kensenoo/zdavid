from __future__ import annotations

import argparse
import json
import uuid

from dotenv import load_dotenv

from bot.paper_engine import build_paper_engine_from_env
from bot.tradingview import TradingViewSignal


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Risk-gated BTC/ETH spot paper trading (never submits live orders)."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="Show the persistent paper account")
    subparsers.add_parser(
        "check-stops",
        help="Check open positions once and simulate triggered stop exits",
    )

    for action in ("buy", "sell"):
        command = subparsers.add_parser(action, help=f"Create one paper {action} fill")
        command.add_argument("--symbol", required=True, choices=("BTCUSDT", "ETHUSDT"))
        command.add_argument(
            "--price",
            help="Reference price; omit to use the configured venue's public ticker",
        )
        command.add_argument(
            "--id",
            default=None,
            help="Unique signal id; an id is generated when omitted",
        )
        if action == "buy":
            command.add_argument(
                "--stop-price",
                required=True,
                help="Required protective stop used for 1% risk sizing",
            )
    return parser


def main() -> None:
    load_dotenv()
    args = build_parser().parse_args()
    engine = build_paper_engine_from_env()
    if args.command == "status":
        print(json.dumps(engine.broker.snapshot(), ensure_ascii=False, indent=2))
        return
    if args.command == "check-stops":
        fills = [fill.to_dict() for fill in engine.check_stops()]
        print(json.dumps({"mode": "paper", "fills": fills}, ensure_ascii=False, indent=2))
        return

    signal = TradingViewSignal(
        action=args.command,
        symbol=args.symbol,
        price=args.price,
        timeframe="manual",
        alert_id=args.id or f"cli-{uuid.uuid4().hex}",
        stop_price=getattr(args, "stop_price", None),
    )
    fill = engine.process_signal(signal)
    print(json.dumps(fill.to_dict(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
