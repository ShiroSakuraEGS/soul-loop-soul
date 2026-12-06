"""資源分類與整理引擎資料模型（規格書第 8 節）。"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


class ClassificationEntry(BaseModel):
    """單一資源的分類整理與完整性驗證紀錄。"""

    resource_id: str
    source_path: str
    relative_path: str
    assigned_category: str
    destination_path: str | None = None
    action: str  # COPIED / REDACTED_COPY / UNCLASSIFIED_COPY / SKIPPED_SECRET
    confidence: float
    confidence_level: str
    classification_basis: list[str] = Field(default_factory=list)
    assigned_topic: str | None = None
    topic_confidence: float | None = None
    human_confirmed: bool = False
    verified_integrity: bool = False
    notes: str = ""


class OrganizationResult(BaseModel):
    """整個 Safe-by-Default 分類整理作業的產出結果。"""

    source_root: str
    output_root: str
    organized_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    mode: str = "SAFE_COPY_AND_VERIFY"
    total_entries: int = 0
    verified_count: int = 0
    unclassified_count: int = 0
    secret_protected_count: int = 0
    entries: list[ClassificationEntry] = Field(default_factory=list)
    manifest_path: str | None = None
    report_path: str | None = None
