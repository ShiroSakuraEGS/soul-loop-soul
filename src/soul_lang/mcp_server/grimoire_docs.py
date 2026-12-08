"""Soul Loop Soul（自循環降靈）MCP 規格與範例資源產生器。

直接從本套件核心文法檔、Canonical IR Pydantic Schema、標準錯誤目錄動態讀取，
確保外部 AI 透過 MCP 讀到的框架規格與編譯器 100% 同步。
"""

from __future__ import annotations

import json

from soul_lang.errors import ERROR_CATALOG
from soul_lang.language.ir import SoulIR
from soul_lang.language.parser import _resolve_grammar_path

# 內建標準 .souls 範例（支援 wheel 獨立安裝後直接提供）
_EMBEDDED_EXAMPLES: dict[str, str] = {
    "zh": '''PROJECT "My_Soul_Character"

    # 1. 探索現有資料夾（唯讀掃描，不改動原檔）
    探索 "./my_ai_folder"

    識別：
        所有語言模型
        所有 API
        所有 MCP Server
        所有 System Prompt
        所有角色設定
        所有知識文件
        所有記憶資料

    # 2. 關聯分析與資源報告
    分析所有資源的用途及關係。
    建立資源報告。

    # 3. 轉換為 AI-Readable Markdown（保留全部原檔）
    轉換所有支援的文件。
    格式：
        MARKDOWN
    建立：
        文件索引
        知識庫
        Metadata
    保留原始文件。

    # 4. Safe-by-Default 安全分類整理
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

    # 5. 召喚與組裝 AI 角色
    召喚角色 "Aiko"
    設定：
        身份 = "AI Virtual Character"
        性格 = "溫柔、好奇、偶爾毒舌"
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
    "en": '''PROJECT "My_Soul_Character"

    # 1. Discover Existing Resources (Read-Only)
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

    # 3. Transform into AI-Readable Markdown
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

    # 5. Assemble & Verify AI Character
    CREATE CHARACTER "Aiko"
    IDENTITY:
        type = "AI Virtual Character"
    PERSONALITY:
        traits = ["Gentle", "Curious", "Playful"]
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
    "mixed": '''# Soul Loop Soul — 中英雙語混合範例（Mode C）

探索 "./my_ai_folder"

IDENTIFY:
    SYSTEM_PROMPT
    MODEL
    API
    MCP

召喚角色 "Aiko"

設定：
    personality = "Curious and gentle"
    language = "Traditional Chinese"

開始互動。
''',
    "multi-agent": '''# Soul Loop Soul — 多代理協作與受控自循環範例（Multi-Agent & Loop）

AGENT "Research_Team"
    GOAL:
        "Synthesize verifiable technical research across local knowledge archives"

    MEMBER:
        Researcher
        Analyst
        Writer
        Reviewer

    WORKFLOW:
        Researcher:
            SEARCH
        Analyst:
            ANALYZE
        Writer:
            GENERATE_REPORT
        Reviewer:
            VERIFY

    PERMISSIONS:
        file_read = true
        file_write = false
        network_access = "APPROVAL_REQUIRED"

    OUTPUT:
        "./reports/final_report.md"
END

CONNECT MCP "Research_Server"
    SOURCE:
        "./mcp/research_server"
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
    """回傳中英雙語 Soul Loop Soul 框架總綱（供外部 AI 設計前讀取）。"""
    return """# Soul Loop Soul（自循環降靈）— Language & Architecture Overview

> *Give intelligence a structure. Give structure a life.*
> **讓智能有形，讓角色有魂，讓任務持續運行。**

---

## 1. 語言定位｜Identity

- **繁體中文**：Soul Loop Soul（`.souls`）是以 **AI Character（AI 虛擬角色）** 與 **AI Agent（人工智能代理）** 為核心的領域專用程式語言與執行架構。透過確定性語法，將資料夾內分散的 Prompt、角色設定、模型設定、API、MCP、知識文件與對話記憶重新識別、轉換、安全整理並降靈組裝為持續運行的 AI 個體。
- **English**: Soul Loop Soul (`.souls`) is a deterministic Domain-Specific Language (DSL) and runtime for **AI Character** and **AI Agent** orchestration. It discovers, transforms, safely organizes, and assembles existing intelligence resources into persistent, verifiable AI entities.

## 2. Character 與 Agent 的邊界｜Character vs. Agent

| 維度 / Aspect | AI Character (`CHARACTER` / `召喚角色`) | AI Agent (`AGENT` / `建立代理`) |
|---|---|---|
| 核心 / Core | 身份、人格、背景、記憶連續性 (Identity & Persona) | 目標、能力、工具、工作流 (Goals, Tools & Workflow) |
| 關鍵區塊 / Blocks | `IDENTITY`, `PERSONALITY`, `SYSTEM_PROMPT`, `MEMORY` | `GOAL`, `CAPABILITIES`, `TOOLS`, `PERMISSIONS`, `WORKFLOW` |

## 3. 安全結界原則｜Safe-by-Default Principles

1. **安全複製驗證 (`READ → ANALYZE → COPY → ORGANIZE → VERIFY`)**：絕不刪除或覆蓋原始檔案。
2. **憑證隔離 (`Secret Shield`)**：絕不硬編碼明文 API Key；一律改用 `AUTH: SECRET "ENV_NAME"`。
3. **沙箱封鎖 (`S016`)**：外部 `.py` / `.js` / `.sh` 腳本預設標記為不可信程式碼，禁止自動執行。
4. **受控循環 (`S014`)**：所有 `LOOP` 強制具備停止上限，禁止無限呼叫模型。

## 4. 建議給 AI 代理的標準工作流｜Standard AI Workflow

1. 先呼叫 `soul_discover(folder_path)` 盤點目標資料夾中的真實資源。
2. 依探索結果呼叫 `soul_forge_blueprint(...)` 或撰寫 `.souls`（中文／英文／混寫皆可）。
3. 務必呼叫 `soul_verify(souls_code)` 通過零衝突 LALR(1) 編譯與靜態安全檢查。
4. 先以 `soul_summon(..., dry_run=True)` 預演步驟，待使用者確認後再設 `dry_run=False` 正式降靈組裝。
""".strip()


def get_grimoire_grammar() -> str:
    """回傳實際載入中的 `grammar.lark` 與中英同義詞規則對照表。"""
    grammar_path = _resolve_grammar_path()
    grammar_text = grammar_path.read_text(encoding="utf-8") if grammar_path.exists() else "# grammar.lark unavailable"
    return (
        "# Soul Loop Soul 0.1 Formal EBNF Grammar (Zero-Conflict Lark LALR(1))\n\n"
        "```lark\n"
        f"{grammar_text.strip()}\n"
        "```\n\n"
        "## Bilingual Canonical Keyword Map｜中英雙語同義詞對照表\n\n"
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
    """輸出完整雙語 S001–S019 標準錯誤碼與安全結界手冊。"""
    from soul_lang.mcp_server.lore import ERROR_TAGS

    lines = [
        "# Soul Loop Soul — Standard Error & Ward Reference (S001–S019)\n",
        "| Code | Standard Type | 雙語說明 / Bilingual Tag | 建議處理 / Remediation |",
        "|---|---|---|---|",
    ]
    for code, (etype, suggestion) in ERROR_CATALOG.items():
        zh_t, en_t = ERROR_TAGS.get(code, (etype, etype))
        lines.append(f"| `{code.value}` | `{etype}` | {zh_t} / {en_t} | {suggestion} |")
    return "\n".join(lines) + "\n"


def get_grimoire_example(variant: str) -> str:
    """取得指定風格（zh / en / mixed / multi-agent）的標準 `.souls` 範例。"""
    key = variant.strip().lower()
    if key in _EMBEDDED_EXAMPLES:
        return _EMBEDDED_EXAMPLES[key]
    return _EMBEDDED_EXAMPLES["zh"]
