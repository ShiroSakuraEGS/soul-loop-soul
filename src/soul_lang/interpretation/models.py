"""Soul Interpretation 資料模型（規格書 Phase 02）。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from soul_lang.entities.schemas import (
    CapabilitiesSpec,
    EntityType,
    InferredAttribute,
    PersonalitySpec,
    UserReviewOverride,
)


class InterpretationResult(BaseModel):
    """對資料夾執行五大分析器後的可追溯推導報告（附證據與待確認問題）。"""

    workspace: str
    candidate_name: str
    candidate_role: str
    candidate_entity_type: EntityType
    language: str = "Traditional Chinese"
    background_points: list[str] = Field(default_factory=list)
    personality: PersonalitySpec = Field(default_factory=PersonalitySpec)
    knowledge_domains: list[str] = Field(default_factory=list)
    capabilities: CapabilitiesSpec = Field(default_factory=CapabilitiesSpec)
    detected_tools: list[dict[str, Any]] = Field(default_factory=list)
    detected_device_manifest: dict[str, Any] | None = None
    observed_prompt_excerpt: str | None = None

    # 每一項可追溯推導（保留 Observed / Inferred / User-defined 來源）
    attributes: list[InferredAttribute] = Field(default_factory=list)
    # 需由使用者確認的澄清問題清單
    questions_for_user: list[str] = Field(default_factory=list)
    # 原始推導快照（套用 UserReviewOverride 後仍完整保存，避免重掃遺失）
    original_inference_snapshot: dict[str, Any] = Field(default_factory=dict)
    applied_override: UserReviewOverride | None = None
