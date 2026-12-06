"""測試 Soul Loop Soul（自循環降靈）官方 MCP Server（`soul-mcp`）。

涵蓋項目：
1. MCPServer 建置與全部 8 Resources / 7 Tools / 4 Prompts 註冊驗證
2. 雙語系統訊息（both / zh / en）模式驗證
3. Workspace 安全結界越界存取攔截（S009）與遞迴 Secret 遮蔽防外洩
4. 自動鍛造 zh / en / mixed / AGENT `.souls` 藍圖並 100% 通過 LALR(1) 編譯
5. 預設 dry_run=True 安全預演與 dry_run=False 端到端安全降靈組裝
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from soul_lang.mcp_server import SoulMCPService, create_mcp_server
from soul_lang.mcp_server.grimoire_docs import (
    get_grimoire_errors,
    get_grimoire_example,
    get_grimoire_grammar,
    get_grimoire_ir_schema,
    get_grimoire_overview,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_mcp_server_registers_all_primitives() -> None:
    """驗證 create_mcp_server 正確註冊 8 Resources、12 Tools（v0.1+v0.2）與 4 Prompts。"""
    mcp, _service = create_mcp_server(workspace_root=REPO_ROOT, default_lang="both")

    async def _inspect() -> tuple[int, int, int]:
        tools = await mcp.list_tools()
        resources = await mcp.list_resources()
        prompts = await mcp.list_prompts()
        return len(tools), len(resources), len(prompts)

    tool_cnt, res_cnt, prompt_cnt = asyncio.run(_inspect())
    assert tool_cnt == 12
    assert res_cnt == 8
    assert prompt_cnt == 4


def test_grimoire_resources_integrity() -> None:
    """驗證規格與範例 Resources 內容完整且 IR Schema 為合法 JSON。"""
    assert "Soul Loop Soul" in get_grimoire_overview()
    assert "LALR(1)" in get_grimoire_grammar()
    assert "S016" in get_grimoire_errors()

    schema_obj = json.loads(get_grimoire_ir_schema())
    assert schema_obj["title"] == "SoulIR"

    for variant in ("zh", "en", "mixed", "multi-agent"):
        ex = get_grimoire_example(variant)
        assert len(ex.strip()) > 40


def test_bilingual_narration_modes_and_discovery() -> None:
    """驗證 both / zh / en 三種雙語系統回應模式與資源探索結構。"""
    svc = SoulMCPService(workspace_root=REPO_ROOT, default_lang="both")

    res_both = svc.discover("examples/sample_ai_project", lang="both")
    assert res_both["ok"] is True
    assert res_both["event"] == "DISCOVERY_COMPLETE"
    assert "zh" in res_both["message"] and "en" in res_both["message"]
    assert "[自循環降靈]" in res_both["message"]["zh"]
    assert "[Soul Loop Soul]" in res_both["message"]["en"]
    assert res_both["data"]["total_files"] >= 11
    assert "api_config.json" in res_both["data"]["security_summary"]["secret_bearing_files"]

    res_zh = svc.discover("examples/sample_ai_project", lang="zh")
    assert set(res_zh["message"].keys()) == {"zh"}

    res_en = svc.discover("examples/sample_ai_project", lang="en")
    assert set(res_en["message"].keys()) == {"en"}


def test_workspace_boundary_ward_blocks_escape_with_s009(tmp_path: Path) -> None:
    """驗證任何企圖脫離 workspace 結界的路徑存取皆立刻觸發 S009 安全結界攔截。"""
    sandbox = tmp_path / "sealed_workspace"
    sandbox.mkdir()
    outside = tmp_path / "outside_dir"
    outside.mkdir()

    svc = SoulMCPService(workspace_root=sandbox, default_lang="both")
    escaped = svc.discover(str(outside))
    assert escaped["ok"] is False
    assert escaped["event"] == "ERROR_S009"
    assert escaped["data"]["error"]["code"] == "S009"
    assert "安全結界攔截" in escaped["message"]["zh"]
    assert "Safe Ward Blocked" in escaped["message"]["en"]


def test_verify_incantation_catches_hardcoded_secret_and_redacts_response() -> None:
    """驗證迴路校驗攔截硬編碼明文金鑰（S009）且回應中絕不外洩明文憑證。"""
    svc = SoulMCPService(workspace_root=REPO_ROOT, default_lang="both")
    fake_secret = "sk-" + "proj-McpLeakGuardTest9876543210ABCDEF"
    unsafe_code = f'''
    CHARACTER "Forbidden"
        IDENTITY:
            secret_note = "{fake_secret}"
    END
    '''
    res = svc.verify(unsafe_code, lang="both")
    assert res["ok"] is False
    assert res["event"] == "ERROR_S009"
    dumped = json.dumps(res, ensure_ascii=False)
    assert fake_secret not in dumped


def test_forge_blueprint_all_modes_and_agent() -> None:
    """驗證自動鍛造的 zh / en / mixed 角色藍圖與 AGENT 藍圖皆通過 LALR(1) 編譯驗證。"""
    svc = SoulMCPService(workspace_root=REPO_ROOT, default_lang="both")

    for smode in ("zh", "en", "mixed"):
        forged = svc.forge_blueprint(
            "examples/sample_ai_project",
            entity_name="Aiko",
            entity_kind="CHARACTER",
            syntax_mode=smode,
        )
        assert forged["ok"] is True
        assert forged["data"]["operation_count"] >= 6
        verified = svc.verify(forged["data"]["souls_code"])
        assert verified["ok"] is True

    agent_forged = svc.forge_blueprint(
        "examples/sample_ai_project",
        entity_name="Research_Scout",
        entity_kind="AGENT",
        goal="Inspect archives safely",
    )
    assert agent_forged["ok"] is True
    assert 'AGENT "Research_Scout"' in agent_forged["data"]["souls_code"]


def test_invoke_ritual_dry_run_and_safe_execution(tmp_path: Path) -> None:
    """驗證 dry_run=True 不寫入磁碟，dry_run=False 完成安全降靈組裝且原檔零改動。"""
    proj = tmp_path / "src_ai"
    proj.mkdir()
    (proj / "system_prompt.md").write_text("# System Prompt\n你是 AI 角色 Aiko。", encoding="utf-8")
    (proj / "notes.txt").write_text("Soul Loop Soul 測試筆記。", encoding="utf-8")

    svc = SoulMCPService(workspace_root=tmp_path, default_lang="both")
    forged = svc.forge_blueprint("src_ai", entity_name="Aiko", syntax_mode="zh")
    code = forged["data"]["souls_code"]

    # 1. Dry-run 不應產生任何輸出目錄
    out_dir = tmp_path / "ritual_out"
    dry = svc.summon(code, output_dir="ritual_out", dry_run=True)
    assert dry["ok"] is True
    assert dry["event"] == "SUMMON_DRY_RUN"
    assert not out_dir.exists()

    # 2. 正式安全降靈執行
    live = svc.summon(code, output_dir="ritual_out", dry_run=False)
    assert live["ok"] is True
    assert live["event"] == "SUMMON_COMPLETE"
    assert "Aiko" in live["data"]["characters"]
    assert (out_dir / "soul.manifest.yaml").exists()
    assert (out_dir / "reports" / "resource_report.md").exists()
    assert (proj / "system_prompt.md").exists()
    assert (proj / "notes.txt").exists()

    # 3. 驗證安全審計與狀態共鳴
    audit = svc.security_audit("src_ai")
    assert audit["ok"] is True
    status = svc.status()
    assert status["ok"] is True
    assert "Aiko" in status["data"]["runtime_snapshot"]["assembled_characters"]
