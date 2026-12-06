"""Soul Interpretation Engine — 整合五大分析器與使用者覆寫保護（規格書 Phase 02）。"""

from __future__ import annotations

from soul_lang.discovery.models import DiscoveryInventory
from soul_lang.entities.schemas import (
    CreationRequest,
    EvidenceRef,
    InferenceOrigin,
    InferredAttribute,
    UserReviewOverride,
)
from soul_lang.interpretation.analyzers import (
    analyze_capabilities,
    analyze_identity,
    analyze_knowledge,
    analyze_personality,
    build_clarification_questions,
    detect_device_manifest,
    load_safe_texts,
)
from soul_lang.interpretation.models import InterpretationResult


class SoulInterpretationEngine:
    """Evidence-Based Soul Interpretation 引擎。

    提供：
    1. `interpret()`：針對 DiscoveryInventory 執行五大分析器，輸出可追溯證據與待確認問題。
    2. `apply_override()`：套用使用者的修改覆蓋（User-defined），同時保留原始推導快照，
       確保未來重新掃描資料夾時絕不會覆蓋使用者的心血設定。
    """

    def interpret(
        self,
        inventory: DiscoveryInventory,
        request: CreationRequest,
        *,
        override: UserReviewOverride | None = None,
    ) -> InterpretationResult:
        """對探索清單執行五大分析器（Identity / Personality / Knowledge / Capability / Relationship）。"""
        texts = load_safe_texts(inventory)
        device_manifest = detect_device_manifest(inventory, texts)

        # 1. Identity Analyzer
        name, role, language, background, observed_prompt, id_attrs = analyze_identity(
            inventory,
            texts,
            user_goal=request.user_goal,
            preferred_name=request.preferred_name,
        )
        # 2. Personality Analyzer
        personality, p_attrs = analyze_personality(inventory, texts)
        # 3. Knowledge Analyzer
        domains, k_attrs = analyze_knowledge(inventory, texts)
        # 4. Capability Analyzer
        entity_type, caps, tools, c_attrs = analyze_capabilities(
            inventory,
            device_manifest=device_manifest,
            preferred_entity_type=request.preferred_entity_type,
            user_goal=request.user_goal,
        )
        # 5. Relationship Analyzer（整合 Discovery 第四層關聯邊為可追溯屬性）
        rel_attrs: list[InferredAttribute] = []
        if inventory.relationships:
            rel_attrs.append(
                InferredAttribute(
                    attribute="relationships.graph",
                    value={"edge_count": len(inventory.relationships)},
                    confidence=0.82,
                    evidence=[
                        EvidenceRef(
                            resource_id=e.source_id,
                            source_path=e.source_path,
                            location=f"link->{e.target_path}",
                            reason=e.evidence,
                        )
                        for e in inventory.relationships[:4]
                    ],
                    inference_method="rule_based",
                    origin=InferenceOrigin.INFERRED,
                )
            )

        questions = build_clarification_questions(entity_type, personality, tools, device_manifest)

        result = InterpretationResult(
            workspace=inventory.root_path,
            candidate_name=name,
            candidate_role=role,
            candidate_entity_type=entity_type,
            language=language,
            background_points=background,
            personality=personality,
            knowledge_domains=domains,
            capabilities=caps,
            detected_tools=tools,
            detected_device_manifest=device_manifest,
            observed_prompt_excerpt=observed_prompt,
            attributes=[*id_attrs, *p_attrs, *k_attrs, *c_attrs, *rel_attrs],
            questions_for_user=questions,
            original_inference_snapshot={
                "candidate_name": name,
                "candidate_role": role,
                "candidate_entity_type": entity_type.value,
                "language": language,
                "traits": list(personality.traits),
                "speaking_style": list(personality.speaking_style),
                "values": list(personality.values),
            },
        )

        if override is not None:
            result = self.apply_override(result, override)
        return result

    def apply_override(
        self,
        result: InterpretationResult,
        override: UserReviewOverride,
    ) -> InterpretationResult:
        """套用使用者審閱後的修改，明確標記為 USER_DEFINED 並保留原始推導不遺失。"""
        updated = result.model_copy(deep=True)
        updated.applied_override = override

        if override.name:
            updated.candidate_name = override.name
            updated.attributes.append(
                InferredAttribute(
                    attribute="identity.name",
                    value=override.name,
                    confidence=1.0,
                    inference_method="user_override",
                    origin=InferenceOrigin.USER_DEFINED,
                    user_confirmed=True,
                )
            )

        if override.entity_type is not None:
            updated.candidate_entity_type = override.entity_type

        if override.role:
            updated.candidate_role = override.role
            updated.attributes.append(
                InferredAttribute(
                    attribute="identity.role",
                    value=override.role,
                    confidence=1.0,
                    inference_method="user_override",
                    origin=InferenceOrigin.USER_DEFINED,
                    user_confirmed=True,
                )
            )

        if override.language:
            updated.language = override.language

        if override.traits is not None:
            updated.personality.traits = list(override.traits)
            for t in override.traits:
                updated.personality.confidence[t] = 1.0
                updated.attributes.append(
                    InferredAttribute(
                        attribute=f"personality.{t}",
                        value=True,
                        confidence=1.0,
                        inference_method="user_override",
                        origin=InferenceOrigin.USER_DEFINED,
                        user_confirmed=True,
                    )
                )

        if override.speaking_style is not None:
            updated.personality.speaking_style = list(override.speaking_style)

        if override.values is not None:
            updated.personality.values = list(override.values)

        if override.enable_tool_execution is not None:
            updated.capabilities.tool_execution = override.enable_tool_execution

        if override.confirmed:
            for attr in updated.attributes:
                attr.user_confirmed = True

        return updated
