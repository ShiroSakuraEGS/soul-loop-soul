"""Soul Loop Soul 3.0 測試套件：
1. 函數式 `.souls` 架構自更新（Schema Evolution、保留使用者設定、備份與 entity.json 同步）
2. 三方言雙向無損互轉（`zh ⇄ en ⇄ elvish`）與精靈語符號加密封印（PBKDF2 + HMAC 防竄改）
3. Pollinations.ai Flux 生圖引擎（URL 參數、選用 Bearer Key 與 gen.pollinations.ai 備援）
4. Web Studio 3.0 API 端點（`/api/souls/transpile`、`/api/souls/upgrade`）
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from starlette.testclient import TestClient

from soul_lang import (
    LATEST_SOULS_SCHEMA_VERSION,
    __version__,
    detect_souls_dialect,
    evolve_ir,
    inspect_souls_architecture,
    is_elvish_dialect,
    is_sealed_elvish,
    seal_souls_elvish,
    transpile_souls,
    unseal_souls_elvish,
    upgrade_souls_project,
    upgrade_souls_source,
)
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.harness.flux_image import FluxImageEngine
from soul_lang.language.ir import HarnessConfigOp
from soul_lang.language.parser import compile_file, compile_ir
from soul_lang.language.semantic import validate_ir
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.web_server import create_soul_web_app
from soul_lang.workspace_manager import adaptive_create_soul

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_version_is_0_3_x() -> None:
    """確認套件與架構目標版本已升級至 0.3.x。"""
    assert __version__ == "0.3.1"
    assert LATEST_SOULS_SCHEMA_VERSION == "0.3.0"


# ===========================================================================
# 1. 函數式 `.souls` 架構自更新引擎
# ===========================================================================
def test_functional_souls_upgrade_from_legacy_v1_preserves_user_intent() -> None:
    """舊版 1.0 `.souls` 經純函式自更新後，應補齊 3.0 區塊並完整保留既有設定。"""
    legacy_zh = """
PROJECT "Legacy_Aiko"

    探索資料夾「./my_notes」

    召喚角色 "Aiko"

    設定：
        身份 = "AI Virtual Character"
        性格 = "溫柔、理性"
        說話風格 = "簡潔自然"
        語言 = "繁體中文"

    開啟角色 "Aiko" 的聊天介面。

END
"""
    ir_before = compile_ir(legacy_zh, source_name="legacy.souls")
    insp = inspect_souls_architecture(ir_before, source=legacy_zh)
    assert insp.detected_generation == "0.1"
    assert insp.needs_upgrade is True
    assert set(insp.missing_blocks) == {"DEPLOY", "SECURITY", "HARNESS"}

    res = upgrade_souls_source(legacy_zh, source_name="legacy.souls")
    assert res.upgraded is True
    assert res.from_generation == "0.1"
    assert res.to_version == "0.3.0"
    assert res.target_dialect == "zh"
    assert len(res.changes) >= 3

    # 驗證升級後的中文程式碼可再次編譯，且保留原角色設定並補入 3.0 Harness（預設 Pollinations）
    ir_after = compile_ir(res.upgraded_code)
    validate_ir(ir_after)
    assert ir_after.project_name == "Legacy_Aiko"
    ops_types = [op.operation for op in ir_after.operations]
    assert "DEPLOY_ENTITY" in ops_types
    assert "SECURITY_PROFILE" in ops_types
    assert "HARNESS_CONFIG" in ops_types

    harness_op = next(op for op in ir_after.operations if isinstance(op, HarnessConfigOp))
    assert harness_op.image_provider == "POLLINATIONS"
    assert harness_op.vibe_html is True
    assert harness_op.image_gen is True

    # 確保原角色 Aiko 與探索路徑皆未被覆蓋
    assert "Aiko" in res.upgraded_code
    assert "./my_notes" in res.upgraded_code


def test_upgrade_never_overrides_existing_user_harness_restrictions() -> None:
    """若使用者已於舊檔關閉生圖或網頁創作，自更新必須嚴格尊重原設定，絕不擅自打開。"""
    locked_souls = """
