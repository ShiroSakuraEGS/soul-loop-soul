"""Soul Loop Soul MCP 魔導典籍資源（Resources）內容產生器。

直接從本套件核心文法檔、Canonical IR Pydantic Schema、標準錯誤目錄與範例檔動態讀取，
確保外部 AI 透過 MCP 讀到的框架規格永遠與編譯器 100% 同步。
"""

from __future__ import annotations

import json
from pathlib import Path

from soul_lang.errors import ERROR_CATALOG
from soul_lang.language.ir import SoulIR
from soul_lang.language.parser import _resolve_grammar_path

# 內建經典範例（當套件以 wheel 安裝而無專案根目錄 examples/ 時亦可完整提供）
_EMBEDDED_EXAMPLES: dict[str, str] = {
    "zh": '''PROJECT "Astral_Chronicle"

    # 1. 星域資源探索（唯讀安全掃描）
    探索 "./my_ai_folder"

    識別：
        所有語言模型
        所有 API
        所有 MCP Server
        所有 System Prompt
        所有角色設定
        所有知識文件
        所有記憶資料

    # 2. 解析星際關聯並生成報告
    分析所有資源的用途及關係。
    建立資源報告。

    # 3. 知識煉成：轉換為 AI-Readable Markdown（保留原檔）
    轉換所有支援的文件。
    格式：
        MARKDOWN
    建立：
        文件索引
        知識庫
        Metadata
    保留原始文件。

    # 4. 安全結界整理
    將資源分類為：
        SYSTEM_PROMPT
        MODEL
        API
        MCP
        CHARACTER
        KNOWLEDGE
        MEMORY
        TOOLS
    未能識別的資源放入：
        "./unclassified"

    # 5. 召喚 AI 角色靈魂核心
    召喚角色 "Aiko"
    設定：
        身份 = "AI Virtual Character"
        性格 = "溫柔、好奇、帶點星際詩意"
        語言 = "繁體中文"
    使用：
        已識別的 System Prompt
        已識別的語言模型
        已識別的知識庫
        已識別的記憶

    連接可用的模型。
    驗證角色設定。
    驗證知識庫。
    驗證工具權限。

    開啟角色 "Aiko" 的聊天介面。

END
''',
    "en": '''PROJECT "Astral_Chronicle"

    # 1. Astral Discovery (Read-Only Scan)
    DISCOVER "./my_ai_folder"

    IDENTIFY ALL:
        LANGUAGE_MODELS
        APIS
        MCP_SERVERS
        SYSTEM_PROMPTS
        CHARACTER_PROFILES
        KNOWLEDGE_FILES
        MEMORY_DATA

    # 2. Analyze Relationships & Report
    ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.
    GENERATE RESOURCE REPORT.

    # 3. Transmute Knowledge into AI-Readable Markdown
    CONVERT ALL SUPPORTED DOCUMENTS.
    FORMAT:
        MARKDOWN
    CREATE:
        DOCUMENT_INDEX
        KNOWLEDGE_BASE
        METADATA
    PRESERVE ORIGINAL FILES.

    # 4. Safe-by-Default Organization
    CLASSIFY:
        SYSTEM_PROMPT
        MODEL
        API
        MCP
        CHARACTER
        KNOWLEDGE
        MEMORY
        TOOLS
    MOVE UNKNOWN RESOURCES TO:
        "./unclassified"

    # 5. Summon & Verify AI Character
    CREATE CHARACTER "Aiko"
    IDENTITY:
        type = "AI Virtual Character"
    PERSONALITY:
        traits = ["Gentle", "Curious", "Starlight-Poetic"]
    LANGUAGE:
        "Traditional Chinese"
    USE DISCOVERED:
        SYSTEM_PROMPT
        MODEL
        KNOWLEDGE
        MEMORY

    CONNECT AVAILABLE MODELS.
    VERIFY CHARACTER.
    VERIFY KNOWLEDGE BASE.
    VERIFY TOOL PERMISSIONS.

    OPEN CHAT "Aiko"

END
''',
    "mixed": '''# Soul Loop Soul — 中英雙語共鳴術式（Mode C / Bilingual Resonance）

探索 "./my_ai_folder"

IDENTIFY:
    SYSTEM_PROMPT
    MODEL
    API
    MCP

建立角色 "Aiko"

設定：
    personality = "Curious, gentle, and astral-poetic"
    language = "Traditional Chinese"

開始互動。
''',
    "multi-agent": '''# Soul Loop Soul — 星界多代理軍團協作術式（Multi-Agent Legion）

AGENT "Astral_Research_Legion"
    GOAL:
        "Synthesize verifiable technical intelligence across scattered archives"

    MEMBER:
        Scout_Researcher
        Arcane_Analyst
        Codex_Writer
        Sentinel_Reviewer

    WORKFLOW:
        Scout_Researcher:
            SEARCH
        Arcane_Analyst:
            ANALYZE
        Codex_Writer:
            GENERATE_REPORT
        Sentinel_Reviewer:
            VERIFY

    PERMISSIONS:
        file_read = true
        file_write = false
        network_access = "APPROVAL_REQUIRED"

    OUTPUT:
        "./reports/astral_legion_report.md"
END

CONNECT MCP "Astral_Grimoire"
    SOURCE:
        "./mcp/grimoire_server"
    PERMISSIONS:
        tools = "APPROVAL_REQUIRED"
        resources = "READ_ONLY"
END

RESOURCE:
    CPU:
        AUTO
    GPU:
        AUTO
    MEMORY:
        MAX = "8GB"
    STRATEGY:
        LOCAL_FIRST
END

LOOP:
    DISCOVER "./my_ai_folder"
    GENERATE:
        RESOURCE_REPORT
END
''',
}


