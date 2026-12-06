"""Soul Loop Soul MCP 雙語科幻×奇幻中二敘事與結界警報語料引擎（zh / en / both）。

核心原則：
- 敘事表層：充滿「星界迴路 × 魔導術式降靈」的中英雙語科幻奇幻儀式感。
- 工程底層：所有錯誤碼、安全策略與結構化資料 100% 保持確定性與機器可讀性。
"""

from __future__ import annotations

from typing import Any, Literal

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.security.secrets import redact_secrets

LangMode = Literal["both", "zh", "en"]

# S001–S016 對應的雙語科幻奇幻結界警報稱號
ERROR_ARCANE_TITLES: dict[SoulErrorCode, tuple[str, str]] = {
    SoulErrorCode.S001: ("【星圖座標虛無】目標遺失", "[STAR-CHART VOID] Target Not Found"),
    SoulErrorCode.S002: ("【異界載體未解碼】格式不支援", "[UNDECODED ARTIFACT] Unsupported Format"),
    SoulErrorCode.S003: ("【靈質共鳴失效】資源識別失敗", "[ETHERIC RESONANCE LOST] Identification Failed"),
    SoulErrorCode.S004: ("【迷霧星雲歸檔】分類模糊待定", "[NEBULA AMBIGUITY] Classification Uncertain"),
    SoulErrorCode.S005: ("【知識煉成中斷】格式轉換失敗", "[TRANSMUTATION FRACTURE] Conversion Failed"),
    SoulErrorCode.S006: ("【高維星核斷線】模型連接失敗", "[ASTRAL CORE OFFLINE] Model Connection Failed"),
    SoulErrorCode.S007: ("【秘鑰紋章失效】API 認證遭拒", "[SIGIL AUTH REJECTED] API Auth Failed"),
    SoulErrorCode.S008: ("【星門通道封閉】MCP 連接失敗", "[STARGATE SEALED] MCP Connection Failed"),
    SoulErrorCode.S009: ("【越界結界拒止】權限防線攔截", "[WARD BOUNDARY VIOLATION] Permission Denied"),
    SoulErrorCode.S010: ("【詠唱術式崩解】語法或執行期異常", "[INCANTATION FRACTURE] Syntax / Runtime Error"),
    SoulErrorCode.S011: ("【記憶結晶寫入受阻】記憶儲存失敗", "[MEMORY CRYSTAL LOCKED] Memory Storage Failed"),
    SoulErrorCode.S012: ("【星典索引毀損】知識索引失敗", "[CODEX INDEX FAULT] Knowledge Index Failed"),
    SoulErrorCode.S013: ("【魔力過載警報】超出資源上限", "[AETHER OVERLOAD] Resource Limit Exceeded"),
    SoulErrorCode.S014: ("【超載循環強制封鎖】觸發安全終止", "[OVERDRIVE LOOP CONTAINED] Loop Limit Reached"),
    SoulErrorCode.S015: ("【降靈介面尚未就緒】聊天通道未啟", "[COMMUNION LINK UNREADY] Chat Interface Failed"),
    SoulErrorCode.S016: ("【禁忌術式攔截】未授權程式碼已封印", "[FORBIDDEN CODE INTERCEPTED] Untrusted Code Blocked"),
}

# 伺服器啟動雙語宣言（提供 MCP instructions 與歡迎橫幅）
SERVER_INSTRUCTIONS = """
【自循環降靈・星界迴路魔導中樞 // SOUL LOOP SOUL — ASTRAL CIRCUIT GRIMOIRE MCP】

[繁體中文｜運作律法]
歡迎接入「自循環降靈（Soul Loop Soul）」官方魔導中樞。
凡接入本星界迴路之 AI 代理，設計與操作 `.souls` 靈魂術式時，必須恪守四大絕對律法：
1. 結構先於智能：先呼叫 `soul_astral_discover` 掃描目標星域，掌握真實資源後再鍛造 `.souls` 術式。
2. 零衝突詠唱校驗：撰寫任何 `.souls` 程式碼後，務必呼叫 `soul_verify_incantation` 確認 LALR(1) 法陣共鳴 100% 通過。
3. 安全結界優先（Safe by Default）：預設僅執行安全複製與 SHA-256 驗證；絕不刪除原檔、絕不外洩明文秘鑰、絕不執行未審查腳本（S016）。
4. 雙語同源同構：無論中文、英文或混寫語法，皆映射為一致的 Canonical IR；可依使用者語系透過 `lang="both" | "zh" | "en"` 切換儀式敘事。

[English | Prime Directives]
Welcome to the official Soul Loop Soul Astral Circuit Grimoire MCP Server.
All connected AI Agents orchestrating `.souls` incantations MUST obey the Four Prime Directives:
1. Structure Before Intelligence: Invoke `soul_astral_discover` first to map real workspace artifacts before drafting `.souls`.
2. Deterministic Verification: Always validate drafted `.souls` via `soul_verify_incantation` until the zero-conflict LALR(1) matrix resonates cleanly.
3. Safe-by-Default Wards: Operate strictly via Safe Copy + SHA-256 verification; never delete originals, never leak raw secrets, never execute untrusted scripts (S016).
4. Bilingual Canonical Equivalence: Chinese, English, and Mixed syntax compile into the exact same Canonical IR; control narration via `lang="both" | "zh" | "en"`.
""".strip()


def normalize_lang(lang: str | None) -> LangMode:
    """正規化語系參數（預設 both 同時提供中英雙語體驗）。"""
    val = (lang or "both").strip().lower()
    if val in ("zh", "zh-tw", "zh-hant", "chinese", "cn"):
        return "zh"
    if val in ("en", "english"):
        return "en"
    return "both"


def format_bilingual_narration(zh: str, en: str, *, lang: LangMode = "both") -> dict[str, str]:
    """依語系設定產出中英雙語或單語科幻奇幻敘事區塊。"""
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
    """封裝統一的魔導中樞回應結構（兼顧中二儀式感與外部 AI 精準解析）。"""
    return {
        "protocol": "SOUL-LOOP-GRIMOIRE/0.1",
        "ok": ok,
        "codename": codename,
        "ritual_narration": format_bilingual_narration(zh_narration, en_narration, lang=lang),
        "wards": {
            "workspace_sealed": workspace_sealed,
            "secrets_redacted": True,
            "safe_copy_only": True,
            "untrusted_code_blocked": True,
        },
        "data": redact_recursive(data),
    }


def build_error_response(exc: SoulError, *, lang: LangMode = "both") -> dict[str, Any]:
    """將標準 SoulError（S001–S016）轉為雙語科幻奇幻結界警報與結構化修復資訊。"""
    zh_title, en_title = ERROR_ARCANE_TITLES.get(
        exc.code,
        ("【未知星域異常】執行中斷", "[UNKNOWN ANOMALY] Execution Halted"),
    )
    zh_msg = f"{zh_title}（代碼 {exc.code.value}）：{exc.detail.reason}｜修復指引：{exc.detail.suggestion}"
    en_msg = (
        f"{en_title} (Code {exc.code.value} at {exc.detail.location}): "
        f"{exc.detail.error_type}. Inspect resource `{exc.detail.resource}` and apply remediation."
    )
    return build_ritual_response(
        codename=f"WARD_ALERT_{exc.code.value}",
        zh_narration=zh_msg,
        en_narration=en_msg,
        data={"error": exc.detail.to_dict()},
        lang=lang,
        ok=False,
    )
