"""Soul Loop Soul 0.3 — 三方言雙向轉譯引擎（`zh ⇄ en ⇄ elvish` 與精靈語加密封印）。

透過 Canonical IR 作為中介表示，實現：
1. `zh -> en` / `en -> zh` 自動無損互轉。
2. `zh / en -> elvish`（可讀靈紋精靈語，可直接由編譯器執行）與反向轉回 `zh / en`。
3. 傳入密鑰 `key` 時，自動將輸出加密封印為 `elvish_sealed` 符文碑文；
   輸入端若為加密封印，傳入 `decryption_key` 即可驗證完整性並還原為任一目標方言。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.language.elvish import (
    CANONICAL_ITEM_TO_ELVISH,
    CANONICAL_KEY_TO_ELVISH,
    CANONICAL_VAL_TO_ELVISH,
    is_elvish_dialect,
    is_sealed_elvish,
    seal_souls_elvish,
    unseal_souls_elvish,
)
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
from soul_lang.language.parser import compile_ir
from soul_lang.language.semantic import validate_ir

Dialect = Literal["zh", "en", "elvish"]
DetectedDialect = Literal["zh", "en", "elvish", "elvish_sealed"]

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")

_ITEM_TO_ZH: dict[str, str] = {
    "LANGUAGE_MODEL": "所有語言模型",
    "API": "所有 API",
    "MCP_SERVER": "所有 MCP Server",
    "SYSTEM_PROMPT": "所有 System Prompt",
    "CHARACTER_PROFILE": "所有角色設定",
    "KNOWLEDGE": "所有知識文件",
    "MEMORY": "所有記憶資料",
    "DOCUMENT_INDEX": "文件索引",
    "KNOWLEDGE_BASE": "知識庫",
    "METADATA": "Metadata",
    "AUTO": "自動模式",
    "GUIDED": "引導模式",
    "GOAL_DRIVEN": "目標導向",
    "IDENTITY": "身份",
    "PERSONALITY": "人格",
    "CAPABILITIES": "能力",
    "RELATIONSHIPS": "關係",
    "REQUIRE_USER_CONFIRMATION": "需要使用者確認",
    "SHOW_EVIDENCE": "顯示證據",
    "ALLOW_OVERRIDE": "允許覆寫",
}

_USE_DISCOVERED_TO_ZH: dict[str, str] = {
    "SYSTEM_PROMPT": "已識別的 System Prompt",
    "MODEL": "已識別的語言模型",
    "KNOWLEDGE": "已識別的知識庫",
    "MEMORY": "已識別的記憶",
}

_ENUM_TO_ZH: dict[str, str] = {
    "LOCAL": "本機",
    "CLOUD": "雲端",
    "DEVICE": "實體裝置",
    "READ_ONLY": "僅限讀取",
    "REQUIRE_APPROVAL": "需人工審批",
    "DISABLED": "停用",
    "SANDBOXED": "沙盒模式",
    "SUPERVISED": "監督模式",
    "MANUAL": "手動模式",
    "PERSISTENT": "持久記憶",
    "AUTO": "自動",
    "CHARACTER": "角色型",
    "AGENT": "代理型",
    "FLUX": "FLUX",
    "POLLINATIONS": "POLLINATIONS",
    "EDU": "教育模式",
    "ELEMENTARY_MID": "國小中年級",
    "ELEMENTARY_HIGH": "國小高年級",
    "JUNIOR_HIGH": "國中",
    "SENIOR_HIGH": "高中",
    "UNIVERSITY": "大學",
    "PUBLIC": "一般民眾",
}


class TranspileResult(BaseModel):
    """方言互轉與精靈語加密／解密結果。"""

    source_dialect: DetectedDialect
    target_dialect: str
    encrypted: bool = False
    code: str
    operation_count: int = 0
    roundtrip_verified: bool = False
    warnings: list[str] = Field(default_factory=list)


def detect_souls_dialect(source: str) -> DetectedDialect:
    """自動偵測 `.souls` 原始碼所屬方言（`zh` / `en` / `elvish` / `elvish_sealed`）。"""
    if is_sealed_elvish(source):
        return "elvish_sealed"
    if is_elvish_dialect(source):
        return "elvish"
    # 排除註解與雙引號字串字面量（使用者資料可能是中文，但語法本身為英文）
    stripped_lines: list[str] = []
    for line in source.splitlines():
        no_comment = line.split("#", 1)[0]
        no_strings = re.sub(r'"(?:\\.|[^"\\])*"', '""', no_comment)
        stripped_lines.append(no_strings)
    if _CJK_RE.search("\n".join(stripped_lines)):
        return "zh"
    return "en"


def _q(text: str) -> str:
    """安全產生雙引號字串字面量。"""
    return json.dumps(str(text), ensure_ascii=False)


def _bool_token(val: bool, dialect: Dialect) -> str:
    if dialect == "zh":
        return "是" if val else "否"
    if dialect == "elvish":
        return "ᛇ" if val else "⊘"
    return "true" if val else "false"


def _enum_token(val: str, dialect: Dialect) -> str:
    upper = str(val).upper()
    if dialect == "zh":
        return _ENUM_TO_ZH.get(upper, upper)
    if dialect == "elvish":
        return CANONICAL_VAL_TO_ELVISH.get(upper, upper)
    return upper


def _item_token(item: str, dialect: Dialect, *, for_use_discovered: bool = False) -> str:
    upper = str(item).upper()
    if dialect == "zh":
        if for_use_discovered and upper in _USE_DISCOVERED_TO_ZH:
            return _USE_DISCOVERED_TO_ZH[upper]
        return _ITEM_TO_ZH.get(upper, item)
    if dialect == "elvish":
        return CANONICAL_ITEM_TO_ELVISH.get(upper, item)
    return upper


def _emit_op(op: IROperation, dialect: Dialect, indent: str) -> list[str]:
    """將單一 Canonical IR 節點序列化為指定方言之程式碼行。"""
    sub = indent + "    "
    lines: list[str] = []

    if isinstance(op, CreateSoulOp):
        if dialect == "zh":
            lines.append(f"{indent}從「{op.source_folder}」建立靈魂。")
        elif dialect == "elvish":
            lines.append(f"{indent}⟡ ᚲ {_q(op.source_folder)}")
        else:
            lines.append(f"{indent}CREATE SOUL FROM {_q(op.source_folder)}")
        return lines

    if isinstance(op, CreationModeOp):
        hdr = {"zh": "模式：", "en": "MODE:", "elvish": "◈ ᛗ:"}[dialect]
        lines.extend([f"{indent}{hdr}", f"{sub}{_item_token(op.mode, dialect)}"])
        return lines

    if isinstance(op, UserGoalOp):
        hdr = {"zh": "目標：", "en": "GOAL:", "elvish": "✦ ᚷ:"}[dialect]
        lines.extend([f"{indent}{hdr}", f"{sub}{_q(op.goal)}"])
        return lines

    if isinstance(op, DiscoverOp):
        if dialect == "zh":
            lines.append(f"{indent}探索資料夾「{op.target}」")
        elif dialect == "elvish":
            lines.append(f"{indent}⌖ ᛞ {_q(op.target)}")
        else:
            lines.append(f"{indent}DISCOVER {_q(op.target)}")
        return lines

    if isinstance(op, IdentifyOp):
        hdr = {"zh": "識別：", "en": "IDENTIFY ALL:", "elvish": "⌖ ᛁ:"}[dialect]
        lines.append(f"{indent}{hdr}")
        for t in op.targets:
            lines.append(f"{sub}{_item_token(t, dialect)}")
        return lines

    if isinstance(op, AnalyzeOp):
        if dialect == "zh":
            lines.append(f"{indent}分析所有資源的用途及關係。")
        elif dialect == "elvish":
            lines.append(f"{indent}⟁ ᚨ")
        else:
            lines.append(f"{indent}ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.")
        return lines

    if isinstance(op, GenerateReportOp):
        if dialect == "zh":
            lines.append(f"{indent}建立資源報告。")
        elif dialect == "elvish":
            lines.append(f"{indent}▤ ᚱ")
        else:
            lines.append(f"{indent}GENERATE RESOURCE REPORT.")
        return lines

    if isinstance(op, ConvertOp):
        if op.target == "ALL_SUPPORTED":
            if dialect == "zh":
                lines.append(f"{indent}轉換所有支援的文件。")
            elif dialect == "elvish":
                lines.append(f"{indent}⇌ ᛏ")
            else:
                lines.append(f"{indent}CONVERT ALL SUPPORTED DOCUMENTS.")
        else:
            if dialect == "zh":
                lines.append(f"{indent}轉換「{op.target}」")
            elif dialect == "elvish":
                lines.append(f"{indent}⇌ ᛏ {_q(op.target)}")
            else:
                lines.append(f"{indent}CONVERT {_q(op.target)}")

        if op.output_format:
            fhdr = {"zh": "格式：", "en": "FORMAT:", "elvish": "◇ ᚠ:"}[dialect]
            lines.extend(["", f"{indent}{fhdr}", f"{sub}{_item_token(op.output_format, dialect)}"])
        if op.create_artifacts:
            chdr = {"zh": "建立：", "en": "CREATE:", "elvish": "⊕ ᛒ:"}[dialect]
            lines.extend(["", f"{indent}{chdr}"])
            for art in op.create_artifacts:
                lines.append(f"{sub}{_item_token(art, dialect)}")
        if op.preserve_original:
            lines.append("")
            if dialect == "zh":
                lines.append(f"{indent}保留原始文件。")
            elif dialect == "elvish":
                lines.append(f"{indent}⛨ ᛈ")
            else:
                lines.append(f"{indent}PRESERVE ORIGINAL FILES.")
        return lines

    if isinstance(op, OrganizeOp):
        if op.categories:
            hdr = {"zh": "將資源分類為：", "en": "CLASSIFY:", "elvish": "❖ ᚦ:"}[dialect]
            lines.append(f"{indent}{hdr}")
            for cat in op.categories:
                lines.append(f"{sub}{_item_token(cat, dialect)}")
        else:
            if dialect == "zh":
                lines.append(f"{indent}整理所有資源。")
            elif dialect == "elvish":
                lines.append(f"{indent}❖ ᛟ")
            else:
                lines.append(f"{indent}ORGANIZE ALL RESOURCES.")
        if op.unknown_target:
            uhdr = {
                "zh": "未能識別的資源放入：",
                "en": "MOVE UNKNOWN RESOURCES TO:",
                "elvish": "⊘ ᚢ:",
            }[dialect]
            lines.extend(["", f"{indent}{uhdr}", f"{sub}{_q(op.unknown_target)}"])
        return lines

    if isinstance(op, InterpretOp):
        hdr = {"zh": "推導：", "en": "INTERPRET:", "elvish": "◉ ᛇ:"}[dialect]
        lines.append(f"{indent}{hdr}")
        for dim in op.dimensions or ["IDENTITY", "PERSONALITY", "KNOWLEDGE", "CAPABILITIES", "RELATIONSHIPS"]:
            lines.append(f"{sub}{_item_token(dim, dialect)}")
        return lines

    if isinstance(op, ReviewPolicyOp):
        hdr = {"zh": "審閱：", "en": "REVIEW:", "elvish": "◎ ᚹ:"}[dialect]
        lines.append(f"{indent}{hdr}")
        if op.require_user_confirmation:
            lines.append(f"{sub}{_item_token('REQUIRE_USER_CONFIRMATION', dialect)}")
        if op.show_evidence:
            lines.append(f"{sub}{_item_token('SHOW_EVIDENCE', dialect)}")
        if op.allow_override:
            lines.append(f"{sub}{_item_token('ALLOW_OVERRIDE', dialect)}")
        return lines

    if isinstance(op, CharacterDefineOp):
        if dialect == "zh":
            lines.append(f"{indent}召喚角色 {_q(op.name)}")
            cfg_lines: list[str] = []
            if op.identity.get("type"):
                cfg_lines.append(f"{sub}身份 = {_q(op.identity['type'])}")
            traits = op.personality.get("traits")
            if isinstance(traits, list) and traits:
                cfg_lines.append(f"{sub}性格 = {_q('、'.join(str(t) for t in traits))}")
            if op.personality.get("speaking_style"):
                cfg_lines.append(f"{sub}說話風格 = {_q(op.personality['speaking_style'])}")
            if op.language:
                cfg_lines.append(f"{sub}語言 = {_q(op.language)}")
            if op.memory:
                mtype = str(op.memory.get("type") or "PERSISTENT").upper()
                cfg_lines.append(f"{sub}記憶 = {_enum_token(mtype, 'zh')}")
            if cfg_lines:
                lines.extend(["", f"{indent}設定：", *cfg_lines])
            if op.use_discovered:
                lines.extend(["", f"{indent}使用："])
                for item in op.use_discovered:
                    lines.append(f"{sub}{_item_token(item, 'zh', for_use_discovered=True)}")
        elif dialect == "elvish":
            lines.append(f"{indent}☉ ᛊ {_q(op.name)}")
            cfg_lines = []
            if op.identity.get("type"):
                cfg_lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['type']} = {_q(op.identity['type'])}")
            traits = op.personality.get("traits")
            if isinstance(traits, list) and traits:
                cfg_lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['personality']} = {_q('、'.join(str(t) for t in traits))}")
            if op.personality.get("speaking_style"):
                cfg_lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['speaking_style']} = {_q(op.personality['speaking_style'])}")
            if op.language:
                cfg_lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['language']} = {_q(op.language)}")
            if op.memory:
                mtype = str(op.memory.get("type") or "PERSISTENT").upper()
                cfg_lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['memory']} = {_enum_token(mtype, 'elvish')}")
            if cfg_lines:
                lines.extend(["", f"{indent}⚙ ᛜ:", *cfg_lines])
            if op.use_discovered:
                lines.extend(["", f"{indent}⟐ ᛃ:"])
                for item in op.use_discovered:
                    lines.append(f"{sub}{_item_token(item, 'elvish')}")
        else:
            lines.append(f"{indent}CREATE CHARACTER {_q(op.name)}")
            if op.identity:
                lines.extend(["", f"{indent}IDENTITY:"])
                for k, v in op.identity.items():
                    lines.append(f"{sub}{k} = {_q(v) if isinstance(v, str) else v}")
            if op.personality:
                lines.extend(["", f"{indent}PERSONALITY:"])
                traits = op.personality.get("traits")
                if isinstance(traits, list) and traits:
                    tlist = ", ".join(_q(t) for t in traits)
                    lines.append(f"{sub}traits = [{tlist}]")
                if op.personality.get("speaking_style"):
                    lines.append(f"{sub}speaking_style = {_q(op.personality['speaking_style'])}")
            if op.language:
                lines.extend(["", f"{indent}LANGUAGE:", f"{sub}{_q(op.language)}"])
            if op.memory:
                lines.extend(["", f"{indent}MEMORY:"])
                if "enabled" in op.memory:
                    lines.append(f"{sub}enabled = {_bool_token(bool(op.memory['enabled']), 'en')}")
                if op.memory.get("type"):
                    lines.append(f"{sub}type = {_q(str(op.memory['type']).upper())}")
            if op.use_discovered:
                lines.extend(["", f"{indent}USE DISCOVERED:"])
                for item in op.use_discovered:
                    lines.append(f"{sub}{_item_token(item, 'en')}")
        return lines

    if isinstance(op, AgentDefineOp):
        if op.name == "DEFAULT_AGENT":
            hdr = {"zh": "代理：", "en": "AGENT:", "elvish": "⬡ ᛝ:"}[dialect]
            enabled = bool(op.permissions.get("enabled", False))
            autonomy = str(op.permissions.get("autonomy", "SUPERVISED")).upper()
            lines.append(f"{indent}{hdr}")
            if dialect == "zh":
                lines.append(f"{sub}啟用 = {_bool_token(enabled, 'zh')}")
                lines.append(f"{sub}自主層級 = {_enum_token(autonomy, 'zh')}")
            elif dialect == "elvish":
                lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['enabled']} = {_bool_token(enabled, 'elvish')}")
                lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['autonomy']} = {_enum_token(autonomy, 'elvish')}")
            else:
                lines.append(f"{sub}enabled = {_bool_token(enabled, 'en')}")
                lines.append(f"{sub}autonomy = {_enum_token(autonomy, 'en')}")
            return lines

        if dialect == "zh":
            lines.append(f"{indent}建立代理 {_q(op.name)}")
        elif dialect == "elvish":
            lines.append(f"{indent}⬡ ᚾ {_q(op.name)}")
        else:
            lines.append(f"{indent}CREATE AGENT {_q(op.name)}")
        if op.goal:
            ghdr = {"zh": "目標：", "en": "GOAL:", "elvish": "✦ ᚷ:"}[dialect]
            lines.extend(["", f"{indent}{ghdr}", f"{sub}{_q(op.goal)}"])
        return lines

    if isinstance(op, ModelDefineOp):
        hdr = {"zh": "模型：", "en": "MODEL:", "elvish": "◈ ᛖ:"}[dialect]
        fallback = bool(op.selection.get("fallback", True))
        lines.append(f"{indent}{hdr}")
        if dialect == "zh":
            lines.append(f"{sub}供應商 = {_enum_token(op.provider, 'zh')}")
            lines.append(f"{sub}自動備援 = {_bool_token(fallback, 'zh')}")
        elif dialect == "elvish":
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['provider']} = {_enum_token(op.provider, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['fallback']} = {_bool_token(fallback, 'elvish')}")
        else:
            lines.append(f"{sub}provider = {_enum_token(op.provider, 'en')}")
            lines.append(f"{sub}fallback = {_bool_token(fallback, 'en')}")
        return lines

    if isinstance(op, ConnectOp):
        rtype = op.resource_type.upper()
        if rtype in ("MODELS", "MODEL"):
            lines.append(
                indent + {"zh": "連接可用的模型。", "en": "CONNECT AVAILABLE MODELS.", "elvish": "⛓ ᛗ"}[dialect]
            )
        elif rtype in ("APIS", "API") and not op.endpoint:
            lines.append(
                indent + {"zh": "連接已授權的 API。", "en": "CONNECT AUTHORIZED APIS.", "elvish": "⛓ ᚨ"}[dialect]
            )
        elif rtype in ("MCP_SERVERS", "MCP") and not op.source:
            lines.append(
                indent + {"zh": "連接已授權的 MCP Server。", "en": "CONNECT AUTHORIZED MCP SERVERS.", "elvish": "⛓ ᛘ"}[dialect]
            )
        else:
            # 獨立具名連線區塊以標準語法保留
            lines.append(f"{indent}CONNECT {rtype} {_q(op.name or 'External')}")
            if op.endpoint:
                lines.extend([f"{sub}ENDPOINT:", f"{sub}    {_q(op.endpoint)}"])
            if op.auth_secret:
                lines.extend([f"{sub}AUTH:", f"{sub}    SECRET {_q(op.auth_secret)}"])
            if op.method:
                lines.extend([f"{sub}METHOD:", f"{sub}    {op.method}"])
            if op.source:
                lines.extend([f"{sub}SOURCE:", f"{sub}    {_q(op.source)}"])
            lines.append(f"{indent}END")
        return lines

    if isinstance(op, DeployOp):
        hdr = {"zh": "部署：", "en": "DEPLOY:", "elvish": "⟐ ᛞ:"}[dialect]
        offline = bool(op.options.get("offline_capable", True))
        lines.append(f"{indent}{hdr}")
        if dialect == "zh":
            lines.append(f"{sub}目標 = {_enum_token(op.target, 'zh')}")
            lines.append(f"{sub}離線可用 = {_bool_token(offline, 'zh')}")
        elif dialect == "elvish":
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['target']} = {_enum_token(op.target, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['offline_capable']} = {_bool_token(offline, 'elvish')}")
        else:
            lines.append(f"{sub}target = {_enum_token(op.target, 'en')}")
            lines.append(f"{sub}offline_capable = {_bool_token(offline, 'en')}")
        return lines

    if isinstance(op, SecurityProfileOp):
        hdr = {"zh": "安全：", "en": "SECURITY:", "elvish": "⛨ ᛊ:"}[dialect]
        lines.append(f"{indent}{hdr}")
        if dialect == "zh":
            lines.append(f"{sub}檔案存取 = {_enum_token(op.file_access, 'zh')}")
            lines.append(f"{sub}外部工具 = {_enum_token(op.external_tools, 'zh')}")
            lines.append(f"{sub}程式碼執行 = {_enum_token(op.code_execution, 'zh')}")
        elif dialect == "elvish":
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['file_access']} = {_enum_token(op.file_access, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['external_tools']} = {_enum_token(op.external_tools, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['code_execution']} = {_enum_token(op.code_execution, 'elvish')}")
        else:
            lines.append(f"{sub}file_access = {_enum_token(op.file_access, 'en')}")
            lines.append(f"{sub}external_tools = {_enum_token(op.external_tools, 'en')}")
            lines.append(f"{sub}code_execution = {_enum_token(op.code_execution, 'en')}")
        return lines

    if isinstance(op, HarnessConfigOp):
        hdr = {"zh": "能力擴展：", "en": "HARNESS:", "elvish": "⌘ ᚺ:"}[dialect]
        lines.append(f"{indent}{hdr}")
        if dialect == "zh":
            lines.append(f"{sub}網頁創作 = {_bool_token(op.vibe_html, 'zh')}")
            lines.append(f"{sub}網頁預覽 = {_bool_token(op.html_preview, 'zh')}")
            lines.append(f"{sub}生圖 = {_bool_token(op.image_gen, 'zh')}")
            lines.append(f"{sub}生圖引擎 = {_enum_token(op.image_provider, 'zh')}")
            lines.append(f"{sub}風格模式 = {_enum_token(op.behavior_mode, 'zh')}")
        elif dialect == "elvish":
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['vibe_html']} = {_bool_token(op.vibe_html, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['html_preview']} = {_bool_token(op.html_preview, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['image_gen']} = {_bool_token(op.image_gen, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['image_provider']} = {_enum_token(op.image_provider, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['behavior_mode']} = {_enum_token(op.behavior_mode, 'elvish')}")
        else:
            lines.append(f"{sub}vibe_html = {_bool_token(op.vibe_html, 'en')}")
            lines.append(f"{sub}html_preview = {_bool_token(op.html_preview, 'en')}")
            lines.append(f"{sub}image_gen = {_bool_token(op.image_gen, 'en')}")
            lines.append(f"{sub}image_provider = {_enum_token(op.image_provider, 'en')}")
            lines.append(f"{sub}behavior_mode = {_enum_token(op.behavior_mode, 'en')}")
        return lines

    if isinstance(op, EducationProfileOp):
        hdr = {"zh": "教育設定：", "en": "EDUCATION:", "elvish": "⚘ ᛖ:"}[dialect]
        lines.append(f"{indent}{hdr}")
        if dialect == "zh":
            lines.append(f"{sub}配置 = {_enum_token(op.profile, 'zh')}")
            lines.append(f"{sub}教學對象 = {_enum_token(op.grade_level, 'zh')}")
            lines.append(f"{sub}鎖定角色 = {_bool_token(op.locked, 'zh')}")
            lines.append(f"{sub}角色檔 = {_q(op.persona_file)}")
        elif dialect == "elvish":
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['profile']} = {_enum_token(op.profile, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['grade_level']} = {_enum_token(op.grade_level, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['locked']} = {_bool_token(op.locked, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['persona_file']} = {_q(op.persona_file)}")
        else:
            lines.append(f"{sub}profile = {_enum_token(op.profile, 'en')}")
            lines.append(f"{sub}grade_level = {_enum_token(op.grade_level, 'en')}")
            lines.append(f"{sub}locked = {_bool_token(op.locked, 'en')}")
            lines.append(f"{sub}persona_file = {_q(op.persona_file)}")
        return lines

    if isinstance(op, SharePolicyOp):
        hdr = {"zh": "分享結界：", "en": "SHARE:", "elvish": "⟐ ᛊ:"}[dialect]
        lines.append(f"{indent}{hdr}")
        if dialect == "zh":
            lines.append(f"{sub}啟用 = {_bool_token(op.enabled, 'zh')}")
            lines.append(f"{sub}時效 = {_q(op.expire)}")
            lines.append(f"{sub}需要代碼 = {_bool_token(op.require_code, 'zh')}")
            lines.append(f"{sub}每人上限 = {op.max_per_guest}")
            lines.append(f"{sub}全站限流 = {op.global_rpm}")
        elif dialect == "elvish":
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['enabled']} = {_bool_token(op.enabled, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['expire']} = {_q(op.expire)}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['require_code']} = {_bool_token(op.require_code, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['max_per_guest']} = {op.max_per_guest}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['global_rpm']} = {op.global_rpm}")
        else:
            lines.append(f"{sub}enabled = {_bool_token(op.enabled, 'en')}")
            lines.append(f"{sub}expire = {_q(op.expire)}")
            lines.append(f"{sub}require_code = {_bool_token(op.require_code, 'en')}")
            lines.append(f"{sub}max_per_guest = {op.max_per_guest}")
            lines.append(f"{sub}global_rpm = {op.global_rpm}")
        return lines

    if isinstance(op, JudgmentPolicyOp):
        hdr = {"zh": "審判規範：", "en": "JUDGMENT:", "elvish": "⚖ ᛃ:"}[dialect]
        lines.append(f"{indent}{hdr}")
        if dialect == "zh":
            lines.append(f"{sub}啟用 = {_bool_token(op.enabled, 'zh')}")
            lines.append(f"{sub}規範檔 = {_q(op.norm_file)}")
            lines.append(f"{sub}必須通過 = {_bool_token(op.require_pass, 'zh')}")
            lines.append(f"{sub}最低分數 = {op.min_score}")
        elif dialect == "elvish":
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['enabled']} = {_bool_token(op.enabled, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['norm_file']} = {_q(op.norm_file)}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['require_pass']} = {_bool_token(op.require_pass, 'elvish')}")
            lines.append(f"{sub}{CANONICAL_KEY_TO_ELVISH['min_score']} = {op.min_score}")
        else:
            lines.append(f"{sub}enabled = {_bool_token(op.enabled, 'en')}")
            lines.append(f"{sub}norm_file = {_q(op.norm_file)}")
            lines.append(f"{sub}require_pass = {_bool_token(op.require_pass, 'en')}")
            lines.append(f"{sub}min_score = {op.min_score}")
        return lines

    if isinstance(op, AssembleOp):
        t = op.target_type.upper()
        if t == "SOUL":
            lines.append(indent + {"zh": "組裝靈魂。", "en": "ASSEMBLE SOUL.", "elvish": "✧ ᛟᛊ"}[dialect])
        elif t == "AGENT":
            lines.append(indent + {"zh": "組裝代理。", "en": "ASSEMBLE AGENT.", "elvish": "✧ ᚾᛊ"}[dialect])
        else:
            lines.append(indent + {"zh": "組裝角色。", "en": "ASSEMBLE CHARACTER.", "elvish": "✧ ᛊᛊ"}[dialect])
        return lines

    if isinstance(op, VerifyOp):
        t = op.target.upper()
        vmap = {
            "SOUL": {"zh": "驗證靈魂。", "en": "VERIFY SOUL.", "elvish": "✓ ᛟ"},
            "CHARACTER": {"zh": "驗證角色設定。", "en": "VERIFY CHARACTER.", "elvish": "✓ ᛊ"},
            "MODEL_CONNECTION": {"zh": "驗證模型連接。", "en": "VERIFY MODEL CONNECTION.", "elvish": "✓ ᛖ"},
            "KNOWLEDGE_BASE": {"zh": "驗證知識庫。", "en": "VERIFY KNOWLEDGE BASE.", "elvish": "✓ ᛚ"},
            "TOOL_PERMISSIONS": {"zh": "驗證工具權限。", "en": "VERIFY TOOL PERMISSIONS.", "elvish": "✓ ᛈ"},
        }
        if t in vmap:
            lines.append(indent + vmap[t][dialect])
        else:
            lines.append(f"{indent}VERIFY {t}")
        return lines

    if isinstance(op, OpenChatOp):
        if dialect == "zh":
            lines.append(f"{indent}開啟角色 {_q(op.target)} 的聊天介面。")
        elif dialect == "elvish":
            lines.append(f"{indent}☽ ᚳ {_q(op.target)}")
        else:
            lines.append(f"{indent}OPEN CHAT {_q(op.target)}")
        return lines

    if isinstance(op, LoopOp):
        hdr = {"zh": "循環：", "en": "LOOP:", "elvish": "∞ ᛚ:"}[dialect]
        lines.append(f"{indent}{hdr}")
        for child in op.operations:
            lines.extend(_emit_op(child, dialect, sub))
        lines.append(indent + ("❖ ᛉ" if dialect == "elvish" else "END"))
        return lines

    if isinstance(op, ControlOp):
        cmap = {
            "PAUSE": {"zh": "暫停", "en": "PAUSE", "elvish": "⏸ ᛈ"},
            "STOP": {"zh": "停止", "en": "STOP", "elvish": "⏹ ᛊ"},
            "RELEASE": {"zh": "釋放", "en": "RELEASE", "elvish": "⏏ ᚱ"},
        }
        lines.append(indent + cmap[op.action][dialect])
        return lines

    if isinstance(op, MemoryDefineOp):
        lines.extend(
            [
                f"{indent}MEMORY {_q(op.name)}",
                f"{sub}STORAGE: {op.storage}",
                f"{indent}END",
            ]
        )
        return lines

    if isinstance(op, KnowledgeDefineOp):
        lines.append(f"{indent}KNOWLEDGE {_q(op.name)}")
        if op.source:
            lines.extend([f"{sub}SOURCE:", f"{sub}    {_q(op.source)}"])
        lines.append(f"{indent}END")
        return lines

    if isinstance(op, ResourceConfigOp):
        lines.extend(
            [
                f"{indent}RESOURCE:",
                f"{sub}CPU:",
                f"{sub}    {op.cpu}",
                f"{sub}GPU:",
                f"{sub}    {op.gpu}",
                f"{sub}STRATEGY:",
                f"{sub}    {op.strategy}",
                f"{indent}END",
            ]
        )
        return lines

    return lines


def emit_ir(ir: SoulIR, dialect: Dialect = "zh") -> str:
    """純函式：將任意 Canonical `SoulIR` 渲染為 `zh`、`en` 或 `elvish` 方言原始碼。"""
    if dialect not in ("zh", "en", "elvish"):
        raise SoulError(
            SoulErrorCode.S010,
            reason=f"不支援的目標方言 `{dialect}`，合法選項為 zh、en 或 elvish。",
            location="language.transpiler.emit_ir",
        )

    out: list[str] = []
    has_project = bool(ir.project_name)
    indent = "    " if has_project else ""

    if dialect == "elvish":
        out.append(f"# ✧ Soul Loop Soul {ir.ir_version} — Elvish Glyph Dialect ✧")
    else:
        out.append(f"# Soul Loop Soul {ir.ir_version} ({dialect.upper()})")

    if has_project:
        if dialect == "elvish":
            out.append(f"✧ ᛟ {_q(ir.project_name or 'Soul_Project')}")
        else:
            out.append(f"PROJECT {_q(ir.project_name or 'Soul_Project')}")
        out.append("")

    for idx, op in enumerate(ir.operations):
        op_lines = _emit_op(op, dialect, indent)
        if op_lines:
            out.extend(op_lines)
            if idx < len(ir.operations) - 1:
                out.append("")

    if has_project:
        out.append("")
        out.append("❖ ᛉ" if dialect == "elvish" else "END")

    return "\n".join(out).rstrip() + "\n"


def transpile_souls(
    source: str,
    *,
    target_dialect: Dialect,
    key: str | None = None,
    decryption_key: str | None = None,
    source_name: str = "<memory>",
    verify_roundtrip: bool = True,
) -> TranspileResult:
    """純函式：將 `.souls` 在 `zh`、`en`、`elvish` 間雙向無損互轉，並可選以精靈語加密封印。

    - 若輸入已為精靈語加密封印，傳入 `decryption_key` 即可自動驗證並解封後轉譯至任意目標方言。
    - 若指定 `key`（加密金鑰），將把輸出結果進一步以 PBKDF2-HMAC-SHA256 加密為精靈語封印碑文。
    """
    src_dialect = detect_souls_dialect(source)
    working_source = source
    if src_dialect == "elvish_sealed":
        working_source = unseal_souls_elvish(source, decryption_key or "")

    ir = compile_ir(working_source, source_name=source_name)
    validate_ir(ir)
    emitted = emit_ir(ir, dialect=target_dialect)

    roundtrip_ok = False
    if verify_roundtrip:
        rt_ir = compile_ir(emitted, source_name=f"<transpiled:{target_dialect}>")
        validate_ir(rt_ir)
        roundtrip_ok = [op.operation for op in rt_ir.operations] == [op.operation for op in ir.operations]

    encrypted = False
    final_code = emitted
    final_dialect: str = target_dialect
    if key:
        # 加密前確保以精靈語或目標方言作為明文再套上精靈語符文封印
        final_code = seal_souls_elvish(emitted, key)
        encrypted = True
        final_dialect = "elvish_sealed"

    return TranspileResult(
        source_dialect=src_dialect,
        target_dialect=final_dialect,
        encrypted=encrypted,
        code=final_code,
        operation_count=len(ir.operations),
        roundtrip_verified=roundtrip_ok,
        warnings=list(ir.warnings),
    )


def translate_souls_file(
    path: str | Path,
    *,
    target_dialect: Dialect,
    output_path: str | Path | None = None,
    key: str | None = None,
    decryption_key: str | None = None,
) -> tuple[TranspileResult, Path | None]:
    """檔案級轉譯輔助函式：讀取 `.souls` 檔案轉譯為目標方言（可選寫出至指定檔案）。"""
    src_path = Path(path).resolve()
    raw = src_path.read_text(encoding="utf-8")
    res = transpile_souls(
        raw,
        target_dialect=target_dialect,
        key=key,
        decryption_key=decryption_key,
        source_name=str(src_path),
    )
    written: Path | None = None
    if output_path is not None:
        out = Path(output_path).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(res.code, encoding="utf-8")
        written = out

        # 若將專案 main.souls 轉譯或加密寫回，同步最新 harness 設定至 .soul_package/entity.json，
        # 確保加密封印後 Web Studio 與執行期完全不受影響
        pkg_candidate = (
            out.parent
            if (out.parent / "entity.json").is_file()
            else out.parent / ".soul_package"
        )
        entity_file = pkg_candidate / "entity.json"
        if entity_file.is_file():
            try:
                from soul_lang.entities.schemas import HarnessSpec, SoulEntity

                plain_ir = compile_ir(
                    unseal_souls_elvish(res.code, key) if res.encrypted and key else res.code,
                    source_name=str(out),
                )
                harness_op = next((op for op in plain_ir.operations if isinstance(op, HarnessConfigOp)), None)
                if harness_op is not None:
                    ent = SoulEntity.model_validate(json.loads(entity_file.read_text(encoding="utf-8")))
                    ent.harness = HarnessSpec(
                        vibe_html=harness_op.vibe_html,
                        html_preview=harness_op.html_preview,
                        image_gen=harness_op.image_gen,
                        image_provider=harness_op.image_provider.lower(),
                        behavior_mode=harness_op.behavior_mode.lower(),
                    )
                    entity_file.write_text(
                        json.dumps(ent.model_dump(mode="json"), ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
            except Exception:
                pass
    return res, written
