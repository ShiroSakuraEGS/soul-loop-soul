"""Soul Loop Soul v0.2 — Folder-to-Soul 完整驗收測試套件（AC01–AC15 與 Test A/B/C）。

涵蓋項目：
- Test A（文學角色建立）：香港文學評論/小說/理論/對話資料夾 -> 探索(trust_level) -> 證據推導 ->
  使用者覆寫保留（user_defined 重掃不被覆蓋）-> `.souls` 生成 -> 四層驗證 -> 組裝 ->
  互動對話（知識來源引用）-> SQLite 持久化記憶與重啟後回復。
- Test B（專業研究 Agent）：研究文件 + API Schema + MCP 設定 -> Goal-Driven 建角 ->
  工具能力推導 -> 四層驗證判定 `USER_APPROVAL_REQUIRED`（語法合法 ≠ 自動核准）-> 審批組裝。
- Test C（實體裝置模擬器）：`examples/embodied_device_project` -> Portable Entity + 相容報告 ->
  `SimulatedDeviceAdapter` 連線與能力註冊 -> 接收事件與回應 -> 合法 `display` 動作執行 ->
  未授權 `motion` 動作被阻斷（`allowed=False` / `S009`）-> `emergency_stop()` 凍結所有輸出。
- 三種建角模式（Auto / Guided / Goal-Driven）統一管線、Cloud 隱私邊界、
  v0.2 `.souls` 執行期（`examples/folder_to_soul_v02.souls`）、以及 CLI 與 MCP 一致性（AC15）。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from soul_lang.cli import app as cli_app
from soul_lang.core_api import SoulCoreAPI
from soul_lang.deployment import DeviceEvent
from soul_lang.entities.schemas import (
    CreationMode,
    CreationRequest,
    DeploymentTarget,
    EntityType,
    InferenceOrigin,
    UserReviewOverride,
)
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.language.parser import compile_file
from soul_lang.mcp_server import SoulMCPService
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.runtime.executor import SoulRuntime
from soul_lang.security.governance import ApprovalStatus, DeviceGovernanceProfile

REPO_ROOT = Path(__file__).resolve().parent.parent


def _create_hk_literature_folder(base: Path) -> Path:
    """建立 Test A 專用的香港文學資料夾（評論、小說、理論、對話樣本）。"""
    folder = base / "hk_literature_archive"
    (folder / "criticism").mkdir(parents=True)
    (folder / "novels").mkdir(parents=True)
    (folder / "theory").mkdir(parents=True)
    (folder / "dialogues").mkdir(parents=True)

    (folder / "criticism" / "city_narrative_review.md").write_text(
        "# 香港城市敘事文本評論\n\n"
        "本文從文本細讀與批評論述切入，分析香港當代都市小說中空間記憶與身分流動的修辭結構。\n"
        "每一項論點皆須回到原文本證據，避免空泛印象式評論。\n",
        encoding="utf-8",
    )
    (folder / "criticism" / "west_west_critique.md").write_text(
        "# 西西與童話敘事分析\n\n"
        "透過結構分析與歷史脈絡比對，探討香港文學如何以日常物件構築魔幻寫實風格。\n",
        encoding="utf-8",
    )
    (folder / "novels" / "harbour_rain.md").write_text(
        "# 維港夜雨（短篇小說）\n\n"
        "渡輪靠岸時，霓虹在水面折成細碎的字句，像一封未曾寄出的香港信箋。\n",
        encoding="utf-8",
    )
    (folder / "theory" / "literary_theory_notes.md").write_text(
        "# 文學理論與敘事學教材\n\n"
        "包含敘事視角、互文性、文本細讀（Close Reading）與文化研究方法論。\n",
        encoding="utf-8",
    )
    (folder / "dialogues" / "sample_dialogue.md").write_text(
        "# 角色對話樣本\n\n"
        "使用者：你怎麼看待這篇都市小說的結尾？\n"
        "研究者：如果我們回到第三段的空間描寫，會發現作者刻意用細膩克制的語氣留下留白。\n",
        encoding="utf-8",
    )
    return folder


def _create_research_agent_folder(base: Path) -> Path:
    """建立 Test B 專用的專業研究 Agent 資料夾（研究報告 + API Schema + MCP 設定）。"""
    folder = base / "research_agent_workspace"
    (folder / "docs").mkdir(parents=True)
    (folder / "apis").mkdir(parents=True)
    (folder / "mcp").mkdir(parents=True)

    (folder / "docs" / "architecture_study.md").write_text(
        "# 分散式知識檢索研究筆記\n\n"
        "本研究比較混合式 BM25 與語意索引在長文本引用追蹤上的精確度與延遲表現。\n",
        encoding="utf-8",
    )
    (folder / "apis" / "citation_api_openapi.json").write_text(
        json.dumps(
            {
                "openapi": "3.0.3",
                "info": {"title": "Citation Lookup API", "version": "1.0.0"},
                "paths": {"/papers/search": {"get": {"summary": "Search academic papers"}}},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (folder / "mcp" / "scholar_mcp_server.json").write_text(
        json.dumps(
            {
                "mcpServers": {
                    "scholar_search": {
                        "command": "python",
                        "args": ["-m", "scholar_mcp"],
                        "permissions": "APPROVAL_REQUIRED",
                    }
                }
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return folder


# ===========================================================================
# Test A — 文學角色完整端到端測試（AC01–AC07, AC09, AC10, AC14）
# ===========================================================================
def test_scenario_a_literature_character_e2e_and_memory_recovery(tmp_path: Path) -> None:
    """驗證 Test A：香港文學資料夾 -> 證據推導 -> 使用者覆寫不遺失 -> 組裝 -> 對話 -> SQLite 重啟回復。"""
    lit_folder = _create_hk_literature_folder(tmp_path)
    pkg_dir = tmp_path / "out_hk_lit_soul"
    api = SoulCoreAPI()

    # 1. Discovery + Evidence-Based Interpretation（AC01, AC02, AC03）
    inv, interp = api.interpret(lit_folder, mode=CreationMode.GUIDED)
    assert inv.total_files == 5
    assert all(r.trust_level == "untrusted" for r in inv.resources)
    assert len(interp.attributes) > 0
    assert all(len(attr.evidence) > 0 for attr in interp.attributes)
    assert len(interp.questions_for_user) >= 1

    # 2. 使用者修改與覆寫，驗證 user_defined 標記與原始推導分離（AC04）
    override = UserReviewOverride(
        name="維港文學觀察者",
        role="香港文學評論與敘事分析角色",
        traits=["理性", "細膩", "重視文本證據", "克制溫和"],
        speaking_style=["以文本細讀為核心", "避免武斷結論"],
        confirmed=True,
        notes="希望語氣溫和客觀，不過度批判",
    )
    reviewed = api.review(interp, override)
    assert reviewed.candidate_name == "維港文學觀察者"
    assert "克制溫和" in reviewed.personality.traits
    assert any(a.origin == InferenceOrigin.USER_DEFINED and a.user_confirmed for a in reviewed.attributes)

    # 3. 完整建角（生成 .souls + 四層驗證 + 組裝 Package，AC05, AC06, AC07）
    req = CreationRequest(
        workspace=str(lit_folder),
        mode=CreationMode.GUIDED,
        deployment_target=DeploymentTarget.LOCAL,
        syntax_mode="zh",
    )
    result = api.create_soul(req, output_dir=pkg_dir, user_override=override, auto_assemble=True)
    assert result.validation.valid is True
    assert all(c.passed for c in result.validation.checks if c.layer in ("syntax", "semantic"))
    assert result.validation.approval_status == ApprovalStatus.AUTO_APPROVED
    assert result.assembly is not None
    assert (pkg_dir / "entity.json").exists()
    assert (pkg_dir / "main.souls").exists()
    assert (pkg_dir / "entity.manifest.json").exists()
    assert (pkg_dir / "user_override.json").exists()
    assert (pkg_dir / "memory" / "memory.sqlite").exists()
    assert result.assembly.knowledge_chunk_count >= 4

    # 4. 驗證重新掃描資料夾時，自動載入 user_override.json 不覆蓋使用者設定（AC04）
    rescan = api.create_soul(req, output_dir=pkg_dir, user_override=None, auto_assemble=False)
    assert rescan.entity.name == "維港文學觀察者"
    assert "克制溫和" in rescan.entity.identity.personality.traits

    # 5. 互動對話並驗證知識來源引用與持久化記憶（AC09, AC10）
    runtime1 = SoulEntityRuntime.from_package(pkg_dir)
    turn1 = runtime1.chat("請用文本細讀說明香港城市敘事評論的核心觀點", session_id="s1", use_model=False)
    assert turn1.entity_name == "維港文學觀察者"
    assert len(turn1.citations) >= 1
    assert any("review" in c or "theory" in c or "critique" in c for c in turn1.citations)

    turn2 = runtime1.chat("記住我下週要研究西西與香港空間記憶的關聯", session_id="s1", use_model=False)
    assert turn2.turn_number == 2
    stop_state = runtime1.stop()
    assert stop_state["lifecycle_state"] == "stopped"

    # 6. 模擬重啟：重新由磁碟載入 Entity Package，驗證記憶與對話輪數完整回復（AC10, AC14）
    runtime2 = SoulEntityRuntime.from_package(pkg_dir)
    assert runtime2.turn_count == 2
    recalled = runtime2.memory.recall("西西 空間記憶")
    assert any("西西" in m.content for m in recalled)
    turn3 = runtime2.chat("我剛剛提到下週要研究哪一位香港作家？", session_id="s1", use_model=False)
    assert turn3.turn_number == 3
    assert any("西西" in m for m in turn3.recalled_memories)


# ===========================================================================
# Test B — 專業研究 Agent 與四層權限把關（AC06, AC07, AC08）
# ===========================================================================
def test_scenario_b_professional_research_agent_permission_gate(tmp_path: Path) -> None:
    """驗證 Test B：Goal-Driven 建立研究 Agent，外部 API/MCP 必須觸發 USER_APPROVAL_REQUIRED。"""
    agent_folder = _create_research_agent_folder(tmp_path)
    pkg_dir = tmp_path / "out_research_agent"
    api = SoulCoreAPI()

    req = CreationRequest(
        workspace=str(agent_folder),
        mode=CreationMode.GOAL_DRIVEN,
        user_goal="建立一個能檢索學術論文、整理引用與分析分散式索引的專業研究 AI Agent",
        preferred_name="ScholarAgent",
        deployment_target=DeploymentTarget.LOCAL,
        syntax_mode="en",
    )

    # 未核准外部工具前：語法與語義通過，Safe-by-Default 保持 tool_execution=False，
    # 且權限層必須判定為 USER_APPROVAL_REQUIRED（語法通過 ≠ 自動核准）
    result = api.create_soul(req, output_dir=pkg_dir, auto_assemble=True, approved_by_user=False)
    ent = result.entity
    assert ent.entity_type in (EntityType.AGENT, EntityType.CHARACTER_AGENT)
    assert len(ent.tools) >= 2
    assert ent.capabilities.tool_execution is False
    assert all(c.passed for c in result.validation.checks if c.layer in ("syntax", "semantic"))
    assert result.validation.approval_status == ApprovalStatus.USER_APPROVAL_REQUIRED
    assert result.assembly is not None
    assert "USER_APPROVAL_FOR_EXTERNAL_TOOLS_OR_DEVICE" in result.assembly.manifest.missing_requirements

    # 使用者明確核准並開啟工具執行後重新組裝，狀態升級為 AUTO_APPROVED 且不再缺少審批
    approved_res = api.create_soul(
        req,
        output_dir=pkg_dir,
        user_override=UserReviewOverride(enable_tool_execution=True, confirmed=True),
        auto_assemble=True,
        approved_by_user=True,
    )
    assert approved_res.entity.capabilities.tool_execution is True
    assert approved_res.assembly is not None
    assert approved_res.assembly.manifest.approval_status == ApprovalStatus.AUTO_APPROVED
    assert "USER_APPROVAL_FOR_EXTERNAL_TOOLS_OR_DEVICE" not in approved_res.assembly.manifest.missing_requirements


# ===========================================================================
# Test C — 實體裝置模擬器、未授權動作阻斷與緊急停止（AC11, AC12, AC13）
# ===========================================================================
def test_scenario_c_embodied_device_simulator_governance_and_estop(tmp_path: Path) -> None:
    """驗證 Test C：從範例裝置資料夾建立實體、部署至模擬器、阻斷未授權 motion 動作並驗證緊急停止。"""
    device_folder = REPO_ROOT / "examples" / "embodied_device_project"
    pkg_dir = tmp_path / "out_lumi_device"
    api = SoulCoreAPI()

    req = CreationRequest(
        workspace=str(device_folder),
        mode=CreationMode.AUTO,
        deployment_target=DeploymentTarget.DEVICE,
        syntax_mode="zh",
    )
    created = api.create_soul(req, output_dir=pkg_dir, auto_assemble=True, approved_by_user=True)
    assert created.assembly is not None
    assert (pkg_dir / "device_manifest.json").exists()
    assert created.compatibility["device"].compatible is True
    assert created.compatibility["local"].compatible is True
    assert created.compatibility["cloud"].compatible is True

    # 部署至 SimulatedDeviceAdapter（預設 DeviceGovernanceProfile：display 允許、motion 禁止）
    deploy_report = api.deploy(
        pkg_dir,
        target=DeploymentTarget.DEVICE,
        approved_by_user=True,
        device_governance=DeviceGovernanceProfile(),
    )
    assert deploy_report.deployed is True
    assert deploy_report.status == "deployed"

    entity_id = created.entity.entity_id
    dev = api.get_simulated_device(entity_id)
    assert dev is not None
    caps = dev.get_capabilities()
    assert caps["display"]["effective_allowed"] is True
    assert caps["motion"]["effective_allowed"] is False

    # 1. 接收裝置語音/感測事件並觸發實體回應與合法 display 輸出
    ev_resp = dev.receive_event(DeviceEvent(event_type="voice_input", payload={"text": "嗨 Lumi，提醒我休息"}))
    assert ev_resp["handled"] is True
    assert ev_resp["reply"] is not None
    assert len(dev.display_text) > 0

    # 2. 執行合法動作 display 成功；超出安全上限音量被阻斷
    ok_act = dev.execute_action("display", {"text": "專注計時 25 分鐘開始"})
    assert ok_act.allowed is True and ok_act.executed is True
    over_vol = dev.execute_action("audio_output", {"text": "太吵測試", "volume": 99})
    assert over_vol.allowed is False and over_vol.executed is False

    # 3. 嘗試未授權硬體動作 motion：必須被阻斷，開啟 raise_on_blocked 時拋出標準 S009
    blocked_motion = dev.execute_action("motion", {"angle": 15})
    assert blocked_motion.allowed is False
    assert blocked_motion.executed is False
    assert blocked_motion.blocked_reason is not None

    dev.raise_on_blocked = True
    with pytest.raises(SoulError) as exc_info:
        dev.execute_action("motion", {"angle": 15})
    assert exc_info.value.code == SoulErrorCode.S009
    dev.raise_on_blocked = False

    # 4. 觸發 Emergency Stop：立即凍結所有輸出動作（連原本允許的 display 也無法再執行）
    estop_state = dev.emergency_stop(reason="使用者按下實體緊急停止鍵")
    assert estop_state["emergency_stopped"] is True
    frozen_display = dev.execute_action("display", {"text": "不應顯示"})
    assert frozen_display.allowed is False
    assert frozen_display.executed is False
    frozen_ev = dev.receive_event(DeviceEvent(event_type="button_press", payload={"button": "A"}))
    assert frozen_ev["handled"] is False


# ===========================================================================
# 跨環境部署（Local + Cloud 隱私邊界）、v0.2 .souls 執行期與 CLI/MCP 一致性（AC11, AC15）
# ===========================================================================
def test_cloud_privacy_guard_and_v02_souls_runtime_and_cli_mcp_parity(tmp_path: Path) -> None:
    """驗證 Cloud 隱私邊界、v0.2 `.souls` 端到端執行，以及 CLI 與 MCP 共用同一 Core API。"""
    # 1. 直接編譯並執行 examples/folder_to_soul_v02.souls
    v02_file = REPO_ROOT / "examples" / "folder_to_soul_v02.souls"
    ir = compile_file(v02_file)
    assert ir.ir_version == "0.3.0"
    exec_res = SoulRuntime(probe_local_models=False).execute_ir(ir, output_dir=tmp_path / "v02_run_out")
    assert exec_res.interpretation is not None
    assert exec_res.deployment_plan is not None
    assert exec_res.security_profile is not None
    assert len(exec_res.characters) >= 1

    # 2. CLI `soul create` 與 `soul deploy` 驗證（AC15）
    runner = CliRunner()
    cli_pkg = tmp_path / "cli_pkg"
    res_create = runner.invoke(
        cli_app,
        [
            "create",
            str(REPO_ROOT / "examples" / "sample_ai_project"),
            "--mode",
            "auto",
            "--output",
            str(cli_pkg),
            "--json",
        ],
    )
    assert res_create.exit_code == 0
    assert (cli_pkg / "entity.manifest.json").exists()

    # Cloud 未授權部署必回傳 requires_approval，且預設不允許同步本機記憶
    api = SoulCoreAPI()
    cloud_unapproved = api.deploy(cli_pkg, target=DeploymentTarget.CLOUD, approved_by_user=False)
    assert cloud_unapproved.deployed is False
    assert cloud_unapproved.status == "requires_approval"
    assert cloud_unapproved.details["allow_cloud_memory_sync"] is False

    cloud_approved = api.deploy(cli_pkg, target=DeploymentTarget.CLOUD, approved_by_user=True)
    assert cloud_approved.deployed is True
    assert (cli_pkg / "cloud_deploy_plan.json").exists()

    # 3. MCP v0.2 Core API 工具驗證（AC15：與 CLI 使用同一核心）
    mcp_svc = SoulMCPService(workspace_root=REPO_ROOT, default_lang="both")
    interp_res = mcp_svc.interpret("examples/embodied_device_project", mode="auto", lang="both")
    assert interp_res["ok"] is True
    assert interp_res["event"] == "INTERPRETATION_COMPLETE"

    create_dry = mcp_svc.create_soul("examples/embodied_device_project", mode="auto", dry_run=True, lang="zh")
    assert create_dry["ok"] is True
    assert create_dry["event"] == "SOUL_CREATE_DRY_RUN"
    assert create_dry["data"]["validation"]["valid"] is True

    # 在 tmp workspace 驗證完整 MCP create -> deploy -> chat -> stop 流程
    mcp_tmp = SoulMCPService(workspace_root=tmp_path, default_lang="zh")
    lit_folder = _create_hk_literature_folder(tmp_path)
    created_mcp = mcp_tmp.create_soul(
        str(lit_folder),
        mode="guided",
        output_dir=str(tmp_path / "mcp_pkg"),
        override_traits=["敏銳", "理性"],
        dry_run=False,
    )
    assert created_mcp["ok"] is True
    assert created_mcp["event"] == "SOUL_CREATED"

    dep_mcp = mcp_tmp.deploy(str(tmp_path / "mcp_pkg"), target="local", check_only=False)
    assert dep_mcp["ok"] is True
    assert dep_mcp["data"]["report"]["deployed"] is True

    chat_mcp = mcp_tmp.chat(str(tmp_path / "mcp_pkg"), "香港城市敘事有哪些特色？", use_model=False)
    assert chat_mcp["ok"] is True
    assert chat_mcp["data"]["turn"]["turn_number"] == 1

    stop_mcp = mcp_tmp.stop_entity(str(tmp_path / "mcp_pkg"))
    assert stop_mcp["ok"] is True
    assert stop_mcp["data"]["status"]["lifecycle_state"] == "stopped"
