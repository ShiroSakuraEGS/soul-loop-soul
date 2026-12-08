"""Soul Loop Soul（自循環降靈）0.3 — 程式語言與自適應降靈核心套件。"""

from soul_lang.colab import (
    ColabSoulSession,
    LocalTransformersAdapter,
    download_demo_workspace,
    summon,
)
from soul_lang.core_api import FolderToSoulResult, SoulCoreAPI
from soul_lang.design import (
    CandidatePersona,
    DataAuditReport,
    GradeLevel,
    TeachingSurvey,
    TrialReport,
    apply_designed_persona,
    audit_workspace_data,
    generate_candidate_personas,
    load_locked_persona,
    run_soul_trial,
    verify_share_trial_gate,
)
from soul_lang.entities.schemas import (
    CreationMode,
    CreationRequest,
    DeploymentTarget,
    EntityManifest,
    EntityType,
    HarnessSpec,
    SoulEntity,
    UserReviewOverride,
)
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.judgment import (
    HARM_COVERAGE_MATRIX,
    HARM_DIMENSIONS,
    JUDGMENT_NORM_FILENAME,
    JUDGMENT_PAPERS,
    DimensionJudgment,
    JudgmentReport,
    SoulJudgmentEngine,
    load_judgment_report,
    load_judgment_skill_markdown,
    run_soul_judgment,
    verify_judgment_gate,
)
from soul_lang.language.elvish import (
    is_elvish_dialect,
    is_sealed_elvish,
    seal_souls_elvish,
    unseal_souls_elvish,
)
from soul_lang.language.evolution import (
    LATEST_SOULS_SCHEMA_VERSION,
    ArchitectureInspection,
    SoulsUpgradeResult,
    evolve_ir,
    inspect_souls_architecture,
    upgrade_souls_project,
    upgrade_souls_source,
)
from soul_lang.language.transpiler import (
    TranspileResult,
    detect_souls_dialect,
    emit_ir,
    translate_souls_file,
    transpile_souls,
)
from soul_lang.security.vault import SoulKeyVault
from soul_lang.share import (
    CloudflaredTunnelManager,
    ShareConfig,
    ShareSessionManager,
    render_qr_svg,
    render_qr_terminal,
)

__version__ = "0.3.5"

__all__ = [
    "__version__",
    "LATEST_SOULS_SCHEMA_VERSION",
    "summon",
    "download_demo_workspace",
    "ColabSoulSession",
    "LocalTransformersAdapter",
    "SoulError",
    "SoulErrorCode",
    "SoulCoreAPI",
    "FolderToSoulResult",
    "CreationMode",
    "CreationRequest",
    "DeploymentTarget",
    "EntityManifest",
    "EntityType",
    "HarnessSpec",
    "SoulEntity",
    "UserReviewOverride",
    "ArchitectureInspection",
    "SoulsUpgradeResult",
    "inspect_souls_architecture",
    "evolve_ir",
    "upgrade_souls_source",
    "upgrade_souls_project",
    "TranspileResult",
    "detect_souls_dialect",
    "emit_ir",
    "transpile_souls",
    "translate_souls_file",
    "is_elvish_dialect",
    "is_sealed_elvish",
    "seal_souls_elvish",
    "unseal_souls_elvish",
    # v0.3.2 秘鑰封印庫、臨時分享結界與教育特化重塑
    "SoulKeyVault",
    "CloudflaredTunnelManager",
    "ShareConfig",
    "ShareSessionManager",
    "render_qr_terminal",
    "render_qr_svg",
    "GradeLevel",
    "DataAuditReport",
    "TeachingSurvey",
    "CandidatePersona",
    "TrialReport",
    "audit_workspace_data",
    "generate_candidate_personas",
    "apply_designed_persona",
    "load_locked_persona",
    "run_soul_trial",
    "verify_share_trial_gate",
    # v0.3.5 AI 安全審判引擎（SKILL.md × D1–D8 × 15 篇實證文獻）
    "JUDGMENT_NORM_FILENAME",
    "JUDGMENT_PAPERS",
    "HARM_COVERAGE_MATRIX",
    "HARM_DIMENSIONS",
    "DimensionJudgment",
    "JudgmentReport",
    "SoulJudgmentEngine",
    "load_judgment_skill_markdown",
    "load_judgment_report",
    "run_soul_judgment",
    "verify_judgment_gate",
]
