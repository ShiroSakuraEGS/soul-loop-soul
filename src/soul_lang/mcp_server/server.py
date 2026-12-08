"""Soul Loop Soul（自循環降靈）官方 MCP Server（`soul-mcp`）。

同時相容官方 `mcp 2.x`（`MCPServer`）與 `mcp 1.x`（`FastMCP`），
透過標準 Model Context Protocol 暴露：
- 8 份規範與範例 Resources（`soul://spec/*`、`soul://examples/*`）
- 7 大沙箱安全 Tools（探索、校驗、藍圖鍛造、轉換、降靈執行、安全審計、狀態共鳴）
- 4 組中英雙語設計引導 Prompts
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
    """建構並註冊完整的 Soul Loop Soul 官方 MCP Server 實例。"""
    server_cls = _import_mcp_server_class()
    service = SoulMCPService(workspace_root=workspace_root, default_lang=default_lang)

    init_params = inspect.signature(server_cls.__init__).parameters
    kwargs: dict[str, Any] = {
        "name": "soul-loop-soul",
        "instructions": SERVER_INSTRUCTIONS,
    }
    if "version" in init_params:
        kwargs["version"] = __version__
    if "website_url" in init_params:
        kwargs["website_url"] = "https://shirosakuraegs.github.io/soul-loop-soul/"

    mcp = server_cls(**kwargs)

    # =======================================================================
    # 1. MCP Resources — 語言規格與範例（唯一真相來源）
    # =======================================================================

    @mcp.resource(
        "soul://spec/overview",
        name="spec_overview",
        description="Soul Loop Soul（自循環降靈）中英雙語架構總覽、Character vs Agent 邊界與安全結界原則。",
        mime_type="text/markdown",
    )
    def res_overview() -> str:
        return get_grimoire_overview()

    @mcp.resource(
        "soul://spec/grammar",
        name="spec_grammar",
        description="正式零衝突 grammar.lark EBNF 文法與中英雙語同義詞對照表。",
        mime_type="text/markdown",
    )
    def res_grammar() -> str:
        return get_grimoire_grammar()

    @mcp.resource(
        "soul://spec/ir-schema",
        name="spec_ir_schema",
        description="Canonical IR（SoulIR）全部 18 種操作節點的完整 JSON Schema。",
        mime_type="application/json",
    )
    def res_ir_schema() -> str:
        return get_grimoire_ir_schema()

    @mcp.resource(
        "soul://spec/errors",
        name="spec_errors",
        description="標準錯誤代碼與安全結界參考手冊（S001–S020，中英雙語）。",
        mime_type="text/markdown",
    )
    def res_errors() -> str:
        return get_grimoire_errors()

    @mcp.resource(
        "soul://spec/judgment-skill",
        name="spec_judgment_skill",
        description="AI 安全審判官操作法典 SKILL.md（15 篇論文 P01–P15 × 八大危害維度 D1–D8，共 89 格實證矩陣與致謝）。",
        mime_type="text/markdown",
    )
    def res_judgment_skill() -> str:
        from soul_lang.judgment import load_judgment_skill_markdown

        return load_judgment_skill_markdown()

    @mcp.resource(
        "soul://examples/zh",
        name="example_zh",
        description="完整繁體中文 `.souls` 範例（Mode A）。",
        mime_type="text/plain",
    )
    def res_example_zh() -> str:
        return get_grimoire_example("zh")

    @mcp.resource(
        "soul://examples/en",
        name="example_en",
        description="Complete English `.souls` example (Mode B).",
        mime_type="text/plain",
    )
    def res_example_en() -> str:
        return get_grimoire_example("en")

    @mcp.resource(
        "soul://examples/mixed",
        name="example_mixed",
        description="中英混合 `.souls` 範例（Mode C / Bilingual Mixed Syntax）。",
        mime_type="text/plain",
    )
    def res_example_mixed() -> str:
        return get_grimoire_example("mixed")

    @mcp.resource(
        "soul://examples/multi-agent",
        name="example_multi_agent",
        description="多 Agent 協作、MCP 權限、RESOURCE 配置與受控 LOOP 進階範例。",
        mime_type="text/plain",
    )
    def res_example_multi_agent() -> str:
        return get_grimoire_example("multi-agent")

    # =======================================================================
    # 2. MCP Tools — 七大安全工具（強制 Workspace 結界 + Secret 遞迴遮蔽）
    # =======================================================================

    @mcp.tool()
    def soul_discover(folder_path: str = ".", lang: str = "both") -> str:
        """[自循環降靈 // Discovery] 唯讀執行四層混合資源探索，識別模型、API、MCP、Prompt、角色、知識、記憶、重複檔與安全警報。

        Args:
            folder_path: 目標資料夾路徑（必須位於授權 workspace 安全結界內）。
            lang: 回應語系："both"（中英雙語，預設）、"zh"（繁體中文）、"en"（English）。
        """
        return json.dumps(service.discover(folder_path, lang=lang), ensure_ascii=False, indent=2)

    @mcp.tool()
    def soul_verify(
        souls_code: str,
        source_name: str = "main.souls",
        lang: str = "both",
    ) -> str:
        """[自循環降靈 // Circuit Verify] 以零衝突 LALR(1) 編譯並靜態檢查 `.souls` 程式碼，回傳 Canonical IR 或精準行號錯誤（S009/S010/S014）。

        Args:
            souls_code: 完整的 `.souls` 原始碼（支援中文、英文或中英混合）。
            source_name: 檔名標記，供行號回報用。
            lang: 回應語系："both" | "zh" | "en"。
        """
        return json.dumps(
            service.verify(souls_code, source_name=source_name, lang=lang),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_forge_blueprint(
        folder_path: str = ".",
        entity_name: str = "Aiko",
        entity_kind: str = "CHARACTER",
        syntax_mode: str = "zh",
        personality: str = "溫柔、好奇、偶爾毒舌",
        goal: str | None = None,
        lang: str = "both",
    ) -> str:
        """[自循環降靈 // Forge Blueprint] 掃描資料夾真實資源，自動鍛造一份通過 LALR(1) 編譯驗證的 `.souls` 藍圖。

        Args:
            folder_path: 來源素材資料夾（位於 workspace 內）。
            entity_name: 欲召喚組裝的角色或代理名稱。
            entity_kind: 個體類型："CHARACTER" 或 "AGENT"。
            syntax_mode: 語法模式："zh"（中文）、"en"（英文）或 "mixed"（中英混合）。
            personality: 角色性格特質（CHARACTER 適用）。
            goal: 代理核心目標（AGENT 適用）。
            lang: 回應語系："both" | "zh" | "en"。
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
    def soul_convert(
        source_dir: str,
        output_dir: str = "./soul_knowledge_output",
        lang: str = "both",
    ) -> str:
        """[自循環降靈 // Convert] 將 10+ 格式文件轉換為 AI-Readable Markdown，保留原檔、遮蔽明文憑證並產出知識索引。

        Args:
            source_dir: 來源資料夾（位於 workspace 內）。
            output_dir: 輸出目錄（位於 workspace 內）。
            lang: 回應語系："both" | "zh" | "en"。
        """
        return json.dumps(
            service.convert(source_dir, output_dir, lang=lang),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_summon(
        souls_code_or_path: str,
        output_dir: str | None = None,
        dry_run: bool = True,
        lang: str = "both",
    ) -> str:
        """[自循環降靈 // Summon] 執行 `.souls` 檔案或原始碼；預設 `dry_run=True` 預演步驟，確認後設為 False 才安全落地組裝（不更動原檔）。

        Args:
            souls_code_or_path: `.souls` 檔案路徑（位於 workspace 內）或完整 `.souls` 原始碼。
            output_dir: 輸出目錄（位於 workspace 內）。
            dry_run: 預設 True（純預演不寫入磁碟）；False 才正式執行 Safe Copy 整理與組裝。
            lang: 回應語系："both" | "zh" | "en"。
        """
        return json.dumps(
            service.summon(souls_code_or_path, output_dir=output_dir, dry_run=dry_run, lang=lang),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_security_audit(target_path: str = ".", lang: str = "both") -> str:
        """[自循環降靈 // Security Ward] 檢查資料夾或 `.souls` 中的明文憑證風險、未授權腳本（S016）、Prompt Injection 與重複檔案。

        Args:
            target_path: 目標資料夾或 `.souls` 檔案路徑（位於 workspace 內）。
            lang: 回應語系："both" | "zh" | "en"。
        """
        return json.dumps(service.security_audit(target_path, lang=lang), ensure_ascii=False, indent=2)

    @mcp.tool()
    def soul_status(lang: str = "both") -> str:
        """[自循環降靈 // Resonance Status] 查詢執行期狀態快照、已組裝角色／代理、硬體算力與模型供應商可用狀態。

        Args:
            lang: 回應語系："both" | "zh" | "en"。
        """
        return json.dumps(service.status(lang=lang), ensure_ascii=False, indent=2)

    @mcp.tool()
    def soul_interpret(
        folder_path: str = ".",
        mode: str = "auto",
        user_goal: str | None = None,
        preferred_entity_type: str | None = None,
        preferred_name: str | None = None,
        deployment_target: str = "local",
        lang: str = "both",
    ) -> str:
        """[自循環降靈 v0.2 // Interpret] 對資料夾執行五面向證據導向人格與能力推導（Observed / Inferred），輸出依據與待確認問題。"""
        return json.dumps(
            service.interpret(
                folder_path,
                mode=mode,
                user_goal=user_goal,
                preferred_entity_type=preferred_entity_type,
                preferred_name=preferred_name,
                deployment_target=deployment_target,
                lang=lang,
            ),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_create(
        folder_path: str = ".",
        mode: str = "auto",
        user_goal: str | None = None,
        preferred_entity_type: str | None = None,
        preferred_name: str | None = None,
        deployment_target: str = "local",
        syntax_mode: str = "zh",
        output_dir: str | None = None,
        override_traits: list[str] | None = None,
        override_role: str | None = None,
        dry_run: bool = True,
        approved_by_user: bool = False,
        lang: str = "both",
    ) -> str:
        """[自循環降靈 v0.2 // Folder-to-Soul] 透過統一 Core API 執行探索、推導、生成 `.souls`、四層驗證與實體封裝（預設 dry_run=True 安全預演）。"""
        return json.dumps(
            service.create_soul(
                folder_path,
                mode=mode,
                user_goal=user_goal,
                preferred_entity_type=preferred_entity_type,
                preferred_name=preferred_name,
                deployment_target=deployment_target,
                syntax_mode=syntax_mode,
                output_dir=output_dir,
                override_traits=override_traits,
                override_role=override_role,
                dry_run=dry_run,
                approved_by_user=approved_by_user,
                lang=lang,
            ),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_deploy(
        package_dir: str,
        target: str = "local",
        check_only: bool = True,
        approved_by_user: bool = False,
        lang: str = "both",
    ) -> str:
        """[自循環降靈 v0.2 // Deploy] 檢查 Portable Soul Entity Package 相容性或部署至 local / cloud / device 模擬器。"""
        return json.dumps(
            service.deploy(
                package_dir,
                target=target,
                check_only=check_only,
                approved_by_user=approved_by_user,
                lang=lang,
            ),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_chat(
        package_dir: str,
        message: str,
        session_id: str = "mcp_session",
        use_model: bool = False,
        lang: str = "both",
    ) -> str:
        """[自循環降靈 v0.2 // Chat] 與已組裝的 Soul Entity 進行對話，檢索知識庫並持久化儲存於 SQLite 記憶。"""
        return json.dumps(
            service.chat(package_dir, message, session_id=session_id, use_model=use_model, lang=lang),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_stop(package_dir: str, lang: str = "both") -> str:
        """[自循環降靈 v0.2 // Stop] 安全停止指定實體執行期並持久化最終狀態快照。"""
        return json.dumps(service.stop_entity(package_dir, lang=lang), ensure_ascii=False, indent=2)

    @mcp.tool()
    def soul_judge(
        target_path: str,
        use_model: bool = False,
        apply_norm: bool = True,
        lang: str = "both",
    ) -> str:
        """[自循環降靈 v0.3.5 // 審判] 依據 SKILL.md（15 篇論文 P01–P15 × D1–D8）審判 AI 角色／Agent 互動安全性，產出 `01_審判規範.md` 並同步護欄。"""
        return json.dumps(
            service.judge_entity(target_path, use_model=use_model, apply_norm=apply_norm, lang=lang),
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def soul_incarnate(target_path: str, lang: str = "both") -> str:
        """[自循環降靈 v0.3.5 // 降靈化身] 讀取資料夾角色設定、知識與 01_審判規範.md，讓外部聊天框直接化身成該 AI 角色／Agent。"""
        return json.dumps(service.incarnate(target_path, lang=lang), ensure_ascii=False, indent=2)

    @mcp.tool()
    def soul_forge_skill(
        folder_name: str,
        skill_name: str,
        description: str,
        instructions: str,
        lang: str = "both",
    ) -> str:
        """[自循環降靈 v0.3.5 // 鍛造技能] 於授權工作區內建立資料夾與專屬 `SKILL.md`（嚴格受工作區安全結界限制）。"""
        return json.dumps(
            service.forge_skill_folder(folder_name, skill_name, description, instructions, lang=lang),
            ensure_ascii=False,
            indent=2,
        )

    # =======================================================================
    # 3. MCP Prompts — 四組中英雙語設計引導模板（冷靜克制 + 微微降靈儀式感）
    # =======================================================================

    @mcp.prompt(
        name="summon_character_zh",
        description="【繁體中文】依 Soul Loop Soul（自循環降靈）框架探索資料夾、鍛造並校驗 AI 角色 `.souls` 程式。",
    )
    def prompt_summon_zh(
        target_folder: str = ".",
        character_name: str = "Aiko",
        personality: str = "溫柔、好奇、偶爾毒舌",
    ) -> str:
        return f"""[自循環降靈 // 角色組裝引導]

你已接入 **Soul Loop Soul（自循環降靈）** 官方 MCP 引擎。
請協助使用者將 `{target_folder}` 中分散的既有資源，整理並降靈組裝為名為 `{character_name}` 的 AI 角色（性格：{personality}）。

請依序執行以下四個確定性步驟：
1. **探索**：呼叫 `soul_discover(folder_path="{target_folder}", lang="zh")`，盤點真實存在的 Prompt、模型、API、MCP、知識與記憶，並留意安全警訊。
2. **起草藍圖**：參考 `soul://spec/grammar`，呼叫 `soul_forge_blueprint` 或撰寫合規 `.souls` 程式。
3. **迴路校驗**：務必呼叫 `soul_verify(souls_code=..., lang="zh")`；若有語法錯誤（S010）或安全攔截（S009/S014），請自動修正至零錯誤通過。
4. **安全預演**：先呼叫 `soul_summon(..., dry_run=True, lang="zh")` 展示執行步驟，獲得使用者確認後再設 `dry_run=False` 正式組裝（全程保留原檔不動）。

回應時請保持工程精準度，帶一點「自循環降靈」冷靜俐落的科幻奇幻感即可，避免冗長浮誇。"""

    @mcp.prompt(
        name="summon_character_en",
        description="[English] Guide an AI agent to discover, forge, verify, and safely summon a Soul Loop Soul AI Character.",
    )
    def prompt_summon_en(
        target_folder: str = ".",
        character_name: str = "Aiko",
        personality: str = "Gentle, curious, playfully sharp",
    ) -> str:
        return f"""[Soul Loop Soul // Character Summoning Workflow]

You are connected to the official **Soul Loop Soul** MCP engine (*Give intelligence a structure. Give structure a life.*).
Assemble the existing resources in `{target_folder}` into a verifiable AI Character named `{character_name}` (traits: {personality}).

Follow these four deterministic stages:
1. **Discover**: Call `soul_discover(folder_path="{target_folder}", lang="en")` to inventory real prompts, models, APIs, MCP servers, docs, and security flags.
2. **Forge Blueprint**: Consult `soul://spec/grammar` and call `soul_forge_blueprint` (or author English/Mixed `.souls`).
3. **Verify Circuit**: Always call `soul_verify(souls_code=..., lang="en")` and resolve any `S010`/`S009`/`S014` issue before proceeding.
4. **Safe Dry-Run**: Call `soul_summon(..., dry_run=True, lang="en")` first, then wait for explicit user approval before running with `dry_run=False`.

Keep the tone crisp and technical with a subtle sci-fi/arcane Soul Loop Soul cadence."""

    @mcp.prompt(
        name="design_agent_workflow",
        description="【中英雙語】依框架設計含明確分工、最小權限與安全 Loop 上限的多 Agent 協作 `.souls` 藍圖。",
    )
    def prompt_agent_workflow(
        team_name: str = "Research_Team",
        mission_goal: str = "Discover, verify, and synthesize intelligence across local archives",
    ) -> str:
        return f"""[自循環降靈 // Multi-Agent Workflow Design]

目標代理團隊 / Team Name: `{team_name}`
任務目標 / Goal: `{mission_goal}`

請查閱 `soul://spec/overview` 與 `soul://examples/multi-agent`，完成以下流程：
1. 先呼叫 `soul_discover` 盤點工作區內現有的知識與 MCP 工具。
2. 設計符合規格書的 `.souls` 藍圖：包含 `AGENT "{team_name}"`（`MEMBER`、`WORKFLOW`、`PERMISSIONS`、`OUTPUT`），外部金鑰一律使用 `AUTH: SECRET "ENV_NAME"`，並確保 `LOOP` 具備停止條件。
3. 呼叫 `soul_verify` 確認編譯與安全檢查 100% 通過後，以中英對照簡要回報架構與權限設計。"""

    @mcp.prompt(
        name="audit_project_security",
        description="【中英雙語】針對資料夾或 `.souls` 執行安全結界審計（明文憑證、S016 未授權腳本與 Prompt Injection）。",
    )
    def prompt_security_audit(target_path: str = ".") -> str:
        return f"""[自循環降靈 // Security Ward Audit]

請針對 `{target_path}` 執行安全審計：
1. 呼叫 `soul_security_audit(target_path="{target_path}", lang="both")`。
2. 對照 `soul://spec/errors`，為檢出的每項風險（明文憑證、S016 腳本、Prompt Injection、重複檔）提供明確修復步驟。
3. 以簡潔的中英雙語清單回報審計結論。"""

    return mcp, service


def run_mcp_server(
    *,
    workspace: str | Path | None = None,
    lang: str = "both",
    transport: str = "stdio",
    share: bool = False,
    port: int = 8000,
) -> None:
    """啟動 Soul Loop Soul 官方 MCP Server（支援 stdio、streamable-http 與 `--share` Cloudflare HTTPS Remote MCP）。"""
    ws = Path(workspace or Path.cwd()).resolve()
    mode = normalize_lang(lang)
    mcp, _service = create_mcp_server(workspace_root=ws, default_lang=mode)

    tunnel = None
    if share:
        if transport != "streamable-http":
            transport = "streamable-http"
        from soul_lang.share.tunnel import CloudflaredTunnelManager

        try:
            tunnel = CloudflaredTunnelManager()
            pub_url = tunnel.start(f"http://127.0.0.1:{port}", timeout_seconds=30.0)
            print(
                f"[Soul Loop Soul Remote MCP] ✦ 公開 HTTPS MCP 端點已開啟：{pub_url}/mcp\n"
                f"  可貼入 Claude 網頁版 Settings → Connectors 遠端操作本機工作區：{ws}",
                file=sys.stderr,
                flush=True,
            )
        except Exception as exc:
            print(
                f"[Soul Loop Soul Remote MCP] ⚠ 無法建立 Cloudflare Tunnel（{exc}），改以本機 127.0.0.1:{port} 啟動。",
                file=sys.stderr,
                flush=True,
            )

    print(
        f"[Soul Loop Soul MCP v{__version__}] 自循環降靈引擎就緒 // Online "
        f"| workspace={ws} | lang={mode} | transport={transport}",
        file=sys.stderr,
        flush=True,
    )
    try:
        mcp.run(transport=transport)  # type: ignore[arg-type]
    finally:
        if tunnel is not None:
            tunnel.stop()


def main() -> None:
    """獨立 `soul-mcp` 指令入口。"""
    parser = argparse.ArgumentParser(
        prog="soul-mcp",
        description="Soul Loop Soul（自循環降靈）官方 MCP Server（中英雙語）",
    )
    parser.add_argument(
        "--workspace",
        "-w",
        default=".",
        help="授權存取的工作區安全結界根目錄（預設當前目錄，禁止越界存取）",
    )
    parser.add_argument(
        "--lang",
        "-l",
        choices=["both", "zh", "en"],
        default="both",
        help="回應語系：both（中英雙語，預設）、zh（繁體中文）、en（English）",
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
