"""Soul Loop Soul CLI — 校驗、自適應探索、自循環、升階、轉換與反轉指令群。"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional

import typer
from rich.panel import Panel
from rich.table import Table

from soul_lang.cli.common import console, handle_soul_error
from soul_lang.cli_theme import arcane_panel
from soul_lang.discovery.engine import DiscoveryEngine
from soul_lang.errors import SoulError
from soul_lang.language.parser import compile_file
from soul_lang.language.semantic import validate_ir
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.organize.reporter import generate_resource_report
from soul_lang.runtime.executor import SoulRuntime


def register_language_commands(app: typer.Typer) -> None:
    """將 `.souls` 語言引擎與演進指令註冊至主 CLI。"""

    @app.command("verify")
    def cmd_verify(
        file: Path = typer.Argument(..., help="要校驗的 `.souls` 檔案或包含 `.souls` 的資料夾路徑"),
        as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出 Canonical IR"),
    ) -> None:
        """✓ [校驗 · ✓ᛈ] 解析 `.souls` 語法與安全邊界並輸出 Canonical IR（相容 `parse`）。"""
        try:
            ir = compile_file(file)
            val = validate_ir(ir)
        except SoulError as exc:
            handle_soul_error(exc)
            return

        if as_json:
            console.print_json(json.dumps(ir.model_dump(), ensure_ascii=False))
            return

        table = Table(title=f"Canonical IR — {ir.project_name or file.name}")
        table.add_column("#", justify="right", style="cyan")
        table.add_column("原行號", justify="right")
        table.add_column("Operation", style="bold green")
        table.add_column("關鍵參數")

        for idx, op in enumerate(ir.operations, start=1):
            d = op.model_dump(exclude={"operation", "source_line"})
            summary = ", ".join(f"{k}={v}" for k, v in d.items() if v not in (None, [], {}, ""))
            table.add_row(str(idx), str(op.source_line), op.operation, summary[:120])

        console.print(table)
        for w in val.warnings:
            console.print(f"[yellow]警告：[/yellow]{w}")

    @app.command("adapt")
    def cmd_adapt(
        folder: Path = typer.Argument(..., help="要執行自適應感知的目標資料夾"),
        report: Optional[Path] = typer.Option(None, "--report", "-r", help="輸出資源報告 Markdown 路徑"),
        enable_llm: bool = typer.Option(False, "--llm", help="啟用可選 LLM 語義分析（僅針對低可信度檔案）"),
        as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出探索清單"),
    ) -> None:
        """⌖ [自適應 · ⌖ᛞ] 四層混合資料夾唯讀探索、資源識別與關聯感知（相容 `discover`）。"""
        try:
            adapter = ModelRegistry().select_adapter() if enable_llm else None
            engine = DiscoveryEngine(model_adapter=adapter)
            inv = engine.discover(folder, enable_llm=enable_llm)
        except SoulError as exc:
            handle_soul_error(exc)
            return

        if report is not None:
            generate_resource_report(inv, report)

        if as_json:
            console.print_json(json.dumps(inv.model_dump(), ensure_ascii=False))
            return

        table = Table(title=f"Soul 自適應資源感知 — {inv.root_path}（共 {inv.total_files} 檔）")
        table.add_column("ID", style="cyan")
        table.add_column("相對路徑")
        table.add_column("格式")
        table.add_column("類別", style="bold green")
        table.add_column("信心度", justify="right")
        table.add_column("安全標記")

        for item in inv.resources:
            flags = []
            if item.has_secrets:
                flags.append("[red]SECRET[/red]")
            if item.untrusted_executable:
                flags.append("[yellow]UNTRUSTED_CODE[/yellow]")
            if item.prompt_injection_risk:
                flags.append("[red]INJECTION_RISK[/red]")
            table.add_row(
                item.resource_id,
                item.relative_path,
                item.detected_format,
                item.category.value,
                f"{item.confidence:.2f}",
                ", ".join(flags) if flags else "[green]SAFE[/green]",
            )

        console.print(table)
        console.print(
            f"推導跨資源關聯：[bold]{len(inv.relationships)}[/bold] 條｜重複檔案群組：[bold]{len(inv.duplicates)}[/bold] 組"
        )
        if report is not None:
            console.print(f"[green]已輸出資源報告：[/green]`{report.resolve()}`")
        for w in inv.warnings:
            console.print(f"[yellow]提醒：[/yellow]{w}")

    @app.command("loop")
    def cmd_loop(
        file: Path = typer.Argument(..., help="要執行的 `.souls` 主程式檔案"),
        output_dir: Optional[Path] = typer.Option(None, "--output", "-o", help="指定輸出目錄"),
        enable_llm: bool = typer.Option(False, "--llm", help="啟用可選 LLM 輔助語義識別"),
        no_probe_local: bool = typer.Option(False, "--offline", help="純離線執行，不探測本地 Ollama 服務"),
        as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出執行報告"),
    ) -> None:
        """∞ [自循環 · ∞ᚱ] 完整執行 `.souls` 自循環程式管線（相容 `run`）。"""
        try:
            ir = compile_file(file)
            runtime = SoulRuntime(enable_llm=enable_llm, probe_local_models=not no_probe_local)
            res = runtime.execute_ir(ir, output_dir=output_dir)
        except SoulError as exc:
            handle_soul_error(exc)
            return

        if as_json:
            console.print_json(json.dumps(res.model_dump(), ensure_ascii=False))
            return

        console.print(
            Panel(
                f"專案：[bold]{res.project_name or file.name}[/bold]\n"
                f"最終狀態：[cyan]{res.final_state}[/cyan]\n"
                f"輸出目錄：`{res.output_dir}`",
                title="Soul Loop Soul — 自循環執行完成",
                border_style="cyan",
            )
        )

        for idx, line in enumerate(res.logs, start=1):
            console.print(f"  [dim]{idx:02d}.[/dim] {line}")

        if res.verifications:
            vtable = Table(title="驗證結果（VERIFY）")
            vtable.add_column("項目", style="bold")
            vtable.add_column("狀態")
            vtable.add_column("說明")
            for check in res.verifications:
                badge = "[green]PASS[/green]" if check.passed else "[yellow]MISSING[/yellow]"
                vtable.add_row(check.target, badge, check.detail)
            console.print(vtable)

        if res.chat_readiness and not res.chat_readiness["ready"]:
            missing_text = "\n".join(f"- {m}" for m in res.chat_readiness["missing_resources"])
            console.print(
                Panel(
                    f"角色 `{res.chat_readiness['target']}` 尚未備妥即時對話所需的全部資源：\n{missing_text}\n\n"
                    f"提示：封印 API Key（`soul seal set gemini`）後，執行 `soul descend` 或 `soul commune` 即可開始互動。",
                    title="聊天介面就緒檢查",
                    border_style="yellow",
                )
            )

    @app.command("ascend")
    def cmd_ascend(
        target: Path = typer.Argument(Path("."), help="要升階更新架構的 `.souls` 檔案或專案資料夾"),
        to_dialect: Optional[str] = typer.Option(None, "--to", help="選填：順便轉換目標方言（zh | en | elvish）"),
        image_provider: str = typer.Option("POLLINATIONS", "--provider", help="預設生圖引擎（POLLINATIONS | FLUX | AUTO）"),
        key: Optional[str] = typer.Option(None, "--key", help="選填：升階後同時以精靈語密鑰加密封印"),
        decrypt_key: Optional[str] = typer.Option(None, "--decrypt-key", help="若原檔為精靈語加密封印，請提供原解密金鑰"),
        dry_run: bool = typer.Option(False, "--dry-run", help="僅預覽架構差異與升階內容，不寫入磁碟"),
        backup: bool = typer.Option(True, "--backup/--no-backup", help="寫入前是否自動建立 `.bak` 備份檔（供 `soul revert` 反轉還原）"),
        as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出升階結果"),
    ) -> None:
        """✧ [升階 · ✧ᚢ] 函數式 `.souls` 架構自更新（自動備份、保留鎖定角色與審判規範；相容 `upgrade`）。"""
        from soul_lang.language.evolution import upgrade_souls_project

        try:
            results = upgrade_souls_project(
                target,
                target_dialect=to_dialect.lower() if to_dialect else None,  # type: ignore[arg-type]
                default_image_provider=image_provider.upper(),
                key=key,
                decryption_key=decrypt_key,
                dry_run=dry_run,
                backup=backup,
            )
        except SoulError as exc:
            handle_soul_error(exc)
            return

        if as_json:
            print(json.dumps([r.model_dump() for r in results], ensure_ascii=False, indent=2))
            return

        for r in results:
            status_txt = "預覽模式（未寫檔）" if r.dry_run else ("已升階並寫回" if r.upgraded else "已是最新架構")
            changes_txt = "\n".join(f"  • {c}" for c in r.changes) if r.changes else "  • 無須異動"
            extra_lines = []
            if r.backup_path:
                extra_lines.append(f"備份檔：`{r.backup_path}`（可隨時以 `soul revert` 反轉還原）")
            if r.entity_json_updated:
                extra_lines.append("已同步更新 `.soul_package/entity.json`")
            extra = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
            console.print(
                arcane_panel(
                    f"檔案：`{r.source_path}`\n"
                    f"世代升階：{r.from_generation} ➔ [soul.gold]{r.to_version}[/soul.gold]（方言：{r.source_dialect} ➔ {r.target_dialect}）\n"
                    f"狀態：{status_txt}\n"
                    f"變更摘要：\n{changes_txt}{extra}",
                    title="Soul Loop Soul — 架構升階報告",
                    tone="arcane",
                )
            )

    @app.command("transmute")
    def cmd_transmute(
        source_file: Path = typer.Argument(..., help="來源 `.souls` 檔案路徑（支援明文或精靈語加密封印）"),
        to_dialect: Optional[str] = typer.Option(
            None,
            "--to",
            "-t",
            help="目標方言：zh（中文）| en（英文）| elvish（精靈語符號）",
        ),
        output: Optional[Path] = typer.Option(None, "--output", "-o", help="輸出檔案路徑（省略則列印至終端）"),
        in_place: bool = typer.Option(False, "--in-place", help="直接覆寫原檔案"),
        key: Optional[str] = typer.Option(None, "--key", help="選填：以指定金鑰輸出為精靈語加密封印"),
        decrypt_key: Optional[str] = typer.Option(None, "--decrypt-key", "-k", help="若來源檔已精靈語加密封印，提供解密金鑰"),
    ) -> None:
        """⇌ [轉換 · ⇌ᛏ] 三方言無損轉換（`zh ⇄ en ⇄ elvish`）與精靈語封印（相容 `transpile`）。"""
        from soul_lang.language.elvish import unseal_souls_elvish
        from soul_lang.language.transpiler import translate_souls_file

        out_target = source_file if in_place else output
        if to_dialect is None:
            if not decrypt_key:
                console.print(
                    arcane_panel(
                        "請指定 `--to zh | en | elvish` 執行方言轉換，或使用 `soul revert <檔案> --decrypt-key <密鑰>` 反轉解封。",
                        title="缺少目標參數",
                        tone="crimson",
                    )
                )
                raise typer.Exit(code=1)
            try:
                plain = unseal_souls_elvish(source_file.read_text(encoding="utf-8"), decrypt_key)
            except SoulError as exc:
                handle_soul_error(exc)
                return
            if out_target is not None:
                out_target.parent.mkdir(parents=True, exist_ok=True)
                out_target.write_text(plain, encoding="utf-8")
                console.print(f"[soul.cyan]✦ 已驗證並解封寫入至：`{out_target}`[/soul.cyan]")
            else:
                print(plain)
            return

        try:
            res, written = translate_souls_file(
                source_file,
                target_dialect=to_dialect.lower(),  # type: ignore[arg-type]
                output_path=out_target,
                key=key,
                decryption_key=decrypt_key,
            )
        except SoulError as exc:
            handle_soul_error(exc)
            return

        if written is not None:
            seal_note = "（已套用精靈語加密封印）" if res.encrypted else ""
            console.print(
                arcane_panel(
                    f"來源方言：{res.source_dialect} ➔ 目標方言：[soul.gold]{res.target_dialect}[/soul.gold]{seal_note}\n"
                    f"操作節點數：{res.operation_count} ｜ 往返無損驗證：{'通過 ✓' if res.roundtrip_verified else '略過'}\n"
                    f"輸出檔案：`{written}`",
                    title="Soul Loop Soul — 方言轉換完成",
                    tone="arcane",
                )
            )
        else:
            print(res.code)

    @app.command("revert")
    def cmd_revert(
        target: Path = typer.Argument(..., help="受精靈語加密封印的 `.souls` 檔案，或要從 `.bak` 備份反轉還原的專案／檔案路徑"),
        decrypt_key: Optional[str] = typer.Option(None, "--decrypt-key", "-k", help="提供解密金鑰，反轉解封精靈語加密 `.souls`"),
        to_dialect: Optional[str] = typer.Option(None, "--to", "-t", help="解封時可選直接還原為指定方言（zh | en | elvish）"),
        output: Optional[Path] = typer.Option(None, "--output", "-o", help="解封輸出檔案路徑（省略則列印至終端）"),
        in_place: bool = typer.Option(False, "--in-place", help="直接將解封結果覆寫回原檔"),
        yes: bool = typer.Option(False, "--yes", "-y", help="從 `.bak` 備份還原時略過互動確認"),
    ) -> None:
        """↺ [反轉 · ↺ᛉ] 逆轉解封精靈語封印檔（`--decrypt-key`），或從最近一次 `.souls.bak.*` 備份安全回溯還原。"""
        from soul_lang.language.elvish import unseal_souls_elvish
        from soul_lang.language.transpiler import transpile_souls

        path = target.resolve()
        if not path.exists():
            console.print(arcane_panel(f"找不到目標路徑：`{path}`。", title="反轉失敗", tone="crimson"))
            raise typer.Exit(code=1)

        # 模式 1：提供 --decrypt-key → 反轉解封精靈語加密封印
        if decrypt_key:
            if not path.is_file():
                console.print(arcane_panel("指定 `--decrypt-key` 解封時，目標必須是 `.souls` 檔案。", title="參數錯誤", tone="crimson"))
                raise typer.Exit(code=1)
            try:
                raw = path.read_text(encoding="utf-8")
                if to_dialect:
                    res = transpile_souls(
                        raw,
                        target_dialect=to_dialect.lower(),  # type: ignore[arg-type]
                        decryption_key=decrypt_key,
                        source_name=str(path),
                    )
                    plain = res.code
                else:
                    plain = unseal_souls_elvish(raw, decrypt_key)
            except SoulError as exc:
                handle_soul_error(exc)
                return

            out_target = path if in_place else output
            if out_target is not None:
                out_target.parent.mkdir(parents=True, exist_ok=True)
                out_target.write_text(plain, encoding="utf-8")
                console.print(f"[soul.cyan]↺ 已反轉解封並寫入：`{out_target}`[/soul.cyan]")
            else:
                print(plain)
            return

        # 模式 2：從最近的 `.souls.bak.*` 備份檔回溯反轉
        search_dir = path if path.is_dir() else path.parent
        pattern = f"{path.name}.bak.*" if path.is_file() else "*.souls.bak.*"
        backups = sorted(search_dir.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
        if not backups:
            console.print(
                arcane_panel(
                    f"在 `{search_dir}` 找不到任何 `{pattern}` 備份檔可回溯。\n"
                    "提示：若要解封精靈語加密檔，請加上 `--decrypt-key <密鑰>`。",
                    title="無可用反轉備份",
                    tone="gold",
                )
            )
            raise typer.Exit(code=1)

        latest_bak = backups[0]
        orig_name = latest_bak.name.split(".bak.", 1)[0]
        dest_file = search_dir / orig_name
        if not (yes or typer.confirm(f"確定要從備份 `{latest_bak.name}` 反轉還原至 `{dest_file.name}` 嗎？", default=True)):
            console.print("[yellow]已取消反轉還原。[/yellow]")
            return

        shutil.copy2(latest_bak, dest_file)
        console.print(
            arcane_panel(
                f"已成功從備份反轉還原！\n備份來源：`{latest_bak}`\n還原目標：`{dest_file}`",
                title="↺ 反轉還原完成",
                tone="emerald",
            )
        )
