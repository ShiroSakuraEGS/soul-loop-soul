"""Soul Loop Soul 標準化錯誤碼與錯誤報告模組（規格書第 20 節）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SoulErrorCode(str, Enum):
    """Soul Loop Soul 0.1 標準錯誤代碼列舉。"""

    S001 = "S001"  # 找不到檔案（File Not Found）
    S002 = "S002"  # 不支援的檔案格式（Unsupported File Format）
    S003 = "S003"  # 資源識別失敗（Resource Identification Failed）
    S004 = "S004"  # 資源分類模糊（Resource Classification Ambiguous）
    S005 = "S005"  # 轉換失敗（Conversion Failed）
    S006 = "S006"  # 模型連接失敗（Model Connection Failed）
    S007 = "S007"  # API 驗證失敗（API Authentication Failed）
    S008 = "S008"  # MCP 連接失敗（MCP Connection Failed）
    S009 = "S009"  # 權限遭拒（Permission Denied）
    S010 = "S010"  # 執行期或語法錯誤（Runtime / Syntax Error）
    S011 = "S011"  # 記憶儲存失敗（Memory Storage Failed）
    S012 = "S012"  # 知識索引失敗（Knowledge Index Failed）
    S013 = "S013"  # 超出資源上限（Resource Limit Exceeded）
    S014 = "S014"  # 達到循環上限（Loop Limit Reached）
    S015 = "S015"  # 聊天介面啟動失敗（Chat Interface Failed）
    S016 = "S016"  # 不可信程式碼遭封鎖（Untrusted Code Blocked）
    S017 = "S017"  # API 金鑰秘鑰庫加／解密或解鎖失敗（Key Vault Error）
    S018 = "S018"  # 臨時分享結界（Cloudflare Tunnel）啟動或驗證失敗（Share Tunnel Error）
    S019 = "S019"  # 角色尚未通過試煉驗收，禁止對外分享（Soul Trial Gate Blocked）
    S020 = "S020"  # AI 安全審判（D1–D8）未通過或尚未執行（Judgment Gate Failed）


# 錯誤代碼對應的標準英文類型名稱與預設建議處理方式
ERROR_CATALOG: dict[SoulErrorCode, tuple[str, str]] = {
    SoulErrorCode.S001: (
        "File Not Found",
        "請確認路徑是否正確，並檢查目標資料夾或檔案是否存在。",
    ),
    SoulErrorCode.S002: (
        "Unsupported File Format",
        "請確認檔案格式是否在支援清單內，或保留原檔於 original/ 並改用支援的格式。",
    ),
    SoulErrorCode.S003: (
        "Resource Identification Failed",
        "請檢查檔案編碼是否受損，或啟用可選 LLM 語義分析輔助判斷。",
    ),
    SoulErrorCode.S004: (
        "Resource Classification Ambiguous",
        "該資源可信度偏低，建議先檢視 unclassified/ 並透過人工確認重新指定分類。",
    ),
    SoulErrorCode.S005: (
        "Conversion Failed",
        "已完整保留原始檔案；請確認解析器依賴是否齊全，並檢查轉換錯誤日誌。",
    ),
    SoulErrorCode.S006: (
        "Model Connection Failed",
        "請確認 API Key、模型供應商端點或本地 Ollama 服務是否已正確啟動。",
    ),
    SoulErrorCode.S007: (
        "API Authentication Failed",
        "請檢查環境變數或 Secret Manager 中對應的金鑰名稱與權限設定。",
    ),
    SoulErrorCode.S008: (
        "MCP Connection Failed",
        "請檢查 MCP Server 路徑、設定檔格式與授權狀態。",
    ),
    SoulErrorCode.S009: (
        "Permission Denied",
        "此操作超出目前權限策略；請在確認安全性後明確授予對應權限。",
    ),
    SoulErrorCode.S010: (
        "Runtime Error",
        "請檢視錯誤發生的行號與詳細原因，修正 `.souls` 語法或執行設定後重試。",
    ),
    SoulErrorCode.S011: (
        "Memory Storage Failed",
        "請檢查記憶目錄的寫入權限與磁碟空間。",
    ),
    SoulErrorCode.S012: (
        "Knowledge Index Failed",
        "請檢查知識檔案格式與索引目標路徑是否可寫入。",
    ),
    SoulErrorCode.S013: (
        "Resource Limit Exceeded",
        "請調整 RESOURCE 區塊的上限配置，或縮減單次處理的資料量。",
    ),
    SoulErrorCode.S014: (
        "Loop Limit Reached",
        "循環已觸發安全終止條件（最大次數、時間、Token 或錯誤上限），請檢視執行報告。",
    ),
    SoulErrorCode.S015: (
        "Chat Interface Failed",
        "請確認角色設定、模型連接與必要資源皆已就緒後，再開啟聊天介面。",
    ),
    SoulErrorCode.S016: (
        "Untrusted Code Blocked",
        "基於安全原則，系統預設禁止自動執行探索到的程式碼；請在沙箱審查後再明確授權。",
    ),
    SoulErrorCode.S017: (
        "Key Vault Error",
        "請確認解鎖密碼是否正確，或透過 `soul key set <供應商>` 重新封印 API 金鑰。",
    ),
    SoulErrorCode.S018: (
        "Share Tunnel Error",
        "請確認網路連線與 Cloudflare Tunnel 狀態；本機 `http://127.0.0.1:8000` 仍可正常運作。",
    ),
    SoulErrorCode.S019: (
        "Soul Trial Gate Blocked",
        "請先執行 `soul rewrite <資料夾> --profile edu`（或 `soul 改寫`）完成自動試煉測試後，再開啟 `--share` 結界分享。",
    ),
    SoulErrorCode.S020: (
        "Judgment Gate Failed",
        "請先執行 `soul judge <資料夾>`（或 `soul 審判 <資料夾>`）依據 SKILL.md 完成 D1–D8 安全審判並檢視 `01_審判規範.md`。",
    ),
}


@dataclass
class SoulErrorDetail:
    """結構化的 Soul 錯誤資訊，符合規格書第 20 節的六大必填欄位。"""

    code: SoulErrorCode
    error_type: str
    location: str
    resource: str
    reason: str
    suggestion: str
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """將錯誤詳情序列化為字典格式。"""
        data: dict[str, Any] = {
            "code": self.code.value,
            "error_type": self.error_type,
            "location": self.location,
            "resource": self.resource,
            "reason": self.reason,
            "suggestion": self.suggestion,
        }
        if self.extra:
            data["extra"] = self.extra
        return data

    def format_human(self) -> str:
        """產出適合人類開發者閱讀的繁體中文錯誤訊息。"""
        return (
            f"[{self.code.value}] {self.error_type}\n"
            f"  發生位置：{self.location}\n"
            f"  相關資源：{self.resource}\n"
            f"  錯誤原因：{self.reason}\n"
            f"  建議處理：{self.suggestion}"
        )


class SoulError(Exception):
    """Soul Loop Soul 統一例外基底類別。"""

    def __init__(
        self,
        code: SoulErrorCode,
        reason: str,
        *,
        location: str = "runtime",
        resource: str = "N/A",
        suggestion: str | None = None,
        error_type: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        default_type, default_suggestion = ERROR_CATALOG[code]
        self.detail = SoulErrorDetail(
            code=code,
            error_type=error_type or default_type,
            location=location,
            resource=resource,
            reason=reason,
            suggestion=suggestion or default_suggestion,
            extra=extra or {},
        )
        super().__init__(self.detail.format_human())

    @property
    def code(self) -> SoulErrorCode:
        """回傳標準錯誤代碼。"""
        return self.detail.code
