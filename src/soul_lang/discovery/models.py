"""資源探索引擎資料模型定義（規格書第 6 節）。"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ResourceCategory(str, Enum):
    """Soul Loop Soul 0.1 標準 AI 資源分類。"""

    MODEL = "MODEL"
    API = "API"
    MCP = "MCP"
    SYSTEM_PROMPT = "SYSTEM_PROMPT"
    CHARACTER = "CHARACTER"
    AGENT = "AGENT"
    KNOWLEDGE = "KNOWLEDGE"
    MEMORY = "MEMORY"
    CODE = "CODE"
    WORKFLOW = "WORKFLOW"
    UNKNOWN = "UNKNOWN"


class ConfidenceLevel(str, Enum):
    """資源識別可信度分級（對應規格書第 8.2 節分類規則）。"""

    CONFIRMED = "CONFIRMED"            # >= 0.85：已確認資源
    HIGH_CONFIDENCE = "HIGH_CONFIDENCE"  # 0.65 - 0.84：高可信度推測資源
    LOW_CONFIDENCE = "LOW_CONFIDENCE"    # < 0.65：低可信度，建議放入 unclassified/


class ResourceItem(BaseModel):
    """單一探索到的資源項目及其完整識別證據。"""

    resource_id: str
    path: str
    relative_path: str
    file_name: str
    extension: str
    detected_format: str
    mime_type: str
    size_bytes: int
    sha256: str
    modified_at: str

    # 識別與分類結果
    category: ResourceCategory = ResourceCategory.UNKNOWN
    secondary_categories: list[ResourceCategory] = Field(default_factory=list)
    confidence: float = 0.0
    confidence_level: ConfidenceLevel = ConfidenceLevel.LOW_CONFIDENCE
    evidence: list[str] = Field(default_factory=list)
    purpose_summary: str = ""
    inferred_by_llm: bool = False
    human_confirmed: bool = False

    # 安全性標記（Safe by Default；v0.2 明確要求所有外部檔案預設標記為 untrusted）
    trust_level: str = "untrusted"
    has_secrets: bool = False
    secret_types: list[str] = Field(default_factory=list)
    untrusted_executable: bool = False
    prompt_injection_risk: bool = False
    injection_patterns: list[str] = Field(default_factory=list)

    # 額外提取的結構化屬性（不含明文機密）
    metadata: dict[str, Any] = Field(default_factory=dict)


class RelationshipEdge(BaseModel):
    """兩個資源之間的關聯推導邊（附可信度與來源證據，不將推測當成已確認事實）。"""

    source_id: str
    source_path: str
    target_id: str
    target_path: str
    relation_type: str  # EXPLICIT_REFERENCE / SHARED_ENTITY / CO_LOCATED_BUNDLE
    confidence: float
    is_inferred: bool = True
    evidence: str


class DuplicateGroup(BaseModel):
    """內容完全相同（SHA-256 一致）的重複檔案群組。"""

    sha256: str
    paths: list[str] = Field(default_factory=list)


class DiscoveryInventory(BaseModel):
    """整個資料夾探索完成後的結構化資源清單。"""

    root_path: str
    scanned_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    total_files: int = 0
    resources: list[ResourceItem] = Field(default_factory=list)
    relationships: list[RelationshipEdge] = Field(default_factory=list)
    duplicates: list[DuplicateGroup] = Field(default_factory=list)
    category_counts: dict[str, int] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
