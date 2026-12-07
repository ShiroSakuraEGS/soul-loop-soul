"""Soul Loop Soul — 科幻 × 奇幻（Cyber-Arcane）終端視覺主題引擎。

專為 Windows CMD / PowerShell / Windows Terminal 最佳化：
- 自動嘗試啟用 Windows VT100 ANSI 色彩模式，讓傳統 cmd.exe 也能顯示高質感漸層與邊框。
- 採用純淨 Unicode 框線與星辰符文（✦ ◈ ⟡ ▸），避免在不同終端字型破版。
- 在 `--json` 或非互動管線模式下自動收斂裝飾，絕不干擾機器解析輸出。
"""

from __future__ import annotations

import os
import sys
from contextlib import nullcontext
from typing import Any

from rich import box
from rich.align import Align
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text
from rich.theme import Theme


def _enable_windows_ansi() -> None:
    """在 Windows CMD / PowerShell 啟用虛擬終端 ANSI 序列（失敗時靜默忽略）。"""
    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        for handle_id in (-11, -12):  # STD_OUTPUT_HANDLE, STD_ERROR_HANDLE
            handle = kernel32.GetStdHandle(handle_id)
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


_enable_windows_ansi()

# 科幻 × 奇幻統一色票（星穹電光青 × 秘法星紫 × 煉金鎏金 × 翡翠靈光）
SOUL_THEME = Theme(
    {
        "soul.cyan": "bold #38bdf8",
        "soul.purple": "bold #a78bfa",
        "soul.gold": "bold #fbbf24",
        "soul.emerald": "bold #34d399",
        "soul.crimson": "bold #fb7185",
        "soul.dim": "#7c8db5",
        "soul.text": "#e2e8f0",
    }
)

soul_console = Console(theme=SOUL_THEME, highlight=False)

_PALETTE_BORDERS: dict[str, tuple[str, str, str]] = {
    # (border_style, title_color, glyph)
    "arcane": ("#a78bfa", "bold #38bdf8", "✦"),
    "cyber": ("#38bdf8", "bold #a78bfa", "◈"),
    "emerald": ("#34d399", "bold #fbbf24", "✧"),
    "gold": ("#fbbf24", "bold #fbbf24", "⟡"),
    "crimson": ("#fb7185", "bold #fb7185", "✖"),
}


def _gradient_text(text: str, colors: tuple[str, ...]) -> Text:
    """將單行文字套用平滑科幻漸層色。"""
    styled = Text()
    if not text:
        return styled
    n = max(1, len(text) - 1)
    max_idx = len(colors) - 1
    for i, ch in enumerate(text):
        color = colors[int(round((i / n) * max_idx))]
        styled.append(ch, style=f"bold {color}")
    return styled


def render_soul_banner(version: str = "", *, compact: bool = False) -> None:
    """顯示科幻 × 奇幻風格的星穹降靈啟動橫幅。"""
    grad = ("#38bdf8", "#60a5fa", "#818cf8", "#a78bfa", "#c084fc", "#f472b6")

    if compact:
        line = Text()
        line.append("  ✦ ", style="bold #fbbf24")
        line.append_text(_gradient_text("SOUL LOOP SOUL", grad))
        line.append("  ◈  ", style="bold #38bdf8")
        line.append("自循環降靈", style="bold #a78bfa")
        if version:
            line.append(f"  [{version}]", style="#7c8db5")
        line.append("  ✦", style="bold #fbbf24")
        soul_console.print(Rule(line, style="#4c5d94", characters="═"))
        return

    art_lines = [
        "   ╔═══════════════════════════════════════════════════════════════╗",
        "   ║   ✦   ◈   S O U L   L O O P   S O U L   ◈   ✦                 ║",
        "   ║          ── ⟡  自  循  環  降  靈  核  心  ⟡ ──               ║",
        "   ╚═══════════════════════════════════════════════════════════════╝",
    ]
    body = Text(justify="center")
    for idx, raw in enumerate(art_lines):
        if idx in (1, 2):
            body.append_text(_gradient_text(raw, grad))
        else:
            body.append(raw, style="#6366f1")
        body.append("\n")

    sub = Text(justify="center")
    sub.append("  ◈ 讓創造力擁有靈魂，讓智能擁有可能。", style="bold #38bdf8")
    sub.append(" · ", style="#7c8db5")
    sub.append("Giving Creativity a Soul. Giving Intelligence Possibilities.", style="bold #fbbf24")
    if version:
        sub.append(f" · v{version}", style="#94a3b8")
    sub.append(" ◈", style="bold #a78bfa")
    body.append_text(sub)

    panel = Panel(
        Align.center(body),
        box=box.DOUBLE_EDGE,
        border_style="#818cf8",
        padding=(0, 2),
        subtitle="[#7c8db5]✦ SAFE-BY-DEFAULT · ADAPTIVE · SELF-LOOP RUNTIME ✦[/#7c8db5]",
    )
    soul_console.print(panel)


def arcane_panel(
    content: str | Any,
    *,
    title: str,
    subtitle: str = "",
    tone: str = "arcane",
) -> Panel:
    """建立統一的科幻 × 奇幻雙線光框面板。"""
    border, title_style, glyph = _PALETTE_BORDERS.get(tone, _PALETTE_BORDERS["arcane"])
    formatted_title = f"[{title_style}]{glyph} {title} {glyph}[/{title_style}]"
    formatted_sub = f"[#7c8db5]{subtitle}[/#7c8db5]" if subtitle else None
    return Panel(
        content,
        title=formatted_title,
        subtitle=formatted_sub,
        border_style=border,
        box=box.DOUBLE_EDGE,
        padding=(1, 2),
    )


def arcane_table(title: str) -> Table:
    """建立科幻 × 奇幻風格的星穹表格。"""
    return Table(
        title=f"[bold #38bdf8]◈ {title} ◈[/bold #38bdf8]",
        box=box.HEAVY_EDGE,
        border_style="#6366f1",
        header_style="bold #fbbf24",
        row_styles=["none", "dim"],
        show_lines=False,
    )


def arcane_rule(title: str) -> None:
    """輸出星穹分隔光束。"""
    soul_console.print(Rule(f"[bold #a78bfa]✦ {title} ✦[/bold #a78bfa]", style="#38bdf8", characters="─"))


def arcane_status(message: str):
    """在互動終端顯示科幻降靈光環動畫；非 TTY（測試／管線）時靜默不干擾輸出。"""
    if not sys.stdout.isatty():
        return nullcontext()
    return soul_console.status(f"[bold #38bdf8]✦ {message}[/bold #38bdf8]", spinner="dots12", spinner_style="#a78bfa")
