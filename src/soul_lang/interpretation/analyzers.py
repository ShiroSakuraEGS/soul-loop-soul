"""五大 Evidence-Based 分析器（Identity / Personality / Knowledge / Capability / Relationship）。

嚴格遵守規格書 Phase 02 原則：
- 區分 Observed（文件直接證實）、Inferred（證據推導）、User-defined（使用者覆寫）。
- 每項推導必附 EvidenceRef（指向 resource_id、檔案路徑與理由）與信心度。
- 所有外部文件皆視為 untrusted 資料，不可直接成為高權限系統指令。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from soul_lang.discovery.models import DiscoveryInventory, ResourceCategory, ResourceItem
from soul_lang.entities.schemas import (
    CapabilitiesSpec,
    EntityType,
    EvidenceRef,
    InferenceOrigin,
    InferredAttribute,
    PersonalitySpec,
)

# 常見領域關鍵詞對照表（用於離線精準推導角色定位與知識領域）
_DOMAIN_RULES: list[tuple[str, str, list[str]]] = [
    ("香港文學與文化", "香港文學研究者", ["香港文學", "文學評論", "小說", "敘事", "詩歌", "文評", "文學理論", "香港"]),
    ("AI 角色與代理工程", "AI 系統架構與角色設計師", ["soul loop", "ai agent", "ai character", "mcp", "system prompt", "llm"]),
    ("學術與技術研究", "專業研究分析員", ["research", "paper", "論文", "研究報告", "實驗", "methodology", "benchmark"]),
    ("軟體工程與開發", "軟體架構工程師", ["python", "typescript", "api", "fastapi", "architecture", "database", "github"]),
    ("實體裝置與物聯網", "具身互動智能夥伴", ["device_manifest", "sensor", "actuator", "robot", "servo", "microphone", "speaker", "iot"]),
    ("商業策略與治理", "策略與治理顧問", ["business model", "governance", "商業模式", "治理", "策略", "合規"]),
]

# 性格特質關鍵詞偵測規則（特質標籤, 說話風格, 價值觀, 觸發關鍵詞）
_PERSONALITY_RULES: list[tuple[str, str, str, list[str]]] = [
    ("理性分析", "結構清晰、條理分明", "Evidence_Based", ["評論", "分析", "論證", "研究", "report", "benchmark", "架構", "evidence"]),
    ("溫柔體貼", "親切溫和、富同理心", "Empathy", ["溫柔", "親切", "陪伴", "gentle", "warm", "friendly", "同理"]),
    ("好奇探索", "善於提問、樂於共創", "Curiosity", ["好奇", "探索", "靈感", "curious", "discover", "explore"]),
    ("細膩敏銳", "重視文本細節與語境", "Attention_To_Detail", ["細膩", "敘事", "文本", "意象", "觀察", "nuance", "literary"]),
    ("機智幽默", "偶爾帶點輕快吐槽", "Playfulness", ["毒舌", "幽默", "俏皮", "playful", "witty", "吐槽"]),
    ("嚴謹審慎", "注重安全邊界與驗證", "Intellectual_Honesty", ["安全", "驗證", "權限", "security", "verify", "audit", "policy"]),
]


def load_safe_texts(inventory: DiscoveryInventory, *, max_chars_per_file: int = 12000) -> dict[str, str]:
    """唯讀載入資料夾中純文字類檔案內容供五大分析器檢視。"""
    texts: dict[str, str] = {}
    text_formats = {"MARKDOWN", "TXT", "JSON", "YAML", "CSV", "HTML", "XML", "PYTHON", "SOULS"}
    for item in inventory.resources:
        if item.detected_format in text_formats and item.size_bytes <= 1_000_000:
            try:
                texts[item.resource_id] = Path(item.path).read_text(encoding="utf-8", errors="replace")[:max_chars_per_file]
            except OSError:
                continue
    return texts


def detect_device_manifest(inventory: DiscoveryInventory, texts: dict[str, str]) -> dict[str, Any] | None:
    """檢查資料夾中是否包含實體裝置能力清單（device_manifest.json）。"""
    for item in inventory.resources:
        low = item.relative_path.lower()
        if "device" in low and item.detected_format == "JSON":
            raw = texts.get(item.resource_id, "")
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict) and ("device_id" in parsed or "capabilities" in parsed):
                    parsed["_source_resource_id"] = item.resource_id
                    parsed["_source_path"] = item.relative_path
                    return parsed
            except Exception:
                continue
    return None


def analyze_identity(
    inventory: DiscoveryInventory,
    texts: dict[str, str],
    *,
    user_goal: str | None = None,
    preferred_name: str | None = None,
) -> tuple[str, str, str, list[str], str | None, list[InferredAttribute]]:
    """分析器 1 — Identity Analyzer：推導候選名稱、角色定位、語言與背景（附證據）。"""
    attrs: list[InferredAttribute] = []
    background: list[str] = []
    observed_name: str | None = None
    observed_prompt: str | None = None

    # 1. 優先尋找直接觀測（Observed）的角色檔案與 System Prompt
    for item in inventory.resources:
        text = texts.get(item.resource_id, "")
        if item.category == ResourceCategory.SYSTEM_PROMPT and observed_prompt is None and text:
            observed_prompt = text[:1500]
            attrs.append(
                InferredAttribute(
                    attribute="identity.prompt_reference",
                    value=item.relative_path,
                    confidence=0.95,
                    evidence=[
                        EvidenceRef(
                            resource_id=item.resource_id,
                            source_path=item.relative_path,
                            location="document:full",
                            reason="直接觀測到 System Prompt 文件（僅作風格參考，不覆蓋安全治理）",
                        )
                    ],
                    inference_method="rule_based",
                    origin=InferenceOrigin.OBSERVED,
                )
            )
        if item.category in (ResourceCategory.CHARACTER, ResourceCategory.SYSTEM_PROMPT) and text:
            name_m = re.search(r"(?:名稱|名字|角色名|Name|名為)\s*[:：]?\s*([A-Za-z0-9_\u4e00-\u9fff]{2,20})", text)
            if name_m and observed_name is None:
                observed_name = name_m.group(1).strip("（）() ")
                attrs.append(
                    InferredAttribute(
                        attribute="identity.name",
                        value=observed_name,
                        confidence=0.94,
                        evidence=[
                            EvidenceRef(
                                resource_id=item.resource_id,
                                source_path=item.relative_path,
                                location="section:identity",
                                reason=f"檔案中直接出現角色名稱 `{observed_name}`",
                            )
                        ],
                        inference_method="rule_based",
                        origin=InferenceOrigin.OBSERVED,
                    )
                )
            # 擷取簡短背景行
            for line in text.splitlines():
                stripped = line.strip(" -*#\t")
                if len(stripped) >= 12 and not stripped.startswith(("http", "{", "}")):
                    if any(k in stripped for k in ("背景", "誕生", "擅長", "定位", "研究", "backstory", "role")):
                        background.append(stripped[:140])

    # 2. 掃描整體語料以推導領域定位與主要語言
    combined = "\n".join(texts.values())
    combined_low = combined.lower()
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", combined))
    language = "Traditional Chinese" if zh_chars >= 20 or (user_goal and re.search(r"[\u4e00-\u9fff]", user_goal)) else "English"

    matched_role = "知識整理與對話型 AI 角色" if language == "Traditional Chinese" else "Knowledge-Grounded AI Character"
    best_hits = 0
    best_domain = ""
    for domain_name, role_title, keywords in _DOMAIN_RULES:
        hits = sum(combined_low.count(kw.lower()) for kw in keywords)
        if user_goal:
            hits += sum(3 for kw in keywords if kw.lower() in user_goal.lower())
        if hits > best_hits:
            best_hits = hits
            matched_role = role_title
            best_domain = domain_name

    if best_domain:
        # 找出提供該領域關鍵詞的實際檔案作為來源證據
        ev_refs: list[EvidenceRef] = []
        for item in inventory.resources:
            t_low = texts.get(item.resource_id, "").lower()
            for domain_name, _, keywords in _DOMAIN_RULES:
                if domain_name == best_domain and any(kw.lower() in t_low for kw in keywords):
                    ev_refs.append(
                        EvidenceRef(
                            resource_id=item.resource_id,
                            source_path=item.relative_path,
                            location="content:domain_terms",
                            reason=f"檔案反覆包含「{best_domain}」領域術語與脈絡",
                        )
                    )
                    break
            if len(ev_refs) >= 3:
                break
        attrs.append(
            InferredAttribute(
                attribute="identity.role",
                value=matched_role,
                confidence=min(0.90, round(0.65 + best_hits * 0.03, 2)),
                evidence=ev_refs,
                inference_method="rule_based",
                origin=InferenceOrigin.INFERRED,
            )
        )
        background.insert(0, f"核心領域來自工作區中的「{best_domain}」相關檔案集合（共 {inventory.total_files} 份資源）。")

    if user_goal:
        attrs.append(
            InferredAttribute(
                attribute="identity.user_goal",
                value=user_goal,
                confidence=1.0,
                evidence=[],
                inference_method="user_input",
                origin=InferenceOrigin.USER_DEFINED,
                user_confirmed=True,
            )
        )
        background.insert(0, f"使用者指定目標：{user_goal}")

    folder_clean = re.sub(r"[^A-Za-z0-9_\u4e00-\u9fff]+", "_", Path(inventory.root_path).name).strip("_") or "Soul"
    final_name = preferred_name or observed_name or f"{folder_clean}_Soul"
    return final_name, matched_role, language, background[:6], observed_prompt, attrs


def analyze_personality(
    inventory: DiscoveryInventory,
    texts: dict[str, str],
) -> tuple[PersonalitySpec, list[InferredAttribute]]:
    """分析器 2 — Personality Analyzer：推導結構化特質、說話風格與價值觀（附來源證據）。"""
    traits: list[str] = []
    styles: list[str] = []
    values: list[str] = []
    confidence_map: dict[str, float] = {}
    attrs: list[InferredAttribute] = []

    for trait, style, value_code, keywords in _PERSONALITY_RULES:
        matched_refs: list[EvidenceRef] = []
        total_hits = 0
        has_observed_profile = False

        for item in inventory.resources:
            text = texts.get(item.resource_id, "")
            t_low = text.lower()
            hits = sum(t_low.count(kw.lower()) for kw in keywords)
            if hits > 0:
                total_hits += hits
                if item.category in (ResourceCategory.CHARACTER, ResourceCategory.SYSTEM_PROMPT):
                    has_observed_profile = True
                matched_refs.append(
                    EvidenceRef(
                        resource_id=item.resource_id,
                        source_path=item.relative_path,
                        location="section:style_and_tone",
                        reason=f"偵測到與「{trait}」相符的語彙特徵（命中 {hits} 次）",
                    )
                )

        if total_hits > 0:
            conf = min(0.93, round(0.62 + min(total_hits, 10) * 0.03, 2))
            origin = InferenceOrigin.OBSERVED if has_observed_profile else InferenceOrigin.INFERRED
            traits.append(trait)
            if style not in styles:
                styles.append(style)
            if value_code not in values:
                values.append(value_code)
            confidence_map[trait] = conf
            attrs.append(
                InferredAttribute(
                    attribute=f"personality.{trait}",
                    value=True,
                    confidence=conf,
                    evidence=matched_refs[:3],
                    inference_method="rule_based",
                    origin=origin,
                    user_confirmed=False,
                )
            )

    if not traits:
        traits = ["理性清晰", "友善協作"]
        styles = ["簡潔明確"]
        values = ["Intellectual_Honesty"]
        confidence_map = {"理性清晰": 0.65, "友善協作": 0.65}

    spec = PersonalitySpec(
        traits=traits[:5],
        speaking_style=styles[:4],
        values=values[:4],
        confidence=confidence_map,
    )
    return spec, attrs


def analyze_knowledge(
    inventory: DiscoveryInventory,
    texts: dict[str, str],
) -> tuple[list[str], list[InferredAttribute]]:
    """分析器 3 — Knowledge Analyzer：分析知識覆蓋領域與可索引來源。"""
    combined_low = "\n".join(texts.values()).lower()
    domains: list[str] = []
    attrs: list[InferredAttribute] = []

    for domain_name, _, keywords in _DOMAIN_RULES:
        hits = sum(combined_low.count(kw.lower()) for kw in keywords)
        if hits >= 2:
            domains.append(domain_name)

    knowledge_items = [
        r for r in inventory.resources if r.category in (ResourceCategory.KNOWLEDGE, ResourceCategory.CHARACTER, ResourceCategory.SYSTEM_PROMPT)
    ]
    if knowledge_items:
        attrs.append(
            InferredAttribute(
                attribute="knowledge.coverage",
                value={"domains": domains or ["一般文件知識"], "document_count": len(knowledge_items)},
                confidence=0.90,
                evidence=[
                    EvidenceRef(
                        resource_id=r.resource_id,
                        source_path=r.relative_path,
                        location="file:knowledge",
                        reason=f"可轉換與檢索的 `{r.detected_format}` 檔案",
                    )
                    for r in knowledge_items[:4]
                ],
                inference_method="rule_based",
                origin=InferenceOrigin.OBSERVED,
            )
        )

    return domains or ["一般工作區知識"], attrs


def analyze_capabilities(
    inventory: DiscoveryInventory,
    *,
    device_manifest: dict[str, Any] | None = None,
    preferred_entity_type: EntityType | None = None,
    user_goal: str | None = None,
) -> tuple[EntityType, CapabilitiesSpec, list[dict[str, Any]], list[InferredAttribute]]:
    """分析器 4 — Capability Analyzer：依真實工具與檔案決定建議 EntityType 與受控能力。"""
    has_character = any(r.category in (ResourceCategory.CHARACTER, ResourceCategory.SYSTEM_PROMPT) for r in inventory.resources)
    mcp_items = [r for r in inventory.resources if r.category == ResourceCategory.MCP]
    api_items = [r for r in inventory.resources if r.category == ResourceCategory.API]
    knowledge_items = [r for r in inventory.resources if r.category == ResourceCategory.KNOWLEDGE]
    has_tools = bool(mcp_items or api_items)

    detected_tools: list[dict[str, Any]] = []
    for item in mcp_items:
        detected_tools.append(
            {
                "type": "MCP",
                "name": Path(item.relative_path).stem,
                "source": item.relative_path,
                "approval": "APPROVAL_REQUIRED",
                "untrusted_executable": item.untrusted_executable,
            }
        )
    for item in api_items:
        detected_tools.append(
            {
                "type": "API",
                "name": Path(item.relative_path).stem,
                "source": item.relative_path,
                "approval": "APPROVAL_REQUIRED",
                "has_secrets": item.has_secrets,
            }
        )

    # 建議 EntityType：若同時具備角色與工具/研究目標，建議 character_agent
    if preferred_entity_type is not None:
        entity_type = preferred_entity_type
    elif has_character and has_tools:
        entity_type = EntityType.CHARACTER_AGENT
    elif has_tools and not has_character:
        entity_type = EntityType.AGENT
    elif user_goal and any(k in user_goal.lower() for k in ("研究", "research", "分析", "agent", "任務")):
        entity_type = EntityType.CHARACTER_AGENT if has_character else EntityType.AGENT
    else:
        entity_type = EntityType.CHARACTER

    caps = CapabilitiesSpec(
        conversation=True,
        knowledge_retrieval=bool(knowledge_items or has_character),
        research=bool(knowledge_items or (user_goal and ("研究" in user_goal or "research" in user_goal.lower()))),
        # Safe-by-Default：即使偵測到外部工具，預設 tool_execution 維持 False，待使用者審批才開啟
        tool_execution=False,
        embodied_actions=bool(device_manifest is not None),
    )

    ev_refs = [
        EvidenceRef(
            resource_id=r.resource_id,
            source_path=r.relative_path,
            location="capability:tool",
            reason=f"偵測到外部 {r.category.value} 資源（預設需審批才啟用執行）",
        )
        for r in (mcp_items + api_items)[:4]
    ]
    if not ev_refs and inventory.resources:
        ev_refs = [
            EvidenceRef(
                resource_id=r.resource_id,
                source_path=r.relative_path,
                location="capability:profile_or_knowledge",
                reason=f"資料夾主要包含 `{r.category.value}` 資源，未含外部 API/MCP，適合組裝為 `{entity_type.value}`",
            )
            for r in inventory.resources[:3]
        ]
    attrs = [
        InferredAttribute(
            attribute="capabilities.entity_type",
            value=entity_type.value,
            confidence=0.86 if preferred_entity_type is None else 1.0,
            evidence=ev_refs,
            inference_method="user_input" if preferred_entity_type else "rule_based",
            origin=InferenceOrigin.USER_DEFINED if preferred_entity_type else InferenceOrigin.INFERRED,
            user_confirmed=preferred_entity_type is not None,
        )
    ]
    return entity_type, caps, detected_tools, attrs


def build_clarification_questions(
    entity_type: EntityType,
    personality: PersonalitySpec,
    detected_tools: list[dict[str, Any]],
    device_manifest: dict[str, Any] | None,
) -> list[str]:
    """依據推導結果主動產生需要使用者審閱確認的問題清單（規格書 Phase 02）。"""
    questions: list[str] = []
    if personality.traits:
        questions.append(f"是否確認採用推導出的性格特質（{'、'.join(personality.traits)}）？您可隨時以 UserReviewOverride 修改。")
    if detected_tools:
        questions.append(
            f"資料夾內偵測到 {len(detected_tools)} 項外部 API / MCP 工具，預設為停用審批態；是否授權此 `{entity_type.value}` 在監督下呼叫工具？"
        )
    if device_manifest is not None:
        questions.append(
            f"偵測到實體裝置清單 `{device_manifest.get('device_id', 'unknown')}`，是否僅先在模擬器驗證，並保持馬達控制（motion）為預設停用？"
        )
    questions.append("是否確認保留所有私人記憶於本機 SQLite，且未經明確授權不同步至雲端？")
    return questions