PROJECT "Strict_Corp"
    安全：
        檔案存取 = 僅限讀取
        外部工具 = 需人工審批
        程式碼執行 = 停用
    能力擴展：
        網頁創作 = 否
        網頁預覽 = 否
        生圖 = 否
        生圖引擎 = FLUX
        風格模式 = 代理型
END
"""
    res = upgrade_souls_source(locked_souls)
    ir = compile_ir(res.upgraded_code)
    harness = next(op for op in ir.operations if isinstance(op, HarnessConfigOp))
    assert harness.vibe_html is False
    assert harness.html_preview is False
    assert harness.image_gen is False
    assert harness.behavior_mode == "AGENT"


def test_upgrade_project_dry_run_backup_and_entity_json_sync(tmp_path: Path) -> None:
    """`upgrade_souls_project` 應支援 dry_run 預覽、建立備份檔，並同步升級 entity.json。"""
    ws = tmp_path / "old_soul_ws"
    ws.mkdir()
    (ws / "readme.md").write_text("# 專案說明\n這是測試用知識文件。\n", encoding="utf-8")
    created = adaptive_create_soul(ws, entity_type="character", syntax_mode="zh")

    # 模擬一份缺少 HARNESS 的舊版 main.souls 與舊版 entity.json
    old_souls = """PROJECT "Old_Project"
    從「./old_soul_ws」建立靈魂。
    召喚角色 "OldHero"
    開啟角色 "OldHero" 的聊天介面。
END
"""
    souls_path = ws / "main.souls"
    souls_path.write_text(old_souls, encoding="utf-8")

    entity_path = Path(created.package_dir) / "entity.json"
    ent_json = json.loads(entity_path.read_text(encoding="utf-8"))
    ent_json["schema_version"] = "0.2.0"
    entity_path.write_text(json.dumps(ent_json, ensure_ascii=False, indent=2), encoding="utf-8")

    # 1. dry_run=True 不得改寫磁碟檔案
    preview = upgrade_souls_project(souls_path, dry_run=True)
    assert len(preview) == 1
    assert preview[0].upgraded is True
    assert preview[0].backup_path is None
    assert souls_path.read_text(encoding="utf-8") == old_souls

    # 2. 正式升級應建立備份並同步 entity.json 至 3.0.0
    applied = upgrade_souls_project(souls_path, dry_run=False, backup=True)
    assert len(applied) == 1
    assert applied[0].upgraded is True
    assert applied[0].backup_path is not None and Path(applied[0].backup_path).exists()
    assert applied[0].entity_json_updated is True

    updated_ent = json.loads(entity_path.read_text(encoding="utf-8"))
    assert updated_ent["schema_version"] == "0.3.0"
    assert updated_ent["harness"]["image_provider"] == "pollinations"


# ===========================================================================
# 2. 三方言雙向無損互轉（zh ⇄ en ⇄ elvish）與精靈語加密封印
# ===========================================================================
def test_three_dialect_roundtrip_zh_en_elvish_equivalence() -> None:
    """驗證 `zh -> en -> elvish -> zh` 三方言三角互轉，每一步皆可編譯且 IR 操作序列 100% 一致。"""
    zh_source = (EXAMPLES_DIR / "main_v02_zh.souls").read_text(encoding="utf-8")
    assert detect_souls_dialect(zh_source) == "zh"
    orig_ops = [op.operation for op in compile_ir(zh_source).operations]

    # zh -> en
    to_en = transpile_souls(zh_source, target_dialect="en")
    assert to_en.source_dialect == "zh"
    assert to_en.target_dialect == "en"
    assert to_en.roundtrip_verified is True
    assert detect_souls_dialect(to_en.code) == "en"
    assert "CREATE SOUL FROM" in to_en.code
    assert "HARNESS:" in to_en.code
    assert [op.operation for op in compile_ir(to_en.code).operations] == orig_ops

    # en -> elvish（可讀精靈語，可直接編譯！）
    to_elvish = transpile_souls(to_en.code, target_dialect="elvish")
    assert to_elvish.source_dialect == "en"
    assert to_elvish.target_dialect == "elvish"
    assert to_elvish.roundtrip_verified is True
    assert is_elvish_dialect(to_elvish.code)
    assert detect_souls_dialect(to_elvish.code) == "elvish"
    assert "✧ ᛟ" in to_elvish.code
    assert "⌘ ᚺ:" in to_elvish.code
    assert [op.operation for op in compile_ir(to_elvish.code).operations] == orig_ops

    # elvish -> zh（完整無損回到中文）
    back_zh = transpile_souls(to_elvish.code, target_dialect="zh")
    assert back_zh.source_dialect == "elvish"
    assert back_zh.target_dialect == "zh"
    assert back_zh.roundtrip_verified is True
    assert "能力擴展：" in back_zh.code
    assert [op.operation for op in compile_ir(back_zh.code).operations] == orig_ops


def test_elvish_sealed_encryption_decryption_and_tamper_detection() -> None:
    """精靈語加密封印應隱藏所有明文、支援正確金鑰直編與轉譯，並在錯金鑰或遭竄改時拋出 S009。"""
    secret_souls = """
