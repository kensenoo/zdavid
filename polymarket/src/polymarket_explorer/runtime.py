from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class RuntimeMode(str, Enum):
    RESEARCH = "research"
    PAPER = "paper"
    SHADOW = "shadow"
    LIVE = "live"


class RuntimePolicyError(PermissionError):
    pass


@dataclass(frozen=True, slots=True)
class RuntimePolicy:
    """Product-level authority boundary. Live execution is intentionally unavailable."""

    mode: RuntimeMode = RuntimeMode.RESEARCH

    def assert_research_allowed(self) -> None:
        if self.mode is RuntimeMode.LIVE:
            raise RuntimePolicyError("live mode is not implemented or authorized")

    def assert_paper_allowed(self) -> None:
        if self.mode not in (RuntimeMode.PAPER, RuntimeMode.SHADOW):
            raise RuntimePolicyError("paper writes require paper or shadow mode")

    def assert_live_allowed(self) -> None:
        raise RuntimePolicyError("live execution is deliberately disabled in this product")
