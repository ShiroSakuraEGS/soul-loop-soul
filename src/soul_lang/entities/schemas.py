"""Soul Loop Soul v0.2 — Portable Soul Entity 核心資料模型（規格書第 3、4、5 節）。

將身份（Identity）、結構化人格（PersonalitySpec ≠ System Prompt）、知識、記憶、能力、
工具與部署環境徹底解耦，實現可在本機、雲端與實體裝置間遷移的 Portable Soul Entity。
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EntityType(str, Enum):
    """Soul Entity 類型（規格書第 5 節）。"""

    CHARACTER = "character"              # 以身份與互動為主
    AGENT = "agent"                      # 以目標與任務執行為主
    CHARACTER_AGENT = "character_agent"  # 兼具角色人格互動與 Agent 工具能力
    COMPOSITE = "composite"              # 由多個 Entity 組成的協作系統


class CreationMode(str, Enum):
    """三種統一入口的建角模式（規格書第 4 節）。"""

    AUTO = "auto"                # Mode A：全自動建角
    GUIDED = "guided"            # Mode B：分析後由使用者選擇
    GOAL_DRIVEN = "goal_driven"  # Mode C：使用者描述目標，系統匹配資源


class InferenceOrigin(str, Enum):
    """人格與能力推導三層次（絕不將推測當成已確認事實）。"""

    OBSERVED = "observed"          # 文件直接證實的內容
    INFERRED = "inferred"          # 根據資料夾推導出的可能特徵
    USER_DEFINED = "user_defined"  # 使用者明確覆寫或確認的特徵


class DeploymentTarget(str, Enum):
    """支援的三大執行部署環境。"""

    LOCAL = "local"
    CLOUD = "cloud"
    DEVICE = "device"


class EvidenceRef(BaseModel):
    """單條可追溯來源證據（連結至 Discovery 產出的 resource_id）。"""

    resource_id: str
    source_path: str
    location: str = "document"
    reason: str


class InferredAttribute(BaseModel):
    """具備來源證據、信心度與覆寫狀態的推導屬性（Evidence-Based Inference）。"""

    attribute: str
    value: Any
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[EvidenceRef] = Field(default_factory=list)
    inference_method: str = "rule_based"  # rule_based / llm_assisted / user_override
    origin: InferenceOrigin = InferenceOrigin.INFERRED
    user_confirmed: bool = False


class PersonalitySpec(BaseModel):
    """結構化人格定義（與特定模型 System Prompt 解耦，便於跨模型遷移）。"""

    traits: list[str] = Field(default_factory=list)
    speaking_style: list[str] = Field(default_factory=list)
    values: list[str] = Field(default_factory=list)
    confidence: dict[str, float] = Field(default_factory=dict)


class IdentitySpec(BaseModel):
    """AI 個體核心身份、外貌氣質與人格結構。"""

    role: str = "AI Character"
    language: str = "Traditional Chinese"
    style_archetype: str = ""
    appearance: str = ""
    generated_system_prompt: str = ""
    background: list[str] = Field(default_factory=list)
    values: list[str] = Field(default_factory=list)
    personality: PersonalitySpec = Field(default_factory=PersonalitySpec)


class CapabilitiesSpec(BaseModel):
    """個體能力宣告。"""

    conversation: bool = True
    knowledge_retrieval: bool = True
    research: bool = False
    tool_execution: bool = False
    embodied_actions: bool = False


class ModelSpec(BaseModel):
    """模型供應商抽象配置。"""

    provider: str = "auto"
    model_id: str | None = None
    fallback: bool = True


class KnowledgeSpec(BaseModel):
    """知識庫來源與索引路徑。"""

    sources: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    index: str = "knowledge/index"


class MemorySpec(BaseModel):
    """記憶政策配置。"""

    session: bool = True
    persistent: bool = True
    storage_path: str = "memory/memory.sqlite"


class RuntimeSpec(BaseModel):
    """執行環境與生命週期狀態。"""

    target: DeploymentTarget = DeploymentTarget.LOCAL
    state: str = "created"
    autonomy: str = "supervised"


class GovernanceSpec(BaseModel):
    """安全治理與權限配置摘要。"""

    permission_profile: str = "restricted"
    require_tool_approval: bool = True
    code_execution_enabled: bool = False
    allow_cloud_memory_sync: bool = False


class HarnessSpec(BaseModel):
    """AI 角色與代理的 Harness 擴展能力配置（可於 `.souls` 開放或關閉）。"""

    vibe_html: bool = True
    html_preview: bool = True
    image_gen: bool = True
    image_provider: str = "flux"
    behavior_mode: str = "auto"  # auto | character | agent


class SoulEntity(BaseModel):
    """Portable Soul Entity 核心物件（含身份、知識、記憶、安全治理與 Harness 能力）。"""

    entity_id: str
    schema_version: str = "0.2.0"
    name: str
    entity_type: EntityType = EntityType.CHARACTER
    identity: IdentitySpec = Field(default_factory=IdentitySpec)
    capabilities: CapabilitiesSpec = Field(default_factory=CapabilitiesSpec)
    harness: HarnessSpec = Field(default_factory=HarnessSpec)
    model: ModelSpec = Field(default_factory=ModelSpec)
    knowledge: KnowledgeSpec = Field(default_factory=KnowledgeSpec)
    memory: MemorySpec = Field(default_factory=MemorySpec)
    tools: list[dict[str, Any]] = Field(default_factory=list)
    runtime: RuntimeSpec = Field(default_factory=RuntimeSpec)
    governance: GovernanceSpec = Field(default_factory=GovernanceSpec)
    evidence_trail: list[InferredAttribute] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class CreationRequest(BaseModel):
    """三種建角模式（Auto / Guided / Goal-Driven）共用的統一輸入模型。"""

    workspace: str
    mode: CreationMode = CreationMode.AUTO
    user_goal: str | None = None
    preferred_entity_type: EntityType | None = None
    preferred_name: str | None = None
    deployment_target: DeploymentTarget = DeploymentTarget.LOCAL
    syntax_mode: str = "zh"  # zh / en / mixed
    user_preferences: dict[str, Any] = Field(default_factory=dict)


class UserReviewOverride(BaseModel):
    """保存使用者的明確修改與確認紀錄，避免重掃資料夾時覆蓋使用者設定。"""

    name: str | None = None
    entity_type: EntityType | None = None
    role: str | None = None
    language: str | None = None
    traits: list[str] | None = None
    speaking_style: list[str] | None = None
    values: list[str] | None = None
    enable_tool_execution: bool | None = None
    confirmed: bool = True
    notes: str = ""
    reviewed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class EntityManifest(BaseModel):
    """Assembly 產出的完整 Entity Manifest，清楚列明依賴、能力、缺件與可部署環境。"""

    manifest_version: str = "0.2.0"
    entity_id: str
    name: str
    entity_type: EntityType
    package_dir: str
    souls_file: str
    entity_file: str
    dependencies: dict[str, list[str]] = Field(default_factory=dict)
    capabilities: list[str] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    compatible_targets: list[str] = Field(default_factory=lambda: ["local", "cloud", "device"])
    approval_status: str = "AUTO_APPROVED"
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
