"""測試 `soul web` 內建網頁伺服器與 `soul chat` 參數修復。"""

from __future__ import annotations

from pathlib import Path

from starlette.testclient import TestClient
from typer.testing import CliRunner

from soul_lang.cli import app as cli_app
from soul_lang.core_api import SoulCoreAPI
from soul_lang.entities.schemas import CreationMode, CreationRequest, DeploymentTarget
from soul_lang.web_server import create_soul_web_app, resolve_package_dir


def _build_test_package(tmp_path: Path) -> Path:
    """建立供 Web 與 Chat 測試使用的迷你 `.soul_package`。"""
    ws = tmp_path / "web_demo_workspace"
    ws.mkdir()
    (ws / "world_cafe_notes.md").write_text(
        "# World Cafe 測試筆記\n\nCurves 韻智組主打 Fitplan AI，目標 10 分鐘完成分店月曆規劃。",
        encoding="utf-8",
    )
    api = SoulCoreAPI()
    req = CreationRequest(
        workspace=str(ws),
        mode=CreationMode.AUTO,
        preferred_name="WebTestSoul",
        deployment_target=DeploymentTarget.LOCAL,
        syntax_mode="zh",
    )
    res = api.create_soul(req, output_dir=ws / ".soul_package", auto_assemble=True)
    assert res.assembly is not None
    return Path(res.assembly.package_dir)


def test_soul_web_endpoints_and_package_resolution(tmp_path: Path) -> None:
    """驗證 `soul web` 的 GET /、GET /api/status、POST /api/chat 與上層資料夾自動解析。"""
    pkg_dir = _build_test_package(tmp_path)
    parent_dir = pkg_dir.parent

    # 驗證傳入上層資料夾或 .soul_package 本身都能正確解析
    assert resolve_package_dir(pkg_dir) == pkg_dir.resolve()
    assert resolve_package_dir(parent_dir) == pkg_dir.resolve()

    web_app, _rt, _keys = create_soul_web_app(
        parent_dir, probe_local_models=False, default_use_model=False, auto_discover_api=False
    )
    client = TestClient(web_app)

    # 1. GET / 回傳網頁介面
    r_index = client.get("/")
    assert r_index.status_code == 200
    assert "Soul Loop Soul" in r_index.text

    # 2. GET /api/status 回傳角色、知識與供應商狀態
    r_status = client.get("/api/status")
    assert r_status.status_code == 200
    status_data = r_status.json()
    assert status_data["entity_name"] == "WebTestSoul"
    assert status_data["knowledge_chunks"] >= 1
    assert "providers" in status_data

    # 3. POST /api/chat 正常問答並附來源引用
    r_chat = client.post(
        "/api/chat",
        json={"message": "Curves 韻智組的 Fitplan AI 目標是什麼？", "session_id": "web_test", "use_model": False},
    )
    assert r_chat.status_code == 200
    chat_data = r_chat.json()
    assert chat_data["entity_name"] == "WebTestSoul"
    assert chat_data["turn_number"] == 1
    assert len(chat_data["citations"]) >= 1

    # 4. 空訊息應回傳 400
    r_empty = client.post("/api/chat", json={"message": "   "})
    assert r_empty.status_code == 400


