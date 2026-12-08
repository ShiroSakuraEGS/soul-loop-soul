"""Soul Loop Soul CLI — 系統脈象、歸寂停止、紀元版本與官方 MCP 權能伺服器指令群。"""

from __future__ import annotations

import json
import os
import signal
from pathlib import Path

import typer
from rich.panel import Panel

from soul_lang import __version__
from soul_lang.cli.common import KEY_COMMAND_DIALECTS, ROOT_COMMAND_DIALECTS, console
from soul_lang.cli_theme import arcane_table, render_soul_banner
from soul_lang.runtime.orchestrator import ResourceOrchestrator
from soul_lang.runtime.state_store import RuntimeStateStore


def register_system_commands(app: typer.Typer) -> None:
    """將系統管理、版本紀元與 MCP 權能伺服器指令註冊至主 CLI。"""

    @app.command("epoch")
    def cmd_epoch(
        dialects: bool = typer.Option(False, "--dialects", help="顯示完整的英／中／精靈語三方言風格指令對照表"),
    ) -> None:
        """✧ [紀元 · ✧ᚹ] 顯示 Soul Loop Soul 啟動橫幅、版本與三方言指令表（相容 `version`）。"""
        render_soul_banner(__version__, compact=False)
        console.print(f"[soul.cyan]✦ Soul Loop Soul（自循環降靈）[/soul.cyan] [soul.gold]v{__version__}[/soul.gold]")
        console.print(
            "[soul.dim]  讓創造力擁有靈魂，讓智能擁有可能。 · Giving Creativity a Soul. Giving Intelligence Possibilities.[/soul.dim]"
        )
        if dialects:
            tbl = arcane_table(title="✦ 三方言風格指令對照表（英文 / 中文 / 精靈語皆可直接執行）")
            tbl.add_column("English 主指令", style="bold cyan")
            tbl.add_column("中文風格指令", style="bold yellow")
            tbl.add_column("精靈語符文", style="magenta")
            tbl.add_column("相容別名", style="dim")
            for en_cmd, (zh_list, elv_list, compat_list) in ROOT_COMMAND_DIALECTS.items():
                tbl.add_row(
                    f"soul {en_cmd}",
                    " / ".join(zh_list),
                    " / ".join(elv_list),
                    ", ".join(compat_list) if compat_list else "—",
                )
            console.print(tbl)

            ktbl = arcane_table(title="⛨ `soul seal`（封印）子指令對照")
            ktbl.add_column("English", style="bold cyan")
            ktbl.add_column("中文風格", style="bold yellow")
            ktbl.add_column("精靈語符文", style="magenta")
            for en_sub, (zh_list, elv_list, compat_list) in KEY_COMMAND_DIALECTS.items():
                alt = f" ({', '.join(compat_list)})" if compat_list else ""
                ktbl.add_row(f"{en_sub}{alt}", " / ".join(zh_list), " / ".join(elv_list))
            console.print(ktbl)

    @app.command("pulse")
    def cmd_pulse() -> None:
        """◈ [脈象 · ◈ᛊ] 查看目前 Soul Runtime 狀態、已組裝個體與硬體資源（相容 `status`）。"""
        store = RuntimeStateStore()
        snap = store.load()
        orch = ResourceOrchestrator()

        if snap is None:
            console.print(
                Panel(
                    f"狀態：IDLE（尚未執行過 `.souls` 專案）\n"
                    f"作業系統：{orch.hardware.os_name}｜CPU 核心：{orch.hardware.cpu_cores}｜加速器：{orch.hardware.gpu_backend}",
                    title="soul pulse（脈象）",
                    border_style="blue",
                )
            )
            return

        console.print(
            Panel(
                f"目前狀態：[bold cyan]{snap.state}[/bold cyan]\n"
                f"專案名稱：{snap.project_name or 'N/A'}\n"
                f"最後執行檔案：`{snap.source_file}`\n"
                f"輸出目錄：`{snap.output_dir}`\n"
                f"已組裝角色：{list(snap.assembled_characters.keys()) or '無'}\n"
                f"已組裝代理：{list(snap.assembled_agents.keys()) or '無'}\n"
                f"缺件提醒：{snap.missing_resources or '無'}\n"
                f"系統資源：{orch.hardware.os_name}｜CPU 核心：{orch.hardware.cpu_cores}｜加速器：{orch.hardware.gpu_backend}\n"
                f"更新時間：{snap.updated_at}",
                title="soul pulse（脈象）",
                border_style="cyan",
            )
        )

    @app.command("banish")
    def cmd_banish() -> None:
        """⏹ [歸寂 · ⏹ᛊ] 安全停止 Runtime 並關閉執行中的 `--share` 結界（相容 `stop`）。"""
        import httpx

        share_state_file = Path.home() / ".soul" / "active_share.json"
        stopped_share = False
        if share_state_file.is_file():
            try:
                info = json.loads(share_state_file.read_text(encoding="utf-8"))
                port = int(info.get("port", 8000))
                pid = int(info.get("pid", 0))
                try:
                    httpx.post(f"http://127.0.0.1:{port}/api/share/stop", timeout=3.0)
                    stopped_share = True
                except Exception:
                    pass
                if pid > 0 and pid != os.getpid():
                    try:
                        os.kill(pid, signal.SIGTERM)
                        stopped_share = True
                    except Exception:
                        pass
            except Exception:
                pass
            finally:
                share_state_file.unlink(missing_ok=True)

        store = RuntimeStateStore()
        snap = store.mark_stopped()
        extra = "\n已同步關閉進行中的 `--share` 臨時分享結界與 Cloudflare Tunnel。" if stopped_share else ""
        console.print(
            Panel(f"Runtime 已安全歸寂停止（狀態：`{snap.state}`）。{extra}", title="soul banish（歸寂）", border_style="yellow")
        )

    @app.command("authority")
    def cmd_authority(
        workspace: Path = typer.Option(Path("."), "--workspace", "-w", help="授權存取的工作區安全結界根目錄（預設當前目錄）"),
        lang: str = typer.Option("both", "--lang", "-l", help="雙語回應語系：both（中英雙語）| zh | en"),
        transport: str = typer.Option("stdio", "--transport", "-t", help="MCP 傳輸協定：stdio | streamable-http"),
        share: bool = typer.Option(False, "--share", help="透過 Cloudflare Tunnel 公開 HTTPS Remote MCP 網址（供 Claude 網頁版直連本機資料夾）"),
        port: int = typer.Option(8000, "--port", "-p", help="streamable-http 監聽埠號（預設 8000）"),
    ) -> None:
        """⛓ [權能 · ⛓ᛘ] 展開 Soul Loop Soul 官方雙語 MCP 權能伺服器（支援 `--share` 遠端直連；相容 `mcp`）。"""
        from soul_lang.mcp_server.server import run_mcp_server

        run_mcp_server(workspace=workspace, lang=lang, transport=transport, share=share, port=port)
