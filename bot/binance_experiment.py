from __future__ import annotations

import argparse
import fcntl
import json
import os
import time
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv

from bot.binance import BinancePublicClient
from bot.market_rules import as_decimal
from bot.paper_engine import PaperEngineConfig, PaperTradingEngine
from bot.strategy import closed_candles, entry_market_quality, moving_average_decision
from bot.tradingview import TradingViewSignal


DEFAULT_SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")
DEFAULT_RUN_DIR = Path(".paper/binance-24h")
Clock = Callable[[], datetime]
Sleeper = Callable[[float], None]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


@dataclass(frozen=True)
class ExperimentPaths:
    root: Path
    state: Path
    observations: Path
    account: Path
    ledger: Path
    lock: Path
    log: Path

    @classmethod
    def under(cls, root: Path) -> "ExperimentPaths":
        return cls(
            root=root,
            state=root / "experiment-state.json",
            observations=root / "observations.jsonl",
            account=root / "account-state.json",
            ledger=root / "trade-ledger.jsonl",
            lock=root / "runner.lock",
            log=root / "runner.log",
        )


@dataclass(frozen=True)
class ExperimentConfig:
    duration_seconds: int
    poll_seconds: int
    symbols: tuple[str, ...]
    interval: str
    paths: ExperimentPaths

    def validate(self) -> None:
        if self.duration_seconds < 1:
            raise ValueError("duration must be positive")
        if self.poll_seconds < 1:
            raise ValueError("poll interval must be positive")
        if not self.symbols:
            raise ValueError("at least one symbol is required")
        unsupported = set(self.symbols) - set(DEFAULT_SYMBOLS)
        if unsupported:
            raise ValueError(
                f"unsupported experiment symbols: {', '.join(sorted(unsupported))}"
            )
        if self.interval != "5m":
            raise ValueError("the reviewed experiment uses 5m candles")


