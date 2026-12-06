"""測試四層混合資源探索引擎：格式偵測、Pattern 識別、重複檢測與關聯推導。"""

from __future__ import annotations

from pathlib import Path

from soul_lang.discovery import DiscoveryEngine, ResourceCategory

SAMPLE_PROJECT = Path(__file__).resolve().parent.parent / "examples" / "sample_ai_project"


def test_four_layer_discovery_on_sample_project() -> None:
    """驗證離線探索引擎能精準識別範例專案中的所有 AI 資源、安全標記、重複檔與關聯圖。"""
    engine = DiscoveryEngine()
    inv = engine.discover(SAMPLE_PROJECT)

    assert inv.total_files >= 11
    by_rel = {item.relative_path: item for item in inv.resources}

    # 驗證各核心資源類別識別
    assert by_rel["system_prompt.md"].category == ResourceCategory.SYSTEM_PROMPT
    assert by_rel["character_profile.md"].category == ResourceCategory.CHARACTER
    assert by_rel["model_config.yaml"].category == ResourceCategory.MODEL
    assert by_rel["api_config.json"].category == ResourceCategory.API
    assert by_rel["mcp_server.json"].category == ResourceCategory.MCP
    assert by_rel["mcp_research_tool.py"].category == ResourceCategory.MCP
    assert by_rel["mcp_research_tool.py"].untrusted_executable is True
    assert by_rel["chat_history.json"].category == ResourceCategory.MEMORY
    assert by_rel["knowledge/metrics.csv"].category == ResourceCategory.KNOWLEDGE
    assert by_rel["knowledge/spec_summary.html"].category == ResourceCategory.KNOWLEDGE
    assert by_rel["mystery.dat"].category == ResourceCategory.UNKNOWN

    # 驗證 Secret 預警精準命中 api_config.json
    assert by_rel["api_config.json"].has_secrets is True
    assert "GENERIC_SECRET_ASSIGNMENT" in by_rel["api_config.json"].secret_types

    # 驗證重複檔案（ai_character_notes.txt 與 duplicate_notes.txt）
    assert len(inv.duplicates) == 1
    dup_paths = set(inv.duplicates[0].paths)
    assert dup_paths == {"knowledge/ai_character_notes.txt", "knowledge/duplicate_notes.txt"}

    # 驗證顯式參照關聯（system_prompt.md 提及 character_profile.md）
    explicit_edges = [
        e for e in inv.relationships
        if e.source_path == "system_prompt.md"
        and e.target_path == "character_profile.md"
        and e.relation_type == "EXPLICIT_REFERENCE"
    ]
    assert len(explicit_edges) == 1
    assert explicit_edges[0].is_inferred is False


def test_optional_llm_semantic_refinement_and_graceful_fallback(tmp_path: Path) -> None:
    """驗證第三層可選 LLM 僅介入低可信度檔，且明確標記 inferred_by_llm=True。"""
    ambiguous = tmp_path / "notes_001.xyz"
    ambiguous.write_text("這是一份記錄 Aiko 與使用者互動規則與口頭禪的備忘錄。", encoding="utf-8")

    class _FakeAdapter:
        def generate_json(self, _prompt: str) -> dict:
            return {"category": "CHARACTER", "confidence": 0.78, "summary": "角色互動備忘錄"}

    engine = DiscoveryEngine(model_adapter=_FakeAdapter())
    inv = engine.discover(tmp_path, enable_llm=True)
    item = inv.resources[0]
    assert item.category == ResourceCategory.CHARACTER
    assert item.inferred_by_llm is True
    assert item.human_confirmed is False
    assert item.confidence <= 0.82
