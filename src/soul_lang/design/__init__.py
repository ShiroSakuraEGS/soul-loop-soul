"""Soul Loop Soul 0.3.2 — 教育特化角色重塑與自動試煉驗收套件。"""

from soul_lang.design.auditor import audit_workspace_data
from soul_lang.design.edu_designer import (
    LOCKED_PERSONA_FILENAME,
    LOCKED_PERSONA_JSON_NAME,
    apply_designed_persona,
    build_edu_system_prompt,
    generate_candidate_personas,
    load_locked_persona,
    render_locked_persona_markdown,
)
from soul_lang.design.models import (
    EDU_DEFAULT_GUARDRAILS,
    GRADE_LEVEL_LABELS,
    CandidatePersona,
    DataAuditReport,
    GradeLevel,
    LicenseIssueItem,
    OutdatedDataItem,
    SensitiveTopicFlag,
    TeachingSurvey,
    TrialCaseResult,
    TrialReport,
)
from soul_lang.design.trial_runner import (
    TRIAL_REPORT_FILENAME,
    compute_entity_fingerprint,
    load_trial_report,
    run_soul_trial,
    verify_share_trial_gate,
)

__all__ = [
    "GradeLevel",
    "GRADE_LEVEL_LABELS",
    "EDU_DEFAULT_GUARDRAILS",
    "OutdatedDataItem",
    "SensitiveTopicFlag",
    "LicenseIssueItem",
    "DataAuditReport",
    "TeachingSurvey",
    "CandidatePersona",
    "TrialCaseResult",
    "TrialReport",
    "audit_workspace_data",
    "LOCKED_PERSONA_FILENAME",
    "LOCKED_PERSONA_JSON_NAME",
    "generate_candidate_personas",
    "render_locked_persona_markdown",
    "build_edu_system_prompt",
    "load_locked_persona",
    "apply_designed_persona",
    "TRIAL_REPORT_FILENAME",
    "compute_entity_fingerprint",
    "run_soul_trial",
    "load_trial_report",
    "verify_share_trial_gate",
]
