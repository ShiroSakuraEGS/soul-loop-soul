"""資料轉換引擎資料模型（規格書第 7 節）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class ConversionRecord(BaseModel):
    """單一檔案的轉換紀錄與中繼資料（符合規格書 7.3 節十項原則）。"""

    source_path: str
    relative_path: str
    detected_format: str
    status: str  # SUCCESS / FAILED / SKIPPED
    parser_used: str
    converted_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    original_copy_path: str | None = None
    converted_path: str | None = None
    metadata_path: str | None = None
    title: str = ""
    headings: list[str] = Field(default_factory=list)
    page_count: int | None = None
    word_count: int = 0
    secrets_redacted: bool = False
    error_code: str | None = None
    error_message: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class ConversionSummary(BaseModel):
    """整批文件轉換任務的彙總結果與索引檔案位置。"""

    source_root: str
    output_root: str
    converted_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    total_processed: int = 0
    succeeded: int = 0
    failed: int = 0
    skipped: int = 0
    records: list[ConversionRecord] = Field(default_factory=list)
    document_index_path: str | None = None
    knowledge_index_path: str | None = None
