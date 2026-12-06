"""執行期狀態持久化模組（支援 `soul status`、`soul stop` 與 `soul chat` 跨指令查詢）。"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class RuntimeSnapshot(BaseModel):
    """持久化儲存於 `.soul_runtime/status.json` 的執行期狀態快照。"""

    state: str = "IDLE"
    project_name: str | None = None
    source_file: str | None = None
    output_dir: str | None = None
    report_path: str | None = None
    manifest_path: str | None = None
    assembled_characters: dict[str, dict[str, Any]] = Field(default_factory=dict)
    assembled_agents: dict[str, dict[str, Any]] = Field(default_factory=dict)
    model_providers: list[dict[str, Any]] = Field(default_factory=list)
    missing_resources: list[str] = Field(default_factory=list)
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RuntimeStateStore:
    """管理本機 `.soul_runtime/status.json` 狀態檔的讀寫。"""

    def __init__(self, workspace_root: str | Path | None = None) -> None:
        self.root = Path(workspace_root or Path.cwd()).resolve()
        self.state_dir = self.root / ".soul_runtime"
        self.status_file = self.state_dir / "status.json"

    def save(self, snapshot: RuntimeSnapshot) -> Path:
        """儲存最新執行期快照。"""
        self.state_dir.mkdir(parents=True, exist_ok=True)
        snapshot.updated_at = datetime.now(timezone.utc).isoformat()
        self.status_file.write_text(
            json.dumps(snapshot.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return self.status_file

    def load(self) -> RuntimeSnapshot | None:
        """讀取既有執行期快照；若尚未初始化則回傳 None。"""
        if not self.status_file.exists():
            return None
        try:
            data = json.loads(self.status_file.read_text(encoding="utf-8"))
            return RuntimeSnapshot.model_validate(data)
        except Exception:
            return None

    def mark_stopped(self) -> RuntimeSnapshot:
        """將執行期狀態更新為 STOPPED（供 `soul stop` 呼叫）。"""
        snap = self.load() or RuntimeSnapshot()
        snap.state = "STOPPED"
        self.save(snap)
        return snap
