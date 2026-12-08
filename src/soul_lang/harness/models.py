"""Harness 執行產物資料模型（Vibe Coding HTML 預覽頁與 Flux 生圖產物）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

ActionMode = Literal["chat", "vibe_html", "image_gen"]


def normalize_action_mode(
    raw_action: str | None = None,
    *,
    use_vibe_html: bool = False,
    use_image_gen: bool = False,
) -> ActionMode:
    """將 CLI 與 Web 端傳入的動作模式正規化為嚴格三選一（`chat` / `vibe_html` / `image_gen`）。"""
    if raw_action is not None:
        norm = str(raw_action).strip().lower()
        if norm in ("vibe", "vibe_html", "vibecoding", "html", "/vibe"):
            return "vibe_html"
        if norm in ("image", "image_gen", "flux", "draw", "生圖", "/image"):
            return "image_gen"
        return "chat"
    if use_vibe_html:
        return "vibe_html"
    if use_image_gen:
        return "image_gen"
    return "chat"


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
