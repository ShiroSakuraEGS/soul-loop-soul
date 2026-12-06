"""Loop 15 狀態機與強制終止條件控制器（規格書第 13.8 & 13.9 節）。"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from soul_lang.errors import SoulError, SoulErrorCode


class LoopState(str, Enum):
    """Soul Loop Soul 0.1 標準 Loop 15 種執行狀態。"""

    IDLE = "IDLE"
    DISCOVERING = "DISCOVERING"
    IDENTIFYING = "IDENTIFYING"
    TRANSFORMING = "TRANSFORMING"
    ORGANIZING = "ORGANIZING"
    ASSEMBLING = "ASSEMBLING"
    CONNECTING = "CONNECTING"
    READY = "READY"
    INTERACTING = "INTERACTING"
    THINKING = "THINKING"
    ACTING = "ACTING"
    OBSERVING = "OBSERVING"
    PAUSED = "PAUSED"
    ERROR = "ERROR"
    STOPPED = "STOPPED"


class StateTransition(BaseModel):
    """單次狀態轉移稽核紀錄。"""

    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    from_state: LoopState
    to_state: LoopState
    note: str = ""


class LoopLimits(BaseModel):
    """強制安全終止條件（規格書第 13.9 節：嚴禁無停止條件的無限循環）。"""

    max_cycles: int = 5
    max_seconds: float = 300.0
    max_errors: int = 3
    max_tokens: int = 100_000
    max_cost_usd: float = 1.0


class LoopController:
    """管理 Loop 狀態機、循環計數、錯誤計數與強制安全終止。"""

    def __init__(self, *, limits: LoopLimits | None = None) -> None:
        self.limits = limits or LoopLimits()
        self.state: LoopState = LoopState.IDLE
        self.history: list[StateTransition] = []
        self.cycles_completed: int = 0
        self.error_count: int = 0
        self.tokens_used: int = 0
        self.cost_usd: float = 0.0
        self.stop_requested: bool = False
        self._started_at: float = time.monotonic()

    def transition(self, next_state: LoopState, note: str = "") -> None:
        """執行狀態轉移並寫入歷史軌跡。"""
        self.history.append(
            StateTransition(from_state=self.state, to_state=next_state, note=note)
        )
        self.state = next_state

    def request_stop(self, reason: str = "使用者請求停止") -> None:
        """設定安全停止旗標並轉入 STOPPED 狀態。"""
        self.stop_requested = True
        self.transition(LoopState.STOPPED, note=reason)

    def record_error(self, reason: str) -> None:
        """累計錯誤次數，達上限時強制終止並拋出 S014。"""
        self.error_count += 1
        self.transition(LoopState.ERROR, note=reason)
        if self.error_count >= self.limits.max_errors:
            self.transition(LoopState.STOPPED, note="達到最大錯誤次數上限，自動終止循環")
            raise SoulError(
                SoulErrorCode.S014,
                reason=f"Loop 錯誤次數達上限（{self.error_count}/{self.limits.max_errors}），最後錯誤：{reason}",
                location="runtime.loop",
                resource="LOOP",
            )

    def check_limits_before_cycle(self) -> None:
        """每次循環開始前強制檢查所有終止條件。"""
        if self.stop_requested or self.state == LoopState.STOPPED:
            raise SoulError(
                SoulErrorCode.S014,
                reason="收到停止指令，已終止後續 Loop 循環。",
                location="runtime.loop",
                resource="LOOP",
            )
        if self.cycles_completed >= self.limits.max_cycles:
            self.transition(LoopState.STOPPED, note="達到最大循環次數")
            raise SoulError(
                SoulErrorCode.S014,
                reason=f"已達最大循環次數上限（{self.limits.max_cycles}）。",
                location="runtime.loop",
                resource="LOOP",
            )
        elapsed = time.monotonic() - self._started_at
        if elapsed > self.limits.max_seconds:
            self.transition(LoopState.STOPPED, note="超出執行時間上限")
            raise SoulError(
                SoulErrorCode.S014,
                reason=f"Loop 執行時間超過上限（{elapsed:.1f}s > {self.limits.max_seconds}s）。",
                location="runtime.loop",
                resource="LOOP",
            )
        if self.tokens_used >= self.limits.max_tokens:
            self.transition(LoopState.STOPPED, note="超出 Token 上限")
            raise SoulError(
                SoulErrorCode.S014,
                reason=f"Token 用量已達上限（{self.tokens_used}/{self.limits.max_tokens}）。",
                location="runtime.loop",
                resource="LOOP",
            )
        if self.cost_usd >= self.limits.max_cost_usd:
            self.transition(LoopState.STOPPED, note="超出成本上限")
            raise SoulError(
                SoulErrorCode.S014,
                reason=f"推論成本已達上限（${self.cost_usd:.4f} / ${self.limits.max_cost_usd:.4f}）。",
                location="runtime.loop",
                resource="LOOP",
            )

    def mark_cycle_complete(self) -> None:
        """記錄單輪循環順利完成。"""
        self.cycles_completed += 1