def test_cmd_chat_select_adapter_kwarg_fixed(tmp_path: Path, monkeypatch) -> None:
    """驗證 `soul chat` 呼叫 `select_adapter(preferred_provider=...)` 不再拋出 TypeError。"""
    pkg_dir = _build_test_package(tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    runner = CliRunner()
    # 離線預覽模式單輪提問
    res_offline = runner.invoke(
        cli_app,
        ["chat", str(pkg_dir), "--offline-preview", "--ask", "Fitplan AI 的目標是什麼？"],
    )
    assert res_offline.exit_code == 0, res_offline.output
    assert "WebTestSoul" in res_offline.output

    # 無 API Key 時應友善提示缺件（exit_code=1），絕不可拋出 TypeError
    res_no_key = runner.invoke(cli_app, ["chat", str(pkg_dir)])
    assert res_no_key.exception is None or isinstance(res_no_key.exception, SystemExit)
    assert "TypeError" not in res_no_key.output


def test_auto_discover_folder_google_api_key_in_memory_only(tmp_path: Path, monkeypatch) -> None:
    """驗證能自動從資料夾內文字檔偵測 Google AI (AQ. / AIza) 金鑰並僅安全綁定於記憶體。"""
    from soul_lang.security.secrets import auto_discover_and_bind_api_keys

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    pkg_dir = _build_test_package(tmp_path)
    fake_vertex_key = "AQ." + "Ab8RN6JlwX2mBPVgcUQvxu2rCkwKYdHbyXoM88Z-TestKey999"
    (pkg_dir.parent / "新增 文本文档.txt").write_text(fake_vertex_key + "\n", encoding="utf-8")

    # 1. 直接呼叫函式掃描 .soul_package（自動往上層資料夾尋找）
    sm, detected = auto_discover_and_bind_api_keys(pkg_dir)
    assert len(detected) == 1
    assert detected[0].provider == "google_gemini"
    assert detected[0].env_var == "GEMINI_API_KEY"
    assert fake_vertex_key not in detected[0].masked_preview
    assert sm.get_secret("GEMINI_API_KEY") == fake_vertex_key

    # 2. 串接至 soul web 後，/api/status 應顯示 google_gemini 已就緒且絕不回傳明文金鑰
    web_app, _rt, web_keys = create_soul_web_app(
        pkg_dir, probe_local_models=False, default_use_model=True, auto_discover_api=True
    )
    assert len(web_keys) == 1
    client = TestClient(web_app)
    r_status = client.get("/api/status")
    assert r_status.status_code == 200
    assert fake_vertex_key not in r_status.text
    status_data = r_status.json()
    assert status_data["active_provider"] == "google_gemini"
    assert len(status_data["auto_detected_keys"]) == 1

    # 3. 驗證 use_model=True 呼叫 /api/chat 不再因 select_adapter(preferred=...) 拋出 TypeError
    r_chat_model = client.post(
        "/api/chat",
        json={"message": "測試線上模式呼叫", "session_id": "web_test_model", "use_model": True},
    )
    assert r_chat_model.status_code == 200


def test_mainstream_api_prefix_detection(tmp_path: Path, monkeypatch) -> None:
    """驗證主流 AI 供應商 API Key 前綴能精準區分且不互相誤判。"""
    from soul_lang.security.secrets import auto_discover_and_bind_api_keys

    for env in (
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENROUTER_API_KEY",
        "OPENAI_API_KEY",
        "XAI_API_KEY",
        "GROQ_API_KEY",
        "PERPLEXITY_API_KEY",
        "DEEPSEEK_API_KEY",
    ):
        monkeypatch.delenv(env, raising=False)

    (tmp_path / "keys.txt").write_text(
        "\n".join(
            [
                "sk-ant-" + "A" * 24,
                "sk-or-v1-" + "B" * 24,
                "sk-proj-" + "C" * 24,
                "xai-" + "D" * 24,
                "gsk_" + "E" * 24,
                "pplx-" + "F" * 24,
                "DEEPSEEK_API_KEY=sk-" + "G" * 24,
            ]
        ),
        encoding="utf-8",
    )

    sm, detected = auto_discover_and_bind_api_keys(tmp_path)
    by_env = {k.env_var: k.provider for k in detected}
    assert by_env["ANTHROPIC_API_KEY"] == "anthropic"
    assert by_env["OPENROUTER_API_KEY"] == "openrouter"
    assert by_env["OPENAI_API_KEY"] == "openai"
    assert by_env["XAI_API_KEY"] == "xai"
    assert by_env["GROQ_API_KEY"] == "groq"
    assert by_env["PERPLEXITY_API_KEY"] == "perplexity"
    assert by_env["DEEPSEEK_API_KEY"] == "deepseek"
    assert sm.has_secret("ANTHROPIC_API_KEY")
    assert sm.has_secret("OPENROUTER_API_KEY")
    assert sm.has_secret("OPENAI_API_KEY")


