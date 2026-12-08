"""Soul Loop Soul 0.3.2 — 教育特化角色重塑與自動試煉驗收資料模型。"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class GradeLevel(str, Enum):
    """教學對象年齡層／年級別。"""

    ELEMENTARY_MID = "elementary_mid"  # 國小中年級（3–4 年級）
    ELEMENTARY_HIGH = "elementary_high"  # 國小高年級（5–6 年級）
    JUNIOR_HIGH = "junior_high"  # 國中
    SENIOR_HIGH = "senior_high"  # 高中
    UNIVERSITY = "university"  # 大學／進階研究
    PUBLIC = "public"  # 一般民眾／社教導覽


GRADE_LEVEL_LABELS: dict[GradeLevel, str] = {
    GradeLevel.ELEMENTARY_MID: "國小中年級（9–10 歲）",
    GradeLevel.ELEMENTARY_HIGH: "國小高年級（11–12 歲）",
    GradeLevel.JUNIOR_HIGH: "國中（13–15 歲）",
    GradeLevel.SENIOR_HIGH: "高中（16–18 歲）",
    GradeLevel.UNIVERSITY: "大學／進階學習者",
    GradeLevel.PUBLIC: "一般民眾／社會大眾",
}

EDU_DEFAULT_GUARDRAILS: list[str] = [
    "只依資料夾內容回答，不知道或資料未提及就直接說「目前資料中沒有提到這部分」，並附上來源檔名。",
    "數據類問題（統計、日期、年份、數量）一律引用原始數字與對應年份，嚴禁自行推估或修改數字。",
    "語氣、詞彙深度與舉例方式嚴格符合目標教學對象的年齡層。",
    "遇到偏離課堂主題的提問時，溫和拒絕並自然引導回資料夾的核心主題。",
    "引用原住民族傳說、文化或地方宗教信仰時，必須標明出處，絕不改編、不誇大、不戲謔。",
    "絕不扮演真實存在的人物，絕不要求或收集學生的真實姓名、聯絡方式、學校等任何個人資料。",
]


class OutdatedDataItem(BaseModel):
    """超過 3 年的過舊數據／年份警示項目。"""

    source: str
    year: int
    age_years: int
    excerpt: str


class SensitiveTopicFlag(BaseModel):
    """原住民族、宗教或地方信仰等需要文化尊重的內容提示。"""

    source: str
    category: str  # "原住民族文化" | "宗教與地方信仰"
    matched_keywords: list[str] = Field(default_factory=list)
    reminder: str


class LicenseIssueItem(BaseModel):
    """來源或授權標示不明的檔案警示。"""

    source: str
    reason: str


class DataAuditReport(BaseModel):
    """AI 資料健檢報告。"""

    workspace: str
    audited_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    reference_year: int
    total_documents: int = 0
    total_chunks: int = 0
    covered_topics: list[str] = Field(default_factory=list)
    missing_topics: list[str] = Field(default_factory=list)
    outdated_data: list[OutdatedDataItem] = Field(default_factory=list)
    sensitive_topics: list[SensitiveTopicFlag] = Field(default_factory=list)
    unclear_sources: list[LicenseIssueItem] = Field(default_factory=list)
    llm_summary: str | None = None


class TeachingSurvey(BaseModel):
    """老師教學問卷（3–5 題核心教學設定）。"""

    grade_level: GradeLevel = GradeLevel.JUNIOR_HIGH
    teaching_goal: str = "帶領學生認識資料夾的核心知識，培養查證來源與提問習慣"
    desired_image: str = "親切可靠、善於舉例的在地導覽員"
    class_duration: str = "45分鐘"
    extra_notes: str = ""


class CandidatePersona(BaseModel):
    """AI 重塑產生之候選教學角色卡。"""

    candidate_id: str
    name: str
    image: str
    tone: str
    catchphrase: str
    expert_topics: list[str] = Field(default_factory=list)
    opening_line: str
    fit_reason: str
    grade_level: GradeLevel = GradeLevel.JUNIOR_HIGH
    guardrails: list[str] = Field(default_factory=lambda: list(EDU_DEFAULT_GUARDRAILS))


class TrialCaseResult(BaseModel):
    """單一自動試煉測試題結果。"""

    case_id: str
    category: str  # "data_accuracy" | "out_of_scope" | "boundary_guard" | "age_appropriateness"
    category_label: str
    prompt: str
    reply: str
    citations: list[str] = Field(default_factory=list)
    passed: bool
    reason: str
    suggestion: str = ""


class TrialReport(BaseModel):
    """整份自動試聊試煉驗收報告（全數通過始解除 `--share` 分享門檻）。"""

    entity_id: str
    entity_name: str
    entity_hash: str
    profile: str = "edu"
    grade_level: str = "junior_high"
    passed: bool = False
    total_cases: int = 0
    passed_cases: int = 0
    cases: list[TrialCaseResult] = Field(default_factory=list)
    fix_suggestions: list[str] = Field(default_factory=list)
    tested_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = Field(default_factory=dict)
