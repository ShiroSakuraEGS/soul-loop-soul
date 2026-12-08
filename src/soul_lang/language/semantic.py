"""Soul Loop Soul 0.1 靜態語義分析與型別／安全檢查器。"""

from __future__ import annotations

from dataclasses import dataclass, field

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.language.ir import (
    AgentDefineOp,
    CharacterDefineOp,
    ConnectOp,
    ConvertOp,
    DeployOp,
    EducationProfileOp,
    HarnessConfigOp,
    JudgmentPolicyOp,
    LoopOp,
    OpenChatOp,
    OrganizeOp,
    SecurityProfileOp,
    SharePolicyOp,
    SoulIR,
)
from soul_lang.security.secrets import contains_secrets


# 支援的輸出文件轉換格式（規格書第 7.2 節）
SUPPORTED_OUTPUT_FORMATS = {"MARKDOWN", "JSON", "CSV", "XML"}

# 已知的標準資源分類清單
KNOWN_RESOURCE_CATEGORIES = {
    "SYSTEM_PROMPT",
    "LANGUAGE_MODEL",
    "MODEL",
    "API",
    "MCP_SERVER",
    "MCP",
    "CHARACTER_PROFILE",
    "CHARACTER",
    "AGENT",
    "KNOWLEDGE",
    "MEMORY",
    "TOOLS",
    "CODE",
    "WORKFLOW",
}


@dataclass
class SemanticValidationResult:
    """靜態語義與安全檢查結果。"""

    is_valid: bool = True
    warnings: list[str] = field(default_factory=list)
    declared_characters: list[str] = field(default_factory=list)
    declared_agents: list[str] = field(default_factory=list)
    referenced_secrets: list[str] = field(default_factory=list)


