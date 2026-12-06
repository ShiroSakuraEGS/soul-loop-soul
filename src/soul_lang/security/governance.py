"""v0.2 權限設定檔（PermissionProfile）與三態審批治理模型（規格書第 4 & 10 節）。"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ApprovalStatus(str, Enum):
    """v0.2 統一三態安全審批結論（語法通過不代表獲得操作授權）。"""

    AUTO_APPROVED = "AUTO_APPROVED"                  # 純本機、唯讀、低風險操作
    USER_APPROVAL_REQUIRED = "USER_APPROVAL_REQUIRED"  # 連接外部服務、啟用工具、部署或改動資料
    BLOCKED = "BLOCKED"                              # 明確違反安全政策或缺少必要權限


class FilesystemProfile(BaseModel):
    """檔案系統權限邊界。"""

    read: bool = True
    write: bool = False
    delete: bool = False


class DeviceGovernanceProfile(BaseModel):
    """實體裝置動作安全策略（預設禁止硬體控制並強制保留緊急停止）。"""

    control: str = "disabled"  # disabled / approval_required / supervised
    emergency_stop: bool = True
    allowed_capabilities: list[str] = Field(default_factory=lambda: ["display", "audio_output", "sensors"])


class ResourceLimitsProfile(BaseModel):
    """Runtime 強制資源上限。"""

    max_runtime_minutes: int = 30
    max_cycles: int = 20
    max_cost_usd: float = 1.00


class PermissionProfile(BaseModel):
    """v0.2 正式共用權限設定檔（預設 restricted）。"""

    name: str = "restricted"
    filesystem: FilesystemProfile = Field(default_factory=FilesystemProfile)
    network_access: str = "approval_required"  # disabled / approval_required / allowed
    tools_execute: str = "approval_required"   # disabled / approval_required / allowed
    code_execution_enabled: bool = False
    device: DeviceGovernanceProfile = Field(default_factory=DeviceGovernanceProfile)
    resource_limits: ResourceLimitsProfile = Field(default_factory=ResourceLimitsProfile)

    @classmethod
    def restricted(cls) -> PermissionProfile:
        """建立預設最嚴格的 restricted 權限設定檔。"""
        return cls()


def evaluate_approval(
    *,
    has_blocking_violation: bool = False,
    requests_external_service: bool = False,
    requests_tool_execution: bool = False,
    requests_device_action: bool = False,
    requests_file_mutation: bool = False,
) -> ApprovalStatus:
    """根據風險特徵決定三態審批狀態。"""
    if has_blocking_violation:
        return ApprovalStatus.BLOCKED
    if any((requests_external_service, requests_tool_execution, requests_device_action, requests_file_mutation)):
        return ApprovalStatus.USER_APPROVAL_REQUIRED
    return ApprovalStatus.AUTO_APPROVED
