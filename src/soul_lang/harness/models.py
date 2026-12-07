"""Harness 執行產物資料模型（Vibe Coding HTML 預覽頁與 Flux 生圖產物）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


class HarnessArtifact(BaseModel):
    """單次 Harness 能力執行的結構化產物記錄。"""

    artifact_id: str
    kind: Literal["html", "image"]
    title: str
    status: Literal["ready", "blocked_by_souls", "missing_api_key", "error"] = "ready"
    file_path: str | None = None
    preview_url: str | None = None
    mime_type: str = "text/html"
    code: str = ""
    prompt_used: str = ""
    provider: str = ""
    behavior_mode: str = "character"
    detail: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
