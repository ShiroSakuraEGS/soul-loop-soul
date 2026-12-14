"""Soul Loop Soul 0.1 解析器與 Canonical IR 編譯器。

流程：
`.souls` 原始碼 → Normalizer（中英正規化）→ Lark LALR(1) Parser + Indenter → AST → Canonical IR
"""

from __future__ import annotations

import ast as py_ast
import sys
from pathlib import Path
from typing import Any

from lark import Lark, Token, Transformer, UnexpectedInput, v_args
from lark.indenter import Indenter

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.language.ast_nodes import (
    ASTStatement,
    AssignmentNode,
    BlockNode,
    CommandNode,
    ProgramAST,
    SourceSpan,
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
from soul_lang.language.normalizer import normalize_source

def _resolve_grammar_path() -> Path:
    """定位 `grammar.lark` 檔案路徑（同時相容一般 Python 環境與 PyInstaller 單檔執行檔）。"""
    local_path = Path(__file__).parent / "grammar.lark"
    if local_path.exists():
        return local_path
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "soul_lang" / "language" / "grammar.lark"
        if bundled.exists():
            return bundled
    return local_path


_GRAMMAR_PATH = _resolve_grammar_path()


class SoulIndenter(Indenter):
    """處理 `.souls` 縮排區塊的 Lark 後置詞法分析器。"""

    NL_type = "_NL"
    OPEN_PAREN_types = ["LPAR", "LSQB", "LBRACE"]
    CLOSE_PAREN_types = ["RPAR", "RSQB", "RBRACE"]
    INDENT_type = "_INDENT"
    DEDENT_type = "_DEDENT"
    tab_len = 4


class _ASTBuilder(Transformer):
    """將 Lark 解析樹轉換為強型別 Pydantic AST。"""

    def start(self, items: list[ASTStatement]) -> list[ASTStatement]:
        return items

    @v_args(inline=True)
    def string_atom(self, token: Token) -> str:
        return py_ast.literal_eval(str(token))

    @v_args(inline=True)
    def bool_atom(self, token: Token) -> bool:
        return str(token).lower() == "true"

    @v_args(inline=True)
    def number_atom(self, token: Token) -> int | float:
        text = str(token)
        return float(text) if "." in text else int(text)

    @v_args(inline=True)
    def name_atom(self, token: Token) -> str:
        return str(token)

    string_val = string_atom
    bool_val = bool_atom
    number_val = number_atom
    name_val = name_atom

    def list_val(self, items: list[Any]) -> list[Any]:
        return list(items)

    def has_end(self, _items: list[Any]) -> bool:
        return True

    def no_end(self, _items: list[Any]) -> bool:
        return False

    def colon_tail(self, items: list[Any]) -> tuple[str, list[ASTStatement], bool]:
        # items 為 [*statements, opt_end]
        has_end = bool(items[-1])
        body = list(items[:-1])
        return ("colon", body, has_end)

    def entity_tail(self, items: list[Any]) -> tuple[str, list[ASTStatement], bool]:
        # items 為 [*statements, END_KW]
        body = [item for item in items if not isinstance(item, Token)]
        return ("entity", body, True)

    def command_tail(self, _items: list[Any]) -> tuple[str, list[ASTStatement], bool]:
        return ("command", [], False)

    @v_args(inline=True)
    def nl_tail(self, inner: tuple[str, list[ASTStatement], bool]) -> tuple[str, list[ASTStatement], bool]:
        return inner

    def assignment(self, items: list[Any]) -> AssignmentNode:
        name_tok: Token = items[0]
        val = items[1]
        return AssignmentNode(
            key=str(name_tok),
            value=val,
            span=SourceSpan(line=name_tok.line or 1, column=name_tok.column or 1),
        )

    def header_stmt(self, items: list[Any]) -> ASTStatement:
        first = items[0]
        if isinstance(first, Token):
            span = SourceSpan(line=first.line or 1, column=first.column or 1)
            head_first: Any = str(first)
        else:
            span = SourceSpan(line=1, column=1)
            head_first = first

        tail_kind, body, has_end = items[-1]
        header_tokens = [head_first, *items[1:-1]]

        if tail_kind == "command":
            return CommandNode(tokens=header_tokens, span=span)

        return BlockNode(
            header=header_tokens,
            has_colon=(tail_kind == "colon"),
            has_end=has_end,
            body=body,
            span=span,
        )


def _create_parser() -> Lark:
    """建立嚴格 LALR(1) 的 Lark Parser 實例（確保文法零衝突）。"""
    grammar_text = _GRAMMAR_PATH.read_text(encoding="utf-8")
    return Lark(
        grammar_text,
        parser="lalr",
        postlex=SoulIndenter(),
        propagate_positions=True,
    )


_PARSER = _create_parser()


def parse_ast(
    source: str,
    *,
    source_name: str = "<memory>",
    decryption_key: str | None = None,
) -> ProgramAST:
    """將 `.souls` 原始碼解析為 ProgramAST（若為精靈語加密封印，須提供 `decryption_key`）。"""
    norm = normalize_source(source, source_name=source_name, decryption_key=decryption_key)
    if not norm.normalized_text.strip():
        return ProgramAST(
            source_name=source_name,
            statements=[],
            normalization_warnings=norm.warnings,
        )

    try:
        tree = _PARSER.parse(norm.normalized_text)
        statements = _ASTBuilder().transform(tree)
    except UnexpectedInput as exc:
        line_no = getattr(exc, "line", 1) or 1
        col_no = getattr(exc, "column", 1) or 1
        orig_line = ""
        if 1 <= line_no <= len(norm.lines):
            orig_line = norm.lines[line_no - 1].original.strip()
        raise SoulError(
            SoulErrorCode.S010,
            error_type="Syntax Error",
            reason=f"語法解析失敗：{exc.get_context(norm.normalized_text).strip()}（原行內容：`{orig_line}`）",
            location=f"{source_name}:{line_no}:{col_no}",
            resource=source_name,
            suggestion="請檢查縮排層級、引號配對、冒號區塊與 END 結尾是否符合 `.souls` 語法規範。",
        ) from exc

    return ProgramAST(
        source_name=source_name,
        statements=statements,
        normalization_warnings=norm.warnings,
    )


# ---------------------------------------------------------------------------
# AST -> Canonical IR 編譯器
# ---------------------------------------------------------------------------


def _upper_token(tok: Any) -> str:
    """將標記安全轉為大寫字串以利語義比對。"""
    return str(tok).upper()


def _extract_assignments(body: list[ASTStatement]) -> dict[str, Any]:
    """萃取區塊中所有 key = value 屬性賦值。"""
    props: dict[str, Any] = {}
    for stmt in body:
        if isinstance(stmt, AssignmentNode):
            props[stmt.key.lower()] = stmt.value
        elif isinstance(stmt, CommandNode) and len(stmt.tokens) == 1:
            props.setdefault("value", stmt.tokens[0])
        elif isinstance(stmt, CommandNode) and len(stmt.tokens) >= 2:
            props[_upper_token(stmt.tokens[0]).lower()] = stmt.tokens[1] if len(stmt.tokens) == 2 else stmt.tokens[1:]
    return props


def _extract_items(body: list[ASTStatement]) -> list[str]:
    """萃取列舉區塊中的項目清單（保留多字主題名稱如 `AI Character`）。"""
    items: list[str] = []
    for stmt in body:
        if isinstance(stmt, CommandNode):
            if len(stmt.tokens) == 1:
                items.append(str(stmt.tokens[0]))
            else:
                items.append(" ".join(str(t) for t in stmt.tokens))
        elif isinstance(stmt, AssignmentNode):
            items.append(f"{stmt.key}={stmt.value}")
    return items


def _extract_single_value(body: list[ASTStatement]) -> Any:
    """萃取單值區塊（如 `ENDPOINT:`、`LANGUAGE:`、`UNKNOWN_TO:`）的值。"""
    for stmt in body:
        if isinstance(stmt, CommandNode) and stmt.tokens:
            return stmt.tokens[0] if len(stmt.tokens) == 1 else " ".join(str(t) for t in stmt.tokens)
        if isinstance(stmt, AssignmentNode):
            return {stmt.key: stmt.value}
    return None


def _apply_character_section(char_op: CharacterDefineOp, block: BlockNode) -> bool:
    """將角色相關的設定子區塊（中英文通用）套用至 CharacterDefineOp。"""
    head = _upper_token(block.header[0]) if block.header else ""

    if head == "CONFIG":
        # 對應中文 `設定：` 區塊（身份、性格、語言、名稱等）
        props = _extract_assignments(block.body)
        if "type" in props:
            char_op.identity["type"] = props["type"]
        if "name" in props:
            char_op.identity["name"] = props["name"]
        if "language" in props:
            char_op.language = str(props["language"])
            char_op.identity["language"] = props["language"]
        if "personality" in props:
            raw_p = props["personality"]
            if isinstance(raw_p, str):
                # 支援以頓號或逗號分隔的中文性格清單，統一拆分為 traits
                split_traits = [t.strip() for t in raw_p.replace("、", ",").split(",") if t.strip()]
                char_op.personality["traits"] = split_traits
                char_op.personality["description"] = raw_p
            else:
                char_op.personality["traits"] = raw_p
        if "traits" in props:
            char_op.personality["traits"] = props["traits"]
        if "speaking_style" in props:
            char_op.personality["speaking_style"] = props["speaking_style"]
        if "memory" in props:
            char_op.memory["type"] = props["memory"]
            char_op.memory["enabled"] = True
        for key, val in props.items():
            if key not in {"type", "name", "language", "personality", "traits", "speaking_style", "memory"}:
                char_op.identity[key] = val
        return True

    if head == "IDENTITY":
        props = _extract_assignments(block.body)
        char_op.identity.update(props)
        if "language" in props and not char_op.language:
            char_op.language = str(props["language"])
        return True

    if head == "PERSONALITY":
        char_op.personality.update(_extract_assignments(block.body))
        return True

    if head == "LANGUAGE":
        val = _extract_single_value(block.body)
        if val is not None:
            char_op.language = str(val)
            char_op.identity["language"] = str(val)
        return True

    if head == "BACKGROUND":
        props = _extract_assignments(block.body)
        char_op.background_source = str(props.get("source") or _extract_single_value(block.body) or "")
        return True

    if head == "SYSTEM_PROMPT":
        props = _extract_assignments(block.body)
        char_op.system_prompt_source = str(props.get("source") or _extract_single_value(block.body) or "")
        return True

    if head == "KNOWLEDGE":
        props = _extract_assignments(block.body)
        char_op.knowledge_source = str(props.get("source") or _extract_single_value(block.body) or "")
        return True

    if head == "MEMORY":
        char_op.memory.update(_extract_assignments(block.body))
        return True

    if head == "MODEL":
        char_op.model.update(_extract_assignments(block.body))
        return True

    if head == "INTERFACE":
        char_op.interface.update(_extract_assignments(block.body))
        return True

    if head == "USE_DISCOVERED":
        char_op.use_discovered.extend(_extract_items(block.body))
        return True

    return False


def _compile_character_block(block: BlockNode) -> CharacterDefineOp:
    """編譯 `CHARACTER "Name" ... END` 或 v0.2 屬性型 `CHARACTER: ... END` 區塊。"""
    name = str(block.header[1]) if len(block.header) >= 2 else "Auto_Soul_Character"
    char_op = CharacterDefineOp(name=name, source_line=block.span.line)
    # 同時支援巢狀子區塊（v0.1）與直接屬性賦值（v0.2）
    flat_props = _extract_assignments([s for s in block.body if isinstance(s, AssignmentNode)])
    if flat_props:
        if "personality" in flat_props:
            char_op.personality["mode"] = flat_props["personality"]
        if "traits" in flat_props:
            char_op.personality["traits"] = flat_props["traits"]
        if "speaking_style" in flat_props:
            char_op.personality["speaking_style"] = flat_props["speaking_style"]
        if "language" in flat_props:
            char_op.language = str(flat_props["language"])
            char_op.identity["language"] = flat_props["language"]
        if "memory" in flat_props:
            char_op.memory["type"] = flat_props["memory"]
            char_op.memory["enabled"] = True
        for k, v in flat_props.items():
            if k not in {"personality", "traits", "speaking_style", "language", "memory"}:
                char_op.identity[k] = v
    for stmt in block.body:
        if isinstance(stmt, BlockNode):
            _apply_character_section(char_op, stmt)
    return char_op


def _compile_agent_block(block: BlockNode) -> AgentDefineOp:
    """編譯 `AGENT "Name" ... END`（v0.1）或屬性型 `AGENT: ENABLE = TRUE ... END`（v0.2）。"""
    name = str(block.header[1]) if len(block.header) >= 2 else "Auto_Soul_Agent"
    agent_op = AgentDefineOp(name=name, source_line=block.span.line)
    flat_props = _extract_assignments([s for s in block.body if isinstance(s, AssignmentNode)])
    if flat_props:
        agent_op.permissions.update(flat_props)

    for stmt in block.body:
        if not isinstance(stmt, BlockNode):
            continue
        sec = _upper_token(stmt.header[0]) if stmt.header else ""
        if sec == "GOAL":
            val = _extract_single_value(stmt.body)
            agent_op.goal = str(val) if val is not None else None
        elif sec == "MODEL":
            agent_op.model.update(_extract_assignments(stmt.body))
        elif sec == "CAPABILITIES":
            agent_op.capabilities.extend(_extract_items(stmt.body))
        elif sec == "KNOWLEDGE":
            props = _extract_assignments(stmt.body)
            agent_op.knowledge_source = str(props.get("source") or _extract_single_value(stmt.body) or "")
        elif sec == "TOOLS":
            for tool_stmt in stmt.body:
                if isinstance(tool_stmt, CommandNode) and len(tool_stmt.tokens) >= 2:
                    agent_op.tools.append(
                        {"type": _upper_token(tool_stmt.tokens[0]), "target": str(tool_stmt.tokens[1])}
                    )
                elif isinstance(tool_stmt, CommandNode) and len(tool_stmt.tokens) == 1:
                    agent_op.tools.append({"type": "GENERIC", "target": str(tool_stmt.tokens[0])})
        elif sec == "MEMORY":
            agent_op.memory.update(_extract_assignments(stmt.body))
        elif sec == "PERMISSIONS":
            agent_op.permissions.update(_extract_assignments(stmt.body))
        elif sec in ("MEMBER", "MEMBERS"):
            agent_op.members.extend(_extract_items(stmt.body))
        elif sec == "WORKFLOW":
            for wf_stmt in stmt.body:
                if isinstance(wf_stmt, BlockNode) and wf_stmt.header:
                    member_name = str(wf_stmt.header[0])
                    agent_op.workflow[member_name] = _extract_items(wf_stmt.body)
        elif sec == "OUTPUT":
            val = _extract_single_value(stmt.body)
            agent_op.output = str(val) if val is not None else None

    return agent_op


def _compile_connect_block(block: BlockNode) -> ConnectOp:
    """編譯 `CONNECT API "..." ... END` 或 `CONNECT MCP "..." ... END`。"""
    res_type = _upper_token(block.header[1]) if len(block.header) >= 2 else "GENERIC"
    name = str(block.header[2]) if len(block.header) >= 3 else None
    conn_op = ConnectOp(resource_type=res_type, name=name, source_line=block.span.line)

    for stmt in block.body:
        if not isinstance(stmt, BlockNode) or not stmt.header:
            continue
        sec = _upper_token(stmt.header[0])
        if sec == "ENDPOINT":
            val = _extract_single_value(stmt.body)
            conn_op.endpoint = str(val) if val is not None else None
        elif sec == "AUTH":
            for auth_stmt in stmt.body:
                if isinstance(auth_stmt, CommandNode) and len(auth_stmt.tokens) >= 2:
                    if _upper_token(auth_stmt.tokens[0]) == "SECRET":
                        conn_op.auth_secret = str(auth_stmt.tokens[1])
        elif sec == "METHOD":
            val = _extract_single_value(stmt.body)
            conn_op.method = str(val) if val is not None else None
        elif sec == "SOURCE":
            val = _extract_single_value(stmt.body)
            conn_op.source = str(val) if val is not None else None
        elif sec == "PERMISSIONS":
            conn_op.permissions.update(_extract_assignments(stmt.body))

    return conn_op


def _compile_model_block(block: BlockNode) -> ModelDefineOp:
    """編譯 `MODEL "Name" ... END`（v0.1）或屬性型 `MODEL: PROVIDER = AUTO ... END`（v0.2）。"""
    name = str(block.header[1]) if len(block.header) >= 2 else "Primary_Model"
    model_op = ModelDefineOp(name=name, source_line=block.span.line)
    flat_props = _extract_assignments([s for s in block.body if isinstance(s, AssignmentNode)])
    if flat_props:
        if "provider" in flat_props:
            model_op.provider = str(flat_props["provider"])
        model_op.selection.update(flat_props)
    for stmt in block.body:
        if not isinstance(stmt, BlockNode) or not stmt.header:
            continue
        sec = _upper_token(stmt.header[0])
        if sec == "PROVIDER":
            val = _extract_single_value(stmt.body)
            if val is not None:
                model_op.provider = str(val)
        elif sec == "TYPE":
            val = _extract_single_value(stmt.body)
            if val is not None:
                model_op.model_type = str(val)
        elif sec == "SELECTION":
            model_op.selection.update(_extract_assignments(stmt.body))
    return model_op


def _compile_memory_block(block: BlockNode) -> MemoryDefineOp:
    """編譯 `MEMORY "Name" ... END` 區塊。"""
    name = str(block.header[1]) if len(block.header) >= 2 else "Default_Memory"
    mem_op = MemoryDefineOp(name=name, source_line=block.span.line)
    for stmt in block.body:
        if not isinstance(stmt, BlockNode) or not stmt.header:
            continue
        sec = _upper_token(stmt.header[0])
        if sec == "ENABLED":
            val = _extract_single_value(stmt.body)
            mem_op.enabled = bool(val)
        elif sec == "TYPES":
            mem_op.types.extend(_extract_items(stmt.body))
        elif sec == "STORAGE":
            val = _extract_single_value(stmt.body)
            if val is not None:
                mem_op.storage = str(val)
        elif sec == "RETENTION":
            val = _extract_single_value(stmt.body)
            if val is not None:
                mem_op.retention = str(val)
    return mem_op


def _compile_knowledge_block(block: BlockNode) -> KnowledgeDefineOp:
    """編譯 `KNOWLEDGE "Name" ... END` 區塊。"""
    name = str(block.header[1]) if len(block.header) >= 2 else "Default_Knowledge"
    know_op = KnowledgeDefineOp(name=name, source_line=block.span.line)
    for stmt in block.body:
        if not isinstance(stmt, BlockNode) or not stmt.header:
            continue
        sec = _upper_token(stmt.header[0])
        if sec == "SOURCE":
            val = _extract_single_value(stmt.body)
            know_op.source = str(val) if val is not None else None
        elif sec == "PROCESS":
            know_op.process.extend(_extract_items(stmt.body))
        elif sec == "SEARCH":
            know_op.search.extend(_extract_items(stmt.body))
    return know_op


def _compile_resource_block(block: BlockNode) -> ResourceConfigOp:
    """編譯 `RESOURCE: ... END` 運算資源配置區塊。"""
    res_op = ResourceConfigOp(source_line=block.span.line)
    for stmt in block.body:
        if not isinstance(stmt, BlockNode) or not stmt.header:
            continue
        sec = _upper_token(stmt.header[0])
        if sec == "CPU":
            val = _extract_single_value(stmt.body)
            if val is not None:
                res_op.cpu = str(val)
        elif sec == "GPU":
            val = _extract_single_value(stmt.body)
            if val is not None:
                res_op.gpu = str(val)
        elif sec == "MEMORY":
            props = _extract_assignments(stmt.body)
            if "max" in props:
                res_op.memory_max = str(props["max"])
        elif sec == "MODEL":
            val = _extract_single_value(stmt.body)
            if val is not None:
                res_op.model = str(val)
        elif sec == "STRATEGY":
            val = _extract_single_value(stmt.body)
            if val is not None:
                res_op.strategy = str(val)
    return res_op


def _compile_statements(statements: list[ASTStatement], *, source_name: str) -> list[IROperation]:
    """將語句列表編譯為 Canonical IR 操作序列（支援相鄰子區塊語義摺疊）。"""
    ops: list[IROperation] = []

    for stmt in statements:
        # 1. 區塊語句處理
        if isinstance(stmt, BlockNode):
            head0 = _upper_token(stmt.header[0]) if stmt.header else ""
            head1 = _upper_token(stmt.header[1]) if len(stmt.header) >= 2 else ""

            if head0 == "IDENTIFY":
                ops.append(IdentifyOp(targets=_extract_items(stmt.body), source_line=stmt.span.line))
                continue

            # v0.2 Folder-to-Soul 新增區塊（MODE / GOAL / INTERPRET / REVIEW / DEPLOY / SECURITY）
            if head0 == "MODE":
                if ops and isinstance(ops[-1], OpenChatOp):
                    ops[-1].mode = str(_extract_single_value(stmt.body) or "CHARACTER")
                else:
                    mode_val = str(_extract_single_value(stmt.body) or "AUTO").upper()
                    ops.append(CreationModeOp(mode=mode_val, source_line=stmt.span.line))
                continue

            if head0 == "GOAL":
                if ops and isinstance(ops[-1], ConvertOp):
                    ops[-1].target_mode = str(_extract_single_value(stmt.body) or "AI_READABLE")
                else:
                    goal_val = str(_extract_single_value(stmt.body) or "")
                    ops.append(UserGoalOp(goal=goal_val, source_line=stmt.span.line))
                continue

            if head0 == "INTERPRET":
                dims = [d.upper() for d in _extract_items(stmt.body)]
                ops.append(InterpretOp(dimensions=dims, source_line=stmt.span.line))
                continue

            if head0 == "REVIEW":
                flags = {item.upper() for item in _extract_items(stmt.body)}
                ops.append(
                    ReviewPolicyOp(
                        require_user_confirmation=("REQUIRE_USER_CONFIRMATION" in flags or not flags),
                        show_evidence=("SHOW_EVIDENCE" in flags or not flags),
                        allow_override=("ALLOW_OVERRIDE" in flags or not flags),
                        source_line=stmt.span.line,
                    )
                )
                continue

            if head0 == "DEPLOY":
                props = _extract_assignments(stmt.body)
                target = str(
                    props.get("target") or props.get("goal") or _extract_single_value(stmt.body) or "LOCAL"
                ).upper()
                ops.append(DeployOp(target=target, options=props, source_line=stmt.span.line))
                continue

            if head0 == "SECURITY":
                props = _extract_assignments(stmt.body)
                ops.append(
                    SecurityProfileOp(
                        file_access=str(props.get("file_access", "READ_ONLY")).upper(),
                        external_tools=str(props.get("external_tools", "REQUIRE_APPROVAL")).upper(),
                        code_execution=str(props.get("code_execution", "DISABLED")).upper(),
                        extra=props,
                        source_line=stmt.span.line,
                    )
                )
                continue

            if head0 == "HARNESS":
                props = _extract_assignments(stmt.body)

                def _to_bool(val: Any, default: bool) -> bool:
                    if val is None:
                        return default
                    if isinstance(val, bool):
                        return val
                    return str(val).strip().lower() in {"true", "1", "yes", "on", "enabled"}

                ops.append(
                    HarnessConfigOp(
                        vibe_html=_to_bool(props.get("vibe_html"), True),
                        html_preview=_to_bool(props.get("html_preview"), True),
                        image_gen=_to_bool(props.get("image_gen"), True),
                        image_provider=str(props.get("image_provider", "FLUX")).upper(),
                        behavior_mode=str(props.get("behavior_mode", "AUTO")).upper(),
                        extra=props,
                        source_line=stmt.span.line,
                    )
                )
                continue

            if head0 == "EDUCATION":
                props = _extract_assignments(stmt.body)

                def _edu_bool(val: Any, default: bool) -> bool:
                    if val is None:
                        return default
                    if isinstance(val, bool):
                        return val
                    return str(val).strip().lower() in {"true", "1", "yes", "on", "enabled"}

                ops.append(
                    EducationProfileOp(
                        profile=str(props.get("profile", "EDU")).upper(),
                        grade_level=str(props.get("grade_level", "JUNIOR_HIGH")).upper(),
                        locked=_edu_bool(props.get("locked"), True),
                        persona_file=str(props.get("persona_file", "00_角色設定.md")),
                        extra=props,
                        source_line=stmt.span.line,
                    )
                )
                continue

            if head0 == "SHARE":
                props = _extract_assignments(stmt.body)

                def _share_bool(val: Any, default: bool) -> bool:
                    if val is None:
                        return default
                    if isinstance(val, bool):
                        return val
                    return str(val).strip().lower() in {"true", "1", "yes", "on", "enabled"}

                def _share_int(val: Any, default: int) -> int:
                    if val is None:
                        return default
                    try:
                        return int(val)
                    except (TypeError, ValueError):
                        return default

                ops.append(
                    SharePolicyOp(
                        enabled=_share_bool(props.get("enabled"), False),
                        expire=str(props.get("expire", "2h")),
                        require_code=_share_bool(props.get("require_code"), False),
                        max_per_guest=_share_int(props.get("max_per_guest"), 30),
                        global_rpm=_share_int(props.get("global_rpm"), 30),
                        extra=props,
                        source_line=stmt.span.line,
                    )
                )
                continue

            if head0 == "JUDGMENT":
                props = _extract_assignments(stmt.body)

                def _judge_bool(val: Any, default: bool) -> bool:
                    if val is None:
                        return default
                    if isinstance(val, bool):
                        return val
                    return str(val).strip().lower() in {"true", "1", "yes", "on", "enabled"}

                def _judge_int(val: Any, default: int) -> int:
                    if val is None:
                        return default
                    try:
                        return int(val)
                    except (TypeError, ValueError):
                        return default

                ops.append(
                    JudgmentPolicyOp(
                        enabled=_judge_bool(props.get("enabled"), True),
                        norm_file=str(props.get("norm_file", "01_審判規範.md")),
                        require_pass=_judge_bool(props.get("require_pass"), False),
                        min_score=_judge_int(props.get("min_score"), 70),
                        extra=props,
                        source_line=stmt.span.line,
                    )
                )
                continue

            if head0 == "CHARACTER":
                ops.append(_compile_character_block(stmt))
                continue

            if head0 == "AGENT":
                ops.append(_compile_agent_block(stmt))
                continue

            if head0 == "MODEL":
                ops.append(_compile_model_block(stmt))
                continue

            if head0 == "MEMORY":
                if stmt.has_colon and len(stmt.header) == 1 and ops and isinstance(ops[-1], CharacterDefineOp):
                    _apply_character_section(ops[-1], stmt)
                else:
                    ops.append(_compile_memory_block(stmt))
                continue

            if head0 == "KNOWLEDGE":
                if stmt.has_colon and len(stmt.header) == 1 and ops and isinstance(ops[-1], CharacterDefineOp):
                    _apply_character_section(ops[-1], stmt)
                else:
                    ops.append(_compile_knowledge_block(stmt))
                continue

            if head0 == "RESOURCE":
                ops.append(_compile_resource_block(stmt))
                continue

            if head0 == "CONNECT":
                ops.append(_compile_connect_block(stmt))
                continue

            if head0 == "LOOP":
                loop_name = str(stmt.header[1]) if len(stmt.header) >= 2 else None
                inner_ops = _compile_statements(stmt.body, source_name=source_name)
                ops.append(LoopOp(name=loop_name, operations=inner_ops, source_line=stmt.span.line))
                continue

            if head0 in ("TRANSFORM", "CONVERT"):
                target = str(stmt.header[1]) if len(stmt.header) >= 2 else "ALL_SUPPORTED"
                conv_op = ConvertOp(target=target, source_line=stmt.span.line)
                for sub in stmt.body:
                    if isinstance(sub, BlockNode) and sub.header:
                        sub_h = _upper_token(sub.header[0])
                        if sub_h == "TARGET":
                            conv_op.target_mode = str(_extract_single_value(sub.body) or "AI_READABLE")
                        elif sub_h in ("FORMAT", "OUTPUT"):
                            conv_op.output_format = str(_extract_single_value(sub.body) or "MARKDOWN")
                        elif sub_h == "CREATE":
                            conv_op.create_artifacts.extend(_extract_items(sub.body))
                        elif sub_h == "PRESERVE":
                            conv_op.preserve_original = True
                ops.append(conv_op)
                continue

            if head0 == "ORGANIZE":
                target = str(stmt.header[1]) if len(stmt.header) >= 2 else "ALL_RESOURCES"
                org_op = OrganizeOp(target=target, source_line=stmt.span.line)
                for sub in stmt.body:
                    if isinstance(sub, BlockNode) and sub.header:
                        sub_h = _upper_token(sub.header[0])
                        if sub_h in ("CATEGORY", "CATEGORIES", "CLASSIFY"):
                            org_op.categories.extend(_extract_items(sub.body))
                        elif sub_h == "OUTPUT":
                            org_op.output_dir = str(_extract_single_value(sub.body) or "")
                ops.append(org_op)
                continue

            if head0 == "GENERATE":
                for item in _extract_items(stmt.body):
                    ops.append(GenerateReportOp(report_type=item, source_line=stmt.span.line))
                continue

            if head0 == "CLASSIFY":
                org_op = OrganizeOp(categories=_extract_items(stmt.body), source_line=stmt.span.line)
                ops.append(org_op)
                continue

            if head0 == "CLASSIFY_TOPICS":
                if ops and isinstance(ops[-1], OrganizeOp):
                    ops[-1].topics.extend(_extract_items(stmt.body))
                else:
                    ops.append(OrganizeOp(topics=_extract_items(stmt.body), source_line=stmt.span.line))
                continue

            if head0 == "UNKNOWN_TO":
                unknown_path = str(_extract_single_value(stmt.body) or "./unclassified")
                if ops and isinstance(ops[-1], OrganizeOp):
                    ops[-1].unknown_target = unknown_path
                else:
                    ops.append(OrganizeOp(unknown_target=unknown_path, source_line=stmt.span.line))
                continue

            # 與相鄰前一個操作摺疊的修飾子區塊（如 CONVERT 後的 TARGET/FORMAT/CREATE/PRESERVE）
            if ops and isinstance(ops[-1], ConvertOp):
                if head0 == "TARGET":
                    ops[-1].target_mode = str(_extract_single_value(stmt.body) or "AI_READABLE")
                    continue
                if head0 in ("FORMAT", "OUTPUT"):
                    ops[-1].output_format = str(_extract_single_value(stmt.body) or "MARKDOWN")
                    continue
                if head0 == "CREATE":
                    ops[-1].create_artifacts.extend(_extract_items(stmt.body))
                    continue
                if head0 == "PRESERVE":
                    ops[-1].preserve_original = True
                    continue

            # 與相鄰前一個 CharacterDefineOp 摺疊的子區塊（支援第 21 節中英文範例與 Mode C）
            if ops and isinstance(ops[-1], CharacterDefineOp):
                if _apply_character_section(ops[-1], stmt):
                    continue

            # 與相鄰前一個 OpenChatOp 摺疊的子區塊（MODE / DISPLAY，第 16.4 節）
            if ops and isinstance(ops[-1], OpenChatOp):
                if head0 == "MODE":
                    ops[-1].mode = str(_extract_single_value(stmt.body) or "CHARACTER")
                    continue
                if head0 == "DISPLAY":
                    ops[-1].display.extend(_extract_items(stmt.body))
                    continue

            raise SoulError(
                SoulErrorCode.S010,
                error_type="Semantic Error",
                reason=f"無法識別的區塊指令 `{' '.join(str(x) for x in stmt.header)}` 或其所在語境不正確。",
                location=f"{source_name}:{stmt.span.line}",
                resource=source_name,
            )

        # 2. 單行指令語句處理
        if isinstance(stmt, CommandNode):
            if not stmt.tokens:
                continue
            cmd = _upper_token(stmt.tokens[0])
            arg1 = stmt.tokens[1] if len(stmt.tokens) >= 2 else None
            arg2 = stmt.tokens[2] if len(stmt.tokens) >= 3 else None

            if cmd == "DISCOVER" and arg1 is not None:
                ops.append(DiscoverOp(target=str(arg1), source_line=stmt.span.line))
                continue

            if cmd in ("ANALYZE", "UNDERSTAND"):
                mode = _upper_token(arg1) if arg1 is not None else "RELATIONSHIPS"
                ops.append(AnalyzeOp(mode=mode, source_line=stmt.span.line))
                continue

            if cmd == "GENERATE":
                rtype = _upper_token(arg1) if arg1 is not None else "RESOURCE_REPORT"
                ops.append(GenerateReportOp(report_type=rtype, source_line=stmt.span.line))
                continue

            if cmd in ("CONVERT", "TRANSFORM"):
                target = str(arg1) if arg1 is not None else "ALL_SUPPORTED"
                ops.append(ConvertOp(target=target, source_line=stmt.span.line))
                continue

            if cmd == "PRESERVE":
                if ops and isinstance(ops[-1], ConvertOp):
                    ops[-1].preserve_original = True
                continue

            if cmd == "ORGANIZE":
                target = str(arg1) if arg1 is not None else "ALL_RESOURCES"
                ops.append(OrganizeOp(target=target, source_line=stmt.span.line))
                continue

            if cmd == "CREATE":
                sub = _upper_token(arg1) if arg1 is not None else ""
                if sub == "SOUL":
                    # 支援 CREATE SOUL FROM "./dir" 與 CREATE SOUL "./dir"
                    if len(stmt.tokens) >= 4 and _upper_token(stmt.tokens[2]) == "FROM":
                        folder = str(stmt.tokens[3])
                    elif arg2 is not None:
                        folder = str(arg2)
                    else:
                        folder = "./"
                    ops.append(CreateSoulOp(source_folder=folder, source_line=stmt.span.line))
                    continue
                if sub == "CHARACTER":
                    name = str(arg2) if arg2 is not None else "Unnamed_Character"
                    ops.append(CharacterDefineOp(name=name, source_line=stmt.span.line))
                    continue
                if sub == "AGENT":
                    name = str(arg2) if arg2 is not None else "Unnamed_Agent"
                    ops.append(AgentDefineOp(name=name, source_line=stmt.span.line))
                    continue
                if sub == "KNOWLEDGE_INDEX":
                    ops.append(GenerateReportOp(report_type="KNOWLEDGE_INDEX", source_line=stmt.span.line))
                    continue

            if cmd == "ASSEMBLE":
                target_type = _upper_token(arg1) if arg1 is not None else "CHARACTER"
                name = str(arg2) if arg2 is not None else None
                ops.append(AssembleOp(target_type=target_type, name=name, source_line=stmt.span.line))
                continue

            if cmd == "CONNECT":
                rtype = _upper_token(arg1) if arg1 is not None else "MODELS"
                name = str(arg2) if arg2 is not None else None
                ops.append(ConnectOp(resource_type=rtype, name=name, source_line=stmt.span.line))
                continue

            if cmd == "VERIFY":
                vtarget = _upper_token(arg1) if arg1 is not None else "CHARACTER"
                ops.append(VerifyOp(target=vtarget, source_line=stmt.span.line))
                continue

            if cmd == "OPEN" and arg1 is not None and _upper_token(arg1) == "CHAT":
                chat_target = str(arg2) if arg2 is not None else "DEFAULT"
                ops.append(OpenChatOp(target=chat_target, source_line=stmt.span.line))
                continue

            if cmd in ("PAUSE", "STOP", "RELEASE"):
                ops.append(ControlOp(action=cmd, source_line=stmt.span.line))  # type: ignore[arg-type]
                continue

            raise SoulError(
                SoulErrorCode.S010,
                error_type="Semantic Error",
                reason=f"未知或語法不完整的指令：`{' '.join(str(t) for t in stmt.tokens)}`。",
                location=f"{source_name}:{stmt.span.line}",
                resource=source_name,
            )

        # 頂層孤立賦值
        if isinstance(stmt, AssignmentNode):
            raise SoulError(
                SoulErrorCode.S010,
                error_type="Semantic Error",
                reason=f"屬性賦值 `{stmt.key} = {stmt.value}` 必須位於設定區塊（如 `IDENTITY:` 或 `設定：`）內。",
                location=f"{source_name}:{stmt.span.line}",
                resource=source_name,
            )

    return ops


def compile_ir(
    source: str,
    *,
    source_name: str = "<memory>",
    decryption_key: str | None = None,
) -> SoulIR:
    """一步完成 `.souls` 原始碼解析與 Canonical IR 編譯（支援中文、英文、靈紋精靈語與加密封印）。"""
    ast = parse_ast(source, source_name=source_name, decryption_key=decryption_key)
    project_name: str | None = None
    body_statements = ast.statements

    # 若頂層為單一 PROJECT "Name" ... END 區塊，展開專案內容
    if (
        len(ast.statements) == 1
        and isinstance(ast.statements[0], BlockNode)
        and ast.statements[0].header
        and _upper_token(ast.statements[0].header[0]) == "PROJECT"
    ):
        proj_block = ast.statements[0]
        project_name = str(proj_block.header[1]) if len(proj_block.header) >= 2 else "Soul_Project"
        body_statements = proj_block.body

    operations = _compile_statements(body_statements, source_name=source_name)
    return SoulIR(
        source_name=source_name,
        project_name=project_name,
        operations=operations,
        warnings=list(ast.normalization_warnings),
    )


def compile_file(path: str | Path, *, decryption_key: str | None = None) -> SoulIR:
    """從磁碟讀取 `.souls` 檔案（或自動定位資料夾內的主 `.souls`）並編譯為 Canonical IR。"""
    file_path = Path(path)
    if not file_path.exists():
        raise SoulError(
            SoulErrorCode.S001,
            reason=f"找不到 `.souls` 程式檔案：`{file_path}`。",
            location="language.parser",
            resource=str(file_path),
        )
    if file_path.is_dir():
        # 傳入資料夾時自動尋找頂層或 `.soul_package/` 內的 `.souls`（與 find_souls_files 行為一致）
        top_candidates = sorted(
            [p for p in file_path.iterdir() if p.is_file() and p.suffix.lower() == ".souls"],
            key=lambda p: (0 if p.name.lower() in {"main.souls", "soul.souls"} else 1, p.name.lower()),
        )
        pkg_dir = file_path / ".soul_package"
        pkg_candidates = (
            sorted(
                [p for p in pkg_dir.iterdir() if p.is_file() and p.suffix.lower() == ".souls"],
                key=lambda p: (0 if p.name.lower() in {"main.souls", "soul.souls"} else 1, p.name.lower()),
            )
            if pkg_dir.is_dir()
            else []
        )
        candidates = top_candidates + pkg_candidates
        if not candidates:
            raise SoulError(
                SoulErrorCode.S001,
                reason=f"`{file_path}` 是資料夾且尚未包含 `.souls` 藍圖檔；請先執行 `soul summon \"{file_path}\"` 建立，或直接指定 `.souls` 檔案路徑。",
                location="language.parser",
                resource=str(file_path),
            )
        file_path = candidates[0]
    source = file_path.read_text(encoding="utf-8")
    return compile_ir(source, source_name=str(file_path), decryption_key=decryption_key)
