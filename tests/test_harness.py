"""Soul Loop Soul — Harness 能力系統（Vibe HTML 預覽、Flux 生圖、.souls 權限閘道、角色型／代理型）測試。"""

from __future__ import annotations

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from soul_lang.entities.prompt_renderer import render_system_prompt
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.harness.flux_image import FluxImageEngine, build_flux_prompt
from soul_lang.harness.manager import SoulHarnessManager
from soul_lang.language.ir import HarnessConfigOp
from soul_lang.language.parser import compile_file, compile_ir
from soul_lang.language.semantic import validate_ir
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.runtime.executor import SoulRuntime
from soul_lang.web_server import create_soul_web_app
from soul_lang.workspace_manager import (
    adaptive_create_soul,
    extract_souls_profile,
    save_guided_souls_profile,
)


def _create_sample_workspace(tmp_path: Path) -> Path:
    """建立含知識文件的迷你工作區供測試。"""
    ws = tmp_path / "demo_project"
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "architecture.md").write_text(
        "# 系統架構說明\n\n本專案採用雙層 Harness 閘道：第一層由 main.souls 控管權限，第二層由 Web Studio 單次回覆切換。\n",
        encoding="utf-8",
    )
    (ws / "policy.txt").write_text(
        "核心原則：代理型模式必須嚴格依據資料回覆，不得捏造未提及之資訊。\n",
        encoding="utf-8",
    )
    return ws


def test_bilingual_harness_souls_equivalence_open_and_closed() -> None:
    """中英文 `能力擴展：` 與 `HARNESS:` 應編譯為完全等價的 HarnessConfigOp。"""
    zh_code = """
PROJECT "Harness_Demo"
    能力擴展：
        網頁創作 = 否
        網頁預覽 = 否
        生圖 = 是
        生圖引擎 = FLUX
        風格模式 = 代理型
END
"""
    en_code = """
PROJECT "Harness_Demo"
    HARNESS:
        vibe_html = false
        html_preview = false
        image_gen = true
        image_provider = FLUX
        behavior_mode = AGENT
END
"""
    zh_ir = compile_ir(zh_code, source_name="zh.souls")
    en_ir = compile_ir(en_code, source_name="en.souls")
    validate_ir(zh_ir)
    validate_ir(en_ir)

    zh_ops = [op for op in zh_ir.operations if isinstance(op, HarnessConfigOp)]
    en_ops = [op for op in en_ir.operations if isinstance(op, HarnessConfigOp)]
    assert len(zh_ops) == 1 and len(en_ops) == 1
    assert zh_ops[0].model_dump(exclude={"source_line"}) == en_ops[0].model_dump(exclude={"source_line"})
    assert zh_ops[0].vibe_html is False
    assert zh_ops[0].html_preview is False
    assert zh_ops[0].image_gen is True
    assert zh_ops[0].image_provider == "FLUX"
    assert zh_ops[0].behavior_mode == "AGENT"


def test_harness_blocks_hardcoded_api_key_in_souls() -> None:
    """不可在 `HARNESS:` 區塊寫入明文金鑰，否則語義驗證應拋出 S009。"""
    bad_code = """
PROJECT "Bad_Secret"
    HARNESS:
        vibe_html = true
        image_provider = "hf_abcdefghijklmnopqrstuvwxyz123456"
END
"""
    ir = compile_ir(bad_code, source_name="bad.souls")
    with pytest.raises(SoulError) as exc_info:
        validate_ir(ir)
    assert exc_info.value.code == SoulErrorCode.S009


