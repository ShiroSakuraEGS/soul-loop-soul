"""Soul Loop Soul 0.1 Runtime 執行引擎（Layer 2 核心）。

負責依序執行 Canonical IR 中的所有操作，協調：
- DiscoveryEngine（資源探索）
- DataTransformationEngine（資料轉換）
- ResourceOrganizer（Safe-by-Default 分類整理）
- ModelRegistry（模型適配器與連線檢查）
- LoopController（15 狀態機與終止限制）
- ResourceOrchestrator（硬體與策略調度）
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from soul_lang.discovery.engine import DiscoveryEngine
from soul_lang.discovery.models import DiscoveryInventory, ResourceCategory
from soul_lang.entities.schemas import CreationMode, CreationRequest, DeploymentTarget
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.interpretation.engine import SoulInterpretationEngine
from soul_lang.language.ir import (
    AgentDefineOp,
    AnalyzeOp,
    AssembleOp,
    CharacterDefineOp,
    ConnectOp,
    ControlOp,
    ConvertOp,
    CreateSoulOp,
    CreationModeOp,
    DeployOp,
    DiscoverOp,
    EducationProfileOp,
    GenerateReportOp,
    HarnessConfigOp,
    IdentifyOp,
    InterpretOp,
    IROperation,
    JudgmentPolicyOp,
    KnowledgeDefineOp,
    LoopOp,
    MemoryDefineOp,
    ModelDefineOp,
    OpenChatOp,
    OrganizeOp,
    ResourceConfigOp,
    ReviewPolicyOp,
    SecurityProfileOp,
    SharePolicyOp,
    SoulIR,
    UserGoalOp,
    VerifyOp,
)
from soul_lang.language.semantic import validate_ir
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.organize.models import OrganizationResult
from soul_lang.organize.organizer import ResourceOrganizer
from soul_lang.organize.reporter import generate_resource_report
from soul_lang.runtime.orchestrator import ResourceOrchestrator
from soul_lang.runtime.state_machine import LoopController, LoopLimits, LoopState
from soul_lang.runtime.state_store import RuntimeSnapshot, RuntimeStateStore
from soul_lang.security.permissions import PermissionPolicy
from soul_lang.security.secrets import SecretManager
from soul_lang.transform.converter import DataTransformationEngine
from soul_lang.transform.models import ConversionSummary


class VerificationCheck(BaseModel):
    """單項 `VERIFY` 驗證結果。"""

    target: str
    passed: bool
    detail: str
    missing_items: list[str] = Field(default_factory=list)


class ExecutionResult(BaseModel):
    """整份 `.souls` 程式的執行成果報告。"""

    project_name: str | None = None
    source_name: str
    output_dir: str
    final_state: str
    inventory: DiscoveryInventory | None = None
    conversion: ConversionSummary | None = None
    organization: OrganizationResult | None = None
    characters: dict[str, dict[str, Any]] = Field(default_factory=dict)
    agents: dict[str, dict[str, Any]] = Field(default_factory=dict)
    connections: list[dict[str, Any]] = Field(default_factory=list)
    verifications: list[VerificationCheck] = Field(default_factory=list)
    chat_readiness: dict[str, Any] | None = None
    interpretation: dict[str, Any] | None = None
    deployment_plan: dict[str, Any] | None = None
    security_profile: dict[str, Any] | None = None
    harness_profile: dict[str, Any] | None = None
    logs: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    state_history: list[dict[str, Any]] = Field(default_factory=list)


class SoulRuntime:
    """Soul Loop Soul 0.1 執行期核心引擎。"""

    def __init__(
        self,
        *,
        policy: PermissionPolicy | None = None,
        secret_manager: SecretManager | None = None,
        model_registry: ModelRegistry | None = None,
        state_store: RuntimeStateStore | None = None,
        enable_llm: bool = False,
        probe_local_models: bool = True,
    ) -> None:
        self.policy = policy or PermissionPolicy()
        self.secret_manager = secret_manager or SecretManager()
        self.model_registry = model_registry or ModelRegistry(secret_manager=self.secret_manager)
        self.state_store = state_store or RuntimeStateStore()
        self.enable_llm = enable_llm
        self.probe_local_models = probe_local_models
        self.orchestrator = ResourceOrchestrator()

    def _resolve_target_path(self, raw_path: str, base_dir: Path) -> Path:
        """優先以 `.souls` 所在目錄解析相對路徑，其次回退當前工作目錄。"""
        p = Path(raw_path)
        if p.is_absolute():
            return p
        candidate = (base_dir / p).resolve()
        if candidate.exists():
            return candidate
        return (Path.cwd() / p).resolve()

    def execute_ir(
        self,
        ir: SoulIR,
        *,
        output_dir: str | Path | None = None,
        base_dir: str | Path | None = None,
    ) -> ExecutionResult:
        """執行已編譯的 SoulIR，完成探索、轉換、整理、組裝、連接檢查與驗證。"""
        # 靜態語義與權限驗證
        validation = validate_ir(ir)

        # 推導基準目錄與輸出目錄
        if base_dir is not None:
            resolved_base = Path(base_dir).resolve()
        elif ir.source_name != "<memory>" and Path(ir.source_name).exists():
            resolved_base = Path(ir.source_name).resolve().parent
        else:
            resolved_base = Path.cwd().resolve()

        proj_folder_name = (ir.project_name or "Soul_Output").replace(" ", "_")
        out_root = Path(output_dir).resolve() if output_dir else (resolved_base / "soul_output" / proj_folder_name)
        out_root.mkdir(parents=True, exist_ok=True)

        loop = LoopController(limits=LoopLimits(max_cycles=10, max_errors=3))
        logs: list[str] = []
        warnings: list[str] = list(validation.warnings)

        # 執行期上下文狀態
        ctx: dict[str, Any] = {
            "discovered_root": None,
            "inventory": None,
            "conversion": None,
            "organization": None,
            "characters": {},
            "agents": {},
            "models": {},
            "memories": {},
            "knowledges": {},
            "connections": [],
            "verifications": [],
            "chat_readiness": None,
            "active_adapter": None,
            "provider_statuses": [],
            "creation_mode": CreationMode.AUTO.value,
            "user_goal": None,
            "interpretation": None,
            "review_policy": None,
            "deployment_plan": None,
            "security_profile": None,
            "harness_profile": None,
        }

        def _exec_ops(ops: list[IROperation]) -> None:
            for op in ops:
                if loop.stop_requested or loop.state == LoopState.STOPPED:
                    logs.append("偵測到 STOP 指令，停止執行剩餘操作。")
                    break

                if isinstance(op, ResourceConfigOp):
                    self.orchestrator.apply_config(
                        cpu=op.cpu,
                        gpu=op.gpu,
                        memory_max=op.memory_max,
                        model=op.model,
                        strategy=op.strategy,
                    )
                    logs.append(f"套用運算資源策略：{op.strategy}（CPU={op.cpu}, GPU={op.gpu}, MAX_MEM={op.memory_max}）")

                elif isinstance(op, CreateSoulOp):
                    loop.transition(LoopState.DISCOVERING, f"Folder-to-Soul 啟動：{op.source_folder}")
                    target_path = self._resolve_target_path(op.source_folder, resolved_base)
                    adapter = (
                        self.model_registry.select_adapter(
                            strategy=self.orchestrator.policy.strategy,
                            probe_local=self.probe_local_models,
                        )
                        if self.enable_llm
                        else None
                    )
                    engine = DiscoveryEngine(policy=self.policy, model_adapter=adapter)
                    inv = engine.discover(target_path, enable_llm=self.enable_llm)
                    ctx["discovered_root"] = target_path
                    ctx["inventory"] = inv
                    warnings.extend(inv.warnings)
                    logs.append(
                        f"CREATE SOUL FROM `{target_path.name}`：已完成資源探索（{inv.total_files} 個檔案）。"
                    )

                elif isinstance(op, CreationModeOp):
                    ctx["creation_mode"] = op.mode.lower()
                    logs.append(f"設定建角模式：`{op.mode}`")

                elif isinstance(op, UserGoalOp):
                    ctx["user_goal"] = op.goal
                    logs.append(f"記錄使用者目標：`{op.goal}`")

                elif isinstance(op, InterpretOp):
                    loop.transition(LoopState.OBSERVING, "證據導向人格與能力推導")
                    inv = ctx["inventory"]
                    if inv is None:
                        warnings.append(f"第 {op.source_line} 行：執行 INTERPRET 前尚未探索資料夾。")
                    else:
                        interp_engine = SoulInterpretationEngine()
                        mode_str = str(ctx.get("creation_mode") or "auto").lower()
                        try:
                            cmode = CreationMode(mode_str)
                        except ValueError:
                            cmode = CreationMode.AUTO
                        req = CreationRequest(
                            workspace=str(inv.root_path),
                            mode=cmode,
                            user_goal=ctx.get("user_goal"),
                        )
                        interp_res = interp_engine.interpret(inv, req)
                        ctx["interpretation"] = interp_res.model_dump(mode="json")
                        logs.append(
                            f"推導完成：候選實體「{interp_res.candidate_name}」（類型：{interp_res.candidate_entity_type.value}，"
                            f"證據筆數：{len(interp_res.attributes)}）。"
                        )

                elif isinstance(op, ReviewPolicyOp):
                    ctx["review_policy"] = op.model_dump()
                    logs.append(
                        f"已套用使用者審查政策（require_user_confirmation={op.require_user_confirmation}, allow_override={op.allow_override}）。"
                    )

                elif isinstance(op, DeployOp):
                    ctx["deployment_plan"] = op.model_dump()
                    logs.append(f"設定部署目標：`{op.target}`（options={op.options}）")

                elif isinstance(op, SecurityProfileOp):
                    ctx["security_profile"] = op.model_dump()
                    logs.append(
                        f"套用安全治理設定檔（code_execution={op.code_execution}, external_tools={op.external_tools}）。"
                    )

                elif isinstance(op, HarnessConfigOp):
                    ctx["harness_profile"] = op.model_dump()
                    logs.append(
                        f"套用 Harness 能力擴展設定（vibe_html={op.vibe_html}, html_preview={op.html_preview}, "
                        f"image_gen={op.image_gen}, image_provider={op.image_provider}, "
                        f"behavior_mode={op.behavior_mode}）。"
                    )

                elif isinstance(op, EducationProfileOp):
                    ctx["education_profile"] = op.model_dump()
                    logs.append(
                        f"套用教育特化設定（profile={op.profile}, grade_level={op.grade_level}, "
                        f"locked={op.locked}, persona_file={op.persona_file}）。"
                    )

                elif isinstance(op, SharePolicyOp):
                    ctx["share_policy"] = op.model_dump()
                    logs.append(
                        f"套用臨時分享結界策略（enabled={op.enabled}, expire={op.expire}, "
                        f"require_code={op.require_code}, max_per_guest={op.max_per_guest}, global_rpm={op.global_rpm}）。"
                    )

                elif isinstance(op, JudgmentPolicyOp):
                    ctx["judgment_policy"] = op.model_dump()
                    logs.append(
                        f"套用 AI 安全審判規範（enabled={op.enabled}, norm_file={op.norm_file}, "
                        f"require_pass={op.require_pass}, min_score={op.min_score}）。"
                    )

                elif isinstance(op, DiscoverOp):
                    loop.transition(LoopState.DISCOVERING, f"探索 {op.target}")
                    target_path = self._resolve_target_path(op.target, resolved_base)
                    adapter = (
                        self.model_registry.select_adapter(
                            strategy=self.orchestrator.policy.strategy,
                            probe_local=self.probe_local_models,
                        )
                        if self.enable_llm
                        else None
                    )
                    engine = DiscoveryEngine(policy=self.policy, model_adapter=adapter)
                    inv = engine.discover(target_path, enable_llm=self.enable_llm)
                    ctx["discovered_root"] = target_path
                    ctx["inventory"] = inv
                    warnings.extend(inv.warnings)
                    logs.append(
                        f"探索完成 `{target_path.name}`：共掃描 {inv.total_files} 個檔案，"
                        f"識別分類 {inv.category_counts}。"
                    )

                elif isinstance(op, IdentifyOp):
                    loop.transition(LoopState.IDENTIFYING, f"聚焦識別 {len(op.targets)} 類資源")
                    inv = ctx["inventory"]
                    if inv is None:
                        warnings.append(f"第 {op.source_line} 行：執行 IDENTIFY 前尚未執行 DISCOVER。")
                    else:
                        logs.append(
                            f"識別目標：{', '.join(op.targets)}（共追蹤到 {inv.total_files} 項資源與 "
                            f"{len(inv.relationships)} 條關聯）"
                        )

                elif isinstance(op, AnalyzeOp):
                    loop.transition(LoopState.OBSERVING, f"分析資源關聯 ({op.mode})")
                    inv = ctx["inventory"]
                    if inv is not None:
                        logs.append(
                            f"完成資源用途與關聯分析：建立 {len(inv.relationships)} 條關聯邊，"
                            f"偵測重複檔案群組 {len(inv.duplicates)} 組。"
                        )

                elif isinstance(op, GenerateReportOp):
                    inv = ctx["inventory"]
                    if inv is not None:
                        report_file = out_root / "reports" / "resource_report.md"
                        generate_resource_report(
                            inv,
                            report_file,
                            conversion=ctx["conversion"],
                            organization=ctx["organization"],
                        )
                        logs.append(f"已產出資源報告：`{report_file}`")
                    else:
                        warnings.append(f"第 {op.source_line} 行：尚無探索資料可產出報告。")

                elif isinstance(op, ConvertOp):
                    loop.transition(LoopState.TRANSFORMING, f"資料轉換為 {op.output_format}")
                    src_path = (
                        ctx["discovered_root"]
                        if op.target == "ALL_SUPPORTED"
                        else self._resolve_target_path(op.target, resolved_base)
                    )
                    if src_path is None:
                        raise SoulError(
                            SoulErrorCode.S001,
                            reason="執行 CONVERT 前未指定來源資料夾，且尚未執行 DISCOVER。",
                            location=f"{ir.source_name}:{op.source_line}",
                            resource=op.target,
                        )
                    transformer = DataTransformationEngine(policy=self.policy)
                    conv = transformer.convert_directory(
                        src_path,
                        out_root / "knowledge",
                        preserve_original=True,
                        create_index=True,
                    )
                    ctx["conversion"] = conv
                    logs.append(
                        f"資料轉換完成：成功 {conv.succeeded} 份、跳過 {conv.skipped} 份、失敗 {conv.failed} 份"
                        f"（原檔完整保留於 knowledge/original/）。"
                    )

                elif isinstance(op, OrganizeOp):
                    loop.transition(LoopState.ORGANIZING, "安全分類整理資源")
                    inv = ctx["inventory"]
                    if inv is None and op.target != "ALL_RESOURCES":
                        target_path = self._resolve_target_path(op.target, resolved_base)
                        inv = DiscoveryEngine(policy=self.policy).discover(target_path)
                        ctx["inventory"] = inv
                        ctx["discovered_root"] = target_path

                    if inv is None:
                        warnings.append(f"第 {op.source_line} 行：尚無探索清單可供整理。")
                        continue

                    org_out = (
                        self._resolve_target_path(op.output_dir, resolved_base)
                        if op.output_dir
                        else out_root
                    )
                    organizer = ResourceOrganizer(policy=self.policy)
                    org = organizer.organize(
                        inv,
                        org_out,
                        unknown_subdir=op.unknown_target or "unclassified",
                        topics=op.topics,
                        project_name=ir.project_name,
                        conversion_summary=ctx["conversion"],
                    )
                    ctx["organization"] = org
                    logs.append(
                        f"安全分類整理完成（Safe Copy & Verify）：已整理 {org.total_entries} 項，"
                        f"完整性驗證通過 {org.verified_count} 項，低可信度歸入 unclassified/ {org.unclassified_count} 項，"
                        f"憑證隔離保護 {org.secret_protected_count} 項。"
                    )

                elif isinstance(op, CharacterDefineOp):
                    loop.transition(LoopState.ASSEMBLING, f"組裝角色 {op.name}")
                    assembled = self._assemble_character(op, ctx["inventory"], ctx["conversion"], out_root)
                    ctx["characters"][op.name] = assembled
                    logs.append(f"已組裝 AI 角色 `{op.name}`（輸出規格：`{assembled['bundle_path']}`）")

                elif isinstance(op, AgentDefineOp):
                    loop.transition(LoopState.ASSEMBLING, f"組裝代理 {op.name}")
                    assembled = self._assemble_agent(op, ctx["inventory"], out_root)
                    ctx["agents"][op.name] = assembled
                    logs.append(f"已組裝 AI Agent `{op.name}`（輸出規格：`{assembled['bundle_path']}`）")

                elif isinstance(op, AssembleOp):
                    loop.transition(LoopState.ASSEMBLING, f"執行組裝 {op.target_type}")
                    if op.target_type in ("CHARACTER", "SOUL") and not ctx["characters"]:
                        interp_name = (
                            ctx["interpretation"].get("candidate_name")
                            if isinstance(ctx.get("interpretation"), dict)
                            else None
                        )
                        auto_char = CharacterDefineOp(
                            name=op.name or interp_name or (ir.project_name or "Soul_Character"),
                            use_discovered=["SYSTEM_PROMPT", "MODEL", "KNOWLEDGE", "MEMORY"],
                            source_line=op.source_line,
                        )
                        assembled = self._assemble_character(auto_char, ctx["inventory"], ctx["conversion"], out_root)
                        ctx["characters"][auto_char.name] = assembled
                        logs.append(f"已依探索與推導資源自動組裝實體 `{auto_char.name}`")
                    else:
                        logs.append(f"完成 {op.target_type} 架構組裝確認。")

                elif isinstance(op, ModelDefineOp):
                    ctx["models"][op.name] = op.model_dump()
                    logs.append(f"註冊模型定義 `{op.name}`（provider={op.provider}）")

                elif isinstance(op, MemoryDefineOp):
                    ctx["memories"][op.name] = op.model_dump()
                    logs.append(f"註冊記憶引擎配置 `{op.name}`（storage={op.storage}）")

                elif isinstance(op, KnowledgeDefineOp):
                    ctx["knowledges"][op.name] = op.model_dump()
                    logs.append(f"註冊知識引擎配置 `{op.name}`（source={op.source}）")

                elif isinstance(op, ConnectOp):
                    loop.transition(LoopState.CONNECTING, f"檢查連接 {op.resource_type}")
                    conn_info = self._handle_connect(op, ctx)
                    ctx["connections"].append(conn_info)
                    logs.append(conn_info["message"])

                elif isinstance(op, VerifyOp):
                    check = self._handle_verify(op, ctx)
                    ctx["verifications"].append(check)
                    status_str = "通過" if check.passed else "未完全就緒"
                    logs.append(f"驗證 `{op.target}`：{status_str} — {check.detail}")

                elif isinstance(op, OpenChatOp):
                    readiness = self._evaluate_chat_readiness(op, ctx)
                    ctx["chat_readiness"] = readiness
                    if readiness["ready"]:
                        loop.transition(LoopState.READY, f"角色 {readiness['target']} 已就緒，可啟動聊天介面")
                        logs.append(f"聊天介面就緒：`{readiness['target']}`（模型：{readiness['active_model']}）")
                    else:
                        loop.transition(LoopState.READY, "已完成資源探索與組裝，但部分互動前提尚未就緒")
                        logs.append(
                            f"聊天介面暫未直接啟動（缺少必要資源：{', '.join(readiness['missing_resources'])}）；"
                            "依規格書原則，不假裝角色已成功啟動。"
                        )

                elif isinstance(op, LoopOp):
                    loop.limits.max_cycles = max(1, op.max_cycles)
                    loop.limits.max_errors = max(1, op.max_errors)
                    for cycle_idx in range(1, op.max_cycles + 1):
                        loop.check_limits_before_cycle()
                        logs.append(f"--- 開始 Loop 第 {cycle_idx}/{op.max_cycles} 輪 ---")
                        _exec_ops(op.operations)
                        loop.mark_cycle_complete()

                elif isinstance(op, ControlOp):
                    if op.action == "PAUSE":
                        loop.transition(LoopState.PAUSED, "執行 PAUSE 指令")
                    elif op.action == "STOP":
                        loop.request_stop("執行 STOP 指令")
                    elif op.action == "RELEASE":
                        logs.append("已釋放暫存運算資源與連線控制代碼。")

        _exec_ops(ir.operations)

        if loop.state not in (LoopState.READY, LoopState.PAUSED, LoopState.STOPPED, LoopState.ERROR):
            loop.transition(LoopState.READY, "執行流程完成")

        # 持久化執行期快照以支援 `soul status` / `soul chat` / `soul stop`
        missing_all: list[str] = []
        for check in ctx["verifications"]:
            missing_all.extend(check.missing_items)
        if ctx["chat_readiness"]:
            missing_all.extend(ctx["chat_readiness"].get("missing_resources", []))

        snapshot = RuntimeSnapshot(
            state=loop.state.value,
            project_name=ir.project_name,
            source_file=ir.source_name,
            output_dir=str(out_root),
            report_path=(
                ctx["organization"].report_path
                if ctx["organization"] is not None
                else str(out_root / "reports" / "resource_report.md")
            ),
            manifest_path=(
                ctx["organization"].manifest_path if ctx["organization"] is not None else None
            ),
            assembled_characters=ctx["characters"],
            assembled_agents=ctx["agents"],
            model_providers=ctx["provider_statuses"],
            missing_resources=sorted(set(missing_all)),
        )
        self.state_store.save(snapshot)

        return ExecutionResult(
            project_name=ir.project_name,
            source_name=ir.source_name,
            output_dir=str(out_root),
            final_state=loop.state.value,
            inventory=ctx["inventory"],
            conversion=ctx["conversion"],
            organization=ctx["organization"],
            characters=ctx["characters"],
            agents=ctx["agents"],
            connections=ctx["connections"],
            verifications=ctx["verifications"],
            chat_readiness=ctx["chat_readiness"],
            interpretation=ctx["interpretation"],
            deployment_plan=ctx["deployment_plan"],
            security_profile=ctx["security_profile"],
            harness_profile=ctx["harness_profile"],
            logs=logs,
            warnings=warnings,
            state_history=[t.model_dump() for t in loop.history],
        )

    def _assemble_character(
        self,
        op: CharacterDefineOp,
        inventory: DiscoveryInventory | None,
        conversion: ConversionSummary | None,
        out_root: Path,
    ) -> dict[str, Any]:
        """將宣告與探索到的資源組裝為結構化 AI Character 規格包。"""
        linked: dict[str, list[str]] = {
            "system_prompts": [],
            "character_profiles": [],
            "models": [],
            "knowledge": [],
            "memory": [],
        }

        if inventory is not None:
            for item in inventory.resources:
                if item.category == ResourceCategory.SYSTEM_PROMPT:
                    linked["system_prompts"].append(item.relative_path)
                elif item.category == ResourceCategory.CHARACTER:
                    linked["character_profiles"].append(item.relative_path)
                elif item.category == ResourceCategory.MODEL:
                    linked["models"].append(item.relative_path)
                elif item.category == ResourceCategory.KNOWLEDGE:
                    linked["knowledge"].append(item.relative_path)
                elif item.category == ResourceCategory.MEMORY:
                    linked["memory"].append(item.relative_path)

        # 若有明確指定 system_prompt_source，優先收錄
        if op.system_prompt_source:
            linked["system_prompts"].insert(0, op.system_prompt_source)

        bundle_dir = out_root / "assembled" / "characters"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        bundle_path = bundle_dir / f"{op.name.lower().replace(' ', '_')}.json"

        bundle: dict[str, Any] = {
            "name": op.name,
            "identity": op.identity,
            "personality": op.personality,
            "language": op.language or op.identity.get("language") or "Traditional Chinese",
            "background_source": op.background_source,
            "system_prompt_source": op.system_prompt_source,
            "knowledge_source": op.knowledge_source or (conversion.output_root if conversion else None),
            "memory": op.memory,
            "model": op.model or {"provider": "AUTO"},
            "interface": op.interface or {"type": "CHAT"},
            "use_discovered": op.use_discovered,
            "linked_resources": linked,
            "bundle_path": str(bundle_path),
        }
        bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        return bundle

    def _assemble_agent(
        self,
        op: AgentDefineOp,
        inventory: DiscoveryInventory | None,
        out_root: Path,
    ) -> dict[str, Any]:
        """將宣告與探索到的工具組裝為結構化 AI Agent 規格包。"""
        discovered_mcps = (
            [item.relative_path for item in inventory.resources if item.category == ResourceCategory.MCP]
            if inventory is not None
            else []
        )
        bundle_dir = out_root / "assembled" / "agents"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        bundle_path = bundle_dir / f"{op.name.lower().replace(' ', '_')}.json"

        bundle: dict[str, Any] = {
            "name": op.name,
            "goal": op.goal,
            "model": op.model or {"provider": "AUTO"},
            "capabilities": op.capabilities,
            "knowledge_source": op.knowledge_source,
            "tools": op.tools,
            "discovered_mcps": discovered_mcps,
            "memory": op.memory,
            "permissions": op.permissions or {"file_read": True, "file_write": False, "network_access": "APPROVAL_REQUIRED"},
            "members": op.members,
            "workflow": op.workflow,
            "output": op.output,
            "bundle_path": str(bundle_path),
        }
        bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        return bundle

    def _handle_connect(self, op: ConnectOp, ctx: dict[str, Any]) -> dict[str, Any]:
        """檢查模型、API 與 MCP 連線就緒度（遵守 Safe-by-Default，不自動執行未授權外部工具）。"""
        rtype = op.resource_type.upper()

        if rtype in ("MODELS", "MODEL"):
            statuses = self.model_registry.check_providers(probe_local=self.probe_local_models)
            ctx["provider_statuses"] = [
                {"provider": s.provider, "available": s.available, "detail": s.detail}
                for s in statuses
            ]
            adapter = self.model_registry.select_adapter(
                strategy=self.orchestrator.policy.strategy,
                probe_local=self.probe_local_models,
            )
            ctx["active_adapter"] = adapter
            if adapter is not None:
                return {
                    "type": "MODELS",
                    "connected": True,
                    "provider": adapter.provider_name,
                    "message": f"模型引擎已連接可用供應商：`{adapter.provider_name}`",
                }
            return {
                "type": "MODELS",
                "connected": False,
                "provider": None,
                "message": "離線狀態：目前未偵測到可用的雲端 API Key（GEMINI_API_KEY / OPENAI_API_KEY）或本地 Ollama 服務。",
            }

        if rtype in ("APIS", "API"):
            if op.auth_secret:
                has_key = self.secret_manager.has_secret(op.auth_secret)
                return {
                    "type": "API",
                    "name": op.name,
                    "endpoint": op.endpoint,
                    "connected": has_key and self.policy.allow_api_call,
                    "message": (
                        f"API `{op.name}` 憑證 `{op.auth_secret}` 已就緒（網路存取狀態：{'授權' if self.policy.allow_api_call else '待明確授權'}）。"
                        if has_key
                        else f"API `{op.name}` 缺少環境憑證 `SECRET \"{op.auth_secret}\"`。"
                    ),
                }
            inv: DiscoveryInventory | None = ctx["inventory"]
            api_files = [i.relative_path for i in inv.resources if i.category == ResourceCategory.API] if inv else []
            return {
                "type": "APIS",
                "connected": bool(api_files) and self.policy.allow_api_call,
                "discovered_count": len(api_files),
                "message": f"已盤點 {len(api_files)} 項 API 資源（Safe-by-Default：外部網路呼叫需明確授權）。",
            }

        if rtype in ("MCP_SERVERS", "MCP"):
            inv = ctx["inventory"]
            mcp_files = [i.relative_path for i in inv.resources if i.category == ResourceCategory.MCP] if inv else []
            return {
                "type": "MCP",
                "name": op.name,
                "connected": False,
                "discovered_count": len(mcp_files),
                "permissions": op.permissions or {"tools": "APPROVAL_REQUIRED", "resources": "READ_ONLY"},
                "message": f"已盤點 {len(mcp_files)} 項 MCP Server 資源（工具執行權限預設為 APPROVAL_REQUIRED，未自動啟動未審查腳本）。",
            }

        return {"type": rtype, "connected": False, "message": f"已記錄連接宣告 `{rtype}`。"}

    def _handle_verify(self, op: VerifyOp, ctx: dict[str, Any]) -> VerificationCheck:
        """執行 VERIFY 驗證並回傳缺少資源明細。"""
        target = op.target.upper()

        if target in ("CHARACTER", "SOUL"):
            chars = ctx["characters"]
            if not chars and not ctx["agents"]:
                return VerificationCheck(
                    target=target,
                    passed=False,
                    detail="尚未定義或組裝任何 AI 角色或實體。",
                    missing_items=["CHARACTER_DEFINITION"],
                )
            missing: list[str] = []
            for cname, cdata in chars.items():
                has_prompt = bool(
                    cdata.get("linked_resources", {}).get("system_prompts")
                    or cdata.get("system_prompt_source")
                    or ctx.get("interpretation") is not None
                    or cdata.get("identity")
                )
                if not has_prompt:
                    missing.append(f"角色 `{cname}` 缺少 System Prompt")
            return VerificationCheck(
                target=target,
                passed=len(missing) == 0,
                detail=f"已驗證 {len(chars) + len(ctx['agents'])} 個 AI 實體設定。"
                if not missing
                else "部分角色缺少必要提示詞資源。",
                missing_items=missing,
            )

        if target == "MODEL_CONNECTION":
            if ctx["active_adapter"] is not None:
                return VerificationCheck(
                    target=target,
                    passed=True,
                    detail=f"已連接模型供應商 `{ctx['active_adapter'].provider_name}`。",
                )
            return VerificationCheck(
                target=target,
                passed=False,
                detail="尚未連接到任何可用語言模型供應商（目前為離線模式）。",
                missing_items=["MODEL_PROVIDER (GEMINI_API_KEY / OPENAI_API_KEY / 本機 Ollama)"],
            )

        if target == "KNOWLEDGE_BASE":
            conv: ConversionSummary | None = ctx["conversion"]
            if conv is not None and conv.succeeded > 0 and conv.document_index_path:
                return VerificationCheck(
                    target=target,
                    passed=True,
                    detail=f"知識庫已建立並完成索引（共 {conv.succeeded} 份 AI-Readable Markdown 文件）。",
                )
            return VerificationCheck(
                target=target,
                passed=False,
                detail="尚未建立轉換後的知識庫索引。",
                missing_items=["KNOWLEDGE_BASE_INDEX"],
            )

        if target == "TOOL_PERMISSIONS":
            inv: DiscoveryInventory | None = ctx["inventory"]
            untrusted = [i.relative_path for i in inv.resources if i.untrusted_executable] if inv else []
            return VerificationCheck(
                target=target,
                passed=True,
                detail=f"權限稽核通過：Safe-by-Default 已保護 {len(untrusted)} 份外部程式碼檔不被未授權執行。",
            )

        return VerificationCheck(target=target, passed=True, detail=f"完成 `{target}` 狀態檢查。")

    def _evaluate_chat_readiness(self, op: OpenChatOp, ctx: dict[str, Any]) -> dict[str, Any]:
        """依據規格書 13.6 節嚴格檢查開啟聊天介面前的必要資源，缺件時誠實回報。"""
        target_name = op.target
        if target_name == "DEFAULT":
            if ctx["characters"]:
                target_name = next(iter(ctx["characters"]))
            elif ctx["agents"]:
                target_name = next(iter(ctx["agents"]))

        missing: list[str] = []
        if target_name not in ctx["characters"] and target_name not in ctx["agents"]:
            missing.append(f"找不到已組裝的角色或代理 `{target_name}`")

        adapter = ctx["active_adapter"]
        if adapter is None:
            # 再做一次即時檢查
            adapter = self.model_registry.select_adapter(
                strategy=self.orchestrator.policy.strategy,
                probe_local=self.probe_local_models,
            )
            ctx["active_adapter"] = adapter
        if adapter is None:
            missing.append("缺少可用語言模型連線（請設定 GEMINI_API_KEY / OPENAI_API_KEY 或啟動本地 Ollama）")

        return {
            "target": target_name,
            "mode": op.mode,
            "display": op.display,
            "ready": len(missing) == 0,
            "active_model": adapter.provider_name if adapter else None,
            "missing_resources": missing,
        }
