"""Soul Loop Soul v0.2 — Embodied Device Simulator & Device Deployment Adapter。

完整實作規格書第 9 節與測試案例 C（Embodied Device Simulation）：
- 實作標準 `DeviceAdapter` 抽象介面的 `SimulatedDeviceAdapter`：
  `connect`、`get_capabilities`、`receive_event`、`execute_action`、
  `get_device_state`、`emergency_stop`、`disconnect`。
- 從 Entity Package 的 `device_manifest.json` 載入硬體能力（或套用安全預設組態）。
- 強制檢查 `DeviceGovernanceProfile` 權限白名單與安全範圍（Range / Rate Limits）：
  未授權硬體動作（例如預設停用的 `motion` / `actuators`）會被立即阻斷（回傳 `allowed=False` 並可選擇拋出 `S009`）。
- 支援即時 `emergency_stop()` 緊急停止機制，一經觸發立即凍結所有輸出動作直到明確解除。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from soul_lang.deployment.base import (
    DeploymentAdapter,
    DeploymentReport,
    DeviceActionResult,
    DeviceAdapter,
    DeviceEvent,
)
from soul_lang.entities.schemas import DeploymentTarget, EntityManifest, SoulEntity
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.security.governance import DeviceGovernanceProfile

# 預設模擬器硬體能力清單（Safe-by-Default：motion 與 actuators 預設停用）
DEFAULT_DEVICE_MANIFEST: dict[str, Any] = {
    "device_id": "sim_desk_companion_01",
    "device_name": "Soul Desk Companion Simulator",
    "capabilities": {
        "display": {"enabled": True, "max_brightness": 100},
        "audio_output": {"enabled": True, "max_volume": 80},
        "audio_input": {"enabled": True},
        "sensors": {"enabled": True, "types": ["presence", "temperature", "button"]},
        "motion": {"enabled": False, "max_angle_deg": 45},
        "actuators": {"enabled": False},
    },
}


class SimulatedDeviceAdapter(DeviceAdapter):
    """可驗證實體裝置整合、權限阻斷與緊急停止機制的軟體模擬器。"""

    def __init__(
        self,
        *,
        entity_runtime: SoulEntityRuntime | None = None,
        device_manifest: dict[str, Any] | None = None,
        governance: DeviceGovernanceProfile | None = None,
        raise_on_blocked: bool = False,
    ) -> None:
        self.entity_runtime = entity_runtime
        self.manifest = device_manifest or json.loads(json.dumps(DEFAULT_DEVICE_MANIFEST))
        self.governance = governance or DeviceGovernanceProfile()
        self.raise_on_blocked = raise_on_blocked

        self.connected: bool = False
        self.emergency_stopped: bool = False
        self.emergency_reason: str | None = None
        self.event_log: list[dict[str, Any]] = []
        self.action_log: list[dict[str, Any]] = []
        self.display_text: str = ""
        self.last_audio: str = ""
        self.registered_capabilities: dict[str, dict[str, Any]] = {}

    def connect(self) -> dict[str, Any]:
        """連線並註冊硬體能力白名單。"""
        self.connected = True
        raw_caps = self.manifest.get("capabilities", {})
        self.registered_capabilities = {}
        for cap_name, cfg in raw_caps.items():
            cap_cfg = cfg if isinstance(cfg, dict) else {"enabled": bool(cfg)}
            self.registered_capabilities[cap_name] = dict(cap_cfg)

        return {
            "connected": True,
            "device_id": self.manifest.get("device_id", "sim_device"),
            "device_name": self.manifest.get("device_name", "Simulated Device"),
            "registered_capabilities": list(self.registered_capabilities.keys()),
        }

    def get_capabilities(self) -> dict[str, Any]:
        """回傳已註冊能力與治理白名單（allowed_capabilities）交集狀態。"""
        allowed_set = {c.lower() for c in self.governance.allowed_capabilities}
        summary: dict[str, Any] = {}
        for cap, cfg in self.registered_capabilities.items():
            hardware_enabled = bool(cfg.get("enabled", False))
            policy_allowed = cap.lower() in allowed_set
            summary[cap] = {
                "hardware_enabled": hardware_enabled,
                "policy_allowed": policy_allowed,
                "effective_allowed": hardware_enabled and policy_allowed and not self.emergency_stopped,
                "config": cfg,
            }
        return summary

    def receive_event(self, event: DeviceEvent) -> dict[str, Any]:
        """接收感測器或使用者輸入事件，並透過 SoulEntityRuntime 產生角色回應。"""
        if not self.connected:
            raise SoulError(
                SoulErrorCode.S007,
                reason="裝置尚未建立連線，無法接收事件。",
                resource=str(self.manifest.get("device_id", "sim_device")),
            )
        if self.emergency_stopped:
            return {
                "handled": False,
                "blocked_reason": f"裝置處於緊急停止狀態（{self.emergency_reason}），已忽略事件。",
                "event_type": event.event_type,
            }

        record = event.model_dump(mode="json")
        self.event_log.append(record)

        reply_text: str | None = None
        turn_data: dict[str, Any] | None = None
        if self.entity_runtime is not None:
            prompt = str(
                event.payload.get("text")
                or event.payload.get("message")
                or f"裝置收到事件 `{event.event_type}`：{json.dumps(event.payload, ensure_ascii=False)}"
            )
            turn = self.entity_runtime.chat(prompt, session_id="device_session", use_model=False)
            reply_text = turn.reply
            turn_data = turn.model_dump(mode="json")
            # 若 display 已獲授權，自動將摘要顯示於螢幕
            if (
                "display" in {c.lower() for c in self.governance.allowed_capabilities}
                and self.registered_capabilities.get("display", {}).get("enabled")
            ):
                self.execute_action("display", {"text": reply_text[:180]})

        return {
            "handled": True,
            "event_type": event.event_type,
            "reply": reply_text,
            "turn": turn_data,
        }

    def execute_action(self, action: str, params: dict[str, Any] | None = None) -> DeviceActionResult:
        """在權限白名單、緊急停止鎖與數值安全範圍保護下執行裝置輸出動作。"""
        params = params or {}
        action_key = action.strip().lower()

        if not self.connected:
            return self._reject(action_key, "裝置尚未連線（Not connected）")

        if self.emergency_stopped:
            return self._reject(
                action_key,
                f"緊急停止已觸發（Emergency Stop Active：{self.emergency_reason}），所有動作皆被凍結。",
            )

        caps = self.get_capabilities()
        cap_info = caps.get(action_key)
        if cap_info is None:
            return self._reject(action_key, f"裝置未宣告能力 `{action_key}`，拒絕未登記硬體操作。")

        if not cap_info["policy_allowed"]:
            return self._reject(
                action_key,
                f"安全治理政策禁止執行硬體動作 `{action_key}`（需使用者明確授權）。",
            )

        if not cap_info["hardware_enabled"]:
            return self._reject(
                action_key,
                f"裝置 Manifest 未啟用硬體能力 `{action_key}`，拒絕越權操作。",
            )

        # 安全範圍檢查（Range Limits）
        cfg = cap_info["config"]
        if action_key == "audio_output" and "volume" in params:
            max_vol = int(cfg.get("max_volume", 80))
            if int(params["volume"]) > max_vol:
                return self._reject(
                    action_key,
                    f"音量 {params['volume']} 超出硬體安全上限 {max_vol}。",
                )

        if action_key == "display":
            self.display_text = str(params.get("text", ""))
        elif action_key == "audio_output":
            self.last_audio = str(params.get("speech", params.get("text", "")))

        result = DeviceActionResult(
            action=action_key,
            allowed=True,
            executed=True,
            output={"applied_params": params},
            device_state={
                "display_text": self.display_text,
                "last_audio": self.last_audio,
                "emergency_stopped": self.emergency_stopped,
            },
        )
        self.action_log.append(result.model_dump(mode="json"))
        return result

    def _reject(self, action: str, reason: str) -> DeviceActionResult:
        """記錄遭阻斷的未授權動作，依設定回傳阻斷結果或拋出標準 S009 錯誤。"""
        res = DeviceActionResult(
            action=action,
            allowed=False,
            executed=False,
            blocked_reason=reason,
            device_state={"emergency_stopped": self.emergency_stopped, "connected": self.connected},
        )
        self.action_log.append(res.model_dump(mode="json"))
        if self.raise_on_blocked:
            raise SoulError(
                SoulErrorCode.S009,
                reason=reason,
                resource=f"device:{action}",
                suggestion="請檢查 DeviceGovernanceProfile 與 device_manifest.json 權限白名單。",
            )
        return res

    def get_device_state(self) -> dict[str, Any]:
        """回傳模擬器完整即時狀態與操作稽核紀錄。"""
        return {
            "device_id": self.manifest.get("device_id", "sim_device"),
            "connected": self.connected,
            "emergency_stopped": self.emergency_stopped,
            "emergency_reason": self.emergency_reason,
            "display_text": self.display_text,
            "last_audio": self.last_audio,
            "event_count": len(self.event_log),
            "action_count": len(self.action_log),
            "capabilities": self.get_capabilities(),
        }

    def emergency_stop(self, reason: str = "User triggered emergency stop") -> dict[str, Any]:
        """觸發最高優先級緊急停止，立即凍結所有輸出與動作。"""
        self.emergency_stopped = True
        self.emergency_reason = reason
        self.display_text = "[EMERGENCY STOP]"
        if self.entity_runtime is not None:
            self.entity_runtime.stop()
        self.action_log.append(
            {
                "action": "EMERGENCY_STOP",
                "allowed": True,
                "executed": True,
                "reason": reason,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        return self.get_device_state()

    def disconnect(self) -> dict[str, Any]:
        """安全斷開模擬裝置連線。"""
        self.connected = False
        return {"connected": False, "device_id": self.manifest.get("device_id", "sim_device")}


class DeviceDeploymentAdapter(DeploymentAdapter):
    """將 Portable Soul Entity 部署至實體裝置或模擬器的標準部署適配器。"""

    target = DeploymentTarget.DEVICE

    def __init__(self) -> None:
        self._active_devices: dict[str, SimulatedDeviceAdapter] = {}

    def _load_package(
        self, package_dir: str | Path
    ) -> tuple[Path, SoulEntity, EntityManifest, dict[str, Any]]:
        pkg = Path(package_dir).resolve()
        entity = SoulEntity.model_validate(json.loads((pkg / "entity.json").read_text(encoding="utf-8")))
        manifest = EntityManifest.model_validate(json.loads((pkg / "entity.manifest.json").read_text(encoding="utf-8")))
        dm_path = pkg / "device_manifest.json"
        if dm_path.exists():
            device_manifest = json.loads(dm_path.read_text(encoding="utf-8"))
        else:
            device_manifest = json.loads(json.dumps(DEFAULT_DEVICE_MANIFEST))
        return pkg, entity, manifest, device_manifest

    def check_compatibility(self, package_dir: str | Path) -> DeploymentReport:
        """檢查實體是否具備裝置部署條件並回報能力相容清單。"""
        pkg, entity, manifest, device_manifest = self._load_package(package_dir)
        warnings: list[str] = []
        has_custom_manifest = (pkg / "device_manifest.json").exists()
        if not has_custom_manifest:
            warnings.append("工作區未提供專屬 `device_manifest.json`，將使用內建 Safe-by-Default 桌面伴侶模擬器配置。")

        raw_caps = device_manifest.get("capabilities", {})
        enabled_hw = [
            name for name, cfg in raw_caps.items()
            if (cfg.get("enabled", False) if isinstance(cfg, dict) else bool(cfg))
        ]
        return DeploymentReport(
            entity_id=entity.entity_id,
            entity_name=entity.name,
            target=DeploymentTarget.DEVICE,
            compatible=True,
            deployed=False,
            status="ready",
            capabilities_enabled=enabled_hw,
            missing_requirements=[],
            warnings=warnings,
            details={
                "device_id": device_manifest.get("device_id", "sim_device"),
                "has_custom_device_manifest": has_custom_manifest,
                "declared_capabilities": list(raw_caps.keys()),
            },
        )

    def deploy(
        self,
        package_dir: str | Path,
        *,
        approved_by_user: bool = False,
        options: dict[str, Any] | None = None,
    ) -> DeploymentReport:
        """載入實體執行期、建立 `SimulatedDeviceAdapter` 並連線註冊硬體能力。"""
        report = self.check_compatibility(package_dir)
        pkg, entity, _, device_manifest = self._load_package(package_dir)
        opts = options or {}

        governance = opts.get("device_governance")
        if not isinstance(governance, DeviceGovernanceProfile):
            governance = DeviceGovernanceProfile()

        runtime = SoulEntityRuntime.from_package(pkg, probe_local_models=False)
        device = SimulatedDeviceAdapter(
            entity_runtime=runtime,
            device_manifest=device_manifest,
            governance=governance,
            raise_on_blocked=bool(opts.get("raise_on_blocked", False)),
        )
        conn_info = device.connect()
        self._active_devices[entity.entity_id] = device

        report.deployed = True
        report.status = "deployed"
        report.runtime_endpoint = f"device://{conn_info['device_id']}/{entity.entity_id}"
        report.details["connection"] = conn_info
        report.details["capabilities"] = device.get_capabilities()
        return report

    def get_device(self, entity_id: str) -> SimulatedDeviceAdapter | None:
        """取得已部署的模擬裝置實例（供事件注入、動作驗證與緊急停止使用）。"""
        return self._active_devices.get(entity_id)
