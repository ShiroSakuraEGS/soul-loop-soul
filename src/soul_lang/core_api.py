"""Soul Loop Soul v0.2 — 統一核心 API（SoulCoreAPI）。

落實 AC15（介面一致性）：
CLI、MCP Server、Desktop/Web UI 與 Python SDK 皆呼叫同一套 `SoulCoreAPI`，
確保三種建角模式（Mode A Auto / Mode B Guided / Mode C Goal-Driven）全部匯流進
同一條 Interpretation -> Review -> Generation -> 4-Layer Validation -> Assembly -> Deployment 管線。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from soul_lang.assembly.builder import AssemblyResult, SoulAssemblyEngine
from soul_lang.deployment import (
    DeploymentManager,
    DeploymentReport,
    DeviceActionResult,
    DeviceEvent,
    SimulatedDeviceAdapter,
)
from soul_lang.discovery.engine import DiscoveryEngine
from soul_lang.discovery.models import DiscoveryInventory
from soul_lang.entities.schemas import (
    CreationMode,
    CreationRequest,
    DeploymentTarget,
    EntityType,
    SoulEntity,
    UserReviewOverride,
)
from soul_lang.generation.soul_generator import SoulGenerator
from soul_lang.generation.validator import FourLayerSoulValidator, FourLayerValidationReport
from soul_lang.interpretation.engine import SoulInterpretationEngine
from soul_lang.interpretation.models import InterpretationResult
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.runtime.entity_runtime import ChatTurnResult, SoulEntityRuntime
from soul_lang.security.governance import ApprovalStatus, DeviceGovernanceProfile, PermissionProfile
from soul_lang.security.permissions import PermissionPolicy
from soul_lang.security.secrets import SecretManager


class FolderToSoulResult(BaseModel):
    """Folder-to-Soul 完整端到端建角管線結果。"""

    request: CreationRequest
    inventory: DiscoveryInventory
    interpretation: InterpretationResult
    entity: SoulEntity
    souls_source: str
    validation: FourLayerValidationReport
    assembly: AssemblyResult | None = None
    deployment: DeploymentReport | None = None
    compatibility: dict[str, DeploymentReport] = Field(default_factory=dict)


class SoulCoreAPI:
    """Soul Loop Soul v0.2 統一核心服務層（CLI / MCP / SDK 共用入口）。"""

    def __init__(
        self,
        *,
        policy: PermissionPolicy | None = None,
        secret_manager: SecretManager | None = None,
        model_registry: ModelRegistry | None = None,
        probe_local_models: bool = False,
    ) -> None:
        self.policy = policy or PermissionPolicy()
        self.secret_manager = secret_manager or SecretManager()
        self.model_registry = model_registry or ModelRegistry(secret_manager=self.secret_manager)
        self.probe_local_models = probe_local_models

        self.discovery_engine = DiscoveryEngine(policy=self.policy)
        self.interpretation_engine = SoulInterpretationEngine()
        self.generator = SoulGenerator()
        self.validator = FourLayerSoulValidator()
        self.assembly_engine = SoulAssemblyEngine(policy=self.policy)
        self.deployment_manager = DeploymentManager()

    def discover(self, workspace: str | Path, *, enable_llm: bool = False) -> DiscoveryInventory:
        """Phase 01 — 深度探索目標資料夾並產出具備來源與 trust_level 的資源清冊。"""
        return self.discovery_engine.discover(Path(workspace).resolve(), enable_llm=enable_llm)

    def interpret(
        self,
        workspace: str | Path,
        *,
        mode: CreationMode | str = CreationMode.AUTO,
        user_goal: str | None = None,
        preferred_entity_type: EntityType | str | None = None,
        preferred_name: str | None = None,
        deployment_target: DeploymentTarget | str = DeploymentTarget.LOCAL,
        existing_override: UserReviewOverride | None = None,
    ) -> tuple[DiscoveryInventory, InterpretationResult]:
        """Phase 01 + 02 — 執行探索並進行可追溯的五面向證據推導。"""
        ws = Path(workspace).resolve()
        inventory = self.discover(ws)
        cmode = mode if isinstance(mode, CreationMode) else CreationMode(str(mode).lower())
        dtarget = (
            deployment_target
            if isinstance(deployment_target, DeploymentTarget)
            else DeploymentTarget(str(deployment_target).lower())
        )
        ptype: EntityType | None = None
        if preferred_entity_type is not None:
            ptype = (
                preferred_entity_type
                if isinstance(preferred_entity_type, EntityType)
                else EntityType(str(preferred_entity_type).lower())
            )

        req = CreationRequest(
            workspace=str(ws),
            mode=cmode,
            user_goal=user_goal,
            preferred_entity_type=ptype,
            preferred_name=preferred_name,
            deployment_target=dtarget,
        )

        # 若目標資料夾或既定封裝曾保存 user_override，呼叫端可傳入以免重掃覆蓋
        interp = self.interpretation_engine.interpret(
            inventory,
            req,
            override=existing_override,
        )
        return inventory, interp

    def review(
        self,
        interpretation: InterpretationResult,
        override: UserReviewOverride,
    ) -> InterpretationResult:
        """Phase 02.5 — 套用使用者審查與覆寫（保留原始推導與 user_defined 標記）。"""
        return self.interpretation_engine.apply_override(interpretation, override)

    def validate(
        self,
        souls_source: str,
        *,
        entity: SoulEntity | None = None,
        permission_profile: PermissionProfile | None = None,
        base_dir: str | Path | None = None,
    ) -> FourLayerValidationReport:
        """Phase 04 — 執行四層驗證（Syntax / Semantic / Resource / Permission）。"""
        validator = (
            FourLayerSoulValidator(profile=permission_profile)
            if permission_profile is not None
            else self.validator
        )
        return validator.validate(
            souls_source,
            entity=entity,
            base_dir=Path(base_dir).resolve() if base_dir is not None else None,
        )

    def create_soul(
        self,
        request: CreationRequest,
        *,
        output_dir: str | Path | None = None,
        user_override: UserReviewOverride | None = None,
        permission_profile: PermissionProfile | None = None,
        auto_assemble: bool = True,
        auto_deploy: bool = False,
        approved_by_user: bool = False,
    ) -> FolderToSoulResult:
        """三種建角模式（Auto / Guided / Goal-Driven）共用的端到端 Folder-to-Soul 管線。"""
        ws = Path(request.workspace).resolve()
        # 自動偵測是否已有歷史 user_override.json，避免重掃覆蓋使用者設定
        effective_override = user_override
        out_path = (
            Path(output_dir).resolve()
            if output_dir is not None
            else (ws / ".soul_package").resolve()
        )
        saved_override_path = out_path / "user_override.json"
        if effective_override is None and saved_override_path.exists():
            effective_override = UserReviewOverride.model_validate(
                json.loads(saved_override_path.read_text(encoding="utf-8"))
            )

        # Phase 01 & 02：探索 + 五面向證據推導（自動保留既有使用者覆寫）
        inventory, interpretation = self.interpret(
            ws,
            mode=request.mode,
            user_goal=request.user_goal,
            preferred_entity_type=request.preferred_entity_type,
            preferred_name=request.preferred_name,
            deployment_target=request.deployment_target,
            existing_override=effective_override,
        )

        # Phase 03：建構 Portable SoulEntity 並產生合法 `.souls` 規格程式
        entity = self.generator.build_entity(request, inventory, interpretation)
        souls_source = self.generator.generate_souls_code(request, entity)

        # Phase 04：強制通過四層驗證（AI 不可自行宣布生成結果有效）
        validation = self.validate(
            souls_source,
            entity=entity,
            permission_profile=permission_profile,
            base_dir=ws,
        )

        # Phase 05：組裝 Portable Soul Entity Package（若 BLOCKED 會被組裝引擎拒絕）
        assembly_res: AssemblyResult | None = None
        compatibility: dict[str, DeploymentReport] = {}
        deployment_res: DeploymentReport | None = None

        if auto_assemble and validation.approval_status != ApprovalStatus.BLOCKED:
            assembly_res = self.assembly_engine.assemble(
                entity,
                inventory,
                souls_source,
                output_dir=out_path,
                validation_report=validation,
                user_override=effective_override,
                approved_by_user=approved_by_user,
            )
            compatibility = self.deployment_manager.check_all(out_path)
            if auto_deploy:
                deployment_res = self.deployment_manager.deploy(
                    out_path,
                    target=request.deployment_target,
                    approved_by_user=approved_by_user,
                )

        return FolderToSoulResult(
            request=request,
            inventory=inventory,
            interpretation=interpretation,
            entity=entity,
            souls_source=souls_source,
            validation=validation,
            assembly=assembly_res,
            deployment=deployment_res,
            compatibility=compatibility,
        )

    def deploy(
        self,
        package_dir: str | Path,
        *,
        target: DeploymentTarget | str = DeploymentTarget.LOCAL,
        approved_by_user: bool = False,
        device_governance: DeviceGovernanceProfile | None = None,
        raise_on_blocked: bool = False,
    ) -> DeploymentReport:
        """Phase 06 — 將已組裝的實體封裝部署至 Local / Cloud / Device。"""
        opts: dict[str, Any] = {"raise_on_blocked": raise_on_blocked}
        if device_governance is not None:
            opts["device_governance"] = device_governance
        return self.deployment_manager.deploy(
            package_dir,
            target=target,
            approved_by_user=approved_by_user,
            options=opts,
        )

    def get_simulated_device(self, entity_id: str) -> SimulatedDeviceAdapter | None:
        """取得已部署至裝置模擬器的控制器實例。"""
        return self.deployment_manager.device.get_device(entity_id)

    def load_runtime(self, package_dir: str | Path) -> SoulEntityRuntime:
        """從 Entity Package 載入並回復互動執行期。"""
        return SoulEntityRuntime.from_package(
            package_dir,
            model_registry=self.model_registry,
            probe_local_models=self.probe_local_models,
        )

    def chat(
        self,
        package_dir: str | Path,
        message: str,
        *,
        session_id: str = "default",
        use_model: bool = True,
    ) -> ChatTurnResult:
        """對已組裝的 Soul Entity 執行單輪互動並持久化記憶。"""
        rt = self.load_runtime(package_dir)
        return rt.chat(message, session_id=session_id, use_model=use_model)

    def status(self, package_dir: str | Path) -> dict[str, Any]:
        """查詢已組裝實體與三大部署環境的即時狀態。"""
        pkg = Path(package_dir).resolve()
        rt = self.load_runtime(pkg)
        compat = {
            k: v.model_dump(mode="json")
            for k, v in self.deployment_manager.check_all(pkg).items()
        }
        return {
            "runtime": rt.status(),
            "deployment_compatibility": compat,
        }

    def stop(self, package_dir: str | Path) -> dict[str, Any]:
        """安全停止指定實體並持久化最終狀態快照。"""
        rt = self.load_runtime(package_dir)
        return rt.stop()

    def send_device_event(self, entity_id: str, event: DeviceEvent) -> dict[str, Any]:
        """向已部署的模擬裝置發送輸入事件。"""
        dev = self.get_simulated_device(entity_id)
        if dev is None:
            raise ValueError(f"找不到已部署於模擬裝置的實體：{entity_id}")
        return dev.receive_event(event)

    def execute_device_action(
        self, entity_id: str, action: str, params: dict[str, Any] | None = None
    ) -> DeviceActionResult:
        """對已部署的模擬裝置請求執行硬體輸出動作（受權限白名單保護）。"""
        dev = self.get_simulated_device(entity_id)
        if dev is None:
            raise ValueError(f"找不到已部署於模擬裝置的實體：{entity_id}")
        return dev.execute_action(action, params)
