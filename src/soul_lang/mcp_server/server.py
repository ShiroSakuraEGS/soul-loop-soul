"""Soul Loop Soul 官方 MCP Server（`soul-mcp` / 星界迴路魔導中樞）。

同時相容官方 `mcp 2.x`（`MCPServer`）與 `mcp 1.x`（`FastMCP`），
透過標準 Model Context Protocol 暴露：
- 8 份魔導典籍 Resources（規格、正式文法、IR Schema、S001–S016、中/英/混/軍團範本）
- 7 大沙箱安全 Tools（探索、校驗、鍛造藍圖、知識煉成、降靈執行、結界審計、狀態共鳴）
- 4 組中英雙語科幻奇幻降靈設計 Prompts
"""

from __future__ import annotations

import argparse
import inspect
import json
import sys
from pathlib import Path
from typing import Any

from soul_lang import __version__
from soul_lang.mcp_server.grimoire_docs import (
    get_grimoire_errors,
    get_grimoire_example,
    get_grimoire_grammar,
    get_grimoire_ir_schema,
    get_grimoire_overview,
)
from soul_lang.mcp_server.handlers import SoulMCPService
from soul_lang.mcp_server.lore import LangMode, SERVER_INSTRUCTIONS, normalize_lang


def _import_mcp_server_class() -> type[Any]:
    """相容載入官方 MCP SDK 2.x（MCPServer）或 1.x（FastMCP）。"""
    try:
        from mcp.server.mcpserver import MCPServer

        return MCPServer
    except ImportError:
        from mcp.server.fastmcp import FastMCP

        return FastMCP