PROJECT "Secret_Moon_Keeper"
    從「./confidential_lore」建立靈魂。
    目標：
        "守護月光圖書館的極機密設定"
    能力擴展：
        網頁創作 = 是
        網頁預覽 = 是
        生圖 = 是
        生圖引擎 = POLLINATIONS
        風格模式 = 角色型
END
"""
    passphrase = "aethel-starlight-key-30"
    sealed_res = transpile_souls(secret_souls, target_dialect="elvish", key=passphrase)
    assert sealed_res.encrypted is True
    assert sealed_res.target_dialect == "elvish_sealed"
    assert is_sealed_elvish(sealed_res.code)
    assert detect_souls_dialect(sealed_res.code) == "elvish_sealed"

    # 機密明文絕不得出現在精靈語封印碑文中
    assert "Secret_Moon_Keeper" not in sealed_res.code
    assert "confidential_lore" not in sealed_res.code
    assert "月光圖書館" not in sealed_res.code

    # 1. 不給金鑰編譯 -> 攔截 S009
    with pytest.raises(SoulError) as no_key_err:
        compile_ir(sealed_res.code)
    assert no_key_err.value.code == SoulErrorCode.S009

    # 2. 錯誤金鑰解密 -> 攔截 S009
    with pytest.raises(SoulError) as bad_key_err:
        unseal_souls_elvish(sealed_res.code, "wrong-password")
    assert bad_key_err.value.code == SoulErrorCode.S009

    # 3. 竄改封印內單一符文 -> HMAC 完整性校驗立刻攔截 S009
    tampered = sealed_res.code.replace("ᚠ", "ᚢ", 1) if "ᚠ" in sealed_res.code else sealed_res.code.replace("ᚢ", "ᚠ", 1)
    with pytest.raises(SoulError) as tamper_err:
        unseal_souls_elvish(tampered, passphrase)
    assert tamper_err.value.code == SoulErrorCode.S009

    # 4. 正確金鑰：可直接 compile_ir 執行，也可轉譯還原為英文或中文
    direct_ir = compile_ir(sealed_res.code, decryption_key=passphrase)
    assert direct_ir.project_name == "Secret_Moon_Keeper"
    restored_en = transpile_souls(sealed_res.code, target_dialect="en", decryption_key=passphrase)
    assert restored_en.target_dialect == "en"
    assert "Secret_Moon_Keeper" in restored_en.code
    assert "POLLINATIONS" in restored_en.code

    # 5. 密封檔案亦支援透過 upgrade_souls_source 解封 -> 升級 -> 自動重新封印
    upgraded_sealed = upgrade_souls_source(sealed_res.code, decryption_key=passphrase)
    assert upgraded_sealed.target_dialect == "elvish_sealed"
    assert is_sealed_elvish(upgraded_sealed.upgraded_code)
    reopened_ir = compile_ir(upgraded_sealed.upgraded_code, decryption_key=passphrase)
    assert any(op.operation == "SECURITY_PROFILE" for op in reopened_ir.operations)


# ===========================================================================
# 3. Pollinations.ai Flux 生圖引擎測試（Mock HTTP，不依賴外部網路）
# ===========================================================================
def test_pollinations_flux_souls_syntax_and_http_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """驗證 `.souls` `生圖引擎 = POLLINATIONS` 與 Pollinations.ai 請求參數、Bearer 授權與端點備援。"""
    zh_pol = """
