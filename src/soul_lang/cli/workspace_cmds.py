"""Soul Loop Soul CLI — 資料夾召喚、教育重塑、網頁降臨、終端通靈與跨環境具現指令群。"""

from __future__ import annotations

import json
import os
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any, Optional

import typer
from rich.panel import Panel
from rich.table import Table

from soul_lang.cli.common import (
    console,
    ensure_pkg_dir,
    handle_soul_error,
    prompt_unlock_vault_into,
    warn_secret_files_if_any,
)
from soul_lang.cli_theme import arcane_panel, arcane_status, arcane_table
from soul_lang.core_api import SoulCoreAPI
from soul_lang.entities.schemas import DeploymentTarget
from soul_lang.errors import SoulError
from soul_lang.harness.models import normalize_action_mode
from soul_lang.language.parser import compile_file
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.runtime.executor import SoulRuntime
from soul_lang.security.secrets import SecretManager, auto_discover_and_bind_api_keys
from soul_lang.workspace_manager import (
    adaptive_create_soul,
    delete_soul_project,
    extract_souls_profile,
    find_souls_files,
    list_soul_project_artifacts,
    save_guided_souls_profile,
)


def _run_guided_edit_wizard(souls_file: Path) -> None:
    """互動式引導修改 `.souls` 檔案，提供清楚的欄位說明並在儲存前自動驗證。"""
    profile = extract_souls_profile(souls_file)
    console.print(
        Panel(
            "歡迎進入 `.souls` 引導式修改精靈！\n"
            "每個步驟都會顯示目前設定與建議寫法，直接按 Enter 可保留原值；\n"
            "儲存時系統會自動執行 LALR(1) 語法與安全邊界檢查，確保修改後一定能正常運行。",
            title="Soul 引導式修改精靈",
            border_style="cyan",
        )
    )

    while True:
        summary_table = Table(title=f"目前設定摘要 — {souls_file.name}")
        summary_table.add_column("編號", style="cyan", justify="right")
        summary_table.add_column("項目", style="bold")
        summary_table.add_column("目前值")
        summary_table.add_row("1", "建角模式與目標 (MODE / GOAL)", f"{profile.mode}｜{profile.goal or '（未設定）'}")
        summary_table.add_row(
            "2",
            "角色設定 (名稱 / 身份 / 性格 / 風格 / 語言)",
            f"{profile.character_name}｜{profile.role}｜{'、'.join(profile.traits)}｜{profile.language}",
        )
        summary_table.add_row(
            "3",
            "部署目標與安全邊界 (DEPLOY / SECURITY)",
            f"target={profile.deploy_target}｜file={profile.file_access}｜tools={profile.external_tools}｜code={profile.code_execution}",
        )
        summary_table.add_row(
            "4",
            "語法方言風格 (zh / en / elvish)",
            {"zh": "繁體中文", "en": "English", "elvish": "精靈語符號"}.get(profile.syntax_mode, profile.syntax_mode),
        )
        summary_table.add_row("5", "檢視 `.souls` 快速語法指引", "查看常用指令與安全規範")
        summary_table.add_row("6", "儲存修改並驗證", "寫回檔案並執行編譯與語義檢查")
        summary_table.add_row("0", "取消並返回", "不儲存任何變更")
        console.print(summary_table)

        choice = typer.prompt("請選擇要修改的項目編號", default="6").strip()

        if choice == "1":
            console.print("[dim]指引：AUTO（自動）｜GUIDED（引導）｜GOAL_DRIVEN（目標導向）[/dim]")
            new_mode = typer.prompt("建角模式 (AUTO / GUIDED / GOAL_DRIVEN)", default=profile.mode).strip().upper()
            if new_mode in {"AUTO", "GUIDED", "GOAL_DRIVEN"}:
                profile.mode = new_mode
            profile.goal = typer.prompt("任務目標 (GOAL)", default=profile.goal).strip()

        elif choice == "2":
            profile.character_name = typer.prompt("角色名稱", default=profile.character_name).strip() or profile.character_name
            profile.role = typer.prompt("角色身份定位", default=profile.role).strip() or profile.role
            traits_raw = typer.prompt("性格特質（頓號或逗號分隔）", default="、".join(profile.traits)).strip()
            if traits_raw:
                profile.traits = [t.strip() for t in traits_raw.replace("、", ",").split(",") if t.strip()]
            profile.speaking_style = typer.prompt("說話風格", default=profile.speaking_style).strip() or profile.speaking_style
            profile.language = typer.prompt("主要回應語言", default=profile.language).strip() or profile.language

        elif choice == "3":
            new_deploy = typer.prompt("部署目標 (LOCAL / CLOUD / DEVICE)", default=profile.deploy_target).strip().upper()
            if new_deploy in {"LOCAL", "CLOUD", "DEVICE"}:
                profile.deploy_target = new_deploy
            new_code_exec = typer.prompt("程式碼執行權限 (DISABLED / SANDBOXED)", default=profile.code_execution).strip().upper()
            if new_code_exec in {"DISABLED", "SANDBOXED"}:
                profile.code_execution = new_code_exec

        elif choice == "4":
            new_lang = typer.prompt("選擇 `.souls` 語法風格 (zh / en / elvish)", default=profile.syntax_mode).strip().lower()
            if new_lang in {"zh", "en", "elvish"}:
                profile.syntax_mode = new_lang

        elif choice == "5":
            console.print(
                Panel(
                    "核心語法：從「./資料夾」建立靈魂 / 召喚角色 / 設定： / 能力擴展： / 教育設定： / 分享結界： / 組裝靈魂 / 驗證靈魂\n"
                    "安全紅線：禁止寫入明文 API Key（S009），請使用 `soul key set`（`soul 封印 鑄鑰`）管理秘鑰。",
                    title="`.souls` 快速指引",
                    border_style="blue",
                )
            )

        elif choice == "6":
            try:
                save_guided_souls_profile(profile)
                console.print(Panel(f"已通過 LALR(1) 編譯與安全驗證並寫回：`{souls_file}`", title="修改完成（儲存成功）", border_style="green"))
                return
            except SoulError as exc:
                handle_soul_error(exc)
                return

        elif choice == "0":
            console.print("[yellow]已取消修改，未變更原檔案。[/yellow]")
            return


