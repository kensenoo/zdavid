from __future__ import annotations

import argparse
import json
import uuid

from dotenv import load_dotenv

from bot.ccxt_public import CcxtPublicDataClient, PublicMarketDataError
from bot.paper_engine import build_paper_engine_from_env
from bot.tradingview import TradingViewSignal


PAPER_SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Risk-gated Spot paper trading (never submits live orders)."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="Show the persistent paper account")
    subparsers.add_parser(
        "check-stops",
        help="Check open positions once and simulate triggered stop exits",
    )
    history = subparsers.add_parser(
        "history",
        help="Read public spot OHLCV for research and paper-trading inputs",
    )
    history.add_argument("--exchange", required=True, choices=("okx", "binance", "bitget", "kraken"))
    history.add_argument("--symbol", required=True, choices=PAPER_SYMBOLS)
    history.add_argument("--timeframe", default="1h", choices=("1m", "5m", "15m", "1h", "4h", "1d"))
    history.add_argument("--limit", type=int, default=200)

    for action in ("buy", "sell"):
        command = subparsers.add_parser(action, help=f"Create one paper {action} fill")
        command.add_argument("--symbol", required=True, choices=PAPER_SYMBOLS)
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
    if args.command == "history":
        client = CcxtPublicDataClient(args.exchange)
        try:
            candles = client.fetch_ohlcv(args.symbol, args.timeframe, args.limit)
        except PublicMarketDataError as error:
            raise SystemExit(f"公开行情暂时不可用：{error}") from error
        print(
            json.dumps(
                {
                    "mode": "paper_only",
                    "source": "ccxt_public_ohlcv",
                    "exchange": args.exchange,
                    "symbol": args.symbol,
                    "timeframe": args.timeframe,
                    "candles": candles,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return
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