def get_grimoire_overview() -> str:
    """回傳中英雙語 Soul Loop Soul 框架總綱（供外部 AI 設計前必讀）。"""
    return """# Soul Loop Soul（自循環降靈）— Astral Grimoire Specification Overview

> *Give intelligence a structure. Give structure a life.*
> **讓智能有形，讓角色有魂，讓任務持續運行。**

---

## 1. 框架定位｜Framework Identity

- **中文**：Soul Loop Soul（`.souls`）是以 **AI Character（AI 虛擬角色）** 與 **AI Agent（人工智能代理）** 為核心的領域專用程式語言與執行架構。你不需要重造 LLM，而是把既有資料夾中分散的 Prompt、角色設定、模型配置、API、MCP、知識文件與對話記憶重新識別、轉換、安全整理並降靈組裝。
- **English**: Soul Loop Soul (`.souls`) is a deterministic Domain-Specific Language (DSL) & runtime for **AI Character** and **AI Agent** orchestration. Instead of reinventing LLMs, it discovers, transforms, safely organizes, and assembles existing intelligence fragments into persistent AI entities.

## 2. 兩大靈體區分｜Character vs. Agent

| 維度 / Dimension | AI Character (`CHARACTER` / `召喚角色`) | AI Agent (`AGENT` / `建立代理`) |
|---|---|---|
| 核心 / Core | 身份、人格、背景、記憶連續性 (Identity & Persona) | 目標、能力、工具、工作流 (Goals, Tools & Autonomy) |
| 必備要素 / Key Blocks | `IDENTITY`, `PERSONALITY`, `SYSTEM_PROMPT`, `MEMORY` | `GOAL`, `CAPABILITIES`, `TOOLS`, `PERMISSIONS`, `WORKFLOW` |

## 3. 四大絕對安全律法｜The Four Safe-by-Default Wards

1. **唯讀優先與安全複製 (`READ → ANALYZE → COPY → ORGANIZE → VERIFY`)**：絕不刪除或覆蓋原始檔案。
2. **絕密憑證封印 (`Secret Shield`)**：絕不將真實 API Key 硬編碼進 `.souls`、Markdown 或報告；一律使用 `AUTH: SECRET "ENV_NAME"`。
3. **禁忌腳本封鎖 (`S016`)**：掃描到的 `.py` / `.js` / `.sh` 預設視為不可信程式碼，禁止自動執行。
4. **受控循環終止 (`S014`)**：所有 `LOOP` 必須設定明確停止上限，禁止無止盡呼叫模型。

## 4. 給所有 AI 代理的標準設計流程｜Standard AI Design Ritual

1. 先呼叫 `soul_astral_discover(folder_path)` 掃描目標資料夾。
2. 根據真實資源，呼叫 `soul_forge_blueprint(...)` 或手寫 `.souls` 術式（中文／英文／混寫皆可）。
3. **務必**呼叫 `soul_verify_incantation(souls_code)` 驗證零衝突 LALR(1) 編譯與靜態安全檢查。
4. 呼叫 `soul_invoke_ritual(..., dry_run=True)` 預演執行計畫，獲得人類同意後再以 `dry_run=False` 正式啟動降靈。
""".strip()


