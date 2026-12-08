"""Soul Generator — 由探索、風格推導與使用者覆寫生成 SoulEntity 與 `.souls` 程式。"""

from __future__ import annotations

import uuid
from pathlib import Path

from soul_lang.discovery.models import DiscoveryInventory, ResourceCategory
from soul_lang.entities.prompt_renderer import render_system_prompt
from soul_lang.entities.schemas import (
    CreationRequest,
    EntityType,
    GovernanceSpec,
    IdentitySpec,
    InferenceOrigin,
    KnowledgeSpec,
    MemorySpec,
    ModelSpec,
    PersonalitySpec,
    RuntimeSpec,
    SoulEntity,
)
from soul_lang.interpretation.analyzers import load_safe_texts
from soul_lang.interpretation.models import InterpretationResult
from soul_lang.interpretation.persona_synthesizer import synthesize_persona_for_folder
from soul_lang.security.secrets import contains_secrets


class SoulGenerator:
    """從結構化推導結果生成 Portable SoulEntity 與可驗證的 v0.2 `.souls` 程式碼。"""

    def build_entity(
        self,
        request: CreationRequest,
        inventory: DiscoveryInventory,
        interpretation: InterpretationResult,
    ) -> SoulEntity:
        """建構完整的 Portable SoulEntity 物件（AI 角色自動合成風格性格與外貌；AI Agent 維持任務導向）。"""
        knowledge_sources = [
            r.relative_path
            for r in inventory.resources
            if r.category in (ResourceCategory.KNOWLEDGE, ResourceCategory.CHARACTER, ResourceCategory.SYSTEM_PROMPT)
            and not r.has_secrets
            and not contains_secrets(r.file_name)
        ]

        entity_id = f"soul_{uuid.uuid5(uuid.NAMESPACE_URL, f'{inventory.root_path}:{interpretation.candidate_name}').hex[:8]}"
        effective_type = request.preferred_entity_type or interpretation.candidate_entity_type

        # 依資料夾檔名與文本風格自動合成性格、語氣與外貌（若使用者已明確覆寫特質則予以保留）
        texts = load_safe_texts(inventory)
        synth = synthesize_persona_for_folder(inventory, effective_type, texts=texts)
        has_user_traits = bool(
            (interpretation.applied_override and interpretation.applied_override.traits)
            or any(
                a.attribute.startswith("personality.") and a.origin == InferenceOrigin.USER_DEFINED
                for a in interpretation.attributes
            )
        )
        has_user_role = any(
            a.attribute == "identity.role" and a.origin == InferenceOrigin.USER_DEFINED
            for a in interpretation.attributes
        )

        # AI 角色若未由使用者覆寫，使用依資料夾風格隨機合成的性格與說話風格
        if effective_type != EntityType.AGENT and not has_user_traits:
            merged_traits = list(synth.traits)
            merged_style = list(synth.speaking_style)
        else:
            merged_traits = list(interpretation.personality.traits or synth.traits)
            merged_style = list(interpretation.personality.speaking_style or synth.speaking_style)

        final_role = (
            interpretation.candidate_role
            if has_user_role or (interpretation.candidate_role and interpretation.candidate_role != "Knowledge-Grounded AI Character")
            else synth.role_title
        )

        personality = PersonalitySpec(
            traits=merged_traits,
            speaking_style=merged_style,
            values=list(interpretation.personality.values),
            confidence=dict(interpretation.personality.confidence),
        )

        entity = SoulEntity(
            entity_id=entity_id,
            schema_version="0.2.0",
            name=interpretation.candidate_name,
            entity_type=effective_type,
            identity=IdentitySpec(
                role=final_role,
                language=interpretation.language,
                style_archetype=synth.style_archetype,
                appearance=synth.appearance,
                background=interpretation.background_points,
                values=interpretation.personality.values,
                personality=personality,
            ),
            capabilities=interpretation.capabilities,
            model=ModelSpec(provider="auto", model_id=None, fallback=True),
            knowledge=KnowledgeSpec(
                sources=knowledge_sources,
                domains=interpretation.knowledge_domains,
                index="knowledge/index",
            ),
            memory=MemorySpec(session=True, persistent=True, storage_path="memory/memory.sqlite"),
            tools=interpretation.detected_tools,
            runtime=RuntimeSpec(
                target=request.deployment_target,
                state="created",
                autonomy="supervised",
            ),
            governance=GovernanceSpec(
                permission_profile="restricted",
                require_tool_approval=True,
                code_execution_enabled=False,
                allow_cloud_memory_sync=False,
            ),
            evidence_trail=interpretation.attributes,
        )
        # 預先渲染並保存角色／代理 System Prompt，供檢視與直接套用
        entity.identity.generated_system_prompt = render_system_prompt(entity)

        # v0.3.2 保護機制：若資料夾已存在老師鎖定的 `00_角色設定.md` / `edu_persona_lock.json`，
        # 重新組裝時不得覆蓋老師確認過的角色名稱、形象、語氣、教育護欄與角色模式。
        from soul_lang.design.edu_designer import apply_locked_persona_to_entity, load_locked_persona
        from soul_lang.design.models import CandidatePersona, GRADE_LEVEL_LABELS, GradeLevel, TeachingSurvey

        locked = load_locked_persona(inventory.root_path)
        if locked and locked.get("locked") is True:
            persona_raw = locked.get("persona")
            survey_raw = locked.get("survey")
            if isinstance(persona_raw, dict):
                try:
                    locked_persona = CandidatePersona.model_validate(persona_raw)
                    locked_survey = (
                        TeachingSurvey.model_validate(survey_raw)
                        if isinstance(survey_raw, dict)
                        else TeachingSurvey(grade_level=locked_persona.grade_level)
                    )
                    apply_locked_persona_to_entity(entity, locked_persona, locked_survey)
                except Exception:
                    if locked.get("name"):
                        entity.name = str(locked["name"])
                    entity.harness.behavior_mode = "character"
            else:
                if locked.get("name"):
                    entity.name = str(locked["name"])
                try:
                    gl = GradeLevel(str(locked.get("grade_level") or "junior_high"))
                    entity.identity.role = f"教育特化 AI 角色（{GRADE_LEVEL_LABELS[gl]}）"
                except ValueError:
                    pass
                entity.entity_type = EntityType.CHARACTER
                entity.harness.behavior_mode = "character"

        # 若已有審判報告，於重新組裝時自動保留已生效之 D1–D8 審判規範區塊
        from soul_lang.judgment.engine import inject_judgment_norm_into_prompt, load_judgment_report

        existing_judgment = load_judgment_report(Path(inventory.root_path).resolve() / ".soul_package")
        if existing_judgment is not None and existing_judgment.applied_to_entity:
            entity.identity.generated_system_prompt = inject_judgment_norm_into_prompt(
                entity.identity.generated_system_prompt or "",
                existing_judgment,
            )

        return entity

    def generate_souls_code(
        self,
        request: CreationRequest,
        entity: SoulEntity,
    ) -> str:
        """透過 Canonical IR 與 `emit_ir()` 單一出口生成零衝突 LALR(1) `.souls` 程式（支援 zh / en / elvish）。"""
        from soul_lang.language.ir import (
            AgentDefineOp,
            AssembleOp,
            CharacterDefineOp,
            CreateSoulOp,
            CreationModeOp,
            DeployOp,
            HarnessConfigOp,
            InterpretOp,
            ModelDefineOp,
            OpenChatOp,
            ReviewPolicyOp,
            SecurityProfileOp,
            SoulIR,
            UserGoalOp,
            VerifyOp,
        )
        from soul_lang.language.transpiler import Dialect, emit_ir

        folder_str = Path(request.workspace).as_posix()
        goal_str = (request.user_goal or f"建立 {entity.identity.role}：{entity.name}").replace('"', "'")
        traits = entity.identity.personality.traits or ["理性", "友善"]
        speaking_style = (
            "、".join(entity.identity.personality.speaking_style)
            if request.syntax_mode.lower() == "zh"
            else ", ".join(entity.identity.personality.speaking_style)
        ) or ("清晰自然" if request.syntax_mode.lower() == "zh" else "Clear and helpful")
        agent_enabled = entity.entity_type.value in ("agent", "character_agent", "composite")
        behavior_mode = "AGENT" if entity.entity_type == EntityType.AGENT else "CHARACTER"

        ir = SoulIR(
            project_name=entity.name,
            operations=[
                CreateSoulOp(source_folder=folder_str),
                CreationModeOp(mode=request.mode.value.upper()),
                UserGoalOp(goal=goal_str),
                InterpretOp(dimensions=["IDENTITY", "PERSONALITY", "KNOWLEDGE", "CAPABILITIES", "RELATIONSHIPS"]),
                ReviewPolicyOp(require_user_confirmation=True, show_evidence=True, allow_override=True),
                CharacterDefineOp(
                    name=entity.name,
                    identity={"type": entity.identity.role},
                    personality={"traits": list(traits), "speaking_style": speaking_style},
                    language=entity.identity.language,
                    memory={"enabled": True, "type": "PERSISTENT"},
                ),
                AgentDefineOp(
                    name="DEFAULT_AGENT",
                    permissions={"enabled": agent_enabled, "autonomy": "SUPERVISED"},
                ),
                ModelDefineOp(name="DEFAULT_MODEL", provider="AUTO", selection={"fallback": True}),
                DeployOp(target=request.deployment_target.value.upper(), options={"offline_capable": True}),
                SecurityProfileOp(
                    file_access="READ_ONLY",
                    external_tools="REQUIRE_APPROVAL",
                    code_execution="DISABLED",
                ),
                HarnessConfigOp(
                    vibe_html=entity.harness.vibe_html,
                    html_preview=entity.harness.html_preview,
                    image_gen=entity.harness.image_gen,
                    image_provider=entity.harness.image_provider.upper(),
                    behavior_mode=behavior_mode,
                ),
                AssembleOp(target_type="SOUL"),
                VerifyOp(target="SOUL"),
                OpenChatOp(target=entity.name),
            ],
        )
        low_mode = request.syntax_mode.lower()
        dialect: Dialect = low_mode if low_mode in ("zh", "en", "elvish") else "en"  # type: ignore[assignment]
        return emit_ir(ir, dialect=dialect)
