from __future__ import annotations

import argparse
from collections.abc import Sequence

from .paper import PaperBroker, PaperTradingError
from .paper_service import PaperTradingService
from .risk import RiskGate, RiskLimits, RiskRejected


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a local-only, risk-gated paper order")
    parser.add_argument("market_id")
    parser.add_argument("outcome")
    parser.add_argument("--shares", type=float, required=True)
    parser.add_argument("--price", type=float, required=True, help="simulated probability price, strictly between 0 and 1")
    parser.add_argument("--max-order-cost", type=float, required=True)
    parser.add_argument("--max-total-cost", type=float, required=True)
    parser.add_argument("--paper-db", default="data/paper_trading.sqlite")
    parser.add_argument("--confirm-paper-order", action="store_true", help="required acknowledgement that this writes a local simulated order only")
    args = parser.parse_args(argv)
    if not args.confirm_paper_order:
        parser.error("refusing to write a paper order without --confirm-paper-order")
    try:
        broker = PaperBroker(args.paper_db)
        service = PaperTradingService(broker, RiskGate(RiskLimits(args.max_order_cost, args.max_total_cost)))
        order = service.buy(args.market_id, args.outcome, shares=args.shares, price=args.price)
    except (PaperTradingError, RiskRejected, ValueError) as exc:
        parser.error(str(exc))
    print(f"Recorded local paper order #{order.id}: {order.market_id} / {order.outcome}")
    print(f"Simulated cost: ${order.cost:,.2f}; remaining simulated cash: ${broker.cash():,.2f}")
    print("No order was submitted to Polymarket or any external service.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