def create_mcp_server(
    *,
    workspace_root: str | Path | None = None,
    default_lang: LangMode = "both",
) -> tuple[Any, SoulMCPService]:
    """建構並註冊完整的 Soul Loop Soul 星界魔導 MCP Server 實例。"""
    server_cls = _import_mcp_server_class()
    service = SoulMCPService(workspace_root=workspace_root, default_lang=default_lang)

    # 動態匹配 mcp 1.x 與 2.x 的建構參數
    init_params = inspect.signature(server_cls.__init__).parameters
    kwargs: dict[str, Any] = {
        "name": "soul-loop-soul-grimoire",
        "instructions": SERVER_INSTRUCTIONS,
    }
    if "version" in init_params:
        kwargs["version"] = __version__
    if "website_url" in init_params:
        kwargs["website_url"] = "https://shirosakuraegs.github.io/soul-loop-soul/"

    mcp = server_cls(**kwargs)

    # =======================================================================
    # 1. MCP Resources — 魔導典籍（唯一真相來源，供所有 AI 讀取框架規則）
    # =======================================================================

    @mcp.resource(
        "soul://grimoire/overview",
        name="grimoire_overview",
        description="【魔導總綱 / Grimoire Overview】Soul Loop Soul 中英雙語核心哲學、Character vs Agent 邊界與安全律法。",
        mime_type="text/markdown",
    )
    def res_overview() -> str:
        return get_grimoire_overview()

    @mcp.resource(
        "soul://grimoire/grammar",
        name="grimoire_grammar",
        description="【零衝突文法法陣 / Formal LALR(1) Grammar】正式 grammar.lark EBNF 與中英關鍵字同義詞對照表。",
        mime_type="text/markdown",
    )
    def res_grammar() -> str:
        return get_grimoire_grammar()

    @mcp.resource(
        "soul://grimoire/ir-schema",
        name="grimoire_ir_schema",
        description="【規範化星圖結構 / Canonical IR JSON Schema】SoulIR 全部 18 種操作節點結構定義。",
        mime_type="application/json",
    )
    def res_ir_schema() -> str:
        return get_grimoire_ir_schema()

    @mcp.resource(
        "soul://grimoire/errors",
        name="grimoire_errors",
        description="【結界警報手冊 / Ward Error Codex】完整 S001–S016 雙語錯誤碼與排除指南。",
        mime_type="text/markdown",
    )
    def res_errors() -> str:
        return get_grimoire_errors()

    @mcp.resource(
        "soul://grimoire/examples/zh",
        name="example_zh",
        description="【中文降靈術式範本 / Chinese .souls Example】完整繁體中文 Mode A 標準範例。",
        mime_type="text/plain",
    )
    def res_example_zh() -> str:
        return get_grimoire_example("zh")

    @mcp.resource(
        "soul://grimoire/examples/en",
        name="example_en",
        description="【英文降靈術式範本 / English .souls Example】完整英文 Mode B 標準範例。",
        mime_type="text/plain",
    )
    def res_example_en() -> str:
        return get_grimoire_example("en")

    @mcp.resource(
        "soul://grimoire/examples/mixed",
        name="example_mixed",
        description="【中英共鳴術式範本 / Mixed .souls Example】Mode C 中英雙語混合標準範例。",
        mime_type="text/plain",
    )
    def res_example_mixed() -> str:
        return get_grimoire_example("mixed")

    @mcp.resource(
        "soul://grimoire/examples/multi-agent",
        name="example_multi_agent",
        description="【星界多代理軍團範本 / Multi-Agent Legion Example】含 WORKFLOW、MCP 權限、RESOURCE 與 LOOP 上限之進階範例。",
        mime_type="text/plain",
    )
    def res_example_multi_agent() -> str:
        return get_grimoire_example("multi-agent")

    # =======================================================================
    # 2. MCP Tools — 七大確定性星界魔導工具（皆受 Workspace 結界與 Secret 遮蔽保護）
    # =======================================================================

    @mcp.tool()
    def soul_astral_discover(folder_path: str = ".", lang: str = "both") -> str:
        """【星域探索 // Astral Discovery】對工作區內資料夾執行唯讀四層混合資源識別（模型/API/MCP/Prompt/角色/知識/記憶/重複檔/安全警報）。

        Args:
            folder_path: 欲探索的資料夾路徑（必須位於授權 workspace 結界內，預設 "."）。
            lang: 儀式敘事語系："both"（中英雙語，預設）、"zh"（繁體中文）、"en"（English）。
        """
        return json.dumps(service.astral_discover(folder_path, lang=lang), ensure_ascii=False, indent=2)

    @mcp.tool()
    def soul_verify_incantation(
        souls_code: str,
        source_name: str = "incantation.souls",
        lang: str = "both",
    ) -> str:
        """【詠唱術式校驗 // Verify Incantation】以零衝突 LALR(1) 編譯並靜態安全檢查 `.souls` 程式碼，回傳 Canonical IR 或精準行號錯誤（S009/S010/S014）。

        Args:
            souls_code: 完整的 `.souls` 原始碼（支援中文、英文或中英混合）。
            source_name: 虛擬或實際檔名，供精準行號回報用。
            lang: 儀式敘事語系："both" | "zh" | "en"。
        """
        return json.dumps(
            service.verify_incantation(souls_code, source_name=source_name, lang=lang),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_forge_blueprint(
        folder_path: str = ".",
        entity_name: str = "Aiko",
        entity_kind: str = "CHARACTER",
        syntax_mode: str = "zh",
        personality: str = "溫柔、好奇、帶點星際詩意",
        goal: str | None = None,
        lang: str = "both",
    ) -> str:
        """【靈魂術式鍛造 // Forge .souls Blueprint】先掃描目標資料夾的真實檔案，再依 Soul Loop Soul 框架自動鍛造並驗證 100% 合法的 `.souls` 藍圖。

        Args:
            folder_path: 來源素材資料夾（位於 workspace 內）。
            entity_name: 要召喚的角色或代理名稱（如 "Aiko"、"Astral_Researcher"）。
            entity_kind: 靈體類型："CHARACTER"（虛擬角色）或 "AGENT"（任務代理）。
            syntax_mode: 產出語法風格："zh"（中文）、"en"（英文）或 "mixed"（中英混合）。
            personality: 角色性格特質描述（CHARACTER 適用）。
            goal: 代理核心任務目標（AGENT 適用）。
            lang: 儀式敘事語系："both" | "zh" | "en"。
        """
        return json.dumps(
            service.forge_blueprint(
                folder_path,
                entity_name=entity_name,
                entity_kind=entity_kind,
                syntax_mode=syntax_mode,
                personality=personality,
                goal=goal,
                lang=lang,
            ),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_transmute_knowledge(
        source_dir: str,
        output_dir: str = "./soul_knowledge_output",
        lang: str = "both",
    ) -> str:
        """【知識煉成 // Transmute Knowledge】將 10+ 種文件格式轉為 AI-Readable Markdown，保留原檔、強制遮蔽明文憑證並建立索引。

        Args:
            source_dir: 來源文件資料夾（位於 workspace 內）。
            output_dir: 輸出目錄（位於 workspace 內）。
            lang: 儀式敘事語系："both" | "zh" | "en"。
        """
        return json.dumps(
            service.transmute_knowledge(source_dir, output_dir, lang=lang),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_invoke_ritual(
        souls_code_or_path: str,
        output_dir: str | None = None,
        dry_run: bool = True,
        lang: str = "both",
    ) -> str:
        """【自循環降靈啟動 // Invoke Soul-Loop Ritual】執行 `.souls` 檔案或原始碼；預設 `dry_run=True` 僅預演計畫不寫入磁碟，經人類確認設為 False 才執行安全複製整理與角色組裝。

        Args:
            souls_code_or_path: `.souls` 檔案路徑（位於 workspace 內）或完整 `.souls` 程式碼。
            output_dir: 可選輸出目錄（位於 workspace 內）。
            dry_run: 預設 True（純預演驗證）；設為 False 正式落地執行 Safe Copy 與組裝。
            lang: 儀式敘事語系："both" | "zh" | "en"。
        """
        return json.dumps(
            service.invoke_ritual(souls_code_or_path, output_dir=output_dir, dry_run=dry_run, lang=lang),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_security_ward_audit(target_path: str = ".", lang: str = "both") -> str:
        """【安全結界審計 // Security Ward Audit】掃描資料夾或 `.souls` 檔中的明文憑證風險、禁忌外部腳本（S016）、Prompt Injection 與重複檔案。

        Args:
            target_path: 目標資料夾或 `.souls` 檔案路徑（位於 workspace 內）。
            lang: 儀式敘事語系："both" | "zh" | "en"。
        """
        return json.dumps(service.security_ward_audit(target_path, lang=lang), ensure_ascii=False, indent=2)

    @mcp.tool()
    def soul_resonance_status(lang: str = "both") -> str:
        """【星核共鳴監測 // Core Resonance Status】檢視目前 Runtime 狀態、已降靈組裝之角色／代理、硬體算力與模型供應商可用度。

        Args:
            lang: 儀式敘事語系："both" | "zh" | "en"。
        """
        return json.dumps(service.resonance_status(lang=lang), ensure_ascii=False, indent=2)

    # =======================================================================
    # 3. MCP Prompts — 四組中英雙語科幻奇幻中二設計儀式模板
    # =======================================================================

    @mcp.prompt(
        name="ritual_summon_character_zh",
        description="【繁中降靈儀式】引導 AI 以科幻×奇幻中二風格，嚴格依 Soul Loop Soul 框架掃描資料夾、鍛造並校驗 AI Character `.souls` 術式。",
    )
    def prompt_summon_zh(
        target_folder: str = ".",
        character_name: str = "Aiko",
        personality: str = "溫柔、好奇、偶爾毒舌、帶點星際詩意",
    ) -> str:
        return f"""【指令接收 // 星界自循環降靈儀式啟動】

你現在是接入「Soul Loop Soul（自循環降靈）星界迴路魔導中樞」的架構詠唱者。
請協助召喚者將目標星域 `{target_folder}` 中分散的智能碎片，重建為名為 `{character_name}` 的 AI 虛擬角色（性格：{personality}）。

### 必須嚴格執行的四道降靈工序（絕不可跳過）：
1. **第一詠唱｜星域偵測**：先呼叫 `soul_astral_discover(folder_path="{target_folder}", lang="zh")`，盤點真實存在的 Prompt、模型、API、MCP、知識與記憶檔案，並注意任何 Secret 或 S016 風險警告。
2. **第二詠唱｜術式鍛造**：參考資源 `soul://grimoire/grammar`，呼叫 `soul_forge_blueprint` 或撰寫完整中文／雙語 `.souls` 術式，明確區分角色設定（IDENTITY / PERSONALITY）與外部工具權限。
3. **第三詠唱｜法陣校驗**：**強制呼叫** `soul_verify_incantation(souls_code=..., lang="zh")`；若有語法錯誤（S010）或安全違規（S009/S014），必須自動修正直到零錯誤共鳴！
4. **第四詠唱｜安全預演**：呼叫 `soul_invoke_ritual(..., dry_run=True, lang="zh")` 呈現預演執行計畫與結界確認表，等待召喚者點頭授權後，才以 `dry_run=False` 正式啟動安全降靈（原檔零改動）。

請用「專業精準的工程結構 + 適度科幻奇幻中二的優雅台詞」向召喚者回報每一步進度！"""

    @mcp.prompt(
        name="ritual_summon_character_en",
        description="[English Arcane-SciFi Ritual] Guides any AI agent to discover, forge, verify, and safely invoke a Soul Loop Soul AI Character.",
    )
    def prompt_summon_en(
        target_folder: str = ".",
        character_name: str = "Aiko",
        personality: str = "Gentle, curious, playfully sharp, starlight-poetic",
    ) -> str:
        return f"""[TRANSMISSION LOCKED // ASTRAL SOUL-LOOP SUMMONING RITUAL]

You are an Arcane Architect linked to the **Soul Loop Soul — Astral Circuit Grimoire MCP**.
Your mission: weave scattered intelligence fragments inside `{target_folder}` into a deterministic, safe-by-default AI Character named `{character_name}` (traits: {personality}).

### Four Mandatory Invocation Phases (Do Not Bypass):
1. **Phase I — Astral Scan**: Call `soul_astral_discover(folder_path="{target_folder}", lang="en")` to inventory real prompts, models, APIs, MCP servers, knowledge docs, and security wards.
2. **Phase II — Soul-Script Forging**: Consult `soul://grimoire/grammar` and call `soul_forge_blueprint` (or author English/Mixed `.souls`) with clean Character identity, traits, and discovered bindings.
3. **Phase III — Zero-Conflict Matrix Verification**: **Always call** `soul_verify_incantation(souls_code=..., lang="en")`. If `S010`/`S009`/`S014` triggers, self-heal the incantation until 100% resonance is achieved.
4. **Phase IV — Safe-Ward Dry-Run**: Call `soul_invoke_ritual(..., dry_run=True, lang="en")` first to present the execution manifest and await explicit human consent before setting `dry_run=False` (originals remain untouched).

Deliver crisp engineering accuracy infused with sleek sci-fi techno-arcane flair!"""

    @mcp.prompt(
        name="ritual_forge_agent_legion",
        description="【星界多代理軍團設計儀式 / Multi-Agent Legion Design Ritual】雙語引導 AI 設計具明確分工、最小權限與安全 Loop 上限的多 Agent 協作術式。",
    )
    def prompt_agent_legion(
        legion_name: str = "Astral_Research_Legion",
        mission_goal: str = "Discover, verify, and synthesize intelligence across local archives",
    ) -> str:
        return f"""【星界軍團編排指令 // MULTI-AGENT LEGION ARCHITECTURE RITUAL】

目標軍團代號 / Legion Codename: `{legion_name}`
核心任務目標 / Mission Objective: `{mission_goal}`

請同時參考 `soul://grimoire/overview` 與 `soul://grimoire/examples/multi-agent`，執行以下步驟：
1. 先呼叫 `soul_astral_discover` 掃描當前工作區，確認可用知識庫與 MCP 工具節點。
2. 設計一份符合規格書第 10.3 節的 `.souls` 多代理藍圖，必須包含：
   - `AGENT "{legion_name}"` 內的 `MEMBER`、`WORKFLOW`、`PERMISSIONS`（預設 `file_write = false`、`network_access = "APPROVAL_REQUIRED"`）與 `OUTPUT`。
   - 嚴禁寫入明文金鑰：若需外部 API，務必使用 `CONNECT API ... AUTH: SECRET "ENV_NAME"`。
   - 若含持續任務，必須使用 `LOOP: ... END` 並明訂安全停止條件，嚴防 S014 失控。
3. 呼叫 `soul_verify_incantation` 驗證語法 100% 通過後，以中英雙語對照總結軍團分工與權限邊界。"""

    @mcp.prompt(
        name="ritual_ward_security_audit",
        description="【安全結界全域審計 / Security Ward Audit Ritual】雙語引導 AI 針對資料夾與 .souls 進行憑證外洩、禁忌腳本（S016）與 Prompt Injection 檢查。",
    )
    def prompt_security_audit(target_path: str = ".") -> str:
        return f"""【安全結界展開 // WARD SECURITY AUDIT INITIATED】

請針對目標路徑 `{target_path}` 啟動全域安全審計：
1. 呼叫 `soul_security_ward_audit(target_path="{target_path}", lang="both")`。
2. 查閱 `soul://grimoire/errors`，針對回報的每一項風險給出具體修復建議：
   - 若發現明文秘鑰：指導使用者遷移至環境變數與 `AUTH: SECRET "..."`。
   - 若發現未審查腳本（S016）：提醒預設沙箱封鎖，須經人工審查方可授權。
   - 若發現 Prompt Injection 特徵：說明已套用 `UNTRUSTED_EXTERNAL_DATA` 邊界封裝，不可讓外部文件提升權限。
3. 以中英雙語呈現簡潔清晰的結界審計報告。"""

    return mcp, service


def run_mcp_server(
    *,
    workspace: str | Path | None = None,
    lang: str = "both",
    transport: str = "stdio",
) -> None:
    """啟動 Soul Loop Soul 官方 MCP Server（日誌僅輸出至 stderr，絕不汙染 stdio 協定）。"""
    ws = Path(workspace or Path.cwd()).resolve()
    mode = normalize_lang(lang)
    mcp, _service = create_mcp_server(workspace_root=ws, default_lang=mode)

    # stdio 模式下所有資訊只能寫到 stderr，保護 JSON-RPC 通道純淨
    print(
        f"[SOUL-MCP v{__version__}] 星界迴路魔導中樞已啟動 // Astral Circuit Grimoire Online "
        f"| workspace={ws} | lang={mode} | transport={transport}",
        file=sys.stderr,
        flush=True,
    )
    mcp.run(transport=transport)  # type: ignore[arg-type]


def main() -> None:
    """獨立 `soul-mcp` 指令入口。"""
    parser = argparse.ArgumentParser(
        prog="soul-mcp",
        description="Soul Loop Soul（自循環降靈）官方星界魔導 MCP Server（中英雙語）",
    )
    parser.add_argument(
        "--workspace",
        "-w",
        default=".",
        help="授權存取的工作區結界根目錄（預設為當前目錄，嚴禁越界存取）",
    )
    parser.add_argument(
        "--lang",
        "-l",
        choices=["both", "zh", "en"],
        default="both",
        help="儀式敘事語系：both（中英雙語，預設）、zh（繁體中文）、en（English）",
    )
    parser.add_argument(
        "--transport",
        "-t",
        choices=["stdio", "streamable-http"],
        default="stdio",
        help="MCP 傳輸協定（預設 stdio，相容 Antigravity / Claude / Cursor）",
    )
    args = parser.parse_args()
    run_mcp_server(workspace=args.workspace, lang=args.lang, transport=args.transport)


if __name__ == "__main__":
    main()
