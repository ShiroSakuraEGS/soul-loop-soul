"""Soul Loop Soul v0.2 — Layer 6 Deployment Adapters 抽象基底與標準協定。

嚴格遵守「Soul Entity 與部署環境分離」架構原則：
同一份 Portable Soul Entity Package 不必更改人格與核心定義，
即可透過本機（Local）、雲端（Cloud）與實體裝置（Device）適配器部署運行。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from soul_lang.entities.schemas import DeploymentTarget


class DeploymentReport(BaseModel):
    """部署相容性檢查與啟動結果報告。"""

    entity_id: str
    entity_name: str
    target: DeploymentTarget
    compatible: bool
    deployed: bool
    status: str  # ready / deployed / requires_approval / blocked / failed
    capabilities_enabled: list[str] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    runtime_endpoint: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class DeviceEvent(BaseModel):
    """來自實體裝置或模擬器的輸入事件（語音、感測器、按鈕等）。"""

    event_type: str  # voice_input / button_press / sensor_trigger / message
    payload: dict[str, Any] = Field(default_factory=dict)
    source: str = "device_sensor"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class DeviceActionResult(BaseModel):
    """實體裝置執行輸出動作的審計回傳結果。"""

    action: str
    allowed: bool
    executed: bool
    blocked_reason: str | None = None
    output: dict[str, Any] = Field(default_factory=dict)
    device_state: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class DeploymentAdapter(ABC):
    """所有部署環境適配器（Local / Cloud / Device）的統一基底介面。"""

    target: DeploymentTarget

    @abstractmethod
    def check_compatibility(self, package_dir: str | Path) -> DeploymentReport:
        """在不啟動執行期的情況下，檢查 Entity Package 與目標環境的相容性。"""

    @abstractmethod
    def deploy(
        self,
        package_dir: str | Path,
        *,
        approved_by_user: bool = False,
        options: dict[str, Any] | None = None,
    ) -> DeploymentReport:
        """部署並啟動實體（須遵守安全治理與使用者審批邊界）。"""


class DeviceAdapter(ABC):
    """實體裝置標準硬體抽象介面（規格書第 9 節與 DEPLOYMENT_SPEC）。"""

    @abstractmethod
    def connect(self) -> dict[str, Any]:
        """建立與實體裝置或模擬器的連線。"""

    @abstractmethod
    def get_capabilities(self) -> dict[str, Any]:
        """查詢裝置宣告與目前啟用的硬體能力清單。"""

    @abstractmethod
    def receive_event(self, event: DeviceEvent) -> dict[str, Any]:
        """接收來自硬體感測器、按鍵或語音的輸入事件。"""

    @abstractmethod
    def execute_action(self, action: str, params: dict[str, Any] | None = None) -> DeviceActionResult:
        """在權限白名單與安全範圍檢查下執行輸出動作。"""

    @abstractmethod
    def get_device_state(self) -> dict[str, Any]:
        """取得裝置即時狀態、是否處於緊急停止、動作與事件歷史。"""

    @abstractmethod
    def emergency_stop(self, reason: str = "User triggered emergency stop") -> dict[str, Any]:
        """立即凍結所有硬體輸出與執行通道（最高優先級安全控制）。"""

    @abstractmethod
    def disconnect(self) -> dict[str, Any]:
        """安全中斷裝置連線。"""
