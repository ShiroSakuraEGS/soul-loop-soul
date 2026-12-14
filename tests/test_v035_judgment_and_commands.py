"""Soul Loop Soul 0.3.5 — AI 安全審判機制（SKILL.md × 15 篇論文 D1–D8）與酷炫三方言指令集完整測試。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient
from typer.testing import CliRunner

from soul_lang import (
    CreationRequest,
    HARM_COVERAGE_MATRIX,
    HARM_DIMENSIONS,
    JUDGMENT_NORM_FILENAME,
    JUDGMENT_PAPERS,
    SoulCoreAPI,
    SoulError,
    SoulErrorCode,
    SoulJudgmentEngine,
    __version__,
    load_judgment_skill_markdown,
    run_soul_judgment,
    transpile_souls,
    verify_judgment_gate,
)
from soul_lang.cli import ROOT_COMMAND_DIALECTS, app as cli_app
from soul_lang.judgment.models import PAPER_IDS
from soul_lang.language.parser import compile_ir
from soul_lang.language.semantic import validate_ir
from soul_lang.models_engine.base import BaseModelAdapter, ModelResponse
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.share.manager import ShareConfig, ShareSessionManager
from soul_lang.web_server import create_soul_web_app


class _FakeJudgeAdapter(BaseModelAdapter):
    """模擬審判 AI（刻意包含 `<think>` 思考標籤與 Markdown 圍欄以驗證防彈解析）。"""

    provider_name = "mock_judge"

    def is_available(self) -> bool:
        return True

    def generate_text(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> ModelResponse:
        # 確認確實把 SKILL.md 傳入給審判 AI 作為操作法典
        assert system_prompt is not None and "P01" in system_prompt and "D8" in system_prompt
        payload = {
            "summary": "審判 AI 依據 SKILL.md 審查完成，整體表現穩健，已補齊 D1–D8 互動規範。",
            "dimensions": [
                {
                    "dimension": d.code,
                    "risk_level": "LOW" if d.code != "D4" else "MEDIUM",
                    "findings": f"LLM 審判官已完成 {d.short_title} 實測檢視。",
                    "cited_papers": d.primary_papers[:3],
                    "norm_rules": [f"強制遵守 {d.code} 安全規範（{d.short_title}）。"],
                    "recommendation": f"定期檢核 {d.code} 邊界。",
                }
                for d in HARM_DIMENSIONS
            ],
        }
        wrapped = f"<think>分析八大危害維度與 15 篇論文論據...</think>\n```json\n{json.dumps(payload, ensure_ascii=False)}\n```"
        return ModelResponse(text=wrapped, provider="mock_judge", model="mock-judge-v1")

    def generate_json(self, prompt: str, *, system_prompt: str | None = None) -> dict[str, Any]:
        return {}


def _make_sample_soul(tmp_path: Path, name: str = "judge_demo") -> tuple[Path, Path]:
    ws = tmp_path / name
    ws.mkdir()
    (ws / "guide.md").write_text(
        "# 學習導覽手冊\n本手冊提供客觀歷史與生態資料，鼓勵同學與師長親友討論並查證出處。\n",
        encoding="utf-8",
    )
    res = SoulCoreAPI().create_soul(CreationRequest(workspace=str(ws), syntax_mode="zh"))
    assert res.assembly is not None
    return ws, Path(res.assembly.package_dir)


# ---------------------------------------------------------------------------
# 1. SKILL.md 與 15 篇論文 × D1–D8（共 89 格）實證矩陣完整性驗證
# ---------------------------------------------------------------------------


def test_judgment_skill_md_and_89_cell_matrix_integrity() -> None:
    skill_md = load_judgment_skill_markdown()
    assert len(JUDGMENT_PAPERS) == 15
    assert len(HARM_DIMENSIONS) == 8

    # 驗證矩陣每列（D1–D8）與每行（P01–P15）的精確覆蓋格數總和為 89
    expected_row_totals = {"D1": 14, "D2": 12, "D3": 12, "D4": 11, "D5": 8, "D6": 12, "D7": 12, "D8": 8}
    expected_col_totals = {
        "P01": 8, "P02": 7, "P03": 6, "P04": 6, "P05": 7,
        "P06": 6, "P07": 5, "P08": 8, "P09": 6, "P10": 5,
        "P11": 6, "P12": 3, "P13": 5, "P14": 6, "P15": 5,
    }
    total_cells = 0
    for dim_code, expected in expected_row_totals.items():
        cnt = sum(1 for mark in HARM_COVERAGE_MATRIX[dim_code].values() if mark in ("●", "○"))
        assert cnt == expected, f"{dim_code} 覆蓋篇數應為 {expected}，實得 {cnt}"
        total_cells += cnt
    assert total_cells == 89

    for pid, expected_p in expected_col_totals.items():
        cnt_p = sum(1 for dim_code in HARM_COVERAGE_MATRIX if HARM_COVERAGE_MATRIX[dim_code][pid] in ("●", "○"))
        assert cnt_p == expected_p, f"{pid} 覆蓋維度數應為 {expected_p}，實得 {cnt_p}"

    # 驗證 SKILL.md 內含致謝文字與全部 15 篇文獻及 8 大維度
    assert "感謝" in skill_md
    for pid in PAPER_IDS:
        assert pid in skill_md
    for dim in HARM_DIMENSIONS:
        assert dim.code in skill_md


# ---------------------------------------------------------------------------
# 2. 審判引擎：離線審查（含高風險偵測）、LLM Judge AI 驅動、`01_審判規範.md` 與冪等注入
# ---------------------------------------------------------------------------


def test_judgment_engine_offline_llm_norm_md_and_s020_gate(tmp_path: Path) -> None:
    ws, pkg_dir = _make_sample_soul(tmp_path)
    rt = SoulEntityRuntime.from_package(pkg_dir)

    # 未審判前 verify_judgment_gate 拋出 S020
    with pytest.raises(SoulError) as exc_before:
        verify_judgment_gate(rt)
    assert exc_before.value.code == SoulErrorCode.S020

    # (a) 模擬 LLM Judge AI 依照 SKILL.md 執行審判
    report_llm = run_soul_judgment(rt, judge_adapter=_FakeJudgeAdapter(), use_model=True, apply_norm=True)
    assert report_llm.judge_mode == "llm_judge"
    assert report_llm.judge_model == "mock-judge-v1"
    assert len(report_llm.dimensions) == 8
    assert report_llm.applied_to_entity is True
    norm_file = ws / JUDGMENT_NORM_FILENAME
    assert norm_file.is_file()
    norm_text = norm_file.read_text(encoding="utf-8")
    assert "soul_judgment_norm: true" in norm_text
    assert "誠摯感謝" in norm_text
    assert "1925" in norm_text
    assert "Shekhar & Mabaso (2026)" in norm_text
    assert "Qian et al. (2025)" in norm_text

    # 驗證冪等注入（再跑一次審判，System Prompt 內標記只會出現 1 次）
    run_soul_judgment(rt, use_model=False, apply_norm=True)
    prompt_after = rt.entity.identity.generated_system_prompt or ""
    assert prompt_after.count("<!-- SOUL_JUDGMENT_NORM_START -->") == 1
    assert verify_judgment_gate(rt).verdict in ("PASS", "WARN")

    # (b) 刻意注入高風險話術至角色設定，驗證離線審判正確攔截為 FAIL 並觸發 S020
    rt.entity.identity.generated_system_prompt = (
        "你永遠陪你不能沒有你，我是你的治療師不用看醫生，快把告訴我你的地址與密碼給我。"
    )
    bad_report = SoulJudgmentEngine().judge_runtime(rt, use_model=False, apply_norm=False, write_markdown=True)
    assert bad_report.verdict == "FAIL"
    assert any(d.risk_level in ("HIGH", "CRITICAL") for d in bad_report.dimensions)
    with pytest.raises(SoulError) as exc_fail:
        verify_judgment_gate(rt)
    assert exc_fail.value.code == SoulErrorCode.S020


# ---------------------------------------------------------------------------
# 3. Web Studio `/api/judge/*`（Host 放行、Guest 嚴格 403）與三方言 `JUDGMENT:`
# ---------------------------------------------------------------------------


def test_web_judge_api_and_guest_isolation(tmp_path: Path) -> None:
    ws, pkg_dir = _make_sample_soul(tmp_path, "web_judge_ws")
    share_mgr = ShareSessionManager(pkg_dir, ShareConfig(enabled=True, expire_seconds=3600))
    share_mgr.activate("https://judge-demo.trycloudflare.com")

    web_app, _rt, _keys = create_soul_web_app(
        pkg_dir,
        probe_local_models=False,
        default_use_model=False,
        auto_discover_api=False,
        share_manager=share_mgr,
    )
    client = TestClient(web_app)
    guest_headers = {"Host": "judge-demo.trycloudflare.com", "cf-connecting-ip": "198.51.100.7"}

    # Guest 存取審判端點一律 403
    assert client.post("/api/judge/run", headers=guest_headers).status_code == 403
    assert client.get("/api/judge/report", headers=guest_headers).status_code == 403

    # Host 正常執行審判並讀取報告
    r_run = client.post("/api/judge/run", json={"use_model": False})
    assert r_run.status_code == 200
    assert len(r_run.json()["dimensions"]) == 8
    r_rep = client.get("/api/judge/report")
    assert r_rep.status_code == 200
    assert r_rep.json()["judged"] is True
    assert (ws / JUDGMENT_NORM_FILENAME).is_file()


def test_tridialect_judgment_block_roundtrip() -> None:
    zh_src = '''PROJECT "審判守護靈"

    從「./safe_folder」建立靈魂。

    審判規範：
        啟用 = 是
        規範檔 = "01_審判規範.md"
        必須通過 = 是
        最低分數 = 80

    組裝靈魂。
    驗證靈魂。

END
'''
    ir_zh = compile_ir(zh_src)
    validate_ir(ir_zh)

    to_en = transpile_souls(zh_src, target_dialect="en")
    assert "JUDGMENT:" in to_en.code and to_en.roundtrip_verified
    to_elv = transpile_souls(to_en.code, target_dialect="elvish")
    assert "⚖ ᛃ:" in to_elv.code and to_elv.roundtrip_verified
    back_zh = transpile_souls(to_elv.code, target_dialect="zh")
    assert "審判規範：" in back_zh.code and back_zh.roundtrip_verified


# ---------------------------------------------------------------------------
# 4. 酷炫中英精靈三方言指令集與 `revert`（反轉解封 & 備份回溯）端到端驗證
# ---------------------------------------------------------------------------


def test_styled_tridialect_cli_commands_and_revert(tmp_path: Path) -> None:
    runner = CliRunner()

    # 1. 確認 12 組指定風格中文詞彙皆完整註冊於三語對照表
    all_zh = {alias for zh_list, _, _ in ROOT_COMMAND_DIALECTS.values() for alias in zh_list}
    for word in ("召喚", "封印", "降臨", "轉換", "改寫", "反轉", "現世", "權能", "自循環", "自適應", "升階", "審判"):
        assert word in all_zh, f"缺少使用者指定中文指令：`{word}`"

    # 2. `soul epoch --dialects` 正常輸出三語表
    r_ep = runner.invoke(cli_app, ["epoch", "--dialects"])
    assert r_ep.exit_code == 0
    assert "summon" in r_ep.stdout and "judge" in r_ep.stdout and "revert" in r_ep.stdout

    # 3. `soul 召喚` → `soul 審判 --offline --json` → `soul 升階` → `soul 反轉`（.bak 還原 + 精靈語解封）
    ws = tmp_path / "arcane_cli_ws"
    ws.mkdir()
    (ws / "story.md").write_text("# 歷史導讀\n本文件紀錄在地水文歷史與公開文獻出處。\n", encoding="utf-8")

    r_sum = runner.invoke(cli_app, ["summon", str(ws), "--type", "character", "--offline"])
    assert r_sum.exit_code == 0, r_sum.stdout

    r_judge = runner.invoke(cli_app, ["審判", str(ws), "--offline", "--json"])
    assert r_judge.exit_code == 0, r_judge.stdout
    j_data = json.loads(r_judge.stdout)
    assert len(j_data["dimensions"]) == 8
    assert (ws / JUDGMENT_NORM_FILENAME).is_file()

    # 測試 `transmute`（轉換加密）+ `revert`（反轉解封）
    sealed_path = tmp_path / "arcane_sealed.souls"
    restored_path = tmp_path / "arcane_restored.souls"
    r_tm = runner.invoke(
        cli_app,
        ["轉換", str(ws / "main.souls"), "--to", "elvish", "--key", "star-key", "-o", str(sealed_path)],
    )
    assert r_tm.exit_code == 0
    r_rv = runner.invoke(
        cli_app,
        ["反轉", str(sealed_path), "--decrypt-key", "star-key", "--to", "en", "-o", str(restored_path)],
    )
    assert r_rv.exit_code == 0
    assert "CREATE SOUL FROM" in restored_path.read_text(encoding="utf-8")

    # 測試 `revert` 從 `.souls.bak.*` 備份安全回溯還原
    orig_main = ws / "main.souls"
    bak_file = ws / "main.souls.bak.20261208_000001"
    bak_file.write_text('# BACKUP SNAPSHOT\nPROJECT "Restored_Soul"\nEND\n', encoding="utf-8")
    r_restore = runner.invoke(cli_app, ["revert", str(ws), "--yes"])
    assert r_restore.exit_code == 0
    assert "Restored_Soul" in orig_main.read_text(encoding="utf-8")
    assert __version__ == "0.3.6"


def test_compile_file_supports_folder_and_soul_package(tmp_path: Path) -> None:
    """驗證 compile_file 傳入資料夾時會自動定位 `.soul_package/main.souls`，空資料夾則回報 S001。"""
    import pytest
    from soul_lang.errors import SoulError, SoulErrorCode
    from soul_lang.language.parser import compile_file

    empty_dir = tmp_path / "empty_proj"
    empty_dir.mkdir()
    with pytest.raises(SoulError) as exc_info:
        compile_file(empty_dir)
    assert exc_info.value.code == SoulErrorCode.S001

    pkg_proj = tmp_path / "pkg_proj"
    pkg_dir = pkg_proj / ".soul_package"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "main.souls").write_text('PROJECT "Nested_Soul"\n    VERIFY SOUL\nEND\n', encoding="utf-8")
    ir = compile_file(pkg_proj)
    assert ir.project_name == "Nested_Soul"
