"""測試 Google Colab 精簡互動函式：`download_demo_workspace`、`LocalTransformersAdapter` 與 `summon`。"""

from __future__ import annotations

from pathlib import Path

from soul_lang import LocalTransformersAdapter, download_demo_workspace, summon


def test_download_demo_workspace_and_summon_with_mock_colab_llm(tmp_path: Path) -> None:
    """驗證 Colab 流程：自動取得示範資料夾 -> 三行 summon -> 模擬 Colab 本地輕量 LLM 回應。"""
    demo_dir = download_demo_workspace(tmp_path / "colab_demo")
    assert demo_dir.is_dir()
    assert (demo_dir / "START_HERE.md").exists()
    assert (demo_dir / "knowledge" / "ai_workshop_brief.md").exists()

    # 測試 LocalTransformersAdapter（注入模擬 pipeline，無須下載真實權重）
    def _fake_pipeline_factory(_model_id: str):
        def _fake_pipe(messages, **_kwargs):
            return [{"generated_text": "星霧咖啡館首月試點預算上限為新台幣 12 萬元（台北信義店與台中勤美店）。"}]

        return _fake_pipe

    adapter = LocalTransformersAdapter("Qwen/Qwen2.5-0.5B-Instruct", _pipeline_factory=_fake_pipeline_factory)
    assert adapter.is_available()
    resp = adapter.generate_text("星霧咖啡館試點預算上限是多少？", system_prompt="你是星霧營運顧問")
    assert resp.provider == "colab_local_llm"
    assert "12 萬元" in resp.text

    # 測試兩三行 summon() 建角與對話（離線檢索模式）
    bot = summon(demo_dir, entity_type="character", model="auto")
    prof = bot.profile()
    assert prof["entity_type"] == "character"
    assert prof["knowledge_chunks"] >= 5
    assert len(prof["appearance"]) > 10

    turn = bot.chat("星霧咖啡館試點預算上限是多少？", use_model=False)
    assert turn.turn_number == 1
    assert len(turn.citations) >= 1
