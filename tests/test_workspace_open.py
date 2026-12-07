"""測試 `soul open <folder>` 資料夾自適應管理：自動建立（含轉檔分類）、運行、引導式修改與安全刪除。"""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from soul_lang.cli import app as cli_app
from soul_lang.language.parser import compile_file
from soul_lang.workspace_manager import (
    extract_souls_profile,
    find_souls_files,
)


def _create_sample_folder(tmp_path: Path) -> Path:
    """建立含繁體中文文件的測試資料夾。"""
    folder = tmp_path / "測試簡報資料夾"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "簡報摘要.txt").write_text(
        "這是一份 12/6 World Cafe 彩排簡報摘要，涵蓋 AI 應用與商業落地指標。",
        encoding="utf-8",
    )
    (folder / "組別清單.csv").write_text(
        "組別,主題\nCurves韻智組,Fitplan AI\n華南銀行組,潛在信貸客群開發\n",
        encoding="utf-8",
    )
    return folder


def test_soul_open_adaptive_create_run_edit_and_safe_delete(tmp_path: Path) -> None:
    """完整驗證 soul open 四大路徑：無檔自適應建立 -> 運行 -> 引導修改 -> 安全刪除不傷原檔。"""
    runner = CliRunner()
    folder = _create_sample_folder(tmp_path)

    # 1. 尚無 .souls：自動觸發自適應建立（含自動轉檔與安全分類）
    assert find_souls_files(folder) == []
    res_create = runner.invoke(cli_app, ["open", str(folder), "--syntax", "zh", "--offline"])
    assert res_create.exit_code == 0, res_create.output

    souls_files = find_souls_files(folder)
    assert len(souls_files) >= 1
    root_souls = folder / "main.souls"
    pkg_dir = folder / ".soul_package"
    assert root_souls.exists()
    assert pkg_dir.is_dir()
    assert (pkg_dir / "knowledge" / "index" / "knowledge_index.md").exists()
    assert (pkg_dir / "organized").is_dir()
    assert (pkg_dir / "resource_report.md").exists()

    # 驗證自動偵測繁體中文且生成的 .souls 可無誤編譯
    profile = extract_souls_profile(root_souls)
    assert profile.language == "繁體中文"
    ir = compile_file(root_souls)
    assert any(op.operation == "CONVERT" for op in ir.operations)
    assert any(op.operation == "ORGANIZE" for op in ir.operations)
    assert any(op.operation == "CREATE_SOUL" for op in ir.operations)

    # 2. 已有 .souls：選擇運行（run）
    res_run = runner.invoke(cli_app, ["open", str(folder), "--action", "run", "--offline"])
    assert res_run.exit_code == 0, res_run.output
    assert "運行完成" in res_run.output

    # 3. 已有 .souls：選擇引導式修改（edit），模擬修改模式為 GOAL_DRIVEN 並設定新目標後儲存
    # 互動序列：選 1 (模式與目標) -> GOAL_DRIVEN -> 新目標 -> 選 6 (儲存並驗證)
    edit_inputs = "1\nGOAL_DRIVEN\n成為 World Cafe 跨組簡報總評顧問\n6\n"
    res_edit = runner.invoke(cli_app, ["open", str(folder), "--action", "edit"], input=edit_inputs)
    assert res_edit.exit_code == 0, res_edit.output
    assert "修改完成" in res_edit.output

    updated_profile = extract_souls_profile(root_souls)
    assert updated_profile.mode == "GOAL_DRIVEN"
    assert "World Cafe" in updated_profile.goal

    # 4. 已有 .souls：選擇安全刪除（delete --yes），驗證 Soul 產物全清除且原始檔案完好保留
    res_del = runner.invoke(cli_app, ["open", str(folder), "--action", "delete", "--yes"])
    assert res_del.exit_code == 0, res_del.output
    assert not root_souls.exists()
    assert not pkg_dir.exists()
    # 使用者的原始檔案必須 100% 保留
    assert (folder / "簡報摘要.txt").exists()
    assert (folder / "組別清單.csv").exists()


def test_character_auto_persona_appearance_vs_agent_mode(tmp_path: Path) -> None:
    """驗證 AI 角色會依資料夾風格自動生成性格、外貌與 System Prompt；AI Agent 則不生成外貌人設。"""
    import json

    runner = CliRunner()

    # 1. AI 角色模式（商務簡報資料夾 -> 應推導為商務簡報與策略顧問風，且有外貌與角色 System Prompt）
    char_folder = _create_sample_folder(tmp_path / "char_case")
    res_char = runner.invoke(cli_app, ["open", str(char_folder), "--type", "character", "--offline"])
    assert res_char.exit_code == 0, res_char.output

    char_entity = json.loads((char_folder / ".soul_package" / "entity.json").read_text(encoding="utf-8"))
    assert char_entity["entity_type"] == "character"
    assert "商務簡報" in char_entity["identity"]["style_archetype"]
    assert len(char_entity["identity"]["appearance"]) > 10
    assert "角色外貌與視覺印象" in char_entity["identity"]["generated_system_prompt"]

    # 2. AI Agent 模式（不生成外貌人設，System Prompt 為任務導向）
    agent_folder = _create_sample_folder(tmp_path / "agent_case")
    res_agent = runner.invoke(cli_app, ["open", str(agent_folder), "--type", "agent", "--offline"])
    assert res_agent.exit_code == 0, res_agent.output

    agent_entity = json.loads((agent_folder / ".soul_package" / "entity.json").read_text(encoding="utf-8"))
    assert agent_entity["entity_type"] == "agent"
    assert agent_entity["identity"]["appearance"] == ""
    assert "AI Agent 執行準則" in agent_entity["identity"]["generated_system_prompt"]
    assert "角色外貌與視覺印象" not in agent_entity["identity"]["generated_system_prompt"]


def test_character_personality_diversity_across_seeds(tmp_path: Path) -> None:
    """驗證角色性格合成具備高多元性（領域核心 × 反差光譜，跨種子產出不同組合）。"""
    from soul_lang.discovery.engine import DiscoveryEngine
    from soul_lang.entities.schemas import EntityType
    from soul_lang.interpretation.persona_synthesizer import synthesize_persona_for_folder

    folder = _create_sample_folder(tmp_path / "diversity_case")
    inv = DiscoveryEngine().discover(folder)

    samples = [synthesize_persona_for_folder(inv, EntityType.CHARACTER, seed=s) for s in range(1, 9)]
    trait_tuples = {tuple(p.traits) for p in samples}
    appearances = {p.appearance for p in samples}
    assert all(len(p.traits) == 4 for p in samples)
    assert all(len(p.speaking_style) == 2 for p in samples)
    assert len(trait_tuples) >= 6
    assert len(appearances) >= 6


