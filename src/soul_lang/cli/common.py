"""Soul Loop Soul CLI 共用基礎設施：三語風格指令分派器（英文／中文／精靈語）、錯誤處理與安全警示。"""

from __future__ import annotations

import sys
from pathlib import Path

import click
import typer
from typer.core import TyperGroup

# 確保在非 UTF-8 語系的 Windows 主控台（如英文 Windows cp1252）也能安全輸出繁體中文、表格與精靈語符文
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

from soul_lang.cli_theme import arcane_panel, soul_console
from soul_lang.errors import SoulError
from soul_lang.security.secrets import SecretManager, scan_workspace_secret_files
from soul_lang.security.vault import SoulKeyVault

console = soul_console

# 頂層核心指令之三語風格對照表：
# 英文主指令 -> (中文風格別名清單, 精靈語符文別名清單, 向下相容英文別名清單)
ROOT_COMMAND_DIALECTS: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "summon": (("召喚", "開啟"), ("⟡ᚲ",), ("open",)),
    "descend": (("降臨", "工坊"), ("☽ᚹ",), ("web",)),
    "commune": (("通靈", "對話"), ("☽ᚳ",), ("chat",)),
    "rewrite": (("改寫", "重塑", "塑魂"), ("⚘ᛖ",), ("design",)),
    "judge": (("審判",), ("⚖ᛃ",), ()),
    "seal": (("封印", "秘鑰"), ("⛨ᚲ",), ("key",)),
    "manifest": (("現世", "具現", "部署"), ("⟐ᛞ",), ("deploy",)),
    "ascend": (("升階", "演進", "升級"), ("✧ᚢ",), ("upgrade",)),
    "transmute": (("轉換", "轉譯"), ("⇌ᛏ",), ("transpile",)),
    "revert": (("反轉", "逆轉"), ("↺ᛉ",), ()),
    "loop": (("自循環", "儀式", "運行"), ("∞ᚱ",), ("run",)),
    "adapt": (("自適應", "探索"), ("⌖ᛞ",), ("discover",)),
    "authority": (("權能", "連結"), ("⛓ᛘ",), ("mcp",)),
    "verify": (("校驗", "解析"), ("✓ᛈ",), ("parse",)),
    "pulse": (("脈象", "狀態"), ("◈ᛊ",), ("status",)),
    "banish": (("歸寂", "停止"), ("⏹ᛊ",), ("stop",)),
    "epoch": (("紀元", "版本"), ("✧ᚹ",), ("version",)),
}

# `soul seal`（封印 / key）子指令群之三語風格對照表
KEY_COMMAND_DIALECTS: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "set": (("鑄鑰", "設定"), ("⊕ᚲ",), ("inscribe",)),
    "unlock": (("解封", "解鎖"), ("☽ᚲ",), ("unseal",)),
    "list": (("清冊", "清單"), ("▤ᚲ",), ("ledger",)),
    "remove": (("銷毀", "移除"), ("⊘ᚲ",), ("purge",)),
    "rotate": (("換印", "輪換"), ("⇌ᚲ",), ("rekey",)),
}


def _build_alias_lookup(spec: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]]) -> dict[str, str]:
    """將三語風格對照表展開為「別名 → 英文主指令」查詢字典。"""
    lookup: dict[str, str] = {}
    for canonical, (zh_aliases, elvish_aliases, compat_aliases) in spec.items():
        lookup[canonical.lower()] = canonical
        for alias in (*zh_aliases, *elvish_aliases, *compat_aliases):
            lookup[alias.strip()] = canonical
            lookup[alias.strip().lower()] = canonical
    return lookup


ROOT_ALIAS_MAP: dict[str, str] = _build_alias_lookup(ROOT_COMMAND_DIALECTS)
KEY_ALIAS_MAP: dict[str, str] = _build_alias_lookup(KEY_COMMAND_DIALECTS)


class RootTriDialectGroup(TyperGroup):
    """支援酷炫英文／中文風格名／精靈語符文／舊指令相容四路自動分派的主指令群。"""

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        ctx.meta["raw_args"] = list(args)
        return super().parse_args(ctx, args)

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        cmd = super().get_command(ctx, cmd_name)
        if cmd is not None:
            return cmd
        canonical = ROOT_ALIAS_MAP.get(cmd_name) or ROOT_ALIAS_MAP.get(cmd_name.lower())
        if canonical:
            return super().get_command(ctx, canonical)
        return None


class KeyTriDialectGroup(TyperGroup):
    """支援英文／中文風格名／精靈語符文自動分派的 `soul seal`（封印）子指令群。"""

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        cmd = super().get_command(ctx, cmd_name)
        if cmd is not None:
            return cmd
        canonical = KEY_ALIAS_MAP.get(cmd_name) or KEY_ALIAS_MAP.get(cmd_name.lower())
        if canonical:
            return super().get_command(ctx, canonical)
        return None


def handle_soul_error(exc: SoulError) -> None:
    """以科幻×奇幻警示光框呈現標準 S001–S020 錯誤資訊並以非零結束碼離開。"""
    console.print(arcane_panel(exc.detail.format_human(), title=f"Soul 錯誤 {exc.code.value}", tone="crimson"))
    raise typer.Exit(code=1)


def warn_secret_files_if_any(workspace: str | Path, *, context_label: str = "專案資料夾") -> None:
    """若專案資料夾內殘留疑似明文 API 金鑰檔案，統一印出安全警示並引導改用 `soul seal set`（`soul 封印 鑄鑰`）。"""
    leaked_files = scan_workspace_secret_files(workspace)
    if not leaked_files:
        return
    console.print(
        arcane_panel(
            f"在{context_label}偵測到疑似含明文 API 金鑰檔案（系統不會打包或暴露給訪客，但強烈建議移出資料夾）：\n"
            + "\n".join(f"  • `{sf}`" for sf in leaked_files[:8])
            + "\n\n建議改用 `soul seal set gemini`（或 `soul 封印 鑄鑰 gemini`）將金鑰封印於 `~/.soul/keys.enc`。",
            title="⚠ 安全警示：偵測到明文金鑰檔案",
            tone="crimson",
        )
    )


def prompt_unlock_vault_into(sm: SecretManager, *, vault_path: Path | None = None) -> dict[str, str]:
    """統一互動解鎖本機秘鑰庫並將明文金鑰僅載入行程記憶體，回傳遮罩摘要。"""
    vault = SoulKeyVault(vault_path=vault_path)
    pw = typer.prompt("請輸入秘鑰庫解鎖密碼", hide_input=True)
    try:
        unlocked_map = sm.load_from_vault(vault, pw)
        vault.clear_memory()
    except SoulError as exc:
        handle_soul_error(exc)
        return {}

    console.print(
        f"[soul.cyan]✦ 秘鑰解鎖成功（已載入記憶體 {len(unlocked_map)} 組："
        + "、".join(f"{k}={v}" for k, v in sorted(unlocked_map.items()))
        + "）[/soul.cyan]"
    )
    return unlocked_map


def ensure_pkg_dir(target: Path | str) -> Path | None:
    """嘗試從輸入路徑解析 `.soul_package` 目錄（含 `entity.json`）。"""
    candidate = Path(target)
    if (candidate / "entity.json").exists():
        return candidate.resolve()
    if (candidate / ".soul_package" / "entity.json").exists():
        return (candidate / ".soul_package").resolve()
    return None
