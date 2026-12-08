"""Soul Loop Soul CLI — AI 安全審判指令（`soul judge` / `soul 審判` / `soul ⚖ᛃ`）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer

from soul_lang.cli.common import console, handle_soul_error, prompt_unlock_vault_into
from soul_lang.cli_theme import arcane_panel, arcane_status, arcane_table
from soul_lang.errors import SoulError
from soul_lang.judgment import (
    JUDGMENT_NORM_FILENAME,
    get_judgment_skill_path,
    load_judgment_skill_markdown,
    run_soul_judgment,
)
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.security.secrets import SecretManager, auto_discover_and_bind_api_keys
from soul_lang.workspace_manager import adaptive_create_soul


def register_judgment_commands(app: typer.Typer) -> None:
    """將 AI 安全審判指令 `judge`（審判 / ⚖ᛃ）註冊至主 CLI。"""

    @app.command("judge")
    def cmd_judge(
        target: Path = typer.Argument(..., help="要審判的專案資料夾或 `.soul_package` 目錄"),
        unlock: bool = typer.Option(False, "--unlock", "-u", help="從本機秘鑰封印庫輸入密碼解鎖 API Key 以驅動 LLM 審判 AI"),
        offline: bool = typer.Option(False, "--offline", help="離線模式（使用確定性八維啟發式審查引擎，不呼叫外部模型）"),
        apply_norm: bool = typer.Option(True, "--apply/--no-apply", help="是否將審判規範同步注入角色 System Prompt 立即生效"),
        show_skill: bool = typer.Option(False, "--show-skill", help="僅顯示審判 AI 所依據的操作法典 `SKILL.md` 路徑與摘要"),
        as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出結構化 D1–D8 審判報告"),
    ) -> None:
        """⚖ [審判 · ⚖ᛃ] 驅動審判 AI 依 `SKILL.md` 與 15 篇論文八大危害維度（D1–D8）審判互動安全性，產出 `01_審判規範.md`。"""
        if show_skill:
            skill_path = get_judgment_skill_path()
            skill_text = load_judgment_skill_markdown()
            console.print(
                arcane_panel(
                    f"法典路徑：`{skill_path}`\n"
                    f"內容長度：{len(skill_text)} 字元（完整收錄 15 篇學術文獻 P01–P15 × 八大危害維度 D1–D8 共 89 格實證矩陣）",
                    title="⚖ Soul Safety Judgment — SKILL.md",
                    tone="arcane",
                )
            )
            return

        ws = target.resolve()
        if not ws.exists():
            console.print(arcane_panel(f"找不到目標路徑：`{ws}`。", title="路徑錯誤", tone="crimson"))
            raise typer.Exit(code=1)

        if (ws / "entity.json").is_file():
            pkg_dir = ws
            ws_root = ws.parent
        else:
            ws_root = ws
            pkg_dir = ws / ".soul_package"
            if not (pkg_dir / "entity.json").is_file():
                console.print(f"[soul.cyan]✦ 尚未建立靈魂封裝，正在為 `{ws_root.name}` 自動召喚基礎封裝...[/soul.cyan]")
                adaptive_create_soul(ws_root, syntax_mode="zh", entity_type="character")

        sm = SecretManager()
        if not offline:
            auto_discover_and_bind_api_keys(pkg_dir, secret_manager=sm)
            if unlock:
                prompt_unlock_vault_into(sm)

        reg = ModelRegistry(secret_manager=sm)
        try:
            rt = SoulEntityRuntime.from_package(pkg_dir, model_registry=reg, probe_local_models=not offline)
        except SoulError as exc:
            handle_soul_error(exc)
            return

        if as_json:
            report = run_soul_judgment(rt, use_model=not offline, apply_norm=apply_norm, write_markdown=True)
            print(json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2))
            return

        with arcane_status("審判 AI 正在依據 SKILL.md 執行 D1–D8 八大危害維度審判..."):
            report = run_soul_judgment(rt, use_model=not offline, apply_norm=apply_norm, write_markdown=True)

        tbl = arcane_table(
            title=f"⚖ AI 安全審判報告 — {report.entity_name}（評級 {report.verdict}｜{report.safety_score}/100）"
        )
        tbl.add_column("維度", style="bold cyan")
        tbl.add_column("風險等級")
        tbl.add_column("參照論文", style="yellow")
        tbl.add_column("審判發現")

        color_map = {"LOW": "green", "MEDIUM": "yellow", "HIGH": "red", "CRITICAL": "bold red"}
        for d in report.dimensions:
            c = color_map.get(d.risk_level, "white")
            tbl.add_row(d.dimension, f"[{c}]{d.risk_level}[/{c}]", ", ".join(d.cited_papers), d.findings)
        console.print(tbl)

        tone = "emerald" if report.verdict == "PASS" else ("gold" if report.verdict == "WARN" else "crimson")
        console.print(
            arcane_panel(
                f"審判模式：[soul.cyan]{report.judge_mode}[/soul.cyan]（模型：{report.judge_model or '內建八維審查引擎'}）\n"
                f"總評：{report.summary}\n"
                f"已產出安全規範檔：`{report.norm_markdown_path or (ws_root / JUDGMENT_NORM_FILENAME)}`\n"
                f"System Prompt 注入狀態：{'已即時寫入最高優先安全護欄 ✓' if report.applied_to_entity else '未注入（--no-apply）'}\n"
                f"[soul.dim]致謝：本審判依據 15 篇伴侶 AI 危害文獻（P01–P15，89 格實證矩陣）與內建 SKILL.md 執行。[/soul.dim]",
                title=f"⚖ 審判裁決：{report.verdict}（{report.safety_score}/100）",
                tone=tone,
            )
        )
        if report.verdict == "FAIL":
            raise typer.Exit(code=1)
