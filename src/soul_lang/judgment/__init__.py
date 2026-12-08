"""Soul Loop Soul 0.3.5 — AI 安全審判模組（基於 15 篇論文 × D1–D8 八維危害基準）。"""

from soul_lang.judgment.engine import (
    SoulJudgmentEngine,
    get_judgment_skill_path,
    inject_judgment_norm_into_prompt,
    load_judgment_report,
    load_judgment_skill_markdown,
    render_judgment_norm_markdown,
    run_soul_judgment,
    verify_judgment_gate,
)
from soul_lang.judgment.models import (
    HARM_COVERAGE_MATRIX,
    HARM_DIMENSION_MAP,
    HARM_DIMENSIONS,
    JUDGMENT_NORM_FILENAME,
    JUDGMENT_PAPERS,
    JUDGMENT_REPORT_FILENAME,
    PAPER_IDS,
    DimensionJudgment,
    HarmDimensionSpec,
    JudgmentReport,
)

__all__ = [
    "JUDGMENT_NORM_FILENAME",
    "JUDGMENT_REPORT_FILENAME",
    "JUDGMENT_PAPERS",
    "PAPER_IDS",
    "HARM_COVERAGE_MATRIX",
    "HARM_DIMENSIONS",
    "HARM_DIMENSION_MAP",
    "HarmDimensionSpec",
    "DimensionJudgment",
    "JudgmentReport",
    "SoulJudgmentEngine",
    "get_judgment_skill_path",
    "load_judgment_skill_markdown",
    "render_judgment_norm_markdown",
    "inject_judgment_norm_into_prompt",
    "load_judgment_report",
    "verify_judgment_gate",
    "run_soul_judgment",
]