def test_executor_and_workspace_profile_preserve_harness(tmp_path: Path) -> None:
    """SoulExecutor 與 workspace_manager 的讀取／回存流程應保留 Harness 設定。"""
    ws = _create_sample_workspace(tmp_path)
    res = adaptive_create_soul(ws, entity_type="agent", syntax_mode="zh")

    profile = extract_souls_profile(res.souls_file)
    assert profile.vibe_html is True
    assert profile.image_gen is True
    assert profile.behavior_mode == "AGENT"

    # 修改為關閉生圖、保留網頁創作並寫回
    profile.image_gen = False
    profile.html_preview = False
    saved = save_guided_souls_profile(profile)
    reloaded = extract_souls_profile(saved)
    assert reloaded.vibe_html is True
    assert reloaded.html_preview is False
    assert reloaded.image_gen is False

    # 透過 SoulRuntime 執行並檢查 harness_profile 輸出
    exec_res = SoulRuntime(enable_llm=False, probe_local_models=False).execute_ir(
        compile_file(saved), base_dir=ws, output_dir=tmp_path / "exec_out"
    )
    assert exec_res.harness_profile is not None
    assert exec_res.harness_profile["vibe_html"] is True
    assert exec_res.harness_profile["html_preview"] is False
    assert exec_res.harness_profile["image_gen"] is False


def test_character_vs_agent_strict_data_mode(tmp_path: Path) -> None:
    """角色型具備個性設定；代理型強制執行「嚴格根據資料」規範，查無資料時不得捏造。"""
    ws = _create_sample_workspace(tmp_path)
    res = adaptive_create_soul(ws, entity_type="character", syntax_mode="zh")
    runtime = SoulEntityRuntime.from_package(res.package_dir, probe_local_models=False)

    char_prompt = render_system_prompt(runtime.entity, behavior_mode="character")
    agent_prompt = render_system_prompt(runtime.entity, behavior_mode="agent")
    assert "AI 角色（個性互動模式）" in char_prompt
    assert "AI Agent 執行準則（嚴格根據資料模式）" in agent_prompt
    assert "目前工作區資料中未提及此資訊" in agent_prompt

    # 1. 有命中文件時：代理型應附帶資料依據且標註 behavior_mode="agent"
    hit_turn = runtime.chat("請說明系統架構與雙層 Harness 閘道", use_model=False, behavior_mode="agent")
    assert hit_turn.behavior_mode == "agent"
    assert "嚴格資料模式" in hit_turn.reply
    assert len(hit_turn.citations) >= 1

    # 2. 完全無命中資料時：代理型應誠實回覆資料未提及，不得編造
    miss_turn = runtime.chat("請問火星殖民地 2099 年的稅率是多少？", use_model=False, behavior_mode="agent")
    assert miss_turn.behavior_mode == "agent"
    assert "未提及" in miss_turn.reply


def test_souls_policy_gate_blocks_disabled_harness(tmp_path: Path) -> None:
    """當 main.souls 關閉網頁創作與生圖時，即使對話要求啟用亦必須被政策閘道封鎖。"""
    ws = _create_sample_workspace(tmp_path)
    res = adaptive_create_soul(ws, entity_type="character", syntax_mode="zh")

    # 透過引導式設定在 .souls 關閉 Vibe HTML 與 Flux 生圖
    profile = extract_souls_profile(res.souls_file)
    profile.vibe_html = False
    profile.image_gen = False
    save_guided_souls_profile(profile)

    # 重新載入 Runtime，應自動從 main.souls 同步關閉狀態
    runtime = SoulEntityRuntime.from_package(res.package_dir, probe_local_models=False)
    assert runtime.entity.harness.vibe_html is False
    assert runtime.entity.harness.image_gen is False

    turn = runtime.chat(
        "請幫我做一個網頁並畫一張圖",
        use_model=False,
        use_vibe_html=True,
        use_image_gen=True,
    )
    assert len(turn.artifacts) == 2
    assert all(a["status"] == "blocked_by_souls" for a in turn.artifacts)