def get_grimoire_grammar() -> str:
    """回傳實際載入中的 `grammar.lark` 與中英同義詞規則摘要。"""
    grammar_path = _resolve_grammar_path()
    grammar_text = grammar_path.read_text(encoding="utf-8") if grammar_path.exists() else "# grammar.lark unavailable"
    return (
        "# Soul Loop Soul 0.1 Formal EBNF Grammar (Zero-Conflict Lark LALR(1))\n\n"
        "```lark\n"
        f"{grammar_text.strip()}\n"
        "```\n\n"
        "## Bilingual Canonical Keyword Matrix｜中英雙語同源對照表\n\n"
        "| 中文語法 (ZH) | 英文語法 (EN) | Canonical IR Operation |\n"
        "|---|---|---|\n"
        '| `探索 "./dir"` / `探索資料夾「./dir」` | `DISCOVER "./dir"` | `DISCOVER` |\n'
        "| `識別：` / `自動識別：` | `IDENTIFY:` / `IDENTIFY ALL:` | `IDENTIFY` |\n"
        "| `分析所有資源的用途及關係。` | `ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.` | `ANALYZE` |\n"
        "| `建立資源報告。` | `GENERATE RESOURCE REPORT.` | `GENERATE_REPORT` |\n"
        "| `轉換所有支援的文件。` | `CONVERT ALL SUPPORTED DOCUMENTS.` | `CONVERT` |\n"
        "| `整理所有資源。` / `將資源分類為：` | `ORGANIZE ALL RESOURCES.` / `CLASSIFY:` | `ORGANIZE` |\n"
        '| `召喚角色 "Name"` / `建立角色 "Name"` | `CREATE CHARACTER "Name"` / `CHARACTER "Name" ... END` | `CHARACTER_DEFINE` |\n'
        '| `建立代理 "Name"` | `CREATE AGENT "Name"` / `AGENT "Name" ... END` | `AGENT_DEFINE` |\n'
        "| `連接可用的模型。` | `CONNECT AVAILABLE MODELS.` / `CONNECT API/MCP ... END` | `CONNECT` |\n"
        "| `驗證角色設定。` | `VERIFY CHARACTER.` | `VERIFY` |\n"
        '| `開啟角色 "Name" 的聊天介面。` | `OPEN CHAT "Name"` | `OPEN_CHAT` |\n'
        "| `循環：` ... `結束` | `LOOP:` ... `END` | `LOOP` |\n"
    )


def get_grimoire_ir_schema() -> str:
    """動態輸出 Canonical IR（`SoulIR`）完整 JSON Schema。"""
    return json.dumps(SoulIR.model_json_schema(), ensure_ascii=False, indent=2)


def get_grimoire_errors() -> str:
    """輸出完整雙語 S001–S016 錯誤與結界警報手冊。"""
    from soul_lang.mcp_server.lore import ERROR_ARCANE_TITLES

    lines = [
        "# Soul Loop Soul — Ward Alert & Standard Error Codex (S001–S016)\n",
        "| Code | Standard Type | 雙語星界警報稱號 / Arcane Alert | 預設建議處理 / Remediation |",
        "|---|---|---|---|",
    ]
    for code, (etype, suggestion) in ERROR_CATALOG.items():
        zh_t, en_t = ERROR_ARCANE_TITLES[code]
        lines.append(f"| `{code.value}` | `{etype}` | {zh_t} / {en_t} | {suggestion} |")
    return "\n".join(lines) + "\n"


def get_grimoire_example(variant: str) -> str:
    """取得指定風格（zh / en / mixed / multi-agent）的標準 `.souls` 術式範本。"""
    key = variant.strip().lower()
    if key in _EMBEDDED_EXAMPLES:
        return _EMBEDDED_EXAMPLES[key]
    return _EMBEDDED_EXAMPLES["zh"]
