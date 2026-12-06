"""測試 Layer 1 語言引擎：詞法正規化、嚴格 LALR(1) 解析、中英同構 IR 與靜態語義驗證。"""

from __future__ import annotations

from pathlib import Path

import pytest

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.language import compile_file, compile_ir, normalize_source, validate_ir

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_zh_and_en_canonical_ir_equivalence() -> None:
    """驗證規格書第 21.1 節中文版與 21.2 節英文版編譯為一致的 Canonical IR 操作序列。"""
    zh_ir = compile_file(EXAMPLES_DIR / "main_zh.souls")
    en_ir = compile_file(EXAMPLES_DIR / "main_en.souls")

    assert zh_ir.project_name == "My_AI_Character"
    assert en_ir.project_name == "My_AI_Character"

    zh_ops = [op.operation for op in zh_ir.operations]
    en_ops = [op.operation for op in en_ir.operations]
    assert zh_ops == en_ops
    assert len(zh_ops) == 15

    # 驗證 DISCOVER 目標與 CHARACTER 定義名稱及使用之探索資源一致
    assert zh_ir.operations[0].target == en_ir.operations[0].target  # type: ignore[union-attr]
    zh_char = zh_ir.operations[6]
    en_char = en_ir.operations[6]
    assert zh_char.name == en_char.name == "Aiko"  # type: ignore[union-attr]
    assert zh_char.use_discovered == en_char.use_discovered  # type: ignore[union-attr]


def test_mixed_syntax_and_fullwidth_punctuation() -> None:
    """驗證中英混合語法、全形引號「」與全形標點皆能確定性解析。"""
    source = """
    探索資料夾「./My_AI_Project」

    識別其中的：
        System Prompt
        語言模型
        API
        MCP Server

    整理所有資源。
    建立 AI 角色架構。
    開啟角色「Aiko」的聊天介面。
    """
    ir = compile_ir(source, source_name="mode_a.souls")
    ops = [op.operation for op in ir.operations]
    assert ops == ["DISCOVER", "IDENTIFY", "ORGANIZE", "ASSEMBLE", "OPEN_CHAT"]
    assert ir.operations[0].target == "./My_AI_Project"  # type: ignore[union-attr]
    assert ir.operations[1].targets == ["SYSTEM_PROMPT", "LANGUAGE_MODEL", "API", "MCP_SERVER"]  # type: ignore[union-attr]
    assert ir.operations[4].target == "Aiko"  # type: ignore[union-attr]


def test_entity_blocks_character_agent_connect_resource_loop() -> None:
    """驗證獨立區塊語法：CHARACTER、多 Agent WORKFLOW、CONNECT API/MCP、RESOURCE 與 LOOP。"""
    source = """
    CHARACTER "Aiko"
        IDENTITY:
            name = "Aiko"
            type = "AI Character"
            language = "Traditional Chinese"
        PERSONALITY:
            traits = ["Curious", "Gentle"]
        BACKGROUND:
            source = "./persona/background.md"
        MEMORY:
            enabled = true
            type = "Long-Term"
    END

    AGENT "Research_Team"
        MEMBER:
            Researcher
            Reviewer
        WORKFLOW:
            Researcher:
                SEARCH
            Reviewer:
                VERIFY
        OUTPUT:
            "./reports/final_report.md"
    END

    CONNECT API "Research_API"
        ENDPOINT:
            "https://api.example.com"
        AUTH:
            SECRET "RESEARCH_API_KEY"
        METHOD:
            REST
    END

    CONNECT MCP "Research_Server"
        SOURCE:
            "./mcp/research_server"
        PERMISSIONS:
            tools = "APPROVAL_REQUIRED"
            resources = "READ_ONLY"
    END

    RESOURCE:
        CPU:
            AUTO
        GPU:
            AUTO
        MEMORY:
            MAX = "8GB"
        MODEL:
            AUTO
        STRATEGY:
            LOCAL_FIRST
    END

    LOOP:
        DISCOVER "./My_AI_Project"
        GENERATE:
            RESOURCE_REPORT
    END
    """
    ir = compile_ir(source)
    val = validate_ir(ir)
    assert val.is_valid
    assert "Aiko" in val.declared_characters
    assert "Research_Team" in val.declared_agents
    assert "RESEARCH_API_KEY" in val.referenced_secrets
    assert [op.operation for op in ir.operations] == [
        "CHARACTER_DEFINE",
        "AGENT_DEFINE",
        "CONNECT",
        "CONNECT",
        "RESOURCE_CONFIG",
        "LOOP",
    ]


