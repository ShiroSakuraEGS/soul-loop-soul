"""Soul Loop Soul（自循環降靈）MCP 雙語終端敘事與安全回報引擎（zh / en / both）。

格調原則：
- 以「自循環降靈」為核心，維持冷靜、精準的工程終端語氣，僅點綴恰到好處的科幻／奇幻儀式感。
- 支援中英雙語（`both`）、繁體中文（`zh`）與英文（`en`），且底層資料結構 100% 確定性可解析。
"""

from __future__ import annotations

from typing import Any, Literal

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.security.secrets import redact_secrets

LangMode = Literal["both", "zh", "en"]

# S001–S016 對應的雙語精簡警報標籤（克制帶點科幻／奇幻韻味）
ERROR_TAGS: dict[SoulErrorCode, tuple[str, str]] = {
    SoulErrorCode.S001: ("目標路徑不存在", "Target Not Found"),
    SoulErrorCode.S002: ("檔案格式未支援", "Unsupported Format"),
    SoulErrorCode.S003: ("資源特徵識別失敗", "Identification Failed"),
    SoulErrorCode.S004: ("分類信心度偏低", "Ambiguous Classification"),
    SoulErrorCode.S005: ("文件轉換中斷", "Conversion Failed"),
    SoulErrorCode.S006: ("模型迴路無法連線", "Model Connection Failed"),
    SoulErrorCode.S007: ("憑證驗證未通過", "Auth Verification Failed"),
    SoulErrorCode.S008: ("MCP 通道連線失敗", "MCP Connection Failed"),
    SoulErrorCode.S009: ("安全結界攔截（權限拒止）", "Safe Ward Blocked (Permission Denied)"),
    SoulErrorCode.S010: ("語法迴路異常", "Syntax / Runtime Fault"),
    SoulErrorCode.S011: ("記憶寫入失敗", "Memory Storage Failed"),
    SoulErrorCode.S012: ("知識索引建立失敗", "Knowledge Index Failed"),
    SoulErrorCode.S013: ("資源配置超出上限", "Resource Limit Exceeded"),
    SoulErrorCode.S014: ("自循環已達安全終止上限", "Loop Safety Limit Reached"),
    SoulErrorCode.S015: ("降靈對話介面尚未就緒", "Chat Interface Unready"),
    SoulErrorCode.S016: ("未授權腳本已由沙箱封印", "Untrusted Script Sealed"),
    SoulErrorCode.S017: ("秘鑰封印庫加解密異常", "Key Vault Error"),
    SoulErrorCode.S018: ("臨時分享結界通道異常", "Share Tunnel Error"),
    SoulErrorCode.S019: ("尚未通過靈魂試煉門檻", "Soul Trial Gate Blocked"),
    SoulErrorCode.S020: ("AI 安全審判（D1–D8）未通過", "Judgment Gate Failed"),
}

# 伺服器啟動雙語指引（簡潔、冷靜、具自循環降靈核心感）
SERVER_INSTRUCTIONS = """
[Soul Loop Soul // 自循環降靈 Official MCP Server]

[繁體中文]
歡迎接入「自循環降靈（Soul Loop Soul）」官方 MCP 引擎。
Give intelligence a structure. Give structure a life. — 讓智能有形，讓角色有魂，讓任務持續運行。
協助使用者設計與操作 `.souls` 程式時，請遵循四項核心規範：
1. 結構先於智能：先呼叫 `soul_discover` 掃描工作區真實檔案，再設計 `.souls` 藍圖。
2. 確定性迴路校驗：任何產出的 `.souls` 程式碼都必須先透過 `soul_verify` 確認 LALR(1) 編譯與安全檢查通過。
3. 安全結界優先（Safe by Default）：只採用安全複製與 SHA-256 驗證；不刪除原檔、不外洩明文金鑰、不執行未審查程式碼（S016）。
4. 雙語同源同構：中文、英文與混寫語法皆編譯為一致的 Canonical IR；可透過 `lang="both" | "zh" | "en"` 切換回應語系。

[English]
Connected to the official Soul Loop Soul (自循環降靈) MCP Engine.
Give intelligence a structure. Give structure a life.
When designing or executing `.souls` programs, follow the Four Core Principles:
1. Structure Before Intelligence: Call `soul_discover` first to map real workspace resources before authoring `.souls`.
2. Deterministic Verification: Always validate `.souls` via `soul_verify` to guarantee zero-conflict LALR(1) compilation.
3. Safe-by-Default Wards: Operate strictly via Safe Copy + SHA-256 verification; never delete originals, leak raw secrets, or execute untrusted scripts (S016).
4. Bilingual Equivalence: Chinese, English, and Mixed syntax share one Canonical IR; set `lang="both" | "zh" | "en"` as needed.
""".strip()


def normalize_lang(lang: str | None) -> LangMode:
    """正規化語系參數（預設 both 同時提供中英雙語回應）。"""
    val = (lang or "both").strip().lower()
    if val in ("zh", "zh-tw", "zh-hant", "chinese", "cn"):
        return "zh"
    if val in ("en", "english"):
        return "en"
    return "both"


def format_bilingual_narration(zh: str, en: str, *, lang: LangMode = "both") -> dict[str, str]:
    """依語系設定產出中英雙語或單語系統訊息。"""
    if lang == "zh":
        return {"zh": zh}
    if lang == "en":
        return {"en": en}
    return {"zh": zh, "en": en}


def redact_recursive(obj: Any) -> Any:
    """對即將回傳給外部 MCP Client 的任何資料遞迴執行憑證遮蔽，杜絕金鑰外洩。"""
    if isinstance(obj, str):
        safe, _ = redact_secrets(obj)
        return safe
    if isinstance(obj, list):
        return [redact_recursive(item) for item in obj]
    if isinstance(obj, dict):
        return {str(k): redact_recursive(v) for k, v in obj.items()}
    return obj


def build_ritual_response(
    *,
    codename: str,
    zh_narration: str,
    en_narration: str,
    data: dict[str, Any],
    lang: LangMode = "both",
    ok: bool = True,
    workspace_sealed: bool = True,
) -> dict[str, Any]:
    """封裝統一的 Soul Loop Soul MCP 回應格式（兼顧微科幻奇幻格調與機器精準解析）。"""
    return {
        "protocol": "SOUL-LOOP-SOUL/0.1",
        "ok": ok,
        "event": codename,
        "message": format_bilingual_narration(zh_narration, en_narration, lang=lang),
        "wards": {
            "workspace_sealed": workspace_sealed,
            "secrets_redacted": True,
            "safe_copy_only": True,
            "untrusted_code_blocked": True,
        },
        "data": redact_recursive(data),
    }


def build_error_response(exc: SoulError, *, lang: LangMode = "both") -> dict[str, Any]:
    """將標準 SoulError（S001–S016）轉為雙語精簡警報與結構化修復建議。"""
    zh_tag, en_tag = ERROR_TAGS.get(exc.code, ("執行異常", "Execution Fault"))
    zh_msg = f"[自循環降靈 // {exc.code.value}] {zh_tag}：{exc.detail.reason}（建議：{exc.detail.suggestion}）"
    en_msg = (
        f"[Soul Loop Soul // {exc.code.value}] {en_tag} at {exc.detail.location}: "
        f"{exc.detail.error_type} on `{exc.detail.resource}`."
    )
    return build_ritual_response(
        codename=f"ERROR_{exc.code.value}",
        zh_narration=zh_msg,
        en_narration=en_msg,
        data={"error": exc.detail.to_dict()},
        lang=lang,
        ok=False,
    )
