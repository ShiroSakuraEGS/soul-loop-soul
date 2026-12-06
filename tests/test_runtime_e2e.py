"""端到端執行期測試：Loop 狀態機終止條件、中英文 `.souls` 完整執行與 CLI 命令測試。"""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from soul_lang.cli import app
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.language import compile_file
from soul_lang.runtime import LoopController, LoopLimits, LoopState, SoulRuntime, RuntimeStateStore
from soul_lang.security import SecretManager

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_loop_state_machine_and_forced_termination() -> None:
    """驗證 Loop 15 狀態轉移與超出最大循環次數 / 錯誤上限時強制拋出 S014。"""
    ctrl = LoopController(limits=LoopLimits(max_cycles=2, max_errors=2))
    assert ctrl.state == LoopState.IDLE
    ctrl.transition(LoopState.DISCOVERING, "掃描開始")
    ctrl.check_limits_before_cycle()
    ctrl.mark_cycle_complete()
    ctrl.check_limits_before_cycle()
    ctrl.mark_cycle_complete()

    # 第 3 輪超過 max_cycles=2 必須拋出 S014
    with pytest.raises(SoulError) as exc_info:
        ctrl.check_limits_before_cycle()
    assert exc_info.value.code == SoulErrorCode.S014
    assert ctrl.state == LoopState.STOPPED


def test_e2e_run_zh_and_en_programs_offline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """在無 API Key 的純離線環境完整執行第 21 節中英文主程式，驗證所有管線產出與誠實缺件回報。"""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    for fname in ("main_zh.souls", "main_en.souls"):
        ir = compile_file(EXAMPLES_DIR / fname)
        out_dir = tmp_path / fname.replace(".souls", "")
        store = RuntimeStateStore(workspace_root=out_dir)
        runtime = SoulRuntime(
            secret_manager=SecretManager(overrides={}),
            state_store=store,
            probe_local_models=False,
        )
        res = runtime.execute_ir(ir, output_dir=out_dir)

        assert res.final_state == LoopState.READY.value
        assert res.inventory is not None and res.inventory.total_files >= 11
        assert res.conversion is not None and res.conversion.succeeded >= 8
        assert res.organization is not None and res.organization.verified_count == res.inventory.total_files
        assert "Aiko" in res.characters
        assert Path(res.characters["Aiko"]["bundle_path"]).exists()

        # 離線無模型時，必須誠實回報 chat_readiness.ready=False 與缺少模型連線
        assert res.chat_readiness is not None
        assert res.chat_readiness["ready"] is False
        assert any("語言模型" in m for m in res.chat_readiness["missing_resources"])


def test_cli_commands_workflow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """驗證 `soul` CLI 核心指令（init / parse / discover / convert / run / status / stop）。"""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    runner = CliRunner()

    # 1. soul init
    r_init = runner.invoke(app, ["init", str(tmp_path / "demo_proj")])
    assert r_init.exit_code == 0
    assert (tmp_path / "demo_proj" / "main.souls").exists()

    # 2. soul parse
    r_parse = runner.invoke(app, ["parse", str(EXAMPLES_DIR / "main_zh.souls"), "--json"])
    assert r_parse.exit_code == 0
    assert '"operation": "DISCOVER"' in r_parse.stdout

    # 3. soul discover
    report_path = tmp_path / "disc_report.md"
    r_disc = runner.invoke(
        app,
        ["discover", str(EXAMPLES_DIR / "sample_ai_project"), "--report", str(report_path)],
    )
    assert r_disc.exit_code == 0
    assert report_path.exists()

    # 4. soul convert
    conv_out = tmp_path / "conv_out"
    r_conv = runner.invoke(
        app,
        ["convert", str(EXAMPLES_DIR / "sample_ai_project" / "knowledge"), "--output", str(conv_out)],
    )
    assert r_conv.exit_code == 0
    assert (conv_out / "index" / "document_index.json").exists()

    # 5. soul run (--offline)
    run_out = tmp_path / "run_out"
    r_run = runner.invoke(
        app,
        ["run", str(EXAMPLES_DIR / "main_zh.souls"), "--output", str(run_out), "--offline"],
    )
    assert r_run.exit_code == 0
    assert (run_out / "soul.manifest.yaml").exists()
    assert (run_out / "reports" / "resource_report.md").exists()

    # 6. soul status & soul stop
    r_status = runner.invoke(app, ["status"])
    assert r_status.exit_code == 0
    assert "Aiko" in r_status.stdout

    r_stop = runner.invoke(app, ["stop"])
    assert r_stop.exit_code == 0
    assert "STOPPED" in r_stop.stdout