def test_syntax_error_reports_s010_and_line() -> None:
    """語法錯誤時必須回報標準錯誤碼 S010 與精確原始行號。"""
    bad_source = 'DISCOVER "./ok"\nBROKEN = [1, 2\n'
    with pytest.raises(SoulError) as exc_info:
        compile_ir(bad_source, source_name="bad.souls")
    assert exc_info.value.code == SoulErrorCode.S010
    assert "bad.souls:2" in exc_info.value.detail.location


def test_secret_hardcoded_in_character_blocked_by_semantic_validator() -> None:
    """角色定義中若誤植明文 API Key，靜態語義檢查必須回報 S009 並拒絕。"""
    fake_key = "sk-" + "proj-LeakedSecretKey1234567890ABCDEFG"
    source = f"""
    CHARACTER "Unsafe"
        IDENTITY:
            note = "{fake_key}"
    END
    """
    ir = compile_ir(source)
    with pytest.raises(SoulError) as exc_info:
        validate_ir(ir)
    assert exc_info.value.code == SoulErrorCode.S009


def test_move_unknown_resources_triggers_safe_warning() -> None:
    """英文示範中的 MOVE UNKNOWN RESOURCES TO: 必須產生 Safe-by-Default 降級提醒。"""
    norm = normalize_source('MOVE UNKNOWN RESOURCES TO:\n    "./unclassified"\n')
    assert any("Safe-by-Default" in w for w in norm.warnings)


def test_v02_unified_zh_and_en_canonical_ir_equivalence() -> None:
    """驗證 v0.1 風格撰寫的 v0.2 中英文整合範例編譯為完全一致的 Canonical IR。"""
    zh_ir = compile_file(EXAMPLES_DIR / "main_v02_zh.souls")
    en_ir = compile_file(EXAMPLES_DIR / "main_v02_en.souls")

    assert zh_ir.project_name == en_ir.project_name == "My_Unified_Soul"
    assert validate_ir(zh_ir).is_valid
    assert validate_ir(en_ir).is_valid

    zh_ops = [op.operation for op in zh_ir.operations]
    en_ops = [op.operation for op in en_ir.operations]
    assert zh_ops == en_ops

    # 驗證關鍵 v0.2 操作節點的語義值在中英文下完全等價
    zh_by_op = {op.operation: op for op in zh_ir.operations}
    en_by_op = {op.operation: op for op in en_ir.operations}

    assert zh_by_op["CREATE_SOUL"].source_folder == en_by_op["CREATE_SOUL"].source_folder  # type: ignore[union-attr]
    assert zh_by_op["CREATION_MODE"].mode == en_by_op["CREATION_MODE"].mode == "GOAL_DRIVEN"  # type: ignore[union-attr]
    assert zh_by_op["INTERPRET_SOUL"].dimensions == en_by_op["INTERPRET_SOUL"].dimensions  # type: ignore[union-attr]
    assert zh_by_op["REVIEW_INFERENCE"].require_user_confirmation is True  # type: ignore[union-attr]
    assert zh_by_op["REVIEW_INFERENCE"].show_evidence is True  # type: ignore[union-attr]
    assert zh_by_op["REVIEW_INFERENCE"].allow_override is True  # type: ignore[union-attr]
    assert zh_by_op["DEPLOY_ENTITY"].target == en_by_op["DEPLOY_ENTITY"].target == "LOCAL"  # type: ignore[union-attr]
    assert zh_by_op["SECURITY_PROFILE"].file_access == en_by_op["SECURITY_PROFILE"].file_access == "READ_ONLY"  # type: ignore[union-attr]
    assert zh_by_op["SECURITY_PROFILE"].external_tools == en_by_op["SECURITY_PROFILE"].external_tools == "REQUIRE_APPROVAL"  # type: ignore[union-attr]
    assert zh_by_op["SECURITY_PROFILE"].code_execution == en_by_op["SECURITY_PROFILE"].code_execution == "DISABLED"  # type: ignore[union-attr]
    assert zh_by_op["CHARACTER_DEFINE"].memory.get("type") == en_by_op["CHARACTER_DEFINE"].memory.get("type") == "PERSISTENT"  # type: ignore[union-attr]