class BinancePaperExperiment:
    """A resumable, public-data-only Binance Spot paper experiment."""

    def __init__(
        self,
        config: ExperimentConfig,
        *,
        client: BinancePublicClient | None = None,
        engine: PaperTradingEngine | None = None,
        clock: Clock = utc_now,
        sleeper: Sleeper = time.sleep,
    ) -> None:
        config.validate()
        self.config = config
        self.client = client or BinancePublicClient()
        if engine is None:
            os.environ["PAPER_MODE"] = "true"
            os.environ["LIVE_TRADING"] = "false"
            os.environ["PAPER_EXECUTION_EXCHANGE"] = "binance"
            os.environ["PAPER_STATE_PATH"] = str(config.paths.account)
            os.environ["PAPER_LEDGER_PATH"] = str(config.paths.ledger)
            paper_config = PaperEngineConfig.from_env()
            from bot.paper import PaperBroker

            engine = PaperTradingEngine(
                exchange="binance",
                broker=PaperBroker(
                    state_path=paper_config.state_path,
                    ledger_path=paper_config.ledger_path,
                    initial_cash=paper_config.initial_cash,
                    fee_bps=paper_config.fee_bps,
                    slippage_bps=paper_config.slippage_bps,
                    max_total_exposure_pct=paper_config.max_total_exposure_pct,
                ),
            )
        self.engine = engine
        self.clock = clock
        self.sleeper = sleeper

    def _initial_state(self, now: datetime) -> dict[str, Any]:
        deadline = now + timedelta(seconds=self.config.duration_seconds)
        return {
            "schema_version": 1,
            "mode": "paper_only",
            "venue": "binance",
            "status": "running",
            "started_at": now.isoformat(),
            "deadline": deadline.isoformat(),
            "completed_at": None,
            "symbols": list(self.config.symbols),
            "interval": self.config.interval,
            "poll_seconds": self.config.poll_seconds,
            "duration_seconds": self.config.duration_seconds,
            "initial_equity": self.engine.broker.snapshot()["equity"],
            "polls": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "last_success_at": None,
            "last_error": None,
            "last_processed_bars": {},
            "strategy": {
                "name": "cost_aware_confirmed_sma_v2",
                "fast_window": 5,
                "slow_window": 20,
                "confirmation_bars": 3,
                "entry_buffer": "0.001",
                "minimum_edge_buffer": "0.001",
                "required_strength": str(
                    max(
                        Decimal("0.001"),
                        Decimal("2")
                        * (
                            self.engine.broker.fee_rate
                            + self.engine.broker.slippage_rate
                        )
                        + Decimal("0.001"),
                    )
                ),
                "fee_bps": str(
                    self.engine.broker.fee_rate * Decimal("10000")
                ),
                "slippage_bps": str(
                    self.engine.broker.slippage_rate * Decimal("10000")
                ),
                "round_trip_cost": str(
                    Decimal("2")
                    * (
                        self.engine.broker.fee_rate
                        + self.engine.broker.slippage_rate
                    )
                ),
                "max_spread_bps": str(
                    self.engine.broker.slippage_rate * Decimal("10000")
                ),
                "loss_cooldown_minutes": int(
                    self.engine.broker.loss_cooldown.total_seconds() // 60
                ),
                "max_total_exposure_pct": str(
                    self.engine.broker.max_total_exposure_pct
                ),
            },
            "source_policy": {
                "binance_spot_market_data": "enabled_public_api",
                "binance_square": "observe_only_no_public_read_api",
                "binance_stocks": "blocked_until_no_key_market_endpoint_is_verified",
                "margin_futures_options_copy": "excluded_by_risk_policy",
            },
        }

    def _load_or_create_state(self) -> dict[str, Any]:
        now = self.clock()
        if self.config.paths.state.exists():
            state = json.loads(self.config.paths.state.read_text(encoding="utf-8"))
            if (
                state.get("schema_version") == 1
                and state.get("status") == "running"
                and datetime.fromisoformat(state["deadline"]) > now
            ):
                return state
            raise RuntimeError(
                "the run directory contains a finished or expired experiment; "
                "use a new run directory"
            )
        state = self._initial_state(now)
        write_json(self.config.paths.state, state)
        return state

    def _record_observation(self, payload: dict[str, Any]) -> None:
        append_jsonl(
            self.config.paths.observations,
            {
                "timestamp": self.clock().isoformat(),
                "mode": "paper_only",
                "venue": "binance",
                **payload,
            },
        )

    def _process_symbol(self, symbol: str, state: dict[str, Any]) -> None:
        now = self.clock()
        candles = closed_candles(
            self.client.klines(symbol, self.config.interval, 30),
            now_ms=int(now.timestamp() * 1000),
        )
        decision = moving_average_decision(
            candles,
            in_position=symbol in self.engine.broker.positions,
            round_trip_cost=Decimal("2")
            * (
                self.engine.broker.fee_rate
                + self.engine.broker.slippage_rate
            ),
        )
        position = self.engine.broker.positions.get(symbol)
        action = (
            "sell"
            if position is not None and decision.price <= position.stop_price
            else decision.action
        )
        state["successful_requests"] += 1
        state["last_success_at"] = now.isoformat()
        previous_bar = state["last_processed_bars"].get(symbol)
        event: dict[str, Any] = {
            "asset_class": "crypto_spot",
            "symbol": symbol,
            "bar_close_time_ms": decision.bar_close_time_ms,
            "price": str(decision.price),
            "fast_sma": str(decision.fast_sma),
            "slow_sma": str(decision.slow_sma),
            "signal_strength": str(decision.signal_strength),
            "required_strength": str(decision.required_strength),
            "strategy_reason": decision.reason,
            "decision": action,
            "result": "duplicate_bar_skipped"
            if previous_bar == decision.bar_close_time_ms
            else "observed",
        }
        if previous_bar == decision.bar_close_time_ms:
            self._record_observation(event)
            return

        state["last_processed_bars"][symbol] = decision.bar_close_time_ms
        if action == "buy":
            book = self.client.book_ticker(symbol)
            state["successful_requests"] += 1
            state["last_success_at"] = now.isoformat()
            quality = entry_market_quality(
                bid=as_decimal(book["bid_price"], field="book bid"),
                ask=as_decimal(book["ask_price"], field="book ask"),
                max_spread_bps=self.engine.broker.slippage_rate
                * Decimal("10000"),
            )
            event.update(
                {
                    "bid_price": book["bid_price"],
                    "ask_price": book["ask_price"],
                    "spread_bps": str(quality.spread_bps),
                    "market_quality_reason": quality.reason,
                }
            )
            if not quality.allowed:
                event["decision"] = "observe"
                event["result"] = "observed"
                self._record_observation(event)
                return
        if action in {"buy", "sell"}:
            signal = TradingViewSignal(
                action=action,
                symbol=symbol,
                price=str(decision.price),
                timeframe=self.config.interval,
                alert_id=(
                    f"binance-24h-{symbol}-{decision.bar_close_time_ms}-"
                    f"{action}"
                ),
                stop_price=(
                    str(decision.price * Decimal("0.98"))
                    if action == "buy"
                    else None
                ),
            )
            try:
                fill = self.engine.process_signal(signal)
                event["result"] = "paper_fill"
                event["fill"] = fill.to_dict()
            except (ValueError, PermissionError) as error:
                event["result"] = "risk_rejected"
                event["error"] = str(error)
        self._record_observation(event)

    def _close_positions(self) -> None:
        for symbol in list(self.engine.broker.positions):
            try:
                price = as_decimal(
                    self.client.ticker(symbol)["price"],
                    field="experiment end price",
                )
                signal = TradingViewSignal(
                    action="sell",
                    symbol=symbol,
                    price=str(price),
                    timeframe=self.config.interval,
                    alert_id=f"binance-24h-close-{symbol}-{uuid.uuid4().hex}",
                )
                fill = self.engine.process_signal(signal)
                self._record_observation(
                    {
                        "asset_class": "crypto_spot",
                        "symbol": symbol,
                        "decision": "sell",
                        "result": "paper_fill",
                        "fill": {**fill.to_dict(), "reason": "experiment_end"},
                    }
                )
            except Exception as error:
                self._record_observation(
                    {
                        "asset_class": "crypto_spot",
                        "symbol": symbol,
                        "decision": "sell",
                        "result": "close_failed",
                        "error": f"{type(error).__name__}: {error}",
                    }
                )

    def run(self) -> dict[str, Any]:
        self.config.paths.root.mkdir(parents=True, exist_ok=True)
        with self.config.paths.lock.open("w", encoding="utf-8") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise RuntimeError("another experiment runner is already active") from error
            lock.write(str(os.getpid()))
            lock.flush()
            state = self._load_or_create_state()
            deadline = datetime.fromisoformat(state["deadline"])
            while self.clock() < deadline:
                state["polls"] += 1
                for symbol in self.config.symbols:
                    try:
                        self._process_symbol(symbol, state)
                    except Exception as error:
                        state["failed_requests"] += 1
                        state["last_error"] = f"{type(error).__name__}: {error}"
                        self._record_observation(
                            {
                                "asset_class": "crypto_spot",
                                "symbol": symbol,
                                "decision": "none",
                                "result": "data_error",
                                "error": state["last_error"],
                            }
                        )
                write_json(self.config.paths.state, state)
                remaining = (deadline - self.clock()).total_seconds()
                if remaining > 0:
                    self.sleeper(min(self.config.poll_seconds, remaining))

            self._close_positions()
            state["status"] = (
                "completed"
                if state["successful_requests"] > 0
                else "failed_no_market_data"
            )
            state["completed_at"] = self.clock().isoformat()
            write_json(self.config.paths.state, state)
            return state


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def calculate_equity_metrics(
    observations: list[dict[str, Any]], initial_equity: Decimal
) -> tuple[Decimal, Decimal]:
    """Approximate drawdown and gross exposure from timestamped paper events."""
    cash = initial_equity
    positions: dict[str, Decimal] = {}
    last_prices: dict[str, Decimal] = {}
    peak_equity = initial_equity
    max_drawdown = Decimal("0")
    max_gross_exposure = Decimal("0")
    for observation in observations:
        symbol = observation.get("symbol")
        if symbol and observation.get("price") is not None:
            last_prices[symbol] = as_decimal(
                observation["price"], field=f"{symbol} observation price"
            )
        fill = observation.get("fill")
        if fill:
            fill_symbol = str(fill["symbol"])
            cash = as_decimal(fill["cash_after"], field="fill cash_after")
            if fill["side"] == "buy":
                positions[fill_symbol] = as_decimal(
                    fill["quantity"], field="fill quantity"
                )
                last_prices.setdefault(
                    fill_symbol,
                    as_decimal(fill["market_price"], field="fill market price"),
                )
            else:
                positions.pop(fill_symbol, None)

        gross_exposure = sum(
            (
                quantity
                * last_prices.get(symbol, Decimal("0"))
                for symbol, quantity in positions.items()
            ),
            Decimal("0"),
        )
        equity = cash + gross_exposure
        peak_equity = max(peak_equity, equity)
        if peak_equity > 0:
            max_drawdown = max(
                max_drawdown,
                (peak_equity - equity) / peak_equity,
            )
        if equity > 0:
            max_gross_exposure = max(
                max_gross_exposure,
                gross_exposure / equity,
            )
    return max_drawdown, max_gross_exposure


