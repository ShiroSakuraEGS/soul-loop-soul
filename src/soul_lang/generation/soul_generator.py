"""Soul Generator — 由 Discovery + Interpretation + User Override 生成 SoulEntity 與 v0.2 `.souls`（Phase 03）。"""

from __future__ import annotations

import uuid
from pathlib import Path

from soul_lang.discovery.models import DiscoveryInventory, ResourceCategory
from soul_lang.entities.schemas import (
    CreationRequest,
    GovernanceSpec,
    IdentitySpec,
    KnowledgeSpec,
    MemorySpec,
    ModelSpec,
    RuntimeSpec,
    SoulEntity,
)
from soul_lang.interpretation.models import InterpretationResult


class SoulGenerator:
    """從結構化推導結果生成 Portable SoulEntity 與可驗證的 v0.2 `.souls` 程式碼。"""

    def build_entity(
        self,
        request: CreationRequest,
        inventory: DiscoveryInventory,
        interpretation: InterpretationResult,
    ) -> SoulEntity:
        """建構完整的 Portable SoulEntity 物件。"""
        knowledge_sources = [
            r.relative_path
            for r in inventory.resources
            if r.category in (ResourceCategory.KNOWLEDGE, ResourceCategory.CHARACTER, ResourceCategory.SYSTEM_PROMPT)
        ]

        entity_id = f"soul_{uuid.uuid5(uuid.NAMESPACE_URL, f'{inventory.root_path}:{interpretation.candidate_name}').hex[:8]}"

        return SoulEntity(
            entity_id=entity_id,
            schema_version="0.2.0",
            name=interpretation.candidate_name,
            entity_type=interpretation.candidate_entity_type,
            identity=IdentitySpec(
                role=interpretation.candidate_role,
                language=interpretation.language,
                background=interpretation.background_points,
                values=interpretation.personality.values,
                personality=interpretation.personality,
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

    def generate_souls_code(
        self,
        request: CreationRequest,
        entity: SoulEntity,
    ) -> str:
        """生成符合 SPEC_0.2 零衝突 LALR(1) 語法的 `.souls` 程式（支援中文／英文）。"""
        folder_str = Path(request.workspace).as_posix()
        mode_str = request.mode.value.upper()
        deploy_str = request.deployment_target.value.upper()
        goal_str = (request.user_goal or f"建立 {entity.identity.role}：{entity.name}").replace('"', "'")
        traits_list = ", ".join(f'"{t}"' for t in (entity.identity.personality.traits or ["理性", "友善"]))
        agent_enabled = "TRUE" if entity.entity_type.value in ("agent", "character_agent", "composite") else "FALSE"

        if request.syntax_mode.lower() == "zh":
            return (
                f'PROJECT "{entity.name}"\n\n'
                f'    從「{folder_str}」建立靈魂\n\n'
                f"    模式：\n"
                f"        {mode_str}\n"
                f"    END\n\n"
                f"    目標：\n"
                f'        "{goal_str}"\n'
                f"    END\n\n"
                f"    推導：\n"
                f"        IDENTITY\n"
                f"        PERSONALITY\n"
                f"        KNOWLEDGE\n"
                f"        CAPABILITIES\n"
                f"        RELATIONSHIPS\n"
                f"    END\n\n"
                f"    審閱：\n"
                f"        REQUIRE_USER_CONFIRMATION\n"
                f"        SHOW_EVIDENCE\n"
                f"        ALLOW_OVERRIDE\n"
                f"    END\n\n"
                f"    CHARACTER:\n"
                f"        PERSONALITY = [{traits_list}]\n"
                f'        SPEAKING_STYLE = "{", ".join(entity.identity.personality.speaking_style) or "清晰自然"}"\n'
                f"        MEMORY = PERSISTENT\n"
                f"    END\n\n"
                f"    AGENT:\n"
                f"        ENABLE = {agent_enabled}\n"
                f"        AUTONOMY = SUPERVISED\n"
                f"    END\n\n"
                f"    MODEL:\n"
                f"        PROVIDER = AUTO\n"
                f"        FALLBACK = TRUE\n"
                f"    END\n\n"
                f"    部署：\n"
                f"        TARGET = {deploy_str}\n"
                f"    END\n\n"
                f"    安全：\n"
                f"        FILE_ACCESS = READ_ONLY\n"
                f"        EXTERNAL_TOOLS = REQUIRE_APPROVAL\n"
                f"        CODE_EXECUTION = DISABLED\n"
                f"    END\n\n"
                f"    組裝靈魂\n"
                f"    驗證靈魂\n"
                f"    OPEN CHAT\n\n"
                f"END\n"
            )

        return (
            f'PROJECT "{entity.name}"\n\n'
            f'    CREATE SOUL FROM "{folder_str}"\n\n'
            f"    MODE:\n"
            f"        {mode_str}\n"
            f"    END\n\n"
            f"    GOAL:\n"
            f'        "{goal_str}"\n'
            f"    END\n\n"
            f"    INTERPRET:\n"
            f"        IDENTITY\n"
            f"        PERSONALITY\n"
            f"        KNOWLEDGE\n"
            f"        CAPABILITIES\n"
            f"        RELATIONSHIPS\n"
            f"    END\n\n"
            f"    REVIEW:\n"
            f"        REQUIRE_USER_CONFIRMATION\n"
            f"        SHOW_EVIDENCE\n"
            f"        ALLOW_OVERRIDE\n"
            f"    END\n\n"
            f"    CHARACTER:\n"
            f"        PERSONALITY = [{traits_list}]\n"
            f'        SPEAKING_STYLE = "{", ".join(entity.identity.personality.speaking_style) or "Clear and helpful"}"\n'
            f"        MEMORY = PERSISTENT\n"
            f"    END\n\n"
            f"    AGENT:\n"
            f"        ENABLE = {agent_enabled}\n"
            f"        AUTONOMY = SUPERVISED\n"
            f"    END\n\n"
            f"    MODEL:\n"
            f"        PROVIDER = AUTO\n"
            f"        FALLBACK = TRUE\n"
            f"    END\n\n"
            f"    DEPLOY:\n"
            f"        TARGET = {deploy_str}\n"
            f"    END\n\n"
            f"    SECURITY:\n"
            f"        FILE_ACCESS = READ_ONLY\n"
            f"        EXTERNAL_TOOLS = REQUIRE_APPROVAL\n"
            f"        CODE_EXECUTION = DISABLED\n"
            f"    END\n\n"
            f"    ASSEMBLE SOUL\n"
            f"    VERIFY SOUL\n"
            f"    OPEN CHAT\n\n"
            f"END\n"
        )