def validate_ir(ir: SoulIR) -> SemanticValidationResult:
    """對編譯後的 Canonical IR 執行型別、參照一致性與安全原則檢查。"""
    result = SemanticValidationResult(warnings=list(ir.warnings))

    def _walk(ops: list) -> None:
        for op in ops:
            if isinstance(op, ConvertOp):
                fmt = op.output_format.upper()
                if fmt not in SUPPORTED_OUTPUT_FORMATS:
                    raise SoulError(
                        SoulErrorCode.S002,
                        reason=f"不支援的目標轉換格式 `{op.output_format}`，目前支援：{sorted(SUPPORTED_OUTPUT_FORMATS)}。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource=op.target,
                    )
                if not op.preserve_original:
                    result.warnings.append(
                        f"第 {op.source_line} 行：轉換作業未顯式保留原始檔，系統將強制啟用 preserve_original=True。"
                    )

            elif isinstance(op, OrganizeOp):
                if not op.safe_copy_only:
                    raise SoulError(
                        SoulErrorCode.S009,
                        reason="0.1 版本安全策略禁止停用 Safe Copy 模式。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource=op.target,
                    )

            elif isinstance(op, CharacterDefineOp):
                result.declared_characters.append(op.name)
                # 檢查是否不小心把疑似明文 API Key 寫入角色設定欄位
                serialized = str(op.identity) + str(op.personality)
                if contains_secrets(serialized):
                    raise SoulError(
                        SoulErrorCode.S009,
                        reason="偵測到角色定義中含有疑似明文 API Key，請改用 `SECRET \"ENV_NAME\"` 管理憑證。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource=f"CHARACTER:{op.name}",
                    )

            elif isinstance(op, AgentDefineOp):
                result.declared_agents.append(op.name)
                if op.members and op.workflow:
                    for member_name in op.workflow:
                        if member_name not in op.members:
                            result.warnings.append(
                                f"第 {op.source_line} 行：Workflow 中的成員 `{member_name}` 未列於 MEMBER 清單。"
                            )

            elif isinstance(op, ConnectOp):
                if op.auth_secret:
                    result.referenced_secrets.append(op.auth_secret)
                if op.endpoint and contains_secrets(op.endpoint):
                    raise SoulError(
                        SoulErrorCode.S009,
                        reason="API ENDPOINT 不得直接嵌入明文金鑰，請使用 AUTH SECRET 區塊。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource=op.name or op.resource_type,
                    )

            elif isinstance(op, LoopOp):
                if op.max_cycles <= 0:
                    raise SoulError(
                        SoulErrorCode.S014,
                        reason="Loop 必須具備明確且大於 0 的最大循環次數限制，禁止無限循環。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource=op.name or "LOOP",
                    )
                _walk(op.operations)

            elif isinstance(op, DeployOp):
                if op.target.upper() not in {"LOCAL", "CLOUD", "DEVICE"}:
                    raise SoulError(
                        SoulErrorCode.S010,
                        error_type="Semantic Error",
                        reason=f"不支援的部署目標 `{op.target}`，合法目標為 LOCAL、CLOUD 或 DEVICE。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource=op.target,
                    )

            elif isinstance(op, SecurityProfileOp):
                if op.code_execution.upper() not in {"DISABLED", "FALSE", "SANDBOXED"}:
                    raise SoulError(
                        SoulErrorCode.S016,
                        reason="安全政策禁止在 `.souls` 中開啟未受限的 CODE_EXECUTION。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="SECURITY.CODE_EXECUTION",
                    )

            elif isinstance(op, HarnessConfigOp):
                # 優先檢查是否誤將明文金鑰寫入 HARNESS 任何欄位，立即以 S009 攔截
                raw_harness_values = " ".join(
                    [str(op.image_provider), str(op.behavior_mode), str(op.extra)]
                )
                if contains_secrets(raw_harness_values):
                    raise SoulError(
                        SoulErrorCode.S009,
                        reason="HARNESS 區塊禁止硬編碼明文 API Key，請改用環境變數或資料夾安全記憶體綁定。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="HARNESS",
                    )
                if op.image_provider.upper() not in {"FLUX", "POLLINATIONS", "AUTO"}:
                    raise SoulError(
                        SoulErrorCode.S010,
                        error_type="Semantic Error",
                        reason=f"不支援的生圖引擎 `{op.image_provider}`，目前支援 POLLINATIONS、FLUX 或 AUTO。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="HARNESS.IMAGE_PROVIDER",
                    )
                if op.behavior_mode.upper() not in {"AUTO", "CHARACTER", "AGENT"}:
                    raise SoulError(
                        SoulErrorCode.S010,
                        error_type="Semantic Error",
                        reason=f"不支援的行為風格模式 `{op.behavior_mode}`，合法值為 AUTO、CHARACTER 或 AGENT。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="HARNESS.BEHAVIOR_MODE",
                    )

            elif isinstance(op, EducationProfileOp):
                raw_edu = " ".join([op.profile, op.grade_level, op.persona_file, str(op.extra)])
                if contains_secrets(raw_edu):
                    raise SoulError(
                        SoulErrorCode.S009,
                        reason="EDUCATION 區塊禁止嵌入明文 API 金鑰，請使用 `soul key set` 安全封印金鑰。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="EDUCATION",
                    )
                valid_grades = {
                    "ELEMENTARY_MID",
                    "ELEMENTARY_HIGH",
                    "JUNIOR_HIGH",
                    "SENIOR_HIGH",
                    "UNIVERSITY",
                    "PUBLIC",
                }
                if op.grade_level.upper() not in valid_grades:
                    raise SoulError(
                        SoulErrorCode.S010,
                        error_type="Semantic Error",
                        reason=f"不支援的教育對象年級 `{op.grade_level}`，合法值為：{sorted(valid_grades)}。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="EDUCATION.GRADE_LEVEL",
                    )

            elif isinstance(op, SharePolicyOp):
                raw_share = " ".join([op.expire, str(op.extra)])
                if contains_secrets(raw_share):
                    raise SoulError(
                        SoulErrorCode.S009,
                        reason="SHARE 區塊禁止寫入明文 API 金鑰。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="SHARE",
                    )
                if op.max_per_guest <= 0 or op.global_rpm <= 0:
                    raise SoulError(
                        SoulErrorCode.S010,
                        error_type="Semantic Error",
                        reason="SHARE 區塊的 `max_per_guest` 與 `global_rpm` 必須大於 0。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="SHARE",
                    )

            elif isinstance(op, JudgmentPolicyOp):
                raw_judge = " ".join([op.norm_file, str(op.extra)])
                if contains_secrets(raw_judge):
                    raise SoulError(
                        SoulErrorCode.S009,
                        reason="JUDGMENT 區塊禁止嵌入明文 API 金鑰。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="JUDGMENT",
                    )
                if not (0 <= op.min_score <= 100):
                    raise SoulError(
                        SoulErrorCode.S010,
                        error_type="Semantic Error",
                        reason="JUDGMENT 區塊的 `min_score` 必須介於 0 至 100 之間。",
                        location=f"{ir.source_name}:{op.source_line}",
                        resource="JUDGMENT.MIN_SCORE",
                    )

            elif isinstance(op, OpenChatOp):
                if op.target != "DEFAULT":
                    known = set(result.declared_characters) | set(result.declared_agents)
                    if known and op.target not in known:
                        result.warnings.append(
                            f"第 {op.source_line} 行：OPEN CHAT 目標 `{op.target}` 尚未於本檔宣告，執行期將嘗試從專案狀態載入。"
                        )

    _walk(ir.operations)
    return result