PROJECT "Pollinations_Demo"
    能力擴展：
        生圖 = 是
        生圖引擎 = POLLINATIONS
        風格模式 = 角色型
END
"""
    ir = compile_ir(zh_pol)
    validate_ir(ir)
    h_op = next(op for op in ir.operations if isinstance(op, HarnessConfigOp))
    assert h_op.image_provider == "POLLINATIONS"

    # 準備實體與 mock HTTP 攔截器
    ws = tmp_path / "pol_ws"
    ws.mkdir()
    (ws / "note.md").write_text("# 靈魂筆記\n星辰幾何風格測試。\n", encoding="utf-8")
    created = adaptive_create_soul(ws, entity_type="character", syntax_mode="zh")
    runtime = SoulEntityRuntime.from_package(created.package_dir, probe_local_models=False)
    runtime.entity.harness.image_provider = "pollinations"

    monkeypatch.setenv("POLLINATIONS_API_KEY", "pk_test_pollinations_token_12345")
    fake_jpeg = b"\xff\xd8\xff\xe0" + (b"\x11" * 128)
    called_requests: list[tuple[str, dict[str, Any]]] = []

    class _FakeResponse:
        def __init__(self, status_code: int, content: bytes, content_type: str = "image/jpeg") -> None:
            self.status_code = status_code
            self.content = content
            self.headers = {"content-type": content_type}

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

    def _fake_get(self: Any, url: str, headers: dict[str, Any] | None = None, **kwargs: Any) -> _FakeResponse:
        called_requests.append((url, dict(headers or {})))
        # 故意讓第一個端點回傳 503，驗證自動備援至 gen.pollinations.ai
        if len(called_requests) == 1:
            return _FakeResponse(503, b"service busy", "text/plain")
        return _FakeResponse(200, fake_jpeg, "image/jpeg")

    monkeypatch.setattr(httpx.Client, "get", _fake_get)

    engine = FluxImageEngine(Path(created.package_dir) / "artifacts", allow_pollinations_free=True)
    art = engine.generate(runtime.entity, "白色畫布與黑色科幻線條星環", [], behavior_mode="character")

    assert art.status == "ready"
    assert art.provider == "pollinations_flux"
    assert art.mime_type == "image/jpeg"
    assert Path(art.file_path).read_bytes() == fake_jpeg
    assert len(called_requests) == 2
    assert called_requests[0][0].startswith("https://gen.pollinations.ai/image/")
    assert "model=flux" in called_requests[0][0]
    assert called_requests[0][1].get("Authorization") == "Bearer pk_test_pollinations_token_12345"
    assert called_requests[1][0].startswith("https://image.pollinations.ai/prompt/")


# ===========================================================================
# 4. Web Studio 3.0 API 端點（/api/souls/transpile 與 /api/souls/upgrade）
# ===========================================================================
def test_web_studio_transpile_and_upgrade_endpoints(tmp_path: Path) -> None:
    """Web Studio 應提供即時三方言轉譯、精靈語加密與架構自更新 API。"""
    ws = tmp_path / "web_v3_ws"
    ws.mkdir()
    (ws / "doc.md").write_text("# 測試文件\nSoul Loop Soul 3.0 測試。\n", encoding="utf-8")
    created = adaptive_create_soul(ws, entity_type="character", syntax_mode="zh")

    app, _, _ = create_soul_web_app(
        created.package_dir,
        probe_local_models=False,
        default_use_model=False,
        auto_discover_api=False,
    )
    client = TestClient(app)

    # 1. zh -> elvish 加密封印
    t_resp = client.post(
        "/api/souls/transpile",
        json={"target_dialect": "elvish", "key": "web-secret-rune"},
    )
    assert t_resp.status_code == 200
    t_data = t_resp.json()
    assert t_data["encrypted"] is True
    assert t_data["target_dialect"] == "elvish_sealed"
    assert is_sealed_elvish(t_data["code"])

    # 2. 用同一個端點解封並轉為英文
    d_resp = client.post(
        "/api/souls/transpile",
        json={
            "source": t_data["code"],
            "target_dialect": "en",
            "decryption_key": "web-secret-rune",
        },
    )
    assert d_resp.status_code == 200
    assert d_resp.json()["target_dialect"] == "en"
    assert "CREATE SOUL FROM" in d_resp.json()["code"]

    # 3. 預覽架構自更新
    u_resp = client.post("/api/souls/upgrade", json={"dry_run": True})
    assert u_resp.status_code == 200
    u_results = u_resp.json()["results"]
    assert len(u_results) >= 1
    assert u_results[0]["to_version"] == "0.3.0"


def test_elvish_encryption_does_not_affect_web_studio(tmp_path: Path) -> None:
    """當專案 main.souls 已以精靈語加密封印時，Web Studio 必須 100% 正常啟動並保留原本 .souls 設定。"""
    ws = tmp_path / "sealed_web_ws"
    ws.mkdir()
    (ws / "law.md").write_text("# 比較法筆記\n本文件記錄比較法核心條文與架構。\n", encoding="utf-8")

    # 建立代理型專案並將其 main.souls 升級且加密封印（模擬 soul upgrade ... --to elvish --key "SakuraEGS"）
    created = adaptive_create_soul(ws, entity_type="agent", syntax_mode="zh")
    upgrade_souls_project(ws, target_dialect="elvish", key="SakuraEGS", dry_run=False)

    # 確認磁碟上 main.souls 已經是精靈語加密封印
    assert is_sealed_elvish((ws / "main.souls").read_text(encoding="utf-8"))

    # 直接以該加密專案資料夾啟動 Web Studio（不傳任何解密金鑰！）
    app, rt, _ = create_soul_web_app(
        ws,
        probe_local_models=False,
        default_use_model=False,
        auto_discover_api=False,
    )
    assert rt.souls_sealed is True
    client = TestClient(app)

    # 1. GET / 與 GET /api/status 皆正常回傳 200，且完整保留原本 .souls 的代理型模式與 Harness 權限
    assert client.get("/").status_code == 200
    st = client.get("/api/status")
    assert st.status_code == 200
    st_data = st.json()
    assert st_data["souls_sealed"] is True
    assert st_data["default_behavior_mode"] == "agent"
    assert st_data["harness"]["vibe_html"] is True

    # 2. POST /api/chat 與 Vibe HTML 預覽端點完全不受加密影響
    chat_resp = client.post(
        "/api/chat",
        json={"message": "整理比較法筆記重點", "use_model": False, "use_vibe_html": True},
    )
    assert chat_resp.status_code == 200
    chat_data = chat_resp.json()
    assert chat_data["behavior_mode"] == "agent"
    assert len(chat_data["artifacts"]) == 1
    assert chat_data["artifacts"][0]["status"] == "ready"
    art_resp = client.get(chat_data["artifacts"][0]["preview_url"])
    assert art_resp.status_code == 200
    assert "<!DOCTYPE html>" in art_resp.text