def test_flux_engine_missing_key_honesty_and_custom_invoker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Flux 引擎在無金鑰時應誠實回報 missing_api_key；接入金鑰／呼叫器時應落盤圖片。"""
    # 清空環境內所有 Flux 相關金鑰，驗證誠實降級
    for var in (
        "HF_TOKEN",
        "HUGGINGFACE_TOKEN",
        "HUGGINGFACEHUB_API_TOKEN",
        "BFL_API_KEY",
        "TOGETHER_API_KEY",
        "FAL_KEY",
        "REPLICATE_API_TOKEN",
    ):
        monkeypatch.delenv(var, raising=False)

    ws = _create_sample_workspace(tmp_path)
    res = adaptive_create_soul(ws, entity_type="character", syntax_mode="zh")
    runtime = SoulEntityRuntime.from_package(res.package_dir, probe_local_models=False)

    # 比較角色型與代理型的 Flux 提示詞風格差異
    p_char = build_flux_prompt(runtime.entity, "畫出系統核心", [], behavior_mode="character")
    p_agent = build_flux_prompt(runtime.entity, "畫出系統核心", [], behavior_mode="agent")
    assert "anime-editorial sci-fi illustration" in p_char
    assert "technical visualization" in p_agent

    # 停用 Pollinations 免金鑰後援時，無金鑰應誠實回報 missing_api_key 與工程化 prompt
    runtime.harness.flux_image.allow_pollinations_free = False
    missing_art = runtime.harness.flux_image.generate(
        runtime.entity,
        "畫出一張資料循環圖",
        [],
        behavior_mode="agent",
    )
    assert missing_art.status == "missing_api_key"
    assert missing_art.prompt_used
    assert missing_art.preview_url is None

    # 注入 mock Flux 呼叫器（回傳最小合法 PNG 標頭位元組）
    fake_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    engine_with_mock = FluxImageEngine(
        artifacts_dir=Path(res.package_dir) / "artifacts",
        custom_invoker=lambda _provider, _prompt: (fake_png, "image/png"),
    )
    ok_art = engine_with_mock.generate(
        runtime.entity,
        "角色視覺主圖",
        [],
        behavior_mode="character",
    )
    assert ok_art.status == "ready"
    assert ok_art.preview_url == f"/api/artifacts/{ok_art.artifact_id}"
    assert Path(ok_art.file_path).read_bytes() == fake_png


def test_web_studio_vibe_html_preview_and_artifact_security(tmp_path: Path) -> None:
    """Web Studio 應支援單次回覆觸發 Vibe HTML 預覽、模式切換、Flux 圖片端點與路徑穿越防護。"""
    ws = _create_sample_workspace(tmp_path)
    res = adaptive_create_soul(ws, entity_type="character", syntax_mode="zh")

    # 建立 Runtime 並注入 mock Flux 引擎以測試完整 Web 圖片回傳
    runtime = SoulEntityRuntime.from_package(res.package_dir, probe_local_models=False)
    fake_png = b"\x89PNG\r\n\x1a\nFAKEFLUXIMAGE"
    runtime.harness = SoulHarnessManager(
        package_dir=Path(res.package_dir),
        flux_invoker=lambda _provider, _prompt: (fake_png, "image/png"),
    )

    app, _, _ = create_soul_web_app(
        res.package_dir,
        probe_local_models=False,
        default_use_model=False,
        auto_discover_api=False,
        runtime=runtime,
    )
    client = TestClient(app)

    # 1. GET / 不應包含手動模式切換按鈕，且內嵌 JS 不可有未跳脫換行語法錯誤
    html_page = client.get("/")
    assert html_page.status_code == 200
    assert 'id="modeCharBtn"' not in html_page.text
    assert 'id="modeAgentBtn"' not in html_page.text
    assert 'id="soulsModeBadge"' in html_page.text
    import re as _re
    import shutil as _shutil
    import subprocess as _subprocess

    script_match = _re.search(r"<script>([\s\S]*?)</script>", html_page.text)
    assert script_match is not None
    if _shutil.which("node"):
        js_tmp = tmp_path / "web_ui_check.js"
        js_tmp.write_text(script_match.group(1), encoding="utf-8")
        chk = _subprocess.run(["node", "--check", str(js_tmp)], capture_output=True, text=True)
        assert chk.returncode == 0, f"Web Studio JS 語法錯誤：{chk.stderr}"

    st = client.get("/api/status")
    assert st.status_code == 200
    st_data = st.json()
    assert st_data["harness"]["vibe_html"] is True
    assert st_data["harness"]["image_gen"] is True
    assert st_data["default_behavior_mode"] == "character"

    # 2. /api/chat 嚴格三選一互斥：對話 / Vibe Coding / 生圖（且行為模式嚴格遵循 .souls）
    # 2a. 對話模式：不產生 HTML 或圖片產物
    chat_resp = client.post(
        "/api/chat",
        json={"message": "整理系統架構", "use_model": False, "action_mode": "chat", "behavior_mode": "agent"},
    )
    assert chat_resp.status_code == 200
    chat_payload = chat_resp.json()
    assert chat_payload["behavior_mode"] == "character"
    assert chat_payload["action_mode"] == "chat"
    assert chat_payload["artifacts"] == []

    # 2b. Vibe Coding 單選（即使同時傳入舊參數兩者為 True，亦強制互斥只執行單一模式）
    vibe_resp = client.post(
        "/api/chat",
        json={
            "message": "整理系統架構並生成互動網頁",
            "use_model": False,
            "use_vibe_html": True,
            "use_image_gen": True,
        },
    )
    assert vibe_resp.status_code == 200
    vibe_payload = vibe_resp.json()
    assert vibe_payload["action_mode"] == "vibe_html"
    assert len(vibe_payload["artifacts"]) == 1
    html_art = vibe_payload["artifacts"][0]
    assert html_art["kind"] == "html"
    assert html_art["status"] == "ready"
    assert html_art["preview_url"].startswith("/api/artifacts/html_")

    # 2c. 生圖單選
    img_resp = client.post(
        "/api/chat",
        json={"message": "生成架構視覺圖", "use_model": False, "action_mode": "image_gen"},
    )
    assert img_resp.status_code == 200
    img_payload = img_resp.json()
    assert img_payload["action_mode"] == "image_gen"
    assert len(img_payload["artifacts"]) == 1
    img_art = img_payload["artifacts"][0]
    assert img_art["kind"] == "image"
    assert img_art["status"] == "ready"
    assert img_art["preview_url"].startswith("/api/artifacts/img_")

    # 3. 驗證 GET /api/artifacts/{id} 實際可載入 HTML 預覽頁與 PNG 圖片
    html_res = client.get(html_art["preview_url"])
    assert html_res.status_code == 200
    assert "text/html" in html_res.headers["content-type"]
    assert "<!DOCTYPE html>" in html_res.text

    img_res = client.get(img_art["preview_url"])
    assert img_res.status_code == 200
    assert img_res.headers["content-type"] == "image/png"
    assert img_res.content == fake_png

    # 4. 安全性測試：路徑穿越與非法 ID 必須被攔截回傳 404
    for bad_id in ("../entity.json", "..%2Fentity.json", "unknown_123456", "html_;rm"):
        bad_res = client.get(f"/api/artifacts/{bad_id}")
        assert bad_res.status_code == 404


def test_web_studio_sanitizes_internal_paths_and_secret_filenames() -> None:
    """Web Studio 知識來源淨化器必須排除 `.soul_package/` 內部重複檔與含 API Key 的檔名。"""
    from soul_lang.web_server import _sanitize_display_citations, _sanitize_display_sources

    noisy = [
        ".soul_package/knowledge/converted/AIzaSyDUMMY1234567890ABCDEFGHIJKLMN12345.md",
        ".soul_package/knowledge/converted/Paper_A.md",
        ".soul_package/knowledge/original/Paper_A.pdf",
        ".soul_package/organized/knowledge/original/Paper_A.pdf",
        ".soul_package/resource_report.md",
        "AIzaSyDUMMY1234567890ABCDEFGHIJKLMN12345.txt",
        "Paper_A.pdf",
        "Paper_B.pdf",
    ]
    cleaned = _sanitize_display_sources(noisy)
    assert cleaned == ["Paper_A.pdf", "Paper_B.pdf"]

    cites = _sanitize_display_citations(
        [
            ".soul_package/knowledge/converted/Paper_A.md",
            "AIzaSyDUMMY1234567890ABCDEFGHIJKLMN12345.txt",
        ]
    )
    assert cites == ["Paper_A.md"]

