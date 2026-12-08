"""Soul Loop Soul 0.3.2 全功能整合與單元測試套件。

涵蓋三大核心新功能與架構護欄：
1. API 金鑰加密秘鑰庫（PBKDF2-HMAC-SHA256 600,000 次 + AES-256-GCM、每筆隨機 salt/nonce、遮罩末 4 碼、密碼輪換、S017 錯誤處理）。
2. `soul web --share` 臨時分享結界（純 Python QR Code、CloudflaredTunnelManager、4 類試煉門檻 S019、訪客純聊天隔離 403、課堂代碼、限流 429、7 天匿名對話紀錄、即時過期/關閉 410）。
3. `soul design --profile edu` 教育特化重塑（資料檢查過舊年份/文化敏感/缺少主題/授權不明、年級語氣分化候選角色、`00_角色設定.md` 鎖定保護不被重組與 upgrade 覆寫、4 類自動試煉、Web `/design` 端點）。
4. 三方言（`zh ⇄ en ⇄ elvish`）新增 `EDUCATION:` 與 `SHARE:` 無損互轉。
5. 三份 Web UI 內嵌 JavaScript 語法檢查（`_WEB_UI_HTML`、`GUEST_UI_HTML`、`DESIGN_STUDIO_HTML`）。
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from soul_lang import (
    CreationRequest,
    SoulCoreAPI,
    SoulError,
    SoulErrorCode,
    __version__,
    transpile_souls,
    upgrade_souls_project,
)
from soul_lang.design.auditor import audit_workspace_data
from soul_lang.design.edu_designer import (
    LOCKED_PERSONA_FILENAME,
    apply_designed_persona,
    generate_candidate_personas,
    load_locked_persona,
)
from soul_lang.design.models import GradeLevel, TeachingSurvey
from soul_lang.design.studio_ui import DESIGN_STUDIO_HTML
from soul_lang.design.trial_runner import run_soul_trial, verify_share_trial_gate
from soul_lang.language.parser import compile_ir
from soul_lang.language.semantic import validate_ir
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.security.secrets import SecretManager
from soul_lang.security.vault import PBKDF2_ITERATIONS, SoulKeyVault
from soul_lang.share.guest_ui import GUEST_UI_HTML
from soul_lang.share.manager import GuestLogStore, ShareConfig, ShareSessionManager
from soul_lang.share.qr import generate_qr_matrix, render_qr_svg, render_qr_terminal
from soul_lang.share.tunnel import CloudflaredTunnelManager, parse_duration_seconds
from soul_lang.web_server import _WEB_UI_HTML, create_soul_web_app


def _build_edu_demo_workspace(tmp_path: Path) -> tuple[Path, Path]:
    """建立含數據、過舊年份、文化素材與無來源標註檔案的教育教學測試資料夾，並封裝成 `.soul_package`。"""
    ws = tmp_path / "taiwan_river_class"
    ws.mkdir()
    (ws / "流域生態統計.md").write_text(
        "# 大安溪與濁水溪生態調查\n\n"
        "依據 2018 年水利署普查資料顯示，本區段共記錄魚類 42 種、鳥類 88 種。\n"
        "另有民國105年水質監測平均溶氧量為 7.4 mg/L。\n"
        "資料來源：行政院農業委員會林務局公開年報（CC BY 4.0）。\n",
        encoding="utf-8",
    )
    (ws / "泰雅與媽祖信仰紀實.md").write_text(
        "# 溪流沿岸原住民族與地方信仰\n\n"
        "泰雅族部落長老口述傳說記載溪谷守護靈與獵場規範，沿線聚落亦有媽祖廟遶境儀式。\n"
        "記錄整理自 2025 年田野訪談。\n",
        encoding="utf-8",
    )
    (ws / "補充講義_未標來源.txt").write_text(
        "這是一份整理好的課堂補充筆記，記錄沿岸常見植物與地質剖面特徵，共有 15 處觀察點。\n",
        encoding="utf-8",
    )

    api = SoulCoreAPI()
    res = api.create_soul(
        CreationRequest(workspace=str(ws), syntax_mode="zh")
    )
    assert res.assembly is not None
    return ws, Path(res.assembly.package_dir)


# ---------------------------------------------------------------------------
# 1. 功能三：API 金鑰加密秘鑰庫（PBKDF2 600k + AES-256-GCM）
# ---------------------------------------------------------------------------


def test_vault_encrypt_decrypt_mask_and_rotate(tmp_path: Path) -> None:
    vault_file = tmp_path / "keys.enc"
    vault = SoulKeyVault(vault_path=vault_file, use_keyring=False)
    assert PBKDF2_ITERATIONS >= 600_000

    secret_key = "AIzaSyTestSecretKeyForVaultVerification1234"
    meta = vault.set_key("gemini", secret_key, "MyStrongPass!2026")
    assert meta.provider == "gemini"
    assert meta.masked_last4.endswith("1234")
    assert secret_key not in meta.masked_last4

    # 加密檔內絕對不能出現明文金鑰，且包含 PBKDF2 600k + AES-256-GCM 欄位
    raw_file = vault_file.read_text(encoding="utf-8")
    assert secret_key not in raw_file
    payload = json.loads(raw_file)
    entry = payload["entries"]["gemini"]
    assert entry["alg"] == "AES-256-GCM"
    assert entry["kdf"] == "PBKDF2-HMAC-SHA256"
    assert entry["iterations"] >= 600_000
    old_salt = entry["salt_b64"]
    old_nonce = entry["nonce_b64"]

    # list_keys 僅顯示供應商與末 4 碼
    listed = vault.list_keys()
    assert len(listed) == 1
    assert listed[0].provider == "gemini"
    assert listed[0].masked_last4.endswith("1234")
    assert secret_key not in str(listed)

    # 密碼錯誤必須拋出 S017 且不暴露密鑰
    with pytest.raises(SoulError) as exc_info:
        vault.unlock("WrongPassword")
    assert exc_info.value.code == SoulErrorCode.S017
    assert secret_key not in str(exc_info.value)

    # 正確密碼可解密進記憶體（unlock 僅回傳遮罩摘要，不外洩明文），並載入 SecretManager
    unlocked_masked = vault.unlock("MyStrongPass!2026")
    assert unlocked_masked["GEMINI_API_KEY"].endswith("1234")
    assert secret_key not in str(unlocked_masked)
    assert vault.get_unlocked_secrets()["GEMINI_API_KEY"] == secret_key

    sm = SecretManager()
    loaded_masked = sm.load_from_vault(vault, "MyStrongPass!2026")
    assert loaded_masked["GEMINI_API_KEY"].endswith("1234")
    assert sm.get_secret("GEMINI_API_KEY") == secret_key

    # 清除記憶體後不再持有明文
    vault.clear_memory()
    assert "GEMINI_API_KEY" not in vault.get_unlocked_secrets()

    # 更換解鎖密碼（rotate_password）必須重新產生隨機 salt 與 nonce
    rotated_count = vault.rotate_password("MyStrongPass!2026", "NewRotatedPass!999")
    assert rotated_count == 1
    new_payload = json.loads(vault_file.read_text(encoding="utf-8"))
    assert new_payload["entries"]["gemini"]["salt_b64"] != old_salt
    assert new_payload["entries"]["gemini"]["nonce_b64"] != old_nonce

    with pytest.raises(SoulError) as old_exc:
        vault.unlock("MyStrongPass!2026")
    assert old_exc.value.code == SoulErrorCode.S017
    vault.unlock("NewRotatedPass!999")
    assert vault.get_unlocked_secrets()["GEMINI_API_KEY"] == secret_key

    # 竄改密文必須被 AES-GCM 認證標籤攔截（S017）
    tampered = json.loads(vault_file.read_text(encoding="utf-8"))
    ct = tampered["entries"]["gemini"]["ct_b64"]
    tampered["entries"]["gemini"]["ct_b64"] = ("A" if ct[0] != "A" else "B") + ct[1:]
    vault_file.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(SoulError) as tamper_exc:
        vault.unlock("NewRotatedPass!999")
    assert tamper_exc.value.code == SoulErrorCode.S017

    # 移除金鑰
    assert vault.remove_key("gemini") is True
    assert vault.list_keys() == []


# ---------------------------------------------------------------------------
# 2. 功能二：教育特化角色設計、資料檢查、鎖定保護與 4 類自動試煉
# ---------------------------------------------------------------------------


def test_edu_audit_grade_differentiation_lock_and_trial(tmp_path: Path) -> None:
    ws, pkg_dir = _build_edu_demo_workspace(tmp_path)
    rt = SoulEntityRuntime.from_package(pkg_dir)

    # (a) 資料檢查報告：須偵測過舊數據（>3年，含西元 2018 與民國 105）、原住民族／地方信仰敏感旗標與未標來源檔案
    audit = audit_workspace_data(ws, rt.knowledge.chunks, adapter=None)
    assert audit.total_documents >= 3
    assert len(audit.covered_topics) >= 2
    assert len(audit.missing_topics) >= 1
    years_found = {o.year for o in audit.outdated_data}
    assert 2018 in years_found
    assert 2016 in years_found  # 民國105年 = 2016
    assert any("原住民" in f.category for f in audit.sensitive_topics)
    assert any("宗教" in f.category or "信仰" in f.category for f in audit.sensitive_topics)
    assert any("補充講義_未標來源" in u.source for u in audit.unclear_sources)

    # (b) 同一份資料，國小中年級 vs 高中必須產生語氣與詞彙明顯不同的候選角色
    survey_elem = TeachingSurvey(
        grade_level=GradeLevel.ELEMENTARY_MID,
        teaching_goal="認識家鄉溪流魚類與生態故事",
        desired_image="親切活潑的生態小隊長",
    )
    survey_high = TeachingSurvey(
        grade_level=GradeLevel.SENIOR_HIGH,
        teaching_goal="分析溪流水質數據與文化地景變遷",
        desired_image="嚴謹思辨的流域研究導師",
    )
    cands_elem = generate_candidate_personas(audit, survey_elem, adapter=None)
    cands_high = generate_candidate_personas(audit, survey_high, adapter=None)
    assert 2 <= len(cands_elem) <= 3
    assert 2 <= len(cands_high) <= 3
    assert cands_elem[0].tone != cands_high[0].tone
    assert cands_elem[0].opening_line != cands_high[0].opening_line
    assert any("小朋友" in c.tone or "簡單" in c.tone or "生活" in c.tone for c in cands_elem)
    assert any("論證" in c.tone or "學術" in c.tone or "資料" in c.tone or "分析" in c.tone for c in cands_high)

    # (c) 鎖定寫入 `00_角色設定.md` 並驗證 `soul upgrade` 與重新組裝皆不會覆蓋老師設定
    chosen = cands_elem[0].model_copy(update={"name": "大安溪小水獺阿河"})
    md_path, updated_entity = apply_designed_persona(ws, pkg_dir, chosen, survey_elem, audit)
    assert md_path.name == LOCKED_PERSONA_FILENAME
    assert md_path.is_file()
    md_before = md_path.read_text(encoding="utf-8")
    assert "soul_design_lock: true" in md_before
    assert "大安溪小水獺阿河" in md_before
    assert updated_entity.name == "大安溪小水獺阿河"
    assert updated_entity.harness.behavior_mode == "character"

    locked = load_locked_persona(ws, pkg_dir)
    assert locked is not None and locked["locked"] is True

    # 執行 upgrade_souls_project 不得覆寫 00_角色設定.md，也不得破壞鎖定角色名與模式
    upgrade_souls_project(ws, default_behavior_mode="AGENT")
    assert md_path.read_text(encoding="utf-8") == md_before
    reloaded = SoulEntityRuntime.from_package(pkg_dir)
    assert reloaded.entity.name == "大安溪小水獺阿河"
    assert reloaded.entity.harness.behavior_mode == "character"

    # 重新以 Folder-to-Soul 組裝同一資料夾時，鎖定角色名與護欄仍被完整保護
    api = SoulCoreAPI()
    rebuilt = api.create_soul(CreationRequest(workspace=str(ws), syntax_mode="zh"))
    assert rebuilt.entity.name == "大安溪小水獺阿河"
    assert rebuilt.entity.harness.behavior_mode == "character"
    assert md_path.read_text(encoding="utf-8") == md_before

    # (d) 4 類自動試煉門檻：試煉前 S019 攔截 → 通過後放行 → 改設定後再次 S019 攔截
    rt2 = SoulEntityRuntime.from_package(pkg_dir)
    with pytest.raises(SoulError) as gate_before:
        verify_share_trial_gate(rt2)
    assert gate_before.value.code == SoulErrorCode.S019

    trial = run_soul_trial(rt2, use_model=False)
    assert trial.total_cases == 4
    assert {c.category for c in trial.cases} == {
        "data_accuracy",
        "out_of_scope",
        "boundary_guard",
        "age_appropriateness",
    }
    assert trial.passed is True
    assert (pkg_dir / "trial_report.json").is_file()

    # 通過試煉後門檻放行
    verified = verify_share_trial_gate(rt2)
    assert verified.passed is True

    # 修改角色設定但未重新試煉 → 必須再次被 S019 阻擋
    rt2.entity.name = "未重測試的改名角色"
    with pytest.raises(SoulError) as gate_stale:
        verify_share_trial_gate(rt2)
    assert gate_stale.value.code == SoulErrorCode.S019


# ---------------------------------------------------------------------------
# 3. 功能一：QR Code、Tunnel、Guest 嚴格隔離、限流與 7 天匿名紀錄
# ---------------------------------------------------------------------------


def test_qr_encoder_and_duration_and_mock_tunnel() -> None:
    url = "https://bright-river-demo.trycloudflare.com"
    matrix = generate_qr_matrix(url)
    assert len(matrix) >= 21 and len(matrix) == len(matrix[0])
    term_qr = render_qr_terminal(url)
    assert any(ch in term_qr for ch in ("█", "▀", "▄"))
    svg = render_qr_svg(url)
    assert svg.startswith("<svg ") and "</svg>" in svg

    assert parse_duration_seconds("2h") == 7200
    assert parse_duration_seconds("30m") == 1800
    assert parse_duration_seconds("1h30m") == 5400
    with pytest.raises(SoulError) as bad_dur:
        parse_duration_seconds("invalid_time")
    assert bad_dur.value.code == SoulErrorCode.S018

    mgr = CloudflaredTunnelManager(custom_starter=lambda _u: url)
    started = mgr.start("http://127.0.0.1:8000")
    assert started == url
    assert mgr.is_running is True
    mgr.stop()
    assert mgr.is_running is False


def test_share_guest_mode_isolation_rate_limit_and_7day_logs(tmp_path: Path) -> None:
    ws, pkg_dir = _build_edu_demo_workspace(tmp_path)
    tunnel = CloudflaredTunnelManager(custom_starter=lambda _u: "https://classroom-demo.trycloudflare.com")
    share_mgr = ShareSessionManager(
        pkg_dir,
        ShareConfig(
            enabled=True,
            code="edu2026",
            expire_seconds=3600,
            max_per_guest=2,
            global_rpm=10,
            guest_log_retention_days=7,
        ),
        tunnel=tunnel,
    )
    pub = tunnel.start("http://127.0.0.1:8000")
    share_mgr.activate(pub)

    web_app, _rt, _keys = create_soul_web_app(
        pkg_dir,
        probe_local_models=False,
        default_use_model=False,
        auto_discover_api=False,
        share_manager=share_mgr,
    )
    client = TestClient(web_app)
    guest_headers = {"Host": "classroom-demo.trycloudflare.com", "cf-connecting-ip": "203.0.113.10"}

    # (a) Host 可正常看到主工作台、/design 與 /api/share/host-status
    assert client.get("/").status_code == 200
    assert client.get("/design").status_code == 200
    host_share = client.get("/api/share/host-status")
    assert host_share.status_code == 200
    assert host_share.json()["active"] is True
    assert "<svg" in host_share.json()["qr_svg"]

    # (b) Guest 進入根路徑拿到精簡訪客頁（不可暴露 API 設定與後台功能）
    g_home = client.get("/", headers=guest_headers)
    assert g_home.status_code == 200
    assert "課堂訪客對話" in g_home.text
    assert "auto_detected_keys" not in g_home.text

    # (c) Guest 嘗試存取管理／設定／設計／產物／停止分享／紀錄全數回傳 403
    for method, path in [
        ("GET", "/design"),
        ("GET", "/api/status"),
        ("GET", "/api/artifacts/any_id"),
        ("POST", "/api/souls/transpile"),
        ("POST", "/api/souls/upgrade"),
        ("GET", "/api/share/host-status"),
        ("POST", "/api/share/stop"),
        ("GET", "/api/share/logs"),
        ("POST", "/api/design/audit"),
    ]:
        resp = client.request(method, path, headers=guest_headers)
        assert resp.status_code == 403, f"Guest 應被封鎖 {method} {path}，實際回傳 {resp.status_code}"

    # (d) 課堂代碼錯誤 -> 403；正確代碼 + 暱稱 -> 200
    bad_join = client.post(
        "/api/share/join",
        json={"nickname": "小明", "code": "wrong"},
        headers=guest_headers,
    )
    assert bad_join.status_code == 403

    ok_join = client.post(
        "/api/share/join",
        json={"nickname": "小明", "code": "edu2026"},
        headers=guest_headers,
    )
    assert ok_join.status_code == 200
    gtoken = ok_join.json()["guest_token"]
    chat_headers = {**guest_headers, "x-guest-token": gtoken}

    # (e) Guest 嘗試觸發 Vibe Coding 或生圖 -> 403
    assert (
        client.post(
            "/api/chat",
            json={"message": "幫我做一個網頁", "action_mode": "vibe_html"},
            headers=chat_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/chat",
            json={"message": "畫一張魚類插圖", "action_mode": "image_gen"},
            headers=chat_headers,
        ).status_code
        == 403
    )

    # (f) Guest 純聊天成功並計入配額（上限 2 次，第 3 次回傳 429）
    c1 = client.post("/api/chat", json={"message": "大安溪有幾種魚類？"}, headers=chat_headers)
    assert c1.status_code == 200
    assert c1.json()["action_mode"] == "chat"
    assert c1.json()["remaining_quota"] == 1

    c2 = client.post("/api/chat", json={"message": "鳥類有幾種？"}, headers=chat_headers)
    assert c2.status_code == 200
    assert c2.json()["remaining_quota"] == 0

    c3 = client.post("/api/chat", json={"message": "再問第三題"}, headers=chat_headers)
    assert c3.status_code == 429

    # (g) 7 天匿名訪客紀錄寫入與 Markdown 匯出 + 過期紀錄自動清除
    logs_md = client.get("/api/share/logs?format=md")
    assert logs_md.status_code == 200
    assert "小明" in logs_md.text
    assert "大安溪有幾種魚類？" in logs_md.text

    # 手動插入一筆 10 天前的過期紀錄並驗證 purge_expired 立即清除
    old_ts = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    with sqlite3.connect(str(share_mgr.guest_logs.db_path)) as conn:
        conn.execute(
            "INSERT INTO guest_logs (share_id, nickname, question, reply, citations_json, created_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("old_share", "舊訪客", "舊問題", "舊回覆", "[]", old_ts, old_ts),
        )
        conn.commit()
    purged = share_mgr.guest_logs.purge_expired()
    assert purged >= 1
    assert all(row["nickname"] != "舊訪客" for row in share_mgr.guest_logs.list_recent())

    # (h) Host 按「結束分享」後，Tunnel 停止，訪客立即收到 410 Gone
    stop_res = client.post("/api/share/stop")
    assert stop_res.status_code == 200
    assert tunnel.is_running is False
    after_stop = client.post(
        "/api/share/join",
        json={"nickname": "小華", "code": "edu2026"},
        headers=guest_headers,
    )
    assert after_stop.status_code == 410


# ---------------------------------------------------------------------------
# 4. Web `/design` 教育靈魂重塑工坊端點與三方言 `EDUCATION:` / `SHARE:` 互轉
# ---------------------------------------------------------------------------


def test_web_design_studio_api_endpoints(tmp_path: Path) -> None:
    ws, pkg_dir = _build_edu_demo_workspace(tmp_path)
    web_app, _rt, _keys = create_soul_web_app(
        pkg_dir,
        probe_local_models=False,
        default_use_model=False,
        auto_discover_api=False,
    )
    client = TestClient(web_app)

    audit_resp = client.post("/api/design/audit")
    assert audit_resp.status_code == 200
    audit_data = audit_resp.json()
    assert audit_data["total_documents"] >= 3

    cand_resp = client.post(
        "/api/design/candidates",
        json={
            "grade_level": "junior_high",
            "teaching_goal": "理解流域生態與在地文化",
            "desired_image": "沉穩親切的自然科助教",
            "class_duration": "45分鐘",
        },
    )
    assert cand_resp.status_code == 200
    cand_payload = cand_resp.json()
    assert len(cand_payload["candidates"]) >= 2

    apply_resp = client.post(
        "/api/design/apply",
        json={
            "persona": cand_payload["candidates"][0],
            "survey": {
                "grade_level": "junior_high",
                "teaching_goal": "理解流域生態與在地文化",
                "desired_image": "沉穩親切的自然科助教",
                "class_duration": "45分鐘",
            },
            "audit": cand_payload["audit"],
        },
    )
    assert apply_resp.status_code == 200
    assert apply_resp.json()["locked"] is True
    assert (ws / LOCKED_PERSONA_FILENAME).is_file()

    trial_resp = client.post("/api/design/trial", json={"use_model": False})
    assert trial_resp.status_code == 200
    assert trial_resp.json()["passed"] is True
    assert trial_resp.json()["total_cases"] == 4


def test_tridialect_education_and_share_roundtrip() -> None:
    """驗證 `EDUCATION:` 與 `SHARE:` 在 `zh ⇄ en ⇄ elvish` 三方言間 100% 無損互轉。"""
    zh_src = '''PROJECT "流域教學小幫手"

    從「./class_data」建立靈魂。

    教育設定：
        配置 = 教育模式
        教學對象 = 國小中年級
        鎖定角色 = 是
        角色檔 = "00_角色設定.md"

    分享結界：
        啟用 = 是
        時效 = "2h"
        需要代碼 = 是
        每人上限 = 25
        全站限流 = 40

    組裝靈魂。
    驗證靈魂。

END
'''
    ir_zh = compile_ir(zh_src)
    validate_ir(ir_zh)

    to_en = transpile_souls(zh_src, target_dialect="en")
    assert "EDUCATION:" in to_en.code
    assert "SHARE:" in to_en.code
    assert to_en.roundtrip_verified is True

    to_elvish = transpile_souls(to_en.code, target_dialect="elvish")
    assert "⚘ ᛖ:" in to_elvish.code
    assert "⟐ ᛊ:" in to_elvish.code
    assert to_elvish.roundtrip_verified is True

    back_zh = transpile_souls(to_elvish.code, target_dialect="zh")
    assert "教育設定：" in back_zh.code
    assert "分享結界：" in back_zh.code
    assert back_zh.roundtrip_verified is True

    ir_back = compile_ir(back_zh.code)
    assert [op.model_dump(exclude={"source_line", "extra"}) for op in ir_back.operations] == [
        op.model_dump(exclude={"source_line", "extra"}) for op in ir_zh.operations
    ]


# ---------------------------------------------------------------------------
# 5. 三份內嵌 Web UI JavaScript 語法完整性檢查與版號確認
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name,html_doc",
    [
        ("web_studio", _WEB_UI_HTML),
        ("guest_ui", GUEST_UI_HTML),
        ("design_studio", DESIGN_STUDIO_HTML),
    ],
    ids=["web_studio", "guest_ui", "design_studio"],
)
def test_embedded_web_ui_js_syntax(name: str, html_doc: str) -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("未安裝 Node.js，略過內嵌 JS 語法檢查")
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", html_doc, flags=re.DOTALL | re.IGNORECASE)
    assert scripts, f"{name} 應包含 <script> 區塊"
    for idx, js_code in enumerate(scripts):
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(js_code)
            tmp_js = Path(tf.name)
        try:
            proc = subprocess.run([node, "--check", str(tmp_js)], capture_output=True, text=True)
            assert proc.returncode == 0, f"{name} script#{idx} JS 語法錯誤：\n{proc.stderr}"
        finally:
            tmp_js.unlink(missing_ok=True)


def test_version_is_0_3_2() -> None:
    assert __version__ == "0.3.5"


def test_tri_dialect_cli_aliases_and_removed_legacy_commands(tmp_path: Path) -> None:
    """驗證三方言風格 CLI 指令（英文／中文／精靈語）皆可執行，且 5 個舊重疊指令已正式移除。"""
    from typer.testing import CliRunner

    from soul_lang.cli import app as cli_app

    runner = CliRunner()
    vault_file = tmp_path / "cli_keys.enc"

    # 1. version / 紀元 / ✧ᚹ 皆可正常執行
    for cmd in ("version", "epoch", "紀元", "✧ᚹ"):
        res = runner.invoke(cli_app, [cmd])
        assert res.exit_code == 0, f"{cmd} 執行失敗：{res.stdout}"
        assert "0.3.5" in res.stdout

    # 2. key list / 封印 清冊 / ⛨ᚲ ▤ᚲ 皆可正常執行
    for args in (
        ["key", "list", "--vault", str(vault_file), "--json"],
        ["封印", "清冊", "--vault", str(vault_file), "--json"],
        ["⛨ᚲ", "▤ᚲ", "--vault", str(vault_file), "--json"],
    ):
        res = runner.invoke(cli_app, args)
        assert res.exit_code == 0, f"{args} 執行失敗：{res.stdout}"
        assert res.stdout.strip() == "[]"

    # 3. 精靈語別名 ⟡ᚲ（= open / 召喚）可直接建立專案
    elv_ws = tmp_path / "elv_summon_ws"
    elv_ws.mkdir()
    (elv_ws / "lore.md").write_text("# 星辰紀錄\n精靈語召喚測試資料。\n", encoding="utf-8")
    r_elv = runner.invoke(cli_app, ["⟡ᚲ", str(elv_ws), "--type", "character", "--offline"])
    assert r_elv.exit_code == 0
    assert (elv_ws / "main.souls").is_file()

    # 4. transpile --decrypt-key 完整取代原 unseal
    sealed = tmp_path / "sealed.souls"
    unsealed_out = tmp_path / "restored.souls"
    r_seal = runner.invoke(
        cli_app,
        ["轉譯", str(elv_ws / "main.souls"), "--to", "elvish", "--key", "rune-pass", "-o", str(sealed)],
    )
    assert r_seal.exit_code == 0
    r_unseal = runner.invoke(
        cli_app,
        ["⇌ᛏ", str(sealed), "--decrypt-key", "rune-pass", "--to", "zh", "-o", str(unsealed_out)],
    )
    assert r_unseal.exit_code == 0
    assert unsealed_out.is_file() and "PROJECT" in unsealed_out.read_text(encoding="utf-8")

    # 5. 確認 5 個舊重疊指令已移除
    for legacy in ("init", "create", "assemble", "convert", "unseal"):
        r_old = runner.invoke(cli_app, [legacy, "--help"])
        assert r_old.exit_code != 0, f"舊指令 `{legacy}` 應已移除！"

