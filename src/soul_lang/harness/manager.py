"""Soul Harness 統一閘道管理器（嚴格遵守 `.souls` 開放／關閉政策與單次對話切換）。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

from soul_lang.entities.schemas import EntityType, SoulEntity
from soul_lang.harness.flux_image import FluxImageEngine
from soul_lang.harness.models import HarnessArtifact
from soul_lang.harness.vibe_html import VibeHtmlEngine
from soul_lang.models_engine.base import BaseModelAdapter
from soul_lang.security.secrets import SecretManager

_SAFE_ARTIFACT_ID_RE = re.compile(r"^[a-zA-Z0-9_\-]+$")


class SoulHarnessManager:
    """協調 Vibe Coding HTML 與 Flux 生圖能力，並強制執行 `.souls` 開關政策。"""

    def __init__(
        self,
        package_dir: Path,
        *,
        secret_manager: SecretManager | None = None,
        flux_invoker: Callable[[str, str], tuple[bytes, str]] | None = None,
    ) -> None:
        self.package_dir = package_dir.resolve()
        self.artifacts_dir = self.package_dir / "artifacts"
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.vibe_html = VibeHtmlEngine(self.artifacts_dir)
        self.flux_image = FluxImageEngine(
            self.artifacts_dir,
            secret_manager=secret_manager,
            custom_invoker=flux_invoker,
        )

    @staticmethod
    def resolve_behavior_mode(entity: SoulEntity, requested_mode: str | None = None) -> str:
        """決定本輪行為模式：`character`（有個性）或 `agent`（嚴格依資料）。"""
        if requested_mode and requested_mode.lower() in ("character", "agent"):
            return requested_mode.lower()
        cfg = (entity.harness.behavior_mode or "auto").lower()
        if cfg in ("character", "agent"):
            return cfg
        return "agent" if entity.entity_type == EntityType.AGENT else "character"

    def run_for_turn(
        self,
        entity: SoulEntity,
        user_message: str,
        knowledge_hits: list[dict[str, str]],
        *,
        use_vibe_html: bool = False,
        use_image_gen: bool = False,
        behavior_mode: str = "character",
        adapter: BaseModelAdapter | None = None,
    ) -> list[HarnessArtifact]:
        """依本輪開關與 `.souls` 政策執行對應的 Harness 能力並回傳產物列表。"""
        artifacts: list[HarnessArtifact] = []

        if use_vibe_html:
            if not entity.harness.vibe_html:
                artifacts.append(
                    HarnessArtifact(
                        artifact_id="blocked_vibe_html",
                        kind="html",
                        title="Vibe Coding HTML 未開放",
                        status="blocked_by_souls",
                        behavior_mode=behavior_mode,
                        detail="此專案的 `.souls` 設定已關閉 Vibe Coding HTML 能力（`vibe_html = false` / `網頁創作 = 否`）。",
                    )
                )
            else:
                artifacts.append(
                    self.vibe_html.generate(
                        entity,
                        user_message,
                        knowledge_hits,
                        behavior_mode=behavior_mode,
                        adapter=adapter,
                    )
                )

        if use_image_gen:
            if not entity.harness.image_gen:
                artifacts.append(
                    HarnessArtifact(
                        artifact_id="blocked_flux_image",
                        kind="image",
                        title="Flux 生圖未開放",
                        status="blocked_by_souls",
                        provider="flux",
                        behavior_mode=behavior_mode,
                        detail="此專案的 `.souls` 設定已關閉 Flux 生圖能力（`image_gen = false` / `生圖 = 否`）。",
                    )
                )
            else:
                artifacts.append(
                    self.flux_image.generate(
                        entity,
                        user_message,
                        knowledge_hits,
                        behavior_mode=behavior_mode,
                        adapter=adapter,
                    )
                )

        return artifacts

    def resolve_artifact_file(self, artifact_id: str) -> tuple[Path, str] | None:
        """安全解析 `artifact_id` 對應的本機檔案路徑與 MIME 類型（防範路徑穿越）。"""
        if not _SAFE_ARTIFACT_ID_RE.match(artifact_id):
            return None

        html_candidate = self.artifacts_dir / "html" / f"{artifact_id}.html"
        if html_candidate.is_file():
            return html_candidate, "text/html; charset=utf-8"

        for ext, mime in ((".png", "image/png"), (".jpg", "image/jpeg"), (".webp", "image/webp")):
            img_candidate = self.artifacts_dir / "images" / f"{artifact_id}{ext}"
            if img_candidate.is_file():
                return img_candidate, mime

        return None
