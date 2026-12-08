"""Soul Loop Soul CLI — 秘鑰封印庫指令群（`soul key` / `soul 封印` / `soul ⛨ᚲ`）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer

from soul_lang.cli.common import KeyTriDialectGroup, console, handle_soul_error
from soul_lang.cli_theme import arcane_panel, arcane_table
from soul_lang.errors import SoulError

key_app = typer.Typer(
    name="seal",
    cls=KeyTriDialectGroup,
    help="⛨ [封印 · ⛨ᚲ] AES-256-GCM 秘鑰封印庫 — 加密保管 API 金鑰（相容 `soul key`）。",
    no_args_is_help=True,
)


@key_app.command("set")
def cmd_key_set(
    provider: str = typer.Argument(..., help="模型供應商名稱（例如 gemini、openai、anthropic、pollinations、hf）"),
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
    no_keyring: bool = typer.Option(False, "--no-keyring", help="僅使用本機加密檔，不同步至作業系統金鑰庫"),
) -> None:
    """⊕ [鑄鑰 · ⊕ᚲ] 封印 API 金鑰至本機加密秘鑰庫（PBKDF2 60萬次 + AES-256-GCM）。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path, use_keyring=not no_keyring)
    is_new_vault = not vault.exists()

    api_key = typer.prompt(f"請輸入 {provider} 的 API 金鑰（畫面不顯示）", hide_input=True)
    password = typer.prompt(
        "請設定秘鑰庫解鎖密碼（至少 4 碼）" if is_new_vault else "請輸入現有秘鑰庫解鎖密碼",
        hide_input=True,
    )
    if is_new_vault:
        confirm = typer.prompt("請再次確認解鎖密碼", hide_input=True)
        if password != confirm:
            console.print(arcane_panel("兩次輸入的解鎖密碼不一致，已取消封印。", title="秘鑰封印取消", tone="crimson"))
            raise typer.Exit(code=1)

    try:
        summary = vault.set_key(provider, api_key, password)
    except SoulError as exc:
        handle_soul_error(exc)
        return

    console.print(
        arcane_panel(
            f"供應商：[soul.gold]{summary.provider}[/soul.gold]（環境變數 `{summary.env_var}`）\n"
            f"金鑰尾碼：[soul.cyan]{summary.masked_last4}[/soul.cyan]\n"
            f"儲存位置：`{vault.vault_path}`（{summary.storage_backend}）\n"
            f"加密規格：PBKDF2-HMAC-SHA256（600,000 次）+ AES-256-GCM\n"
            f"[soul.dim]提示：啟動工作台時加上 `--unlock`（`soul web <資料夾> --unlock` 或 `soul 降臨 <資料夾> --unlock`）即可於記憶體解鎖。[/soul.dim]",
            title="✦ 秘鑰封印完成",
            tone="emerald",
        )
    )


@key_app.command("unlock")
def cmd_key_unlock(
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
) -> None:
    """☽ [解封 · ☽ᚲ] 驗證解鎖密碼並檢視可載入記憶體之秘鑰摘要。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path)
    password = typer.prompt("請輸入秘鑰庫解鎖密碼", hide_input=True)
    try:
        masked = vault.unlock(password)
    except SoulError as exc:
        handle_soul_error(exc)
        return
    finally:
        vault.clear_memory()

    lines = "\n".join(f"  • `{env}` ➔ [soul.cyan]{tail}[/soul.cyan]" for env, tail in sorted(masked.items()))
    console.print(
        arcane_panel(
            f"解鎖驗證通過！共就緒 [soul.gold]{len(masked)}[/soul.gold] 組秘鑰：\n{lines}\n\n"
            f"[soul.dim]安全原則：明文僅存於執行中行程記憶體，本指令結束已自動清空。[/soul.dim]\n"
            f"上課開機請執行：`soul web <資料夾> --unlock`（或 `soul 降臨 <資料夾> --unlock --share`）。",
            title="✦ 秘鑰驗證通過",
            tone="arcane",
        )
    )


@key_app.command("list")
def cmd_key_list(
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
    as_json: bool = typer.Option(False, "--json", help="以 JSON 格式輸出遮蔽摘要"),
) -> None:
    """▤ [清冊 · ▤ᚲ] 列出已封印的供應商與金鑰末 4 碼（不需密碼，絕不露出明文）。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path)
    items = vault.list_keys()
    if as_json:
        print(
            json.dumps(
                [
                    {
                        "provider": it.provider,
                        "env_var": it.env_var,
                        "masked_last4": it.masked_last4,
                        "storage_backend": it.storage_backend,
                        "updated_at": it.updated_at,
                    }
                    for it in items
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if not items:
        console.print(
            arcane_panel(
                f"秘鑰庫目前為空（位置：`{vault.vault_path}`）。\n請執行 `soul key set gemini`（或 `soul 封印 鑄鑰 gemini`）封印第一組 API 金鑰。",
                title="秘鑰封印庫",
                tone="gold",
            )
        )
        return

    tbl = arcane_table(title=f"✦ 已封印秘鑰清冊（{vault.vault_path}）")
    tbl.add_column("供應商", style="bold cyan")
    tbl.add_column("對應環境變數")
    tbl.add_column("金鑰末 4 碼", style="yellow")
    tbl.add_column("儲存層")
    for it in items:
        tbl.add_row(it.provider, it.env_var, it.masked_last4, it.storage_backend)
    console.print(tbl)


@key_app.command("remove")
def cmd_key_remove(
    provider: str = typer.Argument(..., help="要移除的供應商名稱（例如 gemini）"),
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
) -> None:
    """⊘ [銷毀 · ⊘ᚲ] 從秘鑰庫與作業系統金鑰庫移除指定供應商金鑰。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path)
    try:
        removed = vault.remove_key(provider)
    except SoulError as exc:
        handle_soul_error(exc)
        return

    if removed:
        console.print(f"[soul.cyan]✦ 已安全銷毀 `{provider}` 之加密秘鑰。[/soul.cyan]")
    else:
        console.print(f"[yellow]秘鑰庫中找不到 `{provider}`，未進行異動。[/yellow]")


@key_app.command("rotate")
def cmd_key_rotate(
    vault_path: Optional[Path] = typer.Option(None, "--vault", help="自訂秘鑰庫檔案路徑（預設 ~/.soul/keys.enc）"),
) -> None:
    """⇌ [換印 · ⇌ᚲ] 更換秘鑰庫解鎖密碼（以全新隨機 Salt 與 Nonce 重新加密全部金鑰）。"""
    from soul_lang.security.vault import SoulKeyVault

    vault = SoulKeyVault(vault_path=vault_path)
    old_pw = typer.prompt("請輸入目前解鎖密碼", hide_input=True)
    new_pw = typer.prompt("請輸入新的解鎖密碼（至少 4 碼）", hide_input=True)
    confirm = typer.prompt("請再次確認新的解鎖密碼", hide_input=True)
    if new_pw != confirm:
        console.print(arcane_panel("兩次輸入的新密碼不一致，已取消更換。", title="密碼更換取消", tone="crimson"))
        raise typer.Exit(code=1)

    try:
        count = vault.rotate_password(old_pw, new_pw)
    except SoulError as exc:
        handle_soul_error(exc)
        return
    finally:
        vault.clear_memory()

    console.print(
        arcane_panel(
            f"已使用新解鎖密碼與全新隨機鹽值，重新加密 [soul.gold]{count}[/soul.gold] 組秘鑰！",
            title="✦ 秘鑰庫換印完成",
            tone="emerald",
        )
    )