def register_workspace_commands(app: typer.Typer) -> None:
    """將資料夾召喚、重塑、降臨、通靈與具現指令註冊至主 CLI。"""

    @app.command("summon")
    def cmd_summon(
        folder: Path = typer.Argument(..., help="要管理或召喚的目標資料夾路徑"),
        action: Optional[str] = typer.Option(
            None, "--action", "-a", help="非互動模式指定動作：run | edit | delete（無 `.souls` 時自動建立）"
        ),
        entity_type: Optional[str] = typer.Option(
            None, "--type", "-t", help="建立類型：character（AI 角色，自動風格性格與外貌）| agent（AI Agent，任務導向）"
        ),
        syntax: str = typer.Option("zh", "--syntax", "-s", help="自動建立時的語法方言：zh | en | elvish"),
        goal: Optional[str] = typer.Option(None, "--goal", "-g", help="自動建立時的目標描述（可選）"),
        name: Optional[str] = typer.Option(None, "--name", "-n", help="自動建立時的專案／角色名稱（可選）"),
        deploy: str = typer.Option("local", "--deploy", "-d", help="自動建立時的部署目標：local | cloud | device"),
        offline: bool = typer.Option(False, "--offline", help="執行時不探測本地模型服務"),
        yes: bool = typer.Option(False, "--yes", "-y", help="刪除 Soul 專案時略過互動確認（僅刪 Soul 產物，絕不刪原始檔）"),
    ) -> None:
        """✦ [召喚 · ⟡ᚲ] 智慧資料夾入口（無 `.souls` 自動探索轉檔建角；已有則運行／改寫／安全刪除；相容 `open`）。"""
        try:
            ws = folder.resolve()
            souls_files = find_souls_files(ws)
        except SoulError as exc:
            handle_soul_error(exc)
            return

        if not souls_files:
            chosen_type = (entity_type or "").lower().strip()
            if not chosen_type:
                if sys.stdin.isatty():
                    console.print("[bold cyan]請選擇要從此資料夾建立的個體類型：[/bold cyan]")
                    console.print("  [1] AI 角色（依檔案名與文字風格，自動隨機生成性格、外貌與角色 System Prompt）")
                    console.print("  [2] AI Agent（任務與工具導向，維持精簡作業提示詞，不生成外貌人設）")
                    pick_type = typer.prompt("請輸入編號 (1/2)", default="1").strip()
                    chosen_type = "agent" if pick_type == "2" else "character"
                else:
                    chosen_type = "character"
            elif chosen_type not in {"character", "agent", "character_agent", "composite"}:
                console.print(f"[red]不支援的類型：`{chosen_type}`，請使用 character 或 agent。[/red]")
                raise typer.Exit(code=1)

            console.print(
                arcane_panel(
                    f"目標資料夾：`{ws}`\n"
                    f"建立類型：[soul.gold]{'AI 角色（自動生成風格性格與外貌）' if chosen_type != 'agent' else 'AI Agent（任務導向）'}[/soul.gold]\n"
                    "尚未偵測到 `.souls` 檔案，正在啟動自適應召喚流程：\n"
                    "[soul.cyan]▸ 1.[/soul.cyan] 探索資料夾資源、自動偵測語言與風格原型\n"
                    "[soul.cyan]▸ 2.[/soul.cyan] 自動轉換支援文件為 Markdown 並建立知識索引（保留原始檔）\n"
                    "[soul.cyan]▸ 3.[/soul.cyan] Safe-by-Default 自動分類整理並產出資源報告\n"
                    "[soul.cyan]▸ 4.[/soul.cyan] 生成 `main.souls`、System Prompt 並組裝 `.soul_package`",
                    title="Soul 自適應召喚啟動",
                    subtitle="ADAPTIVE SUMMONING",
                    tone="arcane",
                )
            )
            try:
                with arcane_status("自適應掃描、轉檔分類與自循環召喚中..."):
                    created = adaptive_create_soul(
                        ws,
                        syntax_mode=syntax,
                        entity_type=chosen_type,
                        goal=goal,
                        name=name,
                        deploy_target=deploy,
                    )
            except SoulError as exc:
                handle_soul_error(exc)
                return

            conv = created.conversion
            org = created.organization
            ent = created.folder_result.entity
            persona_lines = ""
            if ent.identity.style_archetype:
                persona_lines += f"\n推導風格：[soul.purple]{ent.identity.style_archetype}[/soul.purple]"
            if ent.identity.personality.traits:
                persona_lines += f"\n性格特質：[soul.gold]{'、'.join(ent.identity.personality.traits)}[/soul.gold]"
            if ent.identity.appearance:
                persona_lines += f"\n自動外貌：{ent.identity.appearance}"

            console.print(
                arcane_panel(
                    f"專案與個體：[soul.gold]{ent.name}[/soul.gold]（類型：[soul.cyan]{ent.entity_type.value}[/soul.cyan]｜偵測語言：{created.language}）{persona_lines}\n"
                    f"生成 `.souls`：`{created.souls_file}`\n"
                    f"Entity Package：`{created.package_dir}`\n"
                    f"自動轉檔：成功 {conv.succeeded} 檔｜跳過 {conv.skipped}｜失敗 {conv.failed}\n"
                    f"自動分類：安全複製 {org.total_entries} 檔（已驗證 {org.verified_count}｜待分類 {org.unclassified_count}｜憑證保護 {org.secret_protected_count}）\n\n"
                    f"[soul.cyan]▸ 下一步：[/soul.cyan]\n"
                    f"• 網頁降臨：`soul descend \"{ws}\"`（或 `soul 降臨 \"{ws}\"`）\n"
                    f"• 教育改寫與試煉：`soul rewrite \"{ws}\" --profile edu`（或 `soul 改寫 \"{ws}\"`）\n"
                    f"• AI 安全審判：`soul judge \"{ws}\"`（或 `soul 審判 \"{ws}\"`）",
                    title="✦ Soul 自適應召喚完成",
                    subtitle="SUMMONING COMPLETE",
                    tone="emerald",
                )
            )
            warn_secret_files_if_any(ws)
            return

        # 情況二：資料夾已有 `.souls` → 顯示專案概況並提供 運行 / 引導修改 / 安全刪除
        target_souls = souls_files[0]
        if len(souls_files) > 1 and action is None:
            console.print("[bold cyan]偵測到多個 `.souls` 檔案：[/bold cyan]")
            for idx, p in enumerate(souls_files, start=1):
                console.print(f"  [{idx}] {p.relative_to(ws)}")
            pick = typer.prompt("請輸入要操作的檔案編號", default="1").strip()
            if pick.isdigit() and 1 <= int(pick) <= len(souls_files):
                target_souls = souls_files[int(pick) - 1]

        try:
            profile = extract_souls_profile(target_souls)
        except SoulError as exc:
            handle_soul_error(exc)
            return

        console.print(
            arcane_panel(
                f"目標資料夾：`{ws}`\n"
                f"偵測到 `.souls`：`{target_souls}`\n"
                f"專案名稱：[soul.gold]{profile.project_name}[/soul.gold]｜角色：[soul.cyan]{profile.character_name}[/soul.cyan]\n"
                f"建角模式：{profile.mode}｜部署目標：{profile.deploy_target}｜語言：{profile.language}",
                title="已偵測到現有 Soul 專案",
                subtitle="SOUL MATRIX READY",
                tone="cyber",
            )
        )

        chosen = (action or "").lower().strip()
        if not chosen:
            console.print("請選擇操作：")
            console.print("  [1] 運行 `.souls` 專案（run）")
            console.print("  [2] 引導式修改 `.souls` 設定（edit）")
            console.print("  [3] 安全刪除 Soul 專案產物（delete，絕不刪原始檔）")
            console.print("  [0] 離開（exit）")
            num = typer.prompt("請輸入選項編號", default="1").strip()
            chosen = {"1": "run", "2": "edit", "3": "delete", "0": "exit"}.get(num, num)

        if chosen == "run":
            try:
                ir = compile_file(target_souls)
                runtime = SoulRuntime(enable_llm=False, probe_local_models=not offline)
                res = runtime.execute_ir(ir, base_dir=ws)
            except SoulError as exc:
                handle_soul_error(exc)
                return

            passed = sum(1 for v in res.verifications if v.passed)
            console.print(
                Panel(
                    f"專案名稱：[bold]{res.project_name or target_souls.name}[/bold]\n"
                    f"最終狀態：[cyan]{res.final_state}[/cyan]\n"
                    f"輸出目錄：`{res.output_dir}`\n"
                    f"角色：{list(res.characters.keys()) or '無'}｜驗證通過：{passed}/{len(res.verifications)}",
                    title="soul open（召喚）— 運行完成",
                    border_style="green",
                )
            )
            return

        if chosen == "edit":
            _run_guided_edit_wizard(target_souls)
            return

        if chosen == "delete":
            artifacts = list_soul_project_artifacts(ws)
            if not artifacts:
                console.print("[yellow]未發現可刪除的 Soul 專案產物。[/yellow]")
                return
            listing = "\n".join(f"  • {item.relative_to(ws)}{'/' if item.is_dir() else ''}" for item in artifacts)
            console.print(
                Panel(
                    f"以下 Soul 專案產物將被移除（[bold green]您的原始檔案與文件將 100% 保留不受影響[/bold green]）：\n{listing}",
                    title="安全刪除 Soul 專案確認",
                    border_style="red",
                )
            )
            if not (yes or typer.confirm("確定要刪除上述 Soul 專案產物嗎？", default=False)):
                console.print("[yellow]已取消刪除操作。[/yellow]")
                return
            removed = delete_soul_project(ws)
            console.print(Panel(f"已安全移除 {len(removed)} 項 Soul 專案產物，原始資料夾文件完好無損。", title="刪除完成", border_style="green"))
            return

        if chosen == "exit":
            console.print("[dim]已離開 soul open。[/dim]")
            return

        console.print(f"[red]不支援的操作：`{chosen}`，請使用 run | edit | delete。[/red]")
        raise typer.Exit(code=1)

    @app.command("rewrite")
    def cmd_rewrite(
        folder: Path = typer.Argument(..., help="來源教材資料夾路徑"),
        profile: str = typer.Option("edu", "--profile", "-p", help="設計設定檔：edu（教育特化角色重塑）"),
        test_only: bool = typer.Option(False, "--test-only", help="略過問卷與選角，直接對目前角色執行 4 類自動試煉驗收"),
        grade: Optional[str] = typer.Option(
            None,
            "--grade",
            help="教學對象：elementary_mid | elementary_high | junior_high | senior_high | university | public",
        ),
        goal: Optional[str] = typer.Option(None, "--goal", help="本堂教學目標"),
        image: Optional[str] = typer.Option(None, "--image", help="希望的角色形象"),
        duration: str = typer.Option("45分鐘", "--duration", help="上課時間長度（預設 45分鐘）"),
        unlock: bool = typer.Option(False, "--unlock", "-u", help="從本機秘鑰封印庫輸入密碼解鎖 API Key"),
        offline: bool = typer.Option(False, "--offline", help="離線模式（使用內建適齡重塑與離線試煉）"),
        non_interactive: bool = typer.Option(False, "--non-interactive", help="非互動模式（自動選取第 1 組候選角色並執行試煉）"),
    ) -> None:
        """⚘ [改寫 · ⚘ᛖ] 教育特化靈魂改寫與重塑（AI 資料健檢 → 問卷 → 鎖定 00_角色設定.md → 4 類試煉；相容 `design`）。"""
        from soul_lang.design.auditor import audit_workspace_data
        from soul_lang.design.edu_designer import apply_designed_persona, generate_candidate_personas
        from soul_lang.design.models import GRADE_LEVEL_LABELS, GradeLevel, TeachingSurvey
        from soul_lang.design.trial_runner import run_soul_trial

        ws = folder.resolve()
        if not ws.is_dir():
            console.print(arcane_panel(f"找不到目標資料夾：`{ws}`。", title="路徑錯誤", tone="crimson"))
            raise typer.Exit(code=1)

        pkg_dir = ws / ".soul_package"
        if not (pkg_dir / "entity.json").is_file():
            console.print(f"[soul.cyan]✦ 尚未建立靈魂封裝，正在為 `{ws.name}` 自動轉檔與建置基礎知識庫...[/soul.cyan]")
            adaptive_create_soul(ws, syntax_mode="zh", entity_type="character")

        sm = SecretManager()
        if not offline:
            auto_discover_and_bind_api_keys(pkg_dir, secret_manager=sm)
            if unlock:
                prompt_unlock_vault_into(sm)

        reg = ModelRegistry(secret_manager=sm)
        rt = SoulEntityRuntime.from_package(pkg_dir, model_registry=reg, probe_local_models=not offline)
        adapter = None if offline else reg.select_adapter(probe_local=True)

        if not test_only:
            audit = audit_workspace_data(ws, rt.knowledge.chunks, adapter=adapter)
            outdated_lines = (
                "\n".join(f"  • `{o.source}` — {o.year} 年（距今 {o.age_years} 年）：{o.excerpt[:70]}" for o in audit.outdated_data[:6])
                or "  • 未發現超過 3 年之過舊數據"
            )
            sens_lines = (
                "\n".join(f"  • [{s.category}] `{s.source}`（{', '.join(s.matched_keywords)}）" for s in audit.sensitive_topics[:6])
                or "  • 未偵測到原住民族／宗教敏感詞"
            )
            unclear_lines = (
                "\n".join(f"  • `{u.source}`" for u in audit.unclear_sources[:6])
                or "  • 各檔案皆有來源或參考標註"
            )
            console.print(
                arcane_panel(
                    f"掃描教材：{audit.total_documents} 份（{audit.total_chunks} 條檢索片段，基準年 {audit.reference_year}）\n"
                    f"涵蓋主題：{'、'.join(audit.covered_topics[:8]) or '（無）'}\n"
                    f"疑似缺漏：\n" + ("\n".join(f"  • {m}" for m in audit.missing_topics) or "  • 無") + "\n"
                    f"超過 3 年過舊數據：\n{outdated_lines}\n"
                    f"文化／信仰尊重提醒：\n{sens_lines}\n"
                    f"來源／授權不明：\n{unclear_lines}",
                    title=f"01 / 資料健檢報告（profile={profile}）",
                    tone="arcane",
                )
            )

            if grade:
                try:
                    chosen_grade = GradeLevel(grade.strip().lower())
                except ValueError:
                    chosen_grade = GradeLevel.JUNIOR_HIGH
            elif non_interactive:
                chosen_grade = GradeLevel.JUNIOR_HIGH
            else:
                console.print("[bold cyan]02 / 教學問卷 — 請選擇教學對象：[/bold cyan]")
                grade_list = list(GradeLevel)
                for idx, gl in enumerate(grade_list, start=1):
                    console.print(f"  {idx}. {GRADE_LEVEL_LABELS[gl]} (`{gl.value}`)")
                g_choice = typer.prompt("請輸入編號（1-6）", default="3")
                try:
                    chosen_grade = grade_list[max(0, min(len(grade_list) - 1, int(g_choice) - 1))]
                except Exception:
                    chosen_grade = GradeLevel.JUNIOR_HIGH

            t_goal = goal or (
                TeachingSurvey().teaching_goal
                if non_interactive
                else typer.prompt("本堂課的教學目標", default=TeachingSurvey().teaching_goal)
            )
            t_image = image or (
                TeachingSurvey().desired_image
                if non_interactive
                else typer.prompt("希望的角色形象", default=TeachingSurvey().desired_image)
            )
            t_dur = duration if non_interactive else typer.prompt("上課時間長度", default=duration)
            survey = TeachingSurvey(
                grade_level=chosen_grade,
                teaching_goal=t_goal,
                desired_image=t_image,
                class_duration=t_dur,
            )

            candidates = generate_candidate_personas(audit, survey, adapter=adapter)
            for idx, cand in enumerate(candidates, start=1):
                console.print(
                    arcane_panel(
                        f"角色名稱：[soul.gold]{cand.name}[/soul.gold]\n"
                        f"形象：{cand.image}\n"
                        f"語氣：{cand.tone}\n"
                        f"口頭禪：{cand.catchphrase}\n"
                        f"開場白：{cand.opening_line}\n"
                        f"適配理由：{cand.fit_reason}",
                        title=f"候選角色 #{idx}",
                        tone="cyan" if idx == 1 else "arcane",
                    )
                )

            if non_interactive:
                chosen = candidates[0]
            else:
                pick = typer.prompt(f"請選擇要啟用的候選角色（1-{len(candidates)}）", default="1")
                try:
                    chosen = candidates[max(0, min(len(candidates) - 1, int(pick) - 1))]
                except Exception:
                    chosen = candidates[0]
                chosen.name = typer.prompt("確認／修改角色名稱", default=chosen.name)
                chosen.tone = typer.prompt("確認／修改說話語氣", default=chosen.tone)
                chosen.catchphrase = typer.prompt("確認／修改口頭禪", default=chosen.catchphrase)

            md_path, updated_entity = apply_designed_persona(ws, pkg_dir, chosen, survey, audit)
            rt.entity = updated_entity
            console.print(
                f"[bold green]✦ 已鎖定寫入 `{md_path}`（`soul_design_lock: true`），後續 `soul upgrade` 絕不會覆蓋你的設定。[/bold green]"
            )

        console.print("[soul.cyan]✦ 正在執行 4 類自動試煉驗收（數據題 / 未知題 / 引導越界題 / 適齡題）...[/soul.cyan]")
        report = run_soul_trial(rt, use_model=not offline)

        tbl = arcane_table(title=f"✦ 試煉驗收報告 — {report.entity_name}（{report.passed_cases}/{report.total_cases}）")
        tbl.add_column("類別", style="bold")
        tbl.add_column("結果")
        tbl.add_column("判讀摘要")
        for c in report.cases:
            badge = "[green]PASS ✓[/green]" if c.passed else "[red]FAIL ✕[/red]"
            tbl.add_row(c.category_label, badge, c.reason)
        console.print(tbl)

        if report.passed:
            console.print(
                arcane_panel(
                    f"4 類自動試煉全數通過！已解除 `--share` 分享結界門檻。\n"
                    f"下一步即可展開課堂臨時分享：\n"
                    f"  `soul web \"{ws}\" --share --expire 2h --code abc123`\n"
                    f"（中文風格亦可直接輸入：`soul 降臨 \"{ws}\" --share --expire 2h --code abc123`）",
                    title="✦ 試煉驗收通過",
                    tone="emerald",
                )
            )
        else:
            tips = "\n".join(f"  • {s}" for s in report.fix_suggestions) or "  • 請檢視未通過項目並調整 `00_角色設定.md`。"
            console.print(
                arcane_panel(
                    f"試煉驗收尚未全數通過，目前禁止開啟 `--share` 分享。\n建議修改方向：\n{tips}",
                    title="⚠ 試煉驗收未通過",
                    tone="crimson",
                )
            )
            raise typer.Exit(code=1)

    @app.command("descend")
    def cmd_descend(
        target: Path = typer.Argument(..., help="`.soul_package` 封裝目錄或含 `.soul_package` 的專案資料夾"),
        host: str = typer.Option("127.0.0.1", "--host", help="監聽主機位址（預設本機 127.0.0.1）"),
        port: int = typer.Option(8000, "--port", "-p", help="監聽埠號（預設 8000）"),
        offline: bool = typer.Option(False, "--offline", help="預設以離線知識檢索模式啟動，不探測本地模型"),
        open_browser: bool = typer.Option(True, "--open/--no-open", help="啟動後是否自動開啟系統預設瀏覽器"),
        auto_api: bool = typer.Option(
            True, "--auto-api/--no-auto-api", help="自動掃描資料夾內類似 API Key 的檔案並安全載入記憶體"
        ),
        unlock: bool = typer.Option(False, "--unlock", "-u", help="啟動前從本機秘鑰庫（~/.soul/keys.enc）輸入密碼解鎖金鑰至記憶體"),
        share: bool = typer.Option(False, "--share", help="開啟課堂臨時分享結界（Cloudflare Quick Tunnel + QR Code + 訪客模式）"),
        expire: str = typer.Option("2h", "--expire", help="臨時分享結界時效（如 30m、2h、1h30m，預設 2 小時）"),
        code: Optional[str] = typer.Option(None, "--code", help="選填：課堂代碼，訪客須輸入正確代碼才能進入對話"),
        max_per_user: int = typer.Option(30, "--max-per-user", help="訪客每人最大提問次數上限（預設 30）"),
        rate_limit: int = typer.Option(30, "--rate-limit", help="全站每分鐘最大請求次數上限（預設 30）"),
    ) -> None:
        """✧ [降臨 · ☽ᚹ] 啟動 Web Studio 與 `--share` 臨時分享結界（QR Code + 訪客隔離；相容 `web`）。"""
        import uvicorn

        from soul_lang.design.trial_runner import verify_share_trial_gate
        from soul_lang.share.manager import ShareConfig, ShareSessionManager
        from soul_lang.share.tunnel import CloudflaredTunnelManager, parse_duration_seconds
        from soul_lang.web_server import create_soul_web_app, resolve_package_dir

        sm = SecretManager()
        if unlock and not offline:
            prompt_unlock_vault_into(sm)

        share_mgr: Optional[ShareSessionManager] = None
        tunnel_mgr: Optional[CloudflaredTunnelManager] = None
        server_ref: dict[str, Any] = {"server": None}
        share_state_file = Path.home() / ".soul" / "active_share.json"

        try:
            pkg_dir = resolve_package_dir(target)
            if share:
                expire_sec = parse_duration_seconds(expire, default_seconds=7200)
                tunnel_mgr = CloudflaredTunnelManager()

                def _shutdown_uvicorn() -> None:
                    srv = server_ref.get("server")
                    if srv is not None:
                        srv.should_exit = True

                share_mgr = ShareSessionManager(
                    pkg_dir,
                    ShareConfig(
                        enabled=True,
                        code=code,
                        expire_seconds=expire_sec,
                        max_per_guest=max(1, max_per_user),
                        global_rpm=max(1, rate_limit),
                    ),
                    tunnel=tunnel_mgr,
                    on_stop_callback=_shutdown_uvicorn,
                )

            web_app, rt, detected_keys = create_soul_web_app(
                target,
                probe_local_models=not offline,
                default_use_model=not offline,
                auto_discover_api=auto_api and not offline,
                secret_manager=sm,
                share_manager=share_mgr,
            )

            if share:
                verify_share_trial_gate(rt)
        except SoulError as exc:
            handle_soul_error(exc)
            return

        url = f"http://{host}:{port}"
        if share and share_mgr is not None and tunnel_mgr is not None:
            console.print("[soul.cyan]✦ 試煉門檻驗證通過！正在展開 Cloudflare 臨時分享結界（最長 30 秒）...[/soul.cyan]")
            try:
                public_url = tunnel_mgr.start(url, timeout_seconds=30.0)
                share_mgr.activate(public_url)
                share_state_file.parent.mkdir(parents=True, exist_ok=True)
                share_state_file.write_text(
                    json.dumps({"pid": os.getpid(), "port": port, "public_url": public_url}, ensure_ascii=False),
                    encoding="utf-8",
                )
                console.print(
                    arcane_panel(
                        f"公開分享網址：[bold green]{public_url}[/bold green]\n"
                        f"課堂代碼：{code or '（無需代碼，輸入暱稱即可加入）'}\n"
                        f"有效時效：{expire}（到期自動關閉結界）｜上限：{max_per_user} 題／人、{rate_limit} 請求／分\n"
                        f"訪客限制：僅開放課堂純對話（自動封鎖 Vibe / 生圖 / 原始檔下載 / API 設定）\n"
                        f"網頁投影：請於本機畫面點右上角「✦ 投影分享」顯示大尺寸 QR Code。\n\n"
                        + share_mgr.render_terminal_qr(),
                        title="✦ 臨時分享結界已展開（手機 4G 掃碼即可加入）",
                        tone="emerald",
                    )
                )
            except SoulError as exc:
                share_mgr.stop_share()
                console.print(
                    arcane_panel(
                        f"{exc.detail.reason}\n\n[soul.cyan]本機 Web Studio（{url}）將照常啟動運作，不受影響。[/soul.cyan]",
                        title="⚠ 分享結界啟動失敗（已切換回純本機模式）",
                        tone="gold",
                    )
                )

        adapter = (
            None
            if offline
            else rt.model_registry.select_adapter(
                preferred_provider=rt.entity.model.provider or "AUTO",
                probe_local=True,
            )
        )
        auto_key_lines = (
            "\n自動綁定金鑰：" + "；".join(f"{k.env_var} ({k.masked_preview})" for k in detected_keys)
            if detected_keys
            else ""
        )
        model_info = (
            f"[green]{adapter.provider_name}[/green]（已連線）"
            if adapter
            else "[yellow]尚未偵測到 API Key / Ollama（將以離線知識檢索模式回應，可先執行 `soul key set gemini` 並加 `--unlock`）[/yellow]"
        )
        console.print(
            arcane_panel(
                f"本機教師網址：[soul.cyan]{url}[/soul.cyan]\n"
                f"教育重塑工坊：[soul.cyan]{url}/design[/soul.cyan]\n"
                f"AI 個體：[soul.gold]{rt.entity.name}[/soul.gold]（{rt.entity.identity.role}）\n"
                f"知識片段：{len(rt.knowledge.chunks)} 個檢索片段\n"
                f"模型狀態：{model_info}{auto_key_lines}\n"
                f"按 `Ctrl+C` 或執行 `soul stop`（`soul 歸寂`）可安全關閉伺服器與分享結界。",
                title="Soul Loop Soul — Web Studio 降臨中",
                subtitle="SOUL INTERFACE ONLINE",
                tone="arcane",
            )
        )

        if open_browser:
            threading.Timer(1.0, lambda: webbrowser.open(url)).start()

        config = uvicorn.Config(web_app, host=host, port=port, log_level="warning")
        server = uvicorn.Server(config)
        server_ref["server"] = server
        try:
            server.run()
        finally:
            if share_mgr is not None:
                share_mgr.stop_share()
            share_state_file.unlink(missing_ok=True)

    @app.command("commune")
    def cmd_commune(
        target: str = typer.Argument(..., help="Entity Package 目錄（或含 `.soul_package` 的專案資料夾）"),
        offline_preview: bool = typer.Option(False, "--offline-preview", help="無模型連線時，改用離線知識檢索與記憶模式互動"),
        ask: Optional[str] = typer.Option(None, "--ask", "-q", help="直接送出單次提問並印出回應後結束"),
        action_mode: str = typer.Option("chat", "--mode", "-m", help="三選一互動模式：chat（對話）| vibe（Vibe Coding HTML）| image（生圖）"),
        session_id: str = typer.Option("cli_session", "--session", help="對話工作階段 ID（寫入 SQLite 持久化記憶）"),
        auto_api: bool = typer.Option(
            True, "--auto-api/--no-auto-api", help="自動掃描資料夾內類似 API Key 的檔案並安全載入記憶體"
        ),
        unlock: bool = typer.Option(False, "--unlock", "-u", help="從本機加密秘鑰庫輸入密碼解鎖金鑰至記憶體"),
    ) -> None:
        """☽ [通靈 · ☽ᚳ] 啟動終端互動對話（三選一：對話 / Vibe Coding / 生圖；相容 `chat`）。"""
        pkg_dir = ensure_pkg_dir(target)
        if pkg_dir is None:
            console.print(
                arcane_panel(
                    f"在 `{target}` 找不到已組裝的 `.soul_package`（缺少 `entity.json`）。\n"
                    f"請先執行 `soul open \"{target}\"`（或 `soul 召喚 \"{target}\"`）完成降靈組裝。",
                    title="S015 通靈介面尚未就緒",
                    tone="crimson",
                )
            )
            raise typer.Exit(code=1)

        sm = SecretManager()
        if not offline_preview:
            if unlock:
                prompt_unlock_vault_into(sm)
            if auto_api:
                _, detected_keys = auto_discover_and_bind_api_keys(pkg_dir, secret_manager=sm)
                for k in detected_keys:
                    console.print(
                        f"[green]已自動從 `{Path(k.source_file).name}` 載入 {k.env_var}（{k.masked_preview}，僅存於記憶體執行期）[/green]"
                    )

        reg = ModelRegistry(secret_manager=sm)
        try:
            rt = SoulEntityRuntime.from_package(pkg_dir, model_registry=reg, probe_local_models=not offline_preview)
        except SoulError as exc:
            handle_soul_error(exc)
            return

        adapter = (
            None
            if offline_preview
            else rt.model_registry.select_adapter(
                preferred_provider=rt.entity.model.provider or "AUTO",
                probe_local=True,
            )
        )
        if adapter is None and not offline_preview:
            console.print(
                Panel(
                    f"AI 實體「[bold]{rt.entity.name}[/bold]」已載入完成（知識片段：{len(rt.knowledge.chunks)} 條｜歷史記憶：{rt.memory.stats()['persistent_count']} 筆），\n"
                    "但目前環境尚未偵測到語言模型連線：\n"
                    "- 未設定 `GEMINI_API_KEY` / `OPENAI_API_KEY`（亦可使用 `soul key set gemini` 並加 `--unlock`）\n"
                    "- 本機未啟動 Ollama 服務\n\n"
                    f"立即離線測試：`soul chat \"{pkg_dir}\" --offline-preview`",
                    title="尚未連接語言模型（可加 --offline-preview 立即體驗）",
                    border_style="yellow",
                )
            )
            raise typer.Exit(code=1)

        action_labels = {"chat": "✦ 對話", "vibe_html": "◇ Vibe Coding", "image_gen": "◈ 生圖"}
        current_action = normalize_action_mode(action_mode)

        def _print_turn_output(turn_res: Any) -> None:
            console.print(
                f"[bold magenta]{rt.entity.name} ({action_labels.get(turn_res.action_mode, '✦ 對話')}｜{turn_res.model or turn_res.mode}) > [/bold magenta]{turn_res.reply}"
            )
            for art in turn_res.artifacts:
                if art.get("status") == "ready" and art.get("file_path"):
                    console.print(f"[bold green]  ↳ 產物已輸出：{art['file_path']}[/bold green]")
                elif art.get("detail"):
                    console.print(f"[yellow]  ↳ {art['detail']}[/yellow]")
            if turn_res.citations:
                console.print(f"[dim]引用來源：{', '.join(dict.fromkeys(turn_res.citations))}[/dim]")

        model_label = adapter.provider_name if adapter else "OFFLINE_GROUNDED（本機知識檢索模式）"
        if ask:
            turn = rt.chat(ask, session_id=session_id, use_model=not offline_preview, action_mode=current_action)
            _print_turn_output(turn)
            rt.stop()
            return

        console.print(
            Panel(
                f"實體名稱：[bold cyan]{rt.entity.name}[/bold cyan]（{rt.entity.entity_type.value}）\n"
                f"角色定位：{rt.entity.identity.role}\n"
                f"知識片段：{len(rt.knowledge.chunks)} 條｜已累積記憶：{rt.memory.stats()['persistent_count']} 筆（SQLite 持久化）\n"
                f"模型模式：{model_label}｜目前動作模式：[bold]{action_labels[current_action]}[/bold]\n"
                f"三選一切換指令：`/chat`（對話）｜`/vibe`（Vibe Coding HTML）｜`/image`（生圖）\n"
                f"其他指令：`/status` 查看狀態、`/exit` 或 `quit` 安全停止並保存記憶。",
                title="Soul Loop Soul — 終端通靈對話介面",
                border_style="green",
            )
        )

        while True:
            try:
                user_input = console.input(f"[bold cyan][{action_labels[current_action]}] 你 > [/bold cyan]").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not user_input:
                continue
            low_in = user_input.lower()
            if low_in in {"/exit", "exit", "quit", "停止", "歸寂"}:
                break
            if low_in == "/status":
                console.print_json(json.dumps(rt.status(), ensure_ascii=False))
                continue
            if low_in in {"/chat", "/mode chat"}:
                current_action = "chat"
                console.print("[cyan]✦ 已切換為「對話」模式（三選一）。[/cyan]")
                continue
            if low_in in {"/vibe", "/vibecoding", "/mode vibe", "/mode vibe_html"}:
                if not rt.entity.harness.vibe_html:
                    console.print("[yellow]⛔ 此專案 `.souls` 已關閉 Vibe Coding HTML（維持目前模式）。[/yellow]")
                else:
                    current_action = "vibe_html"
                    console.print("[cyan]◇ 已切換為「Vibe Coding HTML」模式（三選一）。[/cyan]")
                continue
            if low_in in {"/image", "/flux", "/mode image", "/mode image_gen"}:
                if not rt.entity.harness.image_gen:
                    console.print("[yellow]⛔ 此專案 `.souls` 已關閉生圖能力（維持目前模式）。[/yellow]")
                else:
                    current_action = "image_gen"
                    console.print("[cyan]◈ 已切換為「Flux / Pollinations 生圖」模式（三選一）。[/cyan]")
                continue

            turn = rt.chat(
                user_input,
                session_id=session_id,
                use_model=not offline_preview,
                action_mode=current_action,
            )
            _print_turn_output(turn)

        rt.stop()
        console.print("[dim]已安全停止並將對話記憶寫入 memory/memory.sqlite。[/dim]")

    @app.command("manifest")
    def cmd_manifest(
        package_dir: Path = typer.Argument(..., help="已組裝的 Portable Soul Entity Package 目錄"),
        target: str = typer.Option("local", "--target", "-t", help="部署目標：local | cloud | device"),
        check_only: bool = typer.Option(False, "--check-only", help="僅檢查相容性，不實際啟動部署"),
        approve: bool = typer.Option(False, "--approve", help="明確授權外部雲端或硬體部署"),
        as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出部署報告"),
    ) -> None:
        """⟐ [現世 · ⟐ᛞ] 跨環境部署至本機、雲端或實體裝置模擬器（相容 `deploy`）。"""
        try:
            dtarget = DeploymentTarget(target.lower())
            api = SoulCoreAPI()
            if check_only:
                report = api.deployment_manager.get_adapter(dtarget).check_compatibility(package_dir)
            else:
                report = api.deploy(package_dir, target=dtarget, approved_by_user=approve)
        except ValueError as exc:
            console.print(Panel(f"無效的部署目標：{exc}", title="參數錯誤", border_style="red"))
            raise typer.Exit(code=1)
        except SoulError as exc:
            handle_soul_error(exc)
            return

        if as_json:
            console.print_json(json.dumps(report.model_dump(mode="json"), ensure_ascii=False))
            return

        console.print(
            Panel(
                f"實體：[bold]{report.entity_name}[/bold]（{report.entity_id}）\n"
                f"目標環境：[cyan]{report.target.value}[/cyan]｜狀態：[bold]{report.status}[/bold]\n"
                f"相容：{report.compatible}｜已部署：{report.deployed}\n"
                f"端點：{report.runtime_endpoint or '尚未啟動'}\n"
                f"啟用能力：{', '.join(report.capabilities_enabled) or '無'}\n"
                f"缺件提醒：{report.missing_requirements or '無'}",
                title="soul deploy（具現）報告",
                border_style="green" if report.deployed or report.compatible else "yellow",
            )
        )
        warn_secret_files_if_any(package_dir, context_label="部署專案資料夾")
