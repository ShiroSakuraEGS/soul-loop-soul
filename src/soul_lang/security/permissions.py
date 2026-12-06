"""權限模型與 Safe-by-Default 安全邊界檢查模組（規格書第 12.4、18.1、18.3 節）。"""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field

from soul_lang.errors import SoulError, SoulErrorCode


class ToolPermissionLevel(str, Enum):
    """外部工具與 MCP 權限等級。"""

    READ_ONLY = "READ_ONLY"
    WRITE = "WRITE"
    EXECUTE = "EXECUTE"
    NETWORK = "NETWORK"
    ADMIN = "ADMIN"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    DENIED = "DENIED"


class PermissionPolicy(BaseModel):
    """Soul Loop Soul 預設安全權限策略（Safe by Default）。"""

    # 預設允許在指定範圍內唯讀掃描、分析與安全複製
    allow_scan: bool = True
    allow_read: bool = True
    allow_analyze: bool = True
    allow_copy: bool = True

    # 高風險操作預設一律關閉，必須由使用者明確授權
    allow_modify_original: bool = False
    allow_delete_original: bool = False
    allow_move_original: bool = False
    allow_execute_code: bool = False
    allow_api_call: bool = False
    allow_mcp_start: bool = False
    allow_network: bool = False

    # 允許讀寫的合法根目錄（留空代表僅限當前專案工作區與輸出目錄）
    allowed_roots: list[str] = Field(default_factory=list)

    def ensure_path_allowed(self, target: Path, *, operation: str = "read") -> Path:
        """檢查路徑是否在允許的存取邊界內，防止越權存取。"""
        resolved = target.resolve()
        if not self.allowed_roots:
            return resolved

        for root_str in self.allowed_roots:
            root_path = Path(root_str).resolve()
            try:
                resolved.relative_to(root_path)
                return resolved
            except ValueError:
                continue

        raise SoulError(
            SoulErrorCode.S009,
            reason=f"路徑 `{resolved}` 超出目前授權的存取範圍（操作：{operation}）。",
            location="security.permissions",
            resource=str(target),
        )

    def require_operation(self, operation: str, resource: str = "N/A") -> None:
        """針對敏感操作執行權限檢查，未授權時拋出對應標準錯誤碼。"""
        if operation == "execute_code" and not self.allow_execute_code:
            raise SoulError(
                SoulErrorCode.S016,
                reason="基於 Safe-by-Default 原則，系統封鎖了未授權程式碼的自動執行。",
                location="security.sandbox",
                resource=resource,
            )

        mapping = {
            "scan": self.allow_scan,
            "read": self.allow_read,
            "analyze": self.allow_analyze,
            "copy": self.allow_copy,
            "modify_original": self.allow_modify_original,
            "delete_original": self.allow_delete_original,
            "move_original": self.allow_move_original,
            "api_call": self.allow_api_call,
            "mcp_start": self.allow_mcp_start,
            "network": self.allow_network,
        }
        allowed = mapping.get(operation, False)
        if not allowed:
            raise SoulError(
                SoulErrorCode.S009,
                reason=f"操作 `{operation}` 未獲授權（目前安全策略為 Safe-by-Default）。",
                location="security.permissions",
                resource=resource,
            )
