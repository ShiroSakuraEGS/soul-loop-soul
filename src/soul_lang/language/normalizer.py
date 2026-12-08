"""Soul Loop Soul 詞法正規化層（Normalizer）。

本模組負責在進入嚴格 EBNF 解析器前，以 100% 確定性的規則將：
1. 全形引號（「」、』『、“”）與標點符號（：、＝、。）正規化為標準符號。
2. 規格書定義的中文、英文與中英混合片語，對應為一致的標準語法形式。
3. 保留原始行號映射，確保語法或語義錯誤能精準回報至使用者原檔行號。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from soul_lang.language.elvish import (
    ELVISH_ITEM_TO_CANONICAL,
    ELVISH_KEY_TO_CANONICAL,
    ELVISH_LINE_TO_CANONICAL,
    ELVISH_VAL_TO_CANONICAL,
    is_sealed_elvish,
    unseal_souls_elvish,
)


@dataclass
class NormalizedLine:
    """正規化後的單行資訊與原始碼追蹤記錄。"""

    line_number: int
    original: str
    normalized: str
    indent: int


@dataclass
class NormalizationResult:
    """整份 `.souls` 原始碼的正規化輸出。"""

    source_name: str
    normalized_text: str
    lines: list[NormalizedLine] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# 單行指令／標題的確定性正規化規則（由最具體到最通用依序比對）
# 注意：所有規則皆僅作用於去除了前導縮排與行尾註解後的指令本體
_STATEMENT_RULES: list[tuple[re.Pattern[str], str]] = [
    # --- 0. v0.2 Folder-to-Soul 核心指令（CREATE SOUL FROM）---
    (re.compile(r'^(?:專案|計畫)\s*(".*")$'), r"PROJECT \1"),
    (re.compile(r'^(?:從|由)\s*(".*")\s*(?:建立靈魂|降靈建立角色|降靈|建立角色)$'), r"CREATE SOUL FROM \1"),
    (re.compile(r'^(?:建立靈魂|建立\s*SOUL)\s*(".*")$', re.IGNORECASE), r"CREATE SOUL FROM \1"),
    (re.compile(r"^CREATE\s+SOUL\s+FROM\s+(\".*\")$", re.IGNORECASE), r"CREATE SOUL FROM \1"),
    (re.compile(r"^(?:模式|建角模式)\s*:$"), "MODE:"),
    (re.compile(r"^(?:推導|理解分析|解讀)\s*:$"), "INTERPRET:"),
    (re.compile(r"^(?:審閱|人工審閱|確認規則)\s*:$"), "REVIEW:"),
    (re.compile(r"^(?:角色|角色設定)\s*:$"), "CHARACTER:"),
    (re.compile(r"^(?:代理|代理設定)\s*:$"), "AGENT:"),
    (re.compile(r"^(?:模型|模型設定)\s*:$"), "MODEL:"),
    (re.compile(r"^(?:記憶|記憶設定)\s*:$"), "MEMORY:"),
    (re.compile(r"^(?:知識|知識設定)\s*:$"), "KNOWLEDGE:"),
    (re.compile(r"^(?:部署|部署目標)\s*:$"), "DEPLOY:"),
    (re.compile(r"^(?:安全|安全設定|權限設定)\s*:$"), "SECURITY:"),
    (re.compile(r"^(?:能力擴展|能力套件|擴展能力|工具套件|HARNESS)\s*:$", re.IGNORECASE), "HARNESS:"),
    (re.compile(r"^(?:教育設定|教學設定|教育特化|EDUCATION)\s*:$", re.IGNORECASE), "EDUCATION:"),
    (re.compile(r"^(?:分享結界|分享設定|臨時分享|SHARE)\s*:$", re.IGNORECASE), "SHARE:"),
    (re.compile(r"^(?:審判規範|審判設定|安全審判|JUDGMENT)\s*:$", re.IGNORECASE), "JUDGMENT:"),
    (re.compile(r"^(?:組裝靈魂|建立靈魂個體)$"), "ASSEMBLE SOUL"),
    (re.compile(r"^ASSEMBLE\s+SOUL$", re.IGNORECASE), "ASSEMBLE SOUL"),
    (re.compile(r"^(?:驗證靈魂|校驗靈魂)$"), "VERIFY SOUL"),
    (re.compile(r"^VERIFY\s+SOUL$", re.IGNORECASE), "VERIFY SOUL"),
    # --- 1. 資源探索（DISCOVER）---
    (re.compile(r'^(?:探索資料夾|探索目錄|掃描資料夾|探索)\s*(".*")$'), r"DISCOVER \1"),
    # --- 2. 資源識別（IDENTIFY）---
    (re.compile(r"^(?:識別其中的|自動識別|識別全部|識別)\s*:$"), "IDENTIFY:"),
    (re.compile(r"^IDENTIFY\s+ALL\s*:$", re.IGNORECASE), "IDENTIFY:"),
    # --- 3. 資源理解與分析（ANALYZE / UNDERSTAND）---
    (re.compile(r"^(?:分析所有資源的用途及關係|分析資源用途及關係|分析所有資源|理解資源)$"), "ANALYZE RELATIONSHIPS"),
    (
        re.compile(r"^ANALYZE\s+RESOURCE\s+PURPOSES\s+AND\s+RELATIONSHIPS$", re.IGNORECASE),
        "ANALYZE RELATIONSHIPS",
    ),
    # --- 4. 報告生成（GENERATE）---
    (re.compile(r"^(?:建立資源報告|生成資源報告|產出資源報告)$"), "GENERATE RESOURCE_REPORT"),
    (re.compile(r"^GENERATE\s+RESOURCE\s+REPORT$", re.IGNORECASE), "GENERATE RESOURCE_REPORT"),
    (re.compile(r"^(?:建立知識索引|生成知識索引)$"), "CREATE KNOWLEDGE_INDEX"),
    # --- 5. 資料轉換（CONVERT / TRANSFORM）---
    (re.compile(r"^(?:轉換所有支援的文件|轉換所有文件)$"), "CONVERT ALL_SUPPORTED"),
    (re.compile(r"^CONVERT\s+ALL\s+SUPPORTED\s+DOCUMENTS$", re.IGNORECASE), "CONVERT ALL_SUPPORTED"),
    (re.compile(r'^(?:轉換|資料轉換)\s*(".*")$'), r"CONVERT \1"),
    (re.compile(r"^(?:保留原始文件|保留原始檔案)$"), "PRESERVE ORIGINAL_FILES"),
    (re.compile(r"^PRESERVE\s+ORIGINAL\s+FILES$", re.IGNORECASE), "PRESERVE ORIGINAL_FILES"),
    # --- 6. 資源分類與整理（ORGANIZE / CLASSIFY）---
    (re.compile(r"^(?:整理所有資源|分類整理所有資源)$"), "ORGANIZE ALL_RESOURCES"),
    (re.compile(r"^ORGANIZE\s+ALL\s+RESOURCES$", re.IGNORECASE), "ORGANIZE ALL_RESOURCES"),
    (re.compile(r'^(?:整理|分類整理)\s*(".*")$'), r"ORGANIZE \1"),
    (re.compile(r"^(?:將資源分類為|資源分類為|分類為)\s*:$"), "CLASSIFY:"),
    (re.compile(r"^(?:按照以下主題分類|依以下主題分類|主題分類)\s*:$"), "CLASSIFY_TOPICS:"),
    (re.compile(r"^(?:未能識別的資源放入|未識別資源放入|未知資源放入)\s*:$"), "UNKNOWN_TO:"),
    (re.compile(r"^MOVE\s+UNKNOWN\s+RESOURCES\s+TO\s*:$", re.IGNORECASE), "UNKNOWN_TO:"),
    # --- 7. 角色與代理（CHARACTER / AGENT / ASSEMBLE）---
    (re.compile(r'^(?:召喚角色|建立角色|創建角色|定義角色)\s*(".*")$'), r"CREATE CHARACTER \1"),
    (re.compile(r'^(?:建立代理|創建代理|定義代理)\s*(".*")$'), r"CREATE AGENT \1"),
    (re.compile(r"^(?:建立\s*AI\s*角色架構|組裝角色|重建角色)$", re.IGNORECASE), "ASSEMBLE CHARACTER"),
    (re.compile(r"^ASSEMBLE\s+CHARACTER$", re.IGNORECASE), "ASSEMBLE CHARACTER"),
    (re.compile(r"^(?:建立\s*AI\s*代理架構|組裝代理|重建代理)$", re.IGNORECASE), "ASSEMBLE AGENT"),
    (re.compile(r"^ASSEMBLE\s+AGENT$", re.IGNORECASE), "ASSEMBLE AGENT"),
    # --- 8. 區段標題中文對照 ---
    (re.compile(r"^設定\s*:$"), "CONFIG:"),
    (re.compile(r"^使用\s*:$"), "USE_DISCOVERED:"),
    (re.compile(r"^USE\s+DISCOVERED\s*:$", re.IGNORECASE), "USE_DISCOVERED:"),
    (re.compile(r"^格式\s*:$"), "FORMAT:"),
    (re.compile(r"^建立\s*:$"), "CREATE:"),
    (re.compile(r"^目標\s*:$"), "GOAL:"),
    (re.compile(r"^輸出\s*:$"), "OUTPUT:"),
    (re.compile(r"^保留\s*:$"), "PRESERVE:"),
    (re.compile(r"^分類\s*:$"), "CATEGORY:"),
    (re.compile(r"^循環\s*:$"), "LOOP:"),
    (re.compile(r"^資源\s*:$"), "RESOURCE:"),
    # --- 9. 連接（CONNECT）---
    (re.compile(r"^(?:連接可用的模型|連接可用模型|連接模型)$"), "CONNECT MODELS"),
    (re.compile(r"^CONNECT\s+AVAILABLE\s+MODELS$", re.IGNORECASE), "CONNECT MODELS"),
    (re.compile(r"^(?:連接已授權的\s*API|連接授權\s*API|連接\s*API)$", re.IGNORECASE), "CONNECT APIS"),
    (re.compile(r"^CONNECT\s+AUTHORIZED\s+APIS$", re.IGNORECASE), "CONNECT APIS"),
    (
        re.compile(r"^(?:連接已授權的\s*MCP(?:\s*Server)?|連接授權\s*MCP(?:\s*Server)?|連接\s*MCP(?:\s*Server)?)$", re.IGNORECASE),
        "CONNECT MCP_SERVERS",
    ),
    (re.compile(r"^CONNECT\s+AUTHORIZED\s+MCP\s+SERVERS$", re.IGNORECASE), "CONNECT MCP_SERVERS"),
    # --- 10. 驗證（VERIFY）---
    (re.compile(r"^(?:驗證角色設定|驗證角色)$"), "VERIFY CHARACTER"),
    (re.compile(r"^VERIFY\s+CHARACTER$", re.IGNORECASE), "VERIFY CHARACTER"),
    (re.compile(r"^(?:驗證模型連接|驗證模型)$"), "VERIFY MODEL_CONNECTION"),
    (re.compile(r"^VERIFY\s+MODEL\s+CONNECTION$", re.IGNORECASE), "VERIFY MODEL_CONNECTION"),
    (re.compile(r"^(?:驗證知識庫|驗證知識)$"), "VERIFY KNOWLEDGE_BASE"),
    (re.compile(r"^VERIFY\s+KNOWLEDGE\s+BASE$", re.IGNORECASE), "VERIFY KNOWLEDGE_BASE"),
    (re.compile(r"^(?:驗證工具權限|驗證權限)$"), "VERIFY TOOL_PERMISSIONS"),
    (re.compile(r"^VERIFY\s+TOOL\s+PERMISSIONS$", re.IGNORECASE), "VERIFY TOOL_PERMISSIONS"),
    # --- 11. 開啟聊天與互動（OPEN CHAT）---
    (re.compile(r'^(?:開啟角色|開啟代理|開啟)\s*(".*")\s*的聊天介面$'), r"OPEN CHAT \1"),
    (re.compile(r'^(?:開啟聊天介面|開啟聊天)\s*(".*")$'), r"OPEN CHAT \1"),
    (re.compile(r"^(?:開始互動|開啟聊天介面|開啟聊天)$"), 'OPEN CHAT "DEFAULT"'),
    # --- 12. 流程控制（PAUSE / STOP / RELEASE / END）---
    (re.compile(r"^暫停$"), "PAUSE"),
    (re.compile(r"^停止$"), "STOP"),
    (re.compile(r"^釋放$"), "RELEASE"),
    (re.compile(r"^結束$"), "END"),
]

# 單行資源項目／子項同義詞映射（完全比對，不區分英文大小寫）
_ITEM_SYNONYMS: dict[str, str] = {
    # 語言模型類
    "所有語言模型": "LANGUAGE_MODEL",
    "所有模型": "LANGUAGE_MODEL",
    "語言模型": "LANGUAGE_MODEL",
    "已識別的語言模型": "MODEL",
    "language_models": "LANGUAGE_MODEL",
    "language_model": "LANGUAGE_MODEL",
    "models": "LANGUAGE_MODEL",
    "model": "MODEL",
    # API 類
    "所有 api": "API",
    "api": "API",
    "apis": "API",
    # MCP 類
    "所有 mcp server": "MCP_SERVER",
    "所有 mcp": "MCP_SERVER",
    "mcp server": "MCP_SERVER",
    "mcp_servers": "MCP_SERVER",
    "mcp_server": "MCP_SERVER",
    "mcp": "MCP_SERVER",
    # System Prompt 類
    "所有 system prompt": "SYSTEM_PROMPT",
    "system prompt": "SYSTEM_PROMPT",
    "已識別的 system prompt": "SYSTEM_PROMPT",
    "system_prompts": "SYSTEM_PROMPT",
    "system_prompt": "SYSTEM_PROMPT",
    # 角色設定類
    "所有角色設定": "CHARACTER_PROFILE",
    "角色設定": "CHARACTER_PROFILE",
    "character_profiles": "CHARACTER_PROFILE",
    "character_profile": "CHARACTER_PROFILE",
    "character": "CHARACTER",
    # 代理類
    "agent": "AGENT",
    "agents": "AGENT",
    # 知識文件類
    "所有知識文件": "KNOWLEDGE",
    "知識文件": "KNOWLEDGE",
    "已識別的知識庫": "KNOWLEDGE",
    "knowledge_files": "KNOWLEDGE",
    "knowledge": "KNOWLEDGE",
    "知識庫": "KNOWLEDGE_BASE",
    "knowledge_base": "KNOWLEDGE_BASE",
    "文件索引": "DOCUMENT_INDEX",
    "document_index": "DOCUMENT_INDEX",
    "metadata": "METADATA",
    # 記憶資料類
    "所有記憶資料": "MEMORY",
    "記憶資料": "MEMORY",
    "已識別的記憶": "MEMORY",
    "memory_data": "MEMORY",
    "memory": "MEMORY",
    # 工具類
    "工具": "TOOLS",
    "tools": "TOOLS",
    # v0.2 建角模式
    "自動模式": "AUTO",
    "自動": "AUTO",
    "引導模式": "GUIDED",
    "引導": "GUIDED",
    "目標導向": "GOAL_DRIVEN",
    "目標驅動": "GOAL_DRIVEN",
    # v0.2 證據導向推導維度（INTERPRET）
    "身份": "IDENTITY",
    "身分": "IDENTITY",
    "角色身份": "IDENTITY",
    "人格": "PERSONALITY",
    "性格": "PERSONALITY",
    "知識": "KNOWLEDGE",
    "知識領域": "KNOWLEDGE",
    "能力": "CAPABILITIES",
    "工具能力": "CAPABILITIES",
    "關係": "RELATIONSHIPS",
    "資源關係": "RELATIONSHIPS",
    # v0.2 人工審閱規則（REVIEW）
    "需要使用者確認": "REQUIRE_USER_CONFIRMATION",
    "需使用者確認": "REQUIRE_USER_CONFIRMATION",
    "顯示證據": "SHOW_EVIDENCE",
    "顯示推導證據": "SHOW_EVIDENCE",
    "允許覆寫": "ALLOW_OVERRIDE",
    "允許使用者覆寫": "ALLOW_OVERRIDE",
}

# 屬性賦值左側鍵名的中文對照表
_PROPERTY_KEY_SYNONYMS: dict[str, str] = {
    "身份": "type",
    "身分": "type",
    "類型": "type",
    "性格": "personality",
    "人格": "personality",
    "特質": "traits",
    "說話風格": "speaking_style",
    "語氣風格": "speaking_style",
    "語言": "language",
    "記憶": "memory",
    "記憶模式": "memory",
    "名稱": "name",
    "來源": "source",
    "目標": "goal",
    "部署目標": "target",
    "離線可用": "offline_capable",
    "啟用": "enabled",
    "自主層級": "autonomy",
    "自主性": "autonomy",
    "供應商": "provider",
    "自動備援": "fallback",
    "備援": "fallback",
    "檔案存取": "file_access",
    "外部工具": "external_tools",
    "程式碼執行": "code_execution",
    "網頁創作": "vibe_html",
    "網頁生成": "vibe_html",
    "網頁預覽": "html_preview",
    "即時預覽": "html_preview",
    "生圖": "image_gen",
    "圖像生成": "image_gen",
    "圖片生成": "image_gen",
    "生圖引擎": "image_provider",
    "生圖模型": "image_provider",
    "風格模式": "behavior_mode",
    "行為模式": "behavior_mode",
    "互動模式": "behavior_mode",
    "需要確認": "require_confirmation",
    "允許編輯": "allow_edit",
    "策略": "strategy",
    "上限": "max",
    # v0.3.2 教育特化與臨時分享結界屬性鍵
    "配置": "profile",
    "設定檔": "profile",
    "教學對象": "grade_level",
    "年級": "grade_level",
    "年齡層": "grade_level",
    "鎖定角色": "locked",
    "鎖定": "locked",
    "角色檔": "persona_file",
    "角色設定檔": "persona_file",
    "時效": "expire",
    "有效時間": "expire",
    "需要代碼": "require_code",
    "課堂代碼": "require_code",
    "每人上限": "max_per_guest",
    "全站限流": "global_rpm",
    # v0.3.5 審判規範屬性鍵
    "規範檔": "norm_file",
    "必須通過": "require_pass",
    "最低分數": "min_score",
}

# 僅針對標準枚舉／布林屬性鍵執行中文右側值正規化（避免誤改自由文字欄位）
_ENUM_VALUE_KEYS: set[str] = {
    "target",
    "goal",
    "file_access",
    "external_tools",
    "code_execution",
    "autonomy",
    "memory",
    "provider",
    "mode",
    "enable",
    "enabled",
    "fallback",
    "offline_capable",
    "require_confirmation",
    "allow_edit",
    "vibe_html",
    "html_preview",
    "image_gen",
    "image_provider",
    "behavior_mode",
    "profile",
    "grade_level",
    "locked",
    "require_code",
    "require_pass",
}

_ENUM_VALUE_SYNONYMS: dict[str, str] = {
    "本機": "LOCAL",
    "雲端": "CLOUD",
    "實體裝置": "DEVICE",
    "裝置": "DEVICE",
    "僅限讀取": "READ_ONLY",
    "唯讀": "READ_ONLY",
    "需人工審批": "REQUIRE_APPROVAL",
    "需要審批": "REQUIRE_APPROVAL",
    "停用": "DISABLED",
    "禁止": "DISABLED",
    "沙盒": "SANDBOXED",
    "沙盒模式": "SANDBOXED",
    "監督模式": "SUPERVISED",
    "受監督": "SUPERVISED",
    "手動模式": "MANUAL",
    "持久化": "PERSISTENT",
    "持久記憶": "PERSISTENT",
    "自動": "AUTO",
    "角色型": "CHARACTER",
    "角色模式": "CHARACTER",
    "代理型": "AGENT",
    "代理模式": "AGENT",
    "嚴格資料型": "AGENT",
    "flux": "FLUX",
    "pollinations": "POLLINATIONS",
    "pollinations.ai": "POLLINATIONS",
    "教育模式": "EDU",
    "教學模式": "EDU",
    "edu": "EDU",
    "國小中年級": "ELEMENTARY_MID",
    "國小高年級": "ELEMENTARY_HIGH",
    "國中": "JUNIOR_HIGH",
    "高中": "SENIOR_HIGH",
    "大學": "UNIVERSITY",
    "一般民眾": "PUBLIC",
}

_BOOL_VALUE_KEYS: set[str] = {
    "enable",
    "enabled",
    "fallback",
    "offline_capable",
    "require_confirmation",
    "allow_edit",
    "vibe_html",
    "html_preview",
    "image_gen",
    "locked",
    "require_code",
    "require_pass",
}

_BOOL_VALUE_SYNONYMS: dict[str, str] = {
    "是": "true",
    "開啟": "true",
    "啟用": "true",
    "否": "false",
    "關閉": "false",
    "停用": "false",
}

# 不區分大小寫時需正規化為大寫的核心保留字（作為行首第一個 token）
_RESERVED_HEAD_KEYWORDS: set[str] = {
    "PROJECT",
    "DISCOVER",
    "IDENTIFY",
    "UNDERSTAND",
    "ANALYZE",
    "EXTRACT",
    "CONVERT",
    "TRANSFORM",
    "ORGANIZE",
    "CLASSIFY",
    "CLASSIFY_TOPICS",
    "UNKNOWN_TO",
    "IMPORT",
    "CREATE",
    "CHARACTER",
    "AGENT",
    "MODEL",
    "CONNECT",
    "ASSEMBLE",
    "MEMORY",
    "KNOWLEDGE",
    "THINK",
    "ACT",
    "LOOP",
    "VERIFY",
    "OPEN",
    "PAUSE",
    "STOP",
    "RELEASE",
    "RESOURCE",
    "PRESERVE",
    "GENERATE",
    "CONFIG",
    "USE_DISCOVERED",
    "MODE",
    "GOAL",
    "INTERPRET",
    "REVIEW",
    "DEPLOY",
    "SECURITY",
    "HARNESS",
    "EDUCATION",
    "SHARE",
    "JUDGMENT",
    "END",
}


def _split_code_and_comment(line: str) -> tuple[str, str]:
    """將單行切分為程式碼部分與 `#` 註解部分，且不會誤切字串內的 `#`。"""
    in_quote: str | None = None
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_quote is not None:
            escaped = True
            continue
        if in_quote is None:
            if ch in ('"', "「", "『", "“"):
                in_quote = ch
            elif ch == "#":
                return line[:idx], line[idx:]
        else:
            close_map = {'"': '"', "「": "」", "『": "』", "“": "”"}
            if ch == close_map[in_quote]:
                in_quote = None
    return line, ""


def _normalize_outside_strings(text: str) -> str:
    """在不動到字串字面值內容的前提下，正規化全形引號與全形標點。"""
    out: list[str] = []
    in_string = False
    end_quote = '"'
    escaped = False

    for ch in text:
        if escaped:
            out.append(ch)
            escaped = False
            continue

        if in_string:
            if ch == "\\":
                out.append(ch)
                escaped = True
            elif ch == end_quote:
                out.append('"')
                in_string = False
            elif ch == '"' and end_quote != '"':
                out.append('\\"')
            else:
                out.append(ch)
        else:
            if ch == '"':
                out.append('"')
                in_string = True
                end_quote = '"'
            elif ch == "「":
                out.append('"')
                in_string = True
                end_quote = "」"
            elif ch == "『":
                out.append('"')
                in_string = True
                end_quote = "』"
            elif ch == "“":
                out.append('"')
                in_string = True
                end_quote = "”"
            elif ch == "：":
                out.append(":")
            elif ch == "＝":
                out.append("=")
            elif ch in ("，", "、"):
                out.append(",")
            else:
                out.append(ch)

    result = "".join(out).strip()

    # 移除句末裝飾用的中文句號「。」或英文句點「.」（不動到字串內或相對路徑）
    if result.endswith("。"):
        result = result[:-1].rstrip()
    elif result.endswith(".") and not result.endswith('"'):
        result = result[:-1].rstrip()

    return result


def _normalize_assignment(body: str) -> str | None:
    """若該行為 `key = value` 形式，正規化鍵名（支援中文鍵名對照）。"""
    # 確認 `=` 不在字串內
    in_string = False
    eq_idx = -1
    for idx, ch in enumerate(body):
        if ch == '"' and (idx == 0 or body[idx - 1] != "\\"):
            in_string = not in_string
        elif ch == "=" and not in_string:
            eq_idx = idx
            break
    if eq_idx <= 0:
        return None

    left = body[:eq_idx].strip()
    right = body[eq_idx + 1 :].strip()
    # 左側不得包含空白或冒號（避免把含等號的複雜句子誤判）
    if not left or " " in left or ":" in left:
        return None

    canonical_key = _PROPERTY_KEY_SYNONYMS.get(left, ELVISH_KEY_TO_CANONICAL.get(left, left))
    # 規格書 4.5：屬性名稱建議統一為小寫識別符號（除非已全大寫常數如 MAX）
    if canonical_key.isascii():
        canonical_key = canonical_key.lower()

    # 針對標準枚舉／布林屬性鍵，將中文與精靈語右側值安全正規化為 Canonical 識別詞
    unquoted = right[1:-1] if len(right) >= 2 and right.startswith('"') and right.endswith('"') else right
    if unquoted in ELVISH_VAL_TO_CANONICAL:
        right = ELVISH_VAL_TO_CANONICAL[unquoted]
    elif canonical_key in _BOOL_VALUE_KEYS and unquoted in _BOOL_VALUE_SYNONYMS:
        right = _BOOL_VALUE_SYNONYMS[unquoted]
    elif canonical_key in _ENUM_VALUE_KEYS and unquoted in _ENUM_VALUE_SYNONYMS:
        right = _ENUM_VALUE_SYNONYMS[unquoted]
    elif canonical_key in _ENUM_VALUE_KEYS and unquoted.lower() in _ENUM_VALUE_SYNONYMS:
        right = _ENUM_VALUE_SYNONYMS[unquoted.lower()]

    return f"{canonical_key} = {right}"


def _canonicalize_statement(body: str) -> tuple[str, str | None]:
    """將去縮排後的單行本體正規化為標準語法，並回傳可選警告。"""
    warning: str | None = None

    # 偵測 MOVE UNKNOWN RESOURCES 並記錄 Safe-by-Default 提醒
    if re.match(r"^MOVE\s+UNKNOWN\s+RESOURCES\s+TO\s*:$", body, re.IGNORECASE):
        warning = (
            "偵測到 `MOVE UNKNOWN RESOURCES TO:`；依規格書 Safe-by-Default 原則，"
            "執行期將以安全複製（COPY）與索引方式處理，不直接移動原始檔案。"
        )

    # 1. 優先判斷屬性賦值（key = value）
    assignment = _normalize_assignment(body)
    if assignment is not None:
        return assignment, warning

    # 2. 比對精靈語（Elvish Glyph）指令與項目映射
    for pattern, replacement in ELVISH_LINE_TO_CANONICAL:
        if pattern.match(body):
            return pattern.sub(replacement, body), warning
    if body in ELVISH_ITEM_TO_CANONICAL:
        return ELVISH_ITEM_TO_CANONICAL[body], warning

    # 3. 比對確定性指令／標題片語規則
    for pattern, replacement in _STATEMENT_RULES:
        if pattern.match(body):
            return pattern.sub(replacement, body), warning

    # 4. 比對單行資源項目同義詞表
    compact_key = re.sub(r"\s+", " ", body).strip().lower()
    if compact_key in _ITEM_SYNONYMS:
        return _ITEM_SYNONYMS[compact_key], warning

    # 4. 針對行首為英文保留字的語句做大寫正規化（保留引號與其餘內容）
    parts = body.split(None, 1)
    if parts:
        head_clean = parts[0].rstrip(":")
        has_colon = parts[0].endswith(":") and len(parts) == 1
        if head_clean.upper() in _RESERVED_HEAD_KEYWORDS:
            rebuilt_head = head_clean.upper() + (":" if has_colon else "")
            if len(parts) == 2:
                return f"{rebuilt_head} {parts[1]}", warning
            return rebuilt_head, warning

    return body, warning


def normalize_source(
    source: str,
    *,
    source_name: str = "<memory>",
    decryption_key: str | None = None,
) -> NormalizationResult:
    """執行整份 `.souls` 原始碼的確定性正規化（支援中文、英文、靈紋精靈語與加密封印解封）。

    將 Tab 轉為 4 個空白、自動移除整份檔案的共同前導縮排（保留內部相對縮排與原始行號），
    並將中英／精靈語同義詞與全形標點對齊至標準語法。
    """
    if is_sealed_elvish(source):
        source = unseal_souls_elvish(source, decryption_key or "")

    raw_lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    # 預先計算所有非空程式碼行的最小公共縮排（類似 textwrap.dedent，但不改變行號）
    non_empty_indents: list[int] = []
    for raw_line in raw_lines:
        expanded = raw_line.expandtabs(4)
        code_part, _comment = _split_code_and_comment(expanded)
        if code_part.strip():
            non_empty_indents.append(len(code_part) - len(code_part.lstrip(" ")))
    base_indent = min(non_empty_indents) if non_empty_indents else 0

    normalized_lines: list[NormalizedLine] = []
    warnings: list[str] = []
    output_lines: list[str] = []

    for idx, raw_line in enumerate(raw_lines, start=1):
        expanded = raw_line.expandtabs(4)
        code_part, _comment = _split_code_and_comment(expanded)

        # 空行或純註解行：保留空白行以維持行號一對一對齊
        if not code_part.strip():
            normalized_lines.append(
                NormalizedLine(line_number=idx, original=raw_line, normalized="", indent=0)
            )
            output_lines.append("")
            continue

        raw_indent = len(code_part) - len(code_part.lstrip(" "))
        indent = max(0, raw_indent - base_indent)
        cleaned_body = _normalize_outside_strings(code_part.lstrip(" "))
        canonical_body, warn = _canonicalize_statement(cleaned_body)
        if warn:
            warnings.append(f"第 {idx} 行：{warn}")

        rebuilt = (" " * indent) + canonical_body
        normalized_lines.append(
            NormalizedLine(
                line_number=idx,
                original=raw_line,
                normalized=canonical_body,
                indent=indent,
            )
        )
        output_lines.append(rebuilt)

    # 確保檔尾以換行結尾，方便 Indenter 正確關閉所有未閉合縮排層級
    normalized_text = "\n".join(output_lines) + "\n"
    return NormalizationResult(
        source_name=source_name,
        normalized_text=normalized_text,
        lines=normalized_lines,
        warnings=warnings,
    )
