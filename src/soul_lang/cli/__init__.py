"""Soul Loop Soul（自循環降靈）命令列介面套件（`soul` CLI）。

支援酷炫英文／中文風格／精靈語符文三方言直打（並保留舊英文指令相容）：
- `soul summon`    / `soul 召喚`   / `soul ⟡ᚲ`  （相容 `open`）
- `soul descend`   / `soul 降臨`   / `soul ☽ᚹ`  （相容 `web`）
- `soul commune`   / `soul 通靈`   / `soul ☽ᚳ`  （相容 `chat`）
- `soul rewrite`   / `soul 改寫`   / `soul ⚘ᛖ`  （相容 `design`）
- `soul judge`     / `soul 審判`   / `soul ⚖ᛃ`  （AI 安全審判官：讀 SKILL.md 產出 01_審判規範.md）
- `soul seal`      / `soul 封印`   / `soul ⛨ᚲ`  （相容 `key`：鑄鑰 / 解封 / 清冊 / 銷毀 / 換印）
- `soul manifest`  / `soul 現世`   / `soul ⟐ᛞ`  （相容 `deploy`）
- `soul ascend`    / `soul 升階`   / `soul ✧ᚢ`  （相容 `upgrade`）
- `soul transmute` / `soul 轉換`   / `soul ⇌ᛏ`  （相容 `transpile`）
- `soul revert`    / `soul 反轉`   / `soul ↺ᛉ`  （解封精靈語或從 .bak 備份回溯還原）
- `soul loop`      / `soul 自循環` / `soul ∞ᚱ`  （相容 `run`）
- `soul adapt`     / `soul 自適應` / `soul ⌖ᛞ`  （相容 `discover`）
- `soul authority` / `soul 權能`   / `soul ⛓ᛘ`  （相容 `mcp`）
- `soul verify`    / `soul 校驗`   / `soul ✓ᛈ`  （相容 `parse`）
- `soul pulse`     / `soul 脈象`   / `soul ◈ᛊ`  （相容 `status`）
- `soul banish`    / `soul 歸寂`   / `soul ⏹ᛊ`  （相容 `stop`）
- `soul epoch`     / `soul 紀元`   / `soul ✧ᚹ`  （相容 `version`）
"""

from __future__ import annotations

import sys

import typer

from soul_lang import __version__
from soul_lang.cli.common import (
    KEY_ALIAS_MAP,
    KEY_COMMAND_DIALECTS,
    ROOT_ALIAS_MAP,
    ROOT_COMMAND_DIALECTS,
    RootTriDialectGroup,
    console,
)
from soul_lang.cli.judgment_cmds import register_judgment_commands
from soul_lang.cli.key_cmds import key_app
from soul_lang.cli.language_cmds import register_language_commands
from soul_lang.cli.system_cmds import register_system_commands
from soul_lang.cli.workspace_cmds import register_workspace_commands
from soul_lang.cli_theme import render_soul_banner

app = typer.Typer(
    name="soul",
    cls=RootTriDialectGroup,
    help=(
        "✦ Soul Loop Soul（自循環降靈）— 讓創造力擁有靈魂，讓智能擁有可能。\n\n"
        "三方言風格指令直打（英文 / 中文 / 精靈語）：\n"
        "  `soul summon ./資料夾`（召喚 / ⟡ᚲ） · `soul rewrite ./資料夾`（改寫 / ⚘ᛖ） · "
        "`soul judge ./資料夾`（審判 / ⚖ᛃ） · `soul descend ./資料夾 --share`（降臨 / ☽ᚹ） · "
        "`soul seal set gemini`（封印 / ⛨ᚲ）\n"
        "執行 `soul epoch --dialects`（或 `soul 紀元 --dialects`）查看完整三語指令表。"
    ),
    no_args_is_help=True,
)


@app.callback()
def _cli_entry(ctx: typer.Context) -> None:
    """啟動任何子指令前（非 `--json` 與非 `epoch` / `authority`），顯示精簡版星穹降靈光束標頭。"""
    raw_args = tuple(ctx.meta.get("raw_args") or ())
    if any(flag in ("--json", "--help", "-h") for flag in (*sys.argv, *raw_args)):
        return
    invoked = ctx.invoked_subcommand or ""
    canonical = ROOT_ALIAS_MAP.get(invoked) or ROOT_ALIAS_MAP.get(invoked.lower()) or invoked
    if canonical and canonical not in ("epoch", "authority"):
        render_soul_banner(__version__, compact=True)


# 註冊所有核心子模組指令
register_workspace_commands(app)
register_judgment_commands(app)
app.add_typer(key_app, name="seal")
register_language_commands(app)
register_system_commands(app)

__all__ = [
    "app",
    "key_app",
    "console",
    "ROOT_COMMAND_DIALECTS",
    "KEY_COMMAND_DIALECTS",
    "ROOT_ALIAS_MAP",
    "KEY_ALIAS_MAP",
]


if __name__ == "__main__":
    app()
