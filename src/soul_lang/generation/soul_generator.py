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
        """生成融合 v0.1 簡潔風格與 v0.2 能力的零衝突 LALR(1) `.souls` 程式（支援純中文／純英文）。"""
        folder_str = Path(request.workspace).as_posix()
        mode_en = request.mode.value.upper()
        mode_zh_map = {
            "AUTO": "自動模式",
            "GUIDED": "引導模式",
            "GOAL_DRIVEN": "目標導向",
        }
        mode_zh = mode_zh_map.get(mode_en, mode_en)

        deploy_en = request.deployment_target.value.upper()
        deploy_zh_map = {
            "LOCAL": "本機",
            "CLOUD": "雲端",
            "DEVICE": "實體裝置",
        }
        deploy_zh = deploy_zh_map.get(deploy_en, deploy_en)

        goal_str = (request.user_goal or f"建立 {entity.identity.role}：{entity.name}").replace('"', "'")
        traits = entity.identity.personality.traits or ["理性", "友善"]
        traits_list = ", ".join(f'"{t}"' for t in traits)
        traits_zh_str = "、".join(traits)
        speaking_zh = "、".join(entity.identity.personality.speaking_style) or "清晰自然"
        speaking_en = ", ".join(entity.identity.personality.speaking_style) or "Clear and helpful"
        agent_enabled = entity.entity_type.value in ("agent", "character_agent", "composite")
        agent_en = "true" if agent_enabled else "false"
        agent_zh = "是" if agent_enabled else "否"

        if request.syntax_mode.lower() == "zh":
            return (
                f'PROJECT "{entity.name}"\n\n'
                f"    # 1. 指定資料夾為靈魂起點\n\n"
                f'    從「{folder_str}」建立靈魂。\n\n'
                f"    模式：\n"
                f"        {mode_zh}\n\n"
                f"    目標：\n"
                f'        "{goal_str}"\n\n'
                f"    # 2. 證據導向推導與人工審閱\n\n"
                f"    推導：\n"
                f"        身份\n"
                f"        人格\n"
                f"        知識\n"
                f"        能力\n"
                f"        關係\n\n"
                f"    審閱：\n"
                f"        需要使用者確認\n"
                f"        顯示證據\n"
                f"        允許覆寫\n\n"
                f"    # 3. 定義 AI 角色、代理與模型\n\n"
                f'    召喚角色 "{entity.name}"\n\n'
                f"    設定：\n"
                f'        身份 = "{entity.identity.role}"\n'
                f'        性格 = "{traits_zh_str}"\n'
                f'        說話風格 = "{speaking_zh}"\n'
                f'        語言 = "{entity.identity.language}"\n'
                f"        記憶 = 持久記憶\n\n"
                f"    代理：\n"
                f"        啟用 = {agent_zh}\n"
                f"        自主層級 = 監督模式\n\n"
                f"    模型：\n"
                f"        供應商 = 自動\n"
                f"        自動備援 = 是\n\n"
                f"    # 4. 部署目標與安全邊界\n\n"
                f"    部署：\n"
                f"        目標 = {deploy_zh}\n\n"
                f"    安全：\n"
                f"        檔案存取 = 僅限讀取\n"
                f"        外部工具 = 需人工審批\n"
                f"        程式碼執行 = 停用\n\n"
                f"    # 5. 組裝、驗證並啟動互動\n\n"
                f"    組裝靈魂。\n"
                f"    驗證靈魂。\n"
                f'    開啟角色 "{entity.name}" 的聊天介面。\n\n'
                f"END\n"
            )

        return (
            f'PROJECT "{entity.name}"\n\n'
            f"    # 1. Start Soul from Folder\n\n"
            f'    CREATE SOUL FROM "{folder_str}"\n\n'
            f"    MODE:\n"
            f"        {mode_en}\n\n"
            f"    GOAL:\n"
            f'        "{goal_str}"\n\n'
            f"    # 2. Evidence-Based Interpretation & Review\n\n"
            f"    INTERPRET:\n"
            f"        IDENTITY\n"
            f"        PERSONALITY\n"
            f"        KNOWLEDGE\n"
            f"        CAPABILITIES\n"
            f"        RELATIONSHIPS\n\n"
            f"    REVIEW:\n"
            f"        REQUIRE_USER_CONFIRMATION\n"
            f"        SHOW_EVIDENCE\n"
            f"        ALLOW_OVERRIDE\n\n"
            f"    # 3. Assemble Character, Agent & Model\n\n"
            f'    CREATE CHARACTER "{entity.name}"\n\n'
            f"    IDENTITY:\n"
            f'        type = "{entity.identity.role}"\n\n'
            f"    PERSONALITY:\n"
            f"        traits = [{traits_list}]\n"
            f'        speaking_style = "{speaking_en}"\n\n'
            f"    LANGUAGE:\n"
            f'        "{entity.identity.language}"\n\n'
            f"    MEMORY:\n"
            f"        enabled = true\n"
            f'        type = "PERSISTENT"\n\n'
            f"    AGENT:\n"
            f"        enabled = {agent_en}\n"
            f"        autonomy = SUPERVISED\n\n"
            f"    MODEL:\n"
            f"        provider = AUTO\n"
            f"        fallback = true\n\n"
            f"    # 4. Deployment & Security Governance\n\n"
            f"    DEPLOY:\n"
            f"        target = {deploy_en}\n\n"
            f"    SECURITY:\n"
            f"        file_access = READ_ONLY\n"
            f"        external_tools = REQUIRE_APPROVAL\n"
            f"        code_execution = DISABLED\n\n"
            f"    # 5. Assemble, Verify & Launch Chat\n\n"
            f"    ASSEMBLE SOUL.\n"
            f"    VERIFY SOUL.\n"
            f'    OPEN CHAT "{entity.name}"\n\n'
            f"END\n"
        )
