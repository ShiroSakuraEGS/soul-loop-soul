"""PyInstaller 獨立執行檔（soul.exe）啟動入口。

確保在 Windows 主控台環境中強制啟用 UTF-8 輸出，避免繁體中文與表格框線出現亂碼。
"""

from __future__ import annotations

import os
import sys


def main() -> None:
    """配置編碼後啟動 Soul Loop Soul CLI。"""
    os.environ.setdefault("PYTHONUTF8", "1")
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    from soul_lang.cli import app

    app()


if __name__ == "__main__":
    main()
