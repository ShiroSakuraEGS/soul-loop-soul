"""Phase 04 — 四層 Soul Validation 與三態審批引擎（Syntax / Semantic / Resource / Permission）。

落實規格書原則：
- AI 產生的 `.souls` 絕不能自行宣布有效，必須通過真實 Parser 與四層驗證。
- 語法通過不代表操作獲得授權，最終產出 AUTO_APPROVED / USER_APPROVAL_REQUIRED / BLOCKED。
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from soul_lang.entities.schemas import DeploymentTarget, SoulEntity
from soul_lang.errors import SoulError
from soul_lang.language.ir import CreateSoulOp, DiscoverOp, SecurityProfileOp
from soul_lang.language.parser import compile_ir
from soul_lang.language.semantic import validate_ir
from soul_lang.security.governance import ApprovalStatus, PermissionProfile, evaluate_approval


class ValidationCheckItem(BaseModel):
    """單一驗證層的檢查結果。"""

    layer: str  # syntax / semantic / resource / permission
    passed: bool
    detail: str
    error_code: str | None = None


class FourLayerValidationReport(BaseModel):
    """四層驗證總報表與三態安全審批結論。"""

    valid: bool
    approval_status: ApprovalStatus
    checks: list[ValidationCheckItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    approval_reasons: list[str] = Field(default_factory=list)


class FourLayerSoulValidator:
    """執行 Syntax → Semantic → Resource → Permission 四層驗證器。"""

    def __init__(self, *, profile: PermissionProfile | None = None) -> None:
        self.profile = profile or PermissionProfile.restricted()

    def validate(
        self,
        souls_code: str,
        *,
        entity: SoulEntity | None = None,
        base_dir: Path | None = None,
        source_name: str = "generated.souls",
    ) -> FourLayerValidationReport:
        checks: list[ValidationCheckItem] = []
        warnings: list[str] = []
        approval_reasons: list[str] = []
        blocking = False

        # 1. Syntax Validation
        try:
            ir = compile_ir(souls_code, source_name=source_name)
            checks.append(ValidationCheckItem(layer="syntax", passed=True, detail=f"LALR(1) 解析成功（{len(ir.operations)} 步 IR）。"))
        except SoulError as exc:
            checks.append(
                ValidationCheckItem(layer="syntax", passed=False, detail=exc.detail.reason, error_code=exc.code.value)
            )
            return FourLayerValidationReport(
                valid=False,
                approval_status=ApprovalStatus.BLOCKED,
                checks=checks,
                approval_reasons=[f"語法解析失敗（{exc.code.value}）"],
            )

        # 2. Semantic Validation
        try:
            sem = validate_ir(ir)
            warnings.extend(sem.warnings)
            checks.append(ValidationCheckItem(layer="semantic", passed=True, detail="語義型別與靜態安全檢查通過。"))
        except SoulError as exc:
            blocking = True
            checks.append(
                ValidationCheckItem(layer="semantic", passed=False, detail=exc.detail.reason, error_code=exc.code.value)
            )
            approval_reasons.append(f"靜態語義／安全違規（{exc.code.value}）")

        # 3. Resource Validation
        missing_paths: list[str] = []
        root_ref = (base_dir or Path.cwd()).resolve()
        for op in ir.operations:
            raw_p = None
            if isinstance(op, CreateSoulOp):
                raw_p = op.source_folder
            elif isinstance(op, DiscoverOp):
                raw_p = op.target
            if raw_p:
                p = Path(raw_p)
                resolved = p if p.is_absolute() else (root_ref / p)
                if not resolved.exists():
                    missing_paths.append(raw_p)

        if missing_paths:
            checks.append(
                ValidationCheckItem(
                    layer="resource",
                    passed=False,
                    detail=f"找不到指定來源路徑：{', '.join(missing_paths)}",
                    error_code="S001",
                )
            )
            blocking = True
            approval_reasons.append("缺少必要來源資料夾（S001）")
        else:
            checks.append(ValidationCheckItem(layer="resource", passed=True, detail="所有來源資料夾與參考資源均已確認存在。"))

        # 4. Permission Validation（計算三態審批結論）
        req_external = False
        req_tools = False
        req_device = False

        for op in ir.operations:
            if isinstance(op, SecurityProfileOp) and op.code_execution == "ENABLED" and not self.profile.code_execution_enabled:
                blocking = True
                approval_reasons.append("違反 PermissionProfile：禁止啟用任意程式碼執行（S016）")

        if entity is not None:
            if entity.runtime.target == DeploymentTarget.CLOUD:
                req_external = True
                approval_reasons.append("部署至雲端供應商（Cloud Adapter）需使用者審批。")
            if entity.runtime.target == DeploymentTarget.DEVICE or entity.capabilities.embodied_actions:
                req_device = True
                approval_reasons.append("連接實體／模擬裝置並註冊能力需使用者審批。")
            if entity.capabilities.tool_execution or entity.tools:
                req_tools = True
                approval_reasons.append(f"偵測到 {len(entity.tools)} 項外部工具（MCP/API），啟用前需使用者審批。")

        status = evaluate_approval(
            has_blocking_violation=blocking,
            requests_external_service=req_external,
            requests_tool_execution=req_tools,
            requests_device_action=req_device,
        )
        checks.append(
            ValidationCheckItem(
                layer="permission",
                passed=(status != ApprovalStatus.BLOCKED),
                detail=f"權限審批狀態：{status.value}（Profile={self.profile.name}）。",
            )
        )

        return FourLayerValidationReport(
            valid=(not blocking),
            approval_status=status,
            checks=checks,
            warnings=warnings,
            approval_reasons=approval_reasons,
        )
