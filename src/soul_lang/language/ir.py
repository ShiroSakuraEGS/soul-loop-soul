"""Soul Loop Soul 0.1 規範化內部語義表示（Canonical IR，規格書第 4.3 節）。

無論使用者以中文、英文或中英混合語法撰寫 `.souls` 檔案，
解析與編譯後皆會統一映射為本模組定義的 Canonical IR 節點。
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, Field


class BaseIROp(BaseModel):
    """所有 Canonical IR 操作節點的基底類別。"""

    source_line: int = 1


class DiscoverOp(BaseIROp):
    """探索資料夾內資源（DISCOVER）。"""

    operation: Literal["DISCOVER"] = "DISCOVER"
    target: str


class IdentifyOp(BaseIROp):
    """識別指定類型的 AI 資源（IDENTIFY）。"""

    operation: Literal["IDENTIFY"] = "IDENTIFY"
    targets: list[str] = Field(default_factory=list)


class AnalyzeOp(BaseIROp):
    """分析資源用途與彼此關聯（ANALYZE / UNDERSTAND）。"""

    operation: Literal["ANALYZE"] = "ANALYZE"
    mode: str = "RELATIONSHIPS"
    target: str | None = None


class GenerateReportOp(BaseIROp):
    """產出結構化資源報告（GENERATE RESOURCE_REPORT）。"""

    operation: Literal["GENERATE_REPORT"] = "GENERATE_REPORT"
    report_type: str = "RESOURCE_REPORT"


class ConvertOp(BaseIROp):
    """將多格式文件轉換為 AI 友善格式（CONVERT / TRANSFORM）。"""

    operation: Literal["CONVERT"] = "CONVERT"
    target: str = "ALL_SUPPORTED"
    target_mode: str = "AI_READABLE"
    output_format: str = "MARKDOWN"
    create_artifacts: list[str] = Field(default_factory=list)
    preserve_original: bool = True


class OrganizeOp(BaseIROp):
    """對識別後資源進行分類與安全整理（ORGANIZE / CLASSIFY）。"""

    operation: Literal["ORGANIZE"] = "ORGANIZE"
    target: str = "ALL_RESOURCES"
    categories: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    unknown_target: str = "./unclassified"
    output_dir: str | None = None
    safe_copy_only: bool = True


class CharacterDefineOp(BaseIROp):
    """定義或召喚 AI 虛擬角色（CHARACTER / CREATE CHARACTER）。"""

    operation: Literal["CHARACTER_DEFINE"] = "CHARACTER_DEFINE"
    name: str
    identity: dict[str, Any] = Field(default_factory=dict)
    personality: dict[str, Any] = Field(default_factory=dict)
    language: str | None = None
    background_source: str | None = None
    system_prompt_source: str | None = None
    knowledge_source: str | None = None
    memory: dict[str, Any] = Field(default_factory=dict)
    model: dict[str, Any] = Field(default_factory=dict)
    interface: dict[str, Any] = Field(default_factory=dict)
    use_discovered: list[str] = Field(default_factory=list)


class AgentDefineOp(BaseIROp):
    """定義 AI Agent 或多 Agent 協作團隊（AGENT / CREATE AGENT）。"""

    operation: Literal["AGENT_DEFINE"] = "AGENT_DEFINE"
    name: str
    goal: str | None = None
    model: dict[str, Any] = Field(default_factory=dict)
    capabilities: list[str] = Field(default_factory=list)
    knowledge_source: str | None = None
    tools: list[dict[str, Any]] = Field(default_factory=list)
    memory: dict[str, Any] = Field(default_factory=dict)
    permissions: dict[str, Any] = Field(default_factory=dict)
    members: list[str] = Field(default_factory=list)
    workflow: dict[str, list[str]] = Field(default_factory=dict)
    output: str | None = None


class ModelDefineOp(BaseIROp):
    """定義模型與供應商抽象配置（MODEL）。"""

    operation: Literal["MODEL_DEFINE"] = "MODEL_DEFINE"
    name: str
    provider: str = "AUTO"
    model_type: str = "LANGUAGE_MODEL"
    selection: dict[str, Any] = Field(default_factory=dict)


class ConnectOp(BaseIROp):
    """連接模型、API 或 MCP 外部服務（CONNECT）。"""

    operation: Literal["CONNECT"] = "CONNECT"
    resource_type: str  # MODELS / APIS / MCP_SERVERS / API / MCP
    name: str | None = None
    endpoint: str | None = None
    auth_secret: str | None = None
    method: str | None = None
    source: str | None = None
    permissions: dict[str, Any] = Field(default_factory=dict)


class MemoryDefineOp(BaseIROp):
    """定義記憶引擎配置（MEMORY）。"""

    operation: Literal["MEMORY_DEFINE"] = "MEMORY_DEFINE"
    name: str
    enabled: bool = True
    types: list[str] = Field(default_factory=list)
    storage: str = "LOCAL"
    retention: str = "USER_DEFINED"


class KnowledgeDefineOp(BaseIROp):
    """定義知識引擎配置（KNOWLEDGE）。"""

    operation: Literal["KNOWLEDGE_DEFINE"] = "KNOWLEDGE_DEFINE"
    name: str
    source: str | None = None
    process: list[str] = Field(default_factory=list)
    search: list[str] = Field(default_factory=list)


class ResourceConfigOp(BaseIROp):
    """宣告運算資源調度上限與策略（RESOURCE）。"""

    operation: Literal["RESOURCE_CONFIG"] = "RESOURCE_CONFIG"
    cpu: str = "AUTO"
    gpu: str = "AUTO"
    memory_max: str | None = None
    model: str = "AUTO"
    strategy: str = "BALANCED"


class AssembleOp(BaseIROp):
    """執行角色或 Agent 架構組裝（ASSEMBLE）。"""

    operation: Literal["ASSEMBLE"] = "ASSEMBLE"
    target_type: str = "CHARACTER"
    name: str | None = None


class VerifyOp(BaseIROp):
    """驗證角色、模型、知識庫或權限狀態（VERIFY）。"""

    operation: Literal["VERIFY"] = "VERIFY"
    target: str


class OpenChatOp(BaseIROp):
    """啟動內建聊天介面（OPEN CHAT）。"""

    operation: Literal["OPEN_CHAT"] = "OPEN_CHAT"
    target: str = "DEFAULT"
    mode: str = "CHARACTER"
    display: list[str] = Field(default_factory=list)


class ControlOp(BaseIROp):
    """流程控制指令（PAUSE / STOP / RELEASE）。"""

    operation: Literal["CONTROL"] = "CONTROL"
    action: Literal["PAUSE", "STOP", "RELEASE"]


class LoopOp(BaseIROp):
    """自循環執行區塊（LOOP），包含安全終止限制條件。"""

    operation: Literal["LOOP"] = "LOOP"
    name: str | None = None
    operations: list[IROperation] = Field(default_factory=list)
    max_cycles: int = 1
    max_errors: int = 3


# ---------------------------------------------------------------------------
# v0.2 Folder-to-Soul 新增 Canonical IR 操作節點（SPEC_0.2 第 7 節）
# ---------------------------------------------------------------------------


class CreateSoulOp(BaseIROp):
    """從指定資料夾啟動 Folder-to-Soul 建角流程（CREATE SOUL FROM）。"""

    operation: Literal["CREATE_SOUL"] = "CREATE_SOUL"
    source_folder: str


class CreationModeOp(BaseIROp):
    """指定三種建角模式之一（AUTO / GUIDED / GOAL_DRIVEN）。"""

    operation: Literal["CREATION_MODE"] = "CREATION_MODE"
    mode: str = "AUTO"


class UserGoalOp(BaseIROp):
    """使用者描述的建角或代理核心目標（GOAL）。"""

    operation: Literal["USER_GOAL"] = "USER_GOAL"
    goal: str


class InterpretOp(BaseIROp):
    """指定 Evidence-Based Interpretation 分析維度（INTERPRET）。"""

    operation: Literal["INTERPRET_SOUL"] = "INTERPRET_SOUL"
    dimensions: list[str] = Field(default_factory=list)


class ReviewPolicyOp(BaseIROp):
    """指定推導結果的使用者審閱與覆寫規則（REVIEW）。"""

    operation: Literal["REVIEW_INFERENCE"] = "REVIEW_INFERENCE"
    require_user_confirmation: bool = True
    show_evidence: bool = True
    allow_override: bool = True


class DeployOp(BaseIROp):
    """宣告 Soul Entity 部署目標環境（LOCAL / CLOUD / DEVICE）。"""

    operation: Literal["DEPLOY_ENTITY"] = "DEPLOY_ENTITY"
    target: str = "LOCAL"
    options: dict[str, Any] = Field(default_factory=dict)


class SecurityProfileOp(BaseIROp):
    """宣告安全治理設定（FILE_ACCESS / EXTERNAL_TOOLS / CODE_EXECUTION）。"""

    operation: Literal["SECURITY_PROFILE"] = "SECURITY_PROFILE"
    file_access: str = "READ_ONLY"
    external_tools: str = "REQUIRE_APPROVAL"
    code_execution: str = "DISABLED"
    extra: dict[str, Any] = Field(default_factory=dict)


class HarnessConfigOp(BaseIROp):
    """宣告 AI 角色與代理的 Harness 能力開關（Vibe Coding HTML / Flux 生圖 / 角色或代理行為模式）。"""

    operation: Literal["HARNESS_CONFIG"] = "HARNESS_CONFIG"
    vibe_html: bool = True
    html_preview: bool = True
    image_gen: bool = True
    image_provider: str = "FLUX"
    behavior_mode: str = "AUTO"
    extra: dict[str, Any] = Field(default_factory=dict)


class EducationProfileOp(BaseIROp):
    """宣告 0.3.2 教育特化角色設定（年級、鎖定狀態與鎖定設定檔）。"""

    operation: Literal["EDUCATION_PROFILE"] = "EDUCATION_PROFILE"
    profile: str = "EDU"
    grade_level: str = "JUNIOR_HIGH"
    locked: bool = True
    persona_file: str = "00_角色設定.md"
    extra: dict[str, Any] = Field(default_factory=dict)


class SharePolicyOp(BaseIROp):
    """宣告 0.3.2 臨時分享結界策略（時效、課堂代碼、訪客限流）。"""

    operation: Literal["SHARE_POLICY"] = "SHARE_POLICY"
    enabled: bool = False
    expire: str = "2h"
    require_code: bool = False
    max_per_guest: int = 30
    global_rpm: int = 30
    extra: dict[str, Any] = Field(default_factory=dict)


class JudgmentPolicyOp(BaseIROp):
    """宣告 0.3.5 AI 安全審判規範策略（D1–D8 八維審判與 01_審判規範.md）。"""

    operation: Literal["JUDGMENT_POLICY"] = "JUDGMENT_POLICY"
    enabled: bool = True
    norm_file: str = "01_審判規範.md"
    require_pass: bool = False
    min_score: int = 70
    extra: dict[str, Any] = Field(default_factory=dict)


IROperation = Annotated[
    Union[
        DiscoverOp,
        IdentifyOp,
        AnalyzeOp,
        GenerateReportOp,
        ConvertOp,
        OrganizeOp,
        CharacterDefineOp,
        AgentDefineOp,
        ModelDefineOp,
        ConnectOp,
        MemoryDefineOp,
        KnowledgeDefineOp,
        ResourceConfigOp,
        AssembleOp,
        VerifyOp,
        OpenChatOp,
        ControlOp,
        LoopOp,
        CreateSoulOp,
        CreationModeOp,
        UserGoalOp,
        InterpretOp,
        ReviewPolicyOp,
        DeployOp,
        SecurityProfileOp,
        HarnessConfigOp,
        EducationProfileOp,
        SharePolicyOp,
        JudgmentPolicyOp,
    ],
    Field(discriminator="operation"),
]

LoopOp.model_rebuild()


class SoulIR(BaseModel):
    """整份 `.souls` 程式的 Canonical IR 根物件。"""

    ir_version: str = "0.3.0"
    source_name: str = "<memory>"
    project_name: str | None = None
    operations: list[IROperation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