def build_report(paths: ExperimentPaths) -> str:
    if not paths.state.exists():
        raise FileNotFoundError("experiment state does not exist")
    state = json.loads(paths.state.read_text(encoding="utf-8"))
    observations = load_jsonl(paths.observations)
    fills = load_jsonl(paths.ledger)
    ending = (
        json.loads(paths.account.read_text(encoding="utf-8"))
        if paths.account.exists()
        else {}
    )
    sell_fills = [fill for fill in fills if fill.get("side") == "sell"]
    realized = sum(
        (as_decimal(fill["realized_pnl"], field="realized_pnl") for fill in sell_fills),
        Decimal("0"),
    )
    fees = sum(
        (as_decimal(fill["fee"], field="fee") for fill in fills),
        Decimal("0"),
    )
    wins = sum(as_decimal(fill["realized_pnl"], field="pnl") > 0 for fill in sell_fills)
    losses = sum(as_decimal(fill["realized_pnl"], field="pnl") < 0 for fill in sell_fills)
    results = Counter(item.get("result", "unknown") for item in observations)
    rejection_reasons = Counter(
        item.get("error", "unknown")
        for item in observations
        if item.get("result") == "risk_rejected"
    )
    initial_cash = as_decimal(
        state.get("initial_equity", os.getenv("PAPER_INITIAL_CASH_USDT", "10000")),
        field="initial equity",
    )
    ending_equity = as_decimal(ending.get("cash", initial_cash), field="cash")
    for symbol, position in ending.get("positions", {}).items():
        mark = ending.get("last_prices", {}).get(symbol, position["entry_price"])
        ending_equity += as_decimal(
            position["quantity"], field=f"{symbol} quantity"
        ) * as_decimal(mark, field=f"{symbol} mark")
    return_pct = (ending_equity - initial_cash) / initial_cash * Decimal("100")
    max_drawdown, max_gross_exposure = calculate_equity_metrics(
        observations, initial_cash
    )
    completed_trades = len(sell_fills)
    win_rate = (
        Decimal(wins) / Decimal(completed_trades) * Decimal("100")
        if completed_trades
        else Decimal("0")
    )
    gross_profit = sum(
        (
            as_decimal(fill["realized_pnl"], field="pnl")
            for fill in sell_fills
            if as_decimal(fill["realized_pnl"], field="pnl") > 0
        ),
        Decimal("0"),
    )
    gross_loss = -sum(
        (
            as_decimal(fill["realized_pnl"], field="pnl")
            for fill in sell_fills
            if as_decimal(fill["realized_pnl"], field="pnl") < 0
        ),
        Decimal("0"),
    )
    profit_factor = (
        f"{gross_profit / gross_loss:.6f}" if gross_loss > 0 else "不适用"
    )
    requests = int(state.get("successful_requests", 0)) + int(
        state.get("failed_requests", 0)
    )
    success_rate = (
        Decimal(state.get("successful_requests", 0))
        / Decimal(requests)
        * Decimal("100")
        if requests
        else Decimal("0")
    )
    by_symbol: dict[str, dict[str, Decimal | int]] = defaultdict(
        lambda: {
            "round_trips": 0,
            "wins": 0,
            "losses": 0,
            "pnl": Decimal("0"),
            "fees": Decimal("0"),
        }
    )
    for fill in fills:
        symbol_metrics = by_symbol[str(fill["symbol"])]
        symbol_metrics["fees"] += as_decimal(fill["fee"], field="fee")
        if fill["side"] == "sell":
            pnl = as_decimal(fill["realized_pnl"], field="pnl")
            symbol_metrics["round_trips"] += 1
            symbol_metrics["wins"] += int(pnl > 0)
            symbol_metrics["losses"] += int(pnl < 0)
            symbol_metrics["pnl"] += pnl
    symbol_rows = "\n".join(
        f"| {symbol} | {metrics['round_trips']} | "
        f"{metrics['wins']} / {metrics['losses']} | "
        f"{metrics['pnl']:.6f} | {metrics['fees']:.6f} |"
        for symbol, metrics in sorted(by_symbol.items())
    ) or "| 无 | 0 | 0 / 0 | 0 | 0 |"
    rejection_lines = []
    for reason, count in rejection_reasons.most_common():
        if reason.startswith("new paper positions are halted until "):
            reason = "新开仓已由风控冻结至 " + reason.removeprefix(
                "new paper positions are halted until "
            )
        elif " paper positions are cooling down until " in reason:
            reason = "亏损币种仍在冷却期：" + reason
        rejection_lines.append(f"{reason}（{count} 次）")
    rejection_summary = "; ".join(rejection_lines) or "无"
    completed = state.get("status") == "completed"
    is_full_run = completed and int(state.get("duration_seconds", 0)) >= 86_400
    if is_full_run:
        verdict = (
            "24 小时实验按计划完成；结果为亏损或触发风控，"
            "不具备实盘准入资格，状态保持 PAPER_ONLY。"
            if realized < 0 or ending.get("halted_until")
            else "24 小时实验按计划完成；即使结果为正，单次短样本仍不足以进入实盘评估，状态保持 PAPER_ONLY。"
        )
    elif completed:
        verdict = "短时端到端冒烟实验完成；它只验证连接与流程，不是 24 小时结果。"
    else:
        verdict = "实验尚未完成，当前数据只能用于运行状态检查。"
    strategy = state.get("strategy", {})
    return f"""# Binance 纸面试运行报告

> 本报告只记录公开行情驱动的模拟结果，不是投资建议，不包含真实订单。

## 运行结论

{verdict}

- 状态：`{state.get("status")}`
- 开始：`{state.get("started_at")}`
- 计划结束：`{state.get("deadline")}`
- 实际结束：`{state.get("completed_at")}`
- 交易场所与模式：Binance Spot / PAPER_ONLY
- 标的：{", ".join(state.get("symbols", []))}
- 计划时长：{state.get("duration_seconds")} 秒
- 行情周期：{state.get("interval")}，轮询 {state.get("poll_seconds")} 秒
- 时间基准：UTC
- 策略版本：{strategy.get("name", "legacy_sma_v1")}
- 趋势确认：{strategy.get("confirmation_bars", 1)} 根已收盘 K 线
- 最低信号优势：{strategy.get("required_strength", strategy.get("entry_buffer", "0.001"))}
- 模拟成本：单边手续费 {strategy.get("fee_bps", "10")} bps；单边滑点 {strategy.get("slippage_bps", "5")} bps
- 最大实时价差：{strategy.get("max_spread_bps", "未记录")} bps

## 数据与连接质量

- 轮询轮数：{state.get("polls", 0)}
- 成功请求：{state.get("successful_requests", 0)}
- 失败请求：{state.get("failed_requests", 0)}
- 请求成功率：{success_rate:.6f}%
- 最后成功：{state.get("last_success_at")}
- 最后错误：{state.get("last_error") or "无"}
- 观察记录：{len(observations)}
- 结果分类：{dict(sorted(results.items()))}

## 模拟成交

- 成交事件：{len(fills)}
- 完整平仓：{len(sell_fills)}
- 盈利 / 亏损：{wins} / {losses}
- 胜率：{win_rate:.6f}%
- 利润因子：{profit_factor}
- 已实现损益：{realized:.6f} USDT
- 累计模拟手续费：{fees:.6f} USDT
- 期末权益：{ending_equity:.6f} USDT
- 区间收益率：{return_pct:.6f}%
- 估算最大回撤：{max_drawdown * Decimal("100"):.6f}%
- 估算最大总暴露：{max_gross_exposure * Decimal("100"):.6f}%
- 未平仓：{len(ending.get("positions", {}))}
- 风控拒绝：{results.get("risk_rejected", 0)} 次
- 拒绝原因：{rejection_summary}
- 熔断截止：{ending.get("halted_until")}

### 分币种结果

| 币种 | 完整交易 | 盈利 / 亏损 | 已实现损益 USDT | 模拟手续费 USDT |
| --- | ---: | ---: | ---: | ---: |
{symbol_rows}

## 评估方法

- 本次是预先固定规则的向前纸面观察，不是训练集或样本外回测。
- 运行期间没有调整均线窗口、入场缓冲、止损、费用或仓位上限。
- 最大回撤和最大暴露由时间戳观察记录与模拟成交重建，因此属于估算值。

## 信息源与产品边界

- Binance Spot：使用官方公开行情接口，无 API Key。
- Binance Square：官方开发者目录未提供公开读取接口，本轮没有调用私有网页接口或使用登录 Cookie。
- Binance Stocks：官方有 Stocks Trading API，但本轮未在无密钥条件下验证行情端点，因此未纳入自动成交。
- 保证金、合约、期权、跟单：本轮主动排除，避免杠杆与自动化实盘风险。

## 解释限制

24 小时、单一市场阶段和少量标的不足以证明长期盈利能力。无论本轮结果正负，下一步都必须进行覆盖牛市、熊市和震荡期的含费用回测、时间顺序样本外验证与更长时间纸面运行。
"""


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="Binance public-data 24h paper experiment; never submits orders."
    )
    commands = result.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--duration-seconds", type=int, default=86_400)
    run.add_argument("--poll-seconds", type=int, default=300)
    run.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    run.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    status = commands.add_parser("status")
    status.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    report = commands.add_parser("report")
    report.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    report.add_argument("--output", type=Path)
    return result


def main() -> None:
    load_dotenv()
    args = parser().parse_args()
    paths = ExperimentPaths.under(args.run_dir)
    if args.command == "run":
        config = ExperimentConfig(
            duration_seconds=args.duration_seconds,
            poll_seconds=args.poll_seconds,
            symbols=tuple(
                symbol.strip().upper()
                for symbol in args.symbols.split(",")
                if symbol.strip()
            ),
            interval="5m",
            paths=paths,
        )
        state = BinancePaperExperiment(config).run()
        print(json.dumps(state, ensure_ascii=False, indent=2))
    elif args.command == "status":
        if not paths.state.exists():
            raise SystemExit("尚未启动实验")
        print(paths.state.read_text(encoding="utf-8"), end="")
    else:
        text = build_report(paths)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text, encoding="utf-8")
            print(args.output)
        else:
            print(text)


if __name__ == "__main__":
    main()
