from __future__ import annotations

import os
from dataclasses import dataclass

import requests

from bot.tradingview import TradingViewSignal
from bot.paper import PaperFill


@dataclass(frozen=True)
class TelegramNotifier:
    """Outbound-only Telegram notifier for trading alerts.

    It deliberately does not poll messages, accept commands, or expose trading
    controls through Telegram.
    """

    token: str
    chat_id: str

    @classmethod
    def from_env(cls) -> "TelegramNotifier":
        token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        if not token or not chat_id:
            raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set")
        return cls(token=token, chat_id=chat_id)

    def send(self, text: str) -> None:
        response = requests.post(
            f"https://api.telegram.org/bot{self.token}/sendMessage",
            json={"chat_id": self.chat_id, "text": text, "disable_web_page_preview": True},
            timeout=10,
        )
        try:
            payload = response.json()
        except ValueError:
            payload = {}
        if not response.ok or not payload.get("ok"):
            # Never include response.url: it contains the Bot Token.
            description = payload.get("description", f"HTTP {response.status_code}")
            raise RuntimeError(f"Telegram send failed: {description}")

    def notify_signal(self, signal: TradingViewSignal) -> None:
        details = [
            "交易信号（模拟模式）",
            f"币对：{signal.symbol}",
            f"方向：{signal.action}",
        ]
        if signal.price:
            details.append(f"触发价：{signal.price}")
        if signal.timeframe:
            details.append(f"周期：{signal.timeframe}")
        details.append("状态：等待人工确认，未提交订单")
        self.send("\n".join(details))

    def notify_paper_fill(self, fill: PaperFill) -> None:
        self.send("\n".join([
            "模拟成交（不涉及真实资金）",
            f"交易所参考源：{fill.exchange}",
            f"币对：{fill.symbol}",
            f"方向：{fill.side}",
            f"数量：{fill.quantity}",
            f"模拟成交价：{fill.fill_price}",
            f"手续费：{fill.fee}",
            f"已实现盈亏：{fill.realized_pnl}",
        ]))
