"""Soul Loop Soul v0.2 — DeploymentManager 與全套部署適配器匯出。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from soul_lang.deployment.base import (
    DeploymentAdapter,
    DeploymentReport,
    DeviceActionResult,
    DeviceAdapter,
    DeviceEvent,
)
from soul_lang.deployment.cloud import CloudDeploymentAdapter
from soul_lang.deployment.device import DeviceDeploymentAdapter, SimulatedDeviceAdapter
from soul_lang.deployment.local import LocalDeploymentAdapter
from soul_lang.entities.schemas import DeploymentTarget


class DeploymentManager:
    """統一管理 Local / Cloud / Device 三大部署目標的相容性檢查與部署路由。"""

    def __init__(self) -> None:
        self.local = LocalDeploymentAdapter()
        self.cloud = CloudDeploymentAdapter()
        self.device = DeviceDeploymentAdapter()
        self._adapters: dict[DeploymentTarget, DeploymentAdapter] = {
            DeploymentTarget.LOCAL: self.local,
            DeploymentTarget.CLOUD: self.cloud,
            DeploymentTarget.DEVICE: self.device,
        }

    def get_adapter(self, target: DeploymentTarget | str) -> DeploymentAdapter:
        """依目標名稱取得對應的部署適配器。"""
        dt = target if isinstance(target, DeploymentTarget) else DeploymentTarget(str(target).lower())
        return self._adapters[dt]

    def check_all(self, package_dir: str | Path) -> dict[str, DeploymentReport]:
        """一次檢查三個目標環境（Local / Cloud / Device）的相容性報告。"""
        return {
            dt.value: adapter.check_compatibility(package_dir)
            for dt, adapter in self._adapters.items()
        }

    def deploy(
        self,
        package_dir: str | Path,
        *,
        target: DeploymentTarget | str = DeploymentTarget.LOCAL,
        approved_by_user: bool = False,
        options: dict[str, Any] | None = None,
    ) -> DeploymentReport:
        """將已組裝的 Portable Soul Entity Package 部署至指定目標。"""
        adapter = self.get_adapter(target)
        return adapter.deploy(package_dir, approved_by_user=approved_by_user, options=options)


__all__ = [
    "DeploymentAdapter",
    "DeploymentManager",
    "DeploymentReport",
    "DeviceActionResult",
    "DeviceAdapter",
    "DeviceDeploymentAdapter",
    "DeviceEvent",
    "LocalDeploymentAdapter",
    "CloudDeploymentAdapter",
    "SimulatedDeviceAdapter",
]
