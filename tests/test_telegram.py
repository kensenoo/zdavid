from bot.telegram import TelegramNotifier
from bot.tradingview import TradingViewSignal


def test_signal_notification_text(monkeypatch):
    sent = []
    notifier = TelegramNotifier("token", "chat")
    monkeypatch.setattr(TelegramNotifier, "send", lambda _self, text: sent.append(text))
    notifier.notify_signal(TradingViewSignal("buy", "BTCUSDT", "64000", "5m", "id-1"))
    assert "BTCUSDT" in sent[0]
    assert "等待人工确认" in sent[0]
