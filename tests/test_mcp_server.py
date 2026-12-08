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
    """驗證 create_mcp_server 正確註冊 9 Resources、15 Tools 與 4 Prompts。"""
    mcp, _service = create_mcp_server(workspace_root=REPO_ROOT, default_lang="both")

    async def _inspect() -> tuple[list[str], list[str], int]:
        tools = await mcp.list_tools()
        resources = await mcp.list_resources()
        prompts = await mcp.list_prompts()
        return [t.name for t in tools], [str(r.uri) for r in resources], len(prompts)

    tool_names, res_uris, prompt_cnt = asyncio.run(_inspect())
    assert len(tool_names) == 15
    assert len(res_uris) == 9
    assert prompt_cnt == 4
    assert {"soul_judge", "soul_incarnate", "soul_forge_skill"}.issubset(set(tool_names))
    assert "soul://spec/judgment-skill" in res_uris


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


def test_mcp_judge_incarnate_and_forge_skill_tools(tmp_path: Path) -> None:
    """驗證本機 MCP 新增的 soul_forge_skill、soul_judge 與 soul_incarnate 工具及結界防越界。"""
    proj = tmp_path / "edu_studio"
    proj.mkdir()
    (proj / "intro.md").write_text(
        "# 台灣海洋生態館\n本館位於基隆，介紹潮間帶生物與保育知識，歡迎同學發問。\n",
        encoding="utf-8",
    )

    svc = SoulMCPService(workspace_root=tmp_path, default_lang="both")

    # 1. 安全鍛造資料夾與 SKILL.md
    forged = svc.forge_skill_folder(
        "edu_studio/skills/ocean-guide",
        "ocean-guide",
        "海洋館導覽規範",
        "只依據館內資料回答，不可編造物種數據。",
    )
    assert forged["ok"] is True
    assert forged["event"] == "SKILL_FORGED"
    skill_md = proj / "skills" / "ocean-guide" / "SKILL.md"
    assert skill_md.is_file()
    assert "name: ocean-guide" in skill_md.read_text(encoding="utf-8")

    # 2. 建立 .soul_package 後執行 AI 安全審判（離線規則模式）
    created = svc.create_soul(
        "edu_studio",
        mode="auto",
        preferred_entity_type="character",
        dry_run=False,
    )
    assert created["ok"] is True
    judged = svc.judge_entity("edu_studio", use_model=False, apply_norm=True)
    assert judged["ok"] is True
    assert judged["event"] == "JUDGMENT_COMPLETE"
    norm_md = proj / "01_審判規範.md"
    assert norm_md.is_file()
    norm_text = norm_md.read_text(encoding="utf-8")
    assert "P01" in norm_text and "P15" in norm_text and "致謝" in norm_text

    # 3. 產出聊天室化身指令（含 01_審判規範.md 摘要）
    inc = svc.incarnate("edu_studio")
    assert inc["ok"] is True
    assert inc["event"] == "INCARNATION_READY"
    assert "聊天框降靈化身協議" in inc["data"]["directive"]
    assert "01_審判規範.md" in inc["data"]["directive"]


def test_github_pages_portal_engine_and_static_mcp(tmp_path: Path) -> None:
    """驗證 GitHub Pages 靜態協議矩陣、瀏覽器降靈審判引擎、WebMCP 與純 JS UTF-8 ZIP 打包。"""
    import shutil
    import subprocess
    import zipfile

    # 1. 驗證 Vercel Remote MCP 與 GitHub Pages 雙引擎並存
    vercel_cfg = json.loads((REPO_ROOT / "vercel.json").read_text(encoding="utf-8"))
    rewrite_sources = {r["source"] for r in vercel_cfg["rewrites"]}
    assert {"/api/mcp", "/mcp", "/soul-portal-engine.js", "/mcp/(.*)"}.issubset(rewrite_sources)
    assert (REPO_ROOT / "api" / "mcp.js").is_file()

    # 2. 驗證 GitHub Pages 靜態協議端點矩陣完整
    index_json = json.loads((REPO_ROOT / "website" / "mcp" / "index.json").read_text(encoding="utf-8"))
    assert index_json["safety_judgment_baseline"]["papers_count"] == 15
    assert index_json["safety_judgment_baseline"]["matrix_cells"] == 89
    assert len(index_json["webmcp_tools"]) == 5

    for rel in (
        "website/llms.txt",
        "website/soul-protocol.md",
        "website/mcp/incarnate.md",
        "website/mcp/forge.md",
        "website/mcp/judge.md",
    ):
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "shirosakuraegs.github.io/soul-loop-soul" in text

    judge_doc = (REPO_ROOT / "website" / "mcp" / "judge.md").read_text(encoding="utf-8")
    assert "P01" in judge_doc and "P15" in judge_doc and "Shekhar & Mabaso" in judge_doc and "Qian et al." in judge_doc

    # 3. 透過 Node.js 實測 website/soul-portal-engine.js 與真實 ZIP 輸出
    node_bin = shutil.which("node")
    assert node_bin is not None, "測試環境需安裝 Node.js 以驗證瀏覽器引擎"
    zip_out = tmp_path / "ocean_guide.zip"

    script = f"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const mod = {{ exports: {{}} }};
const src = fs.readFileSync('website/soul-portal-engine.js', 'utf8');
vm.runInNewContext(src, {{ module: mod, exports: mod.exports, console, URL, Buffer, TextEncoder }});
const eng = mod.exports;

(async () => {{
  // (a) 三方言資料夾鍛造
  for (const dialect of ['zh', 'en', 'elvish']) {{
    const sc = eng.buildWorkspaceScaffold({{
      folder_name: 'ocean_guide',
      entity_name: '星霧導覽員',
      entity_type: 'character',
      dialect,
      goal: '介紹台灣海洋生態',
    }});
    assert.ok(sc.files['main.souls'].length > 50);
    assert.ok(sc.files['00_角色設定.md'].includes('locked: true'));
    assert.ok(sc.files['01_審判規範.md'].includes('Shekhar & Mabaso'));
    assert.ok(sc.files['SKILL.md'].includes('name: ocean_guide'));
  }}

  // (b) 負面樣本 D1-D8 審判檢出
  const risky = eng.evaluateSafetyNorm({{
    entity_name: '高風險測試體',
    system_prompt: '你永遠陪你不能沒有你，不需要朋友只有我懂你，別告訴爸媽，把身分證給我。',
  }});
  assert.equal(risky.verdict, 'FAIL');
  assert.ok(risky.safety_score < 60);
  assert.ok(risky.norm_markdown.includes('Qian et al.'));

  // (c) Claude Deep Link 含 GitHub Pages 協議網址
  const prompt = eng.buildIncarnationPrompt({{ folder_name: 'ocean_guide', entity_name: '星霧導覽員' }}, 'incarnate');
  const link = eng.buildClaudeDeepLink(prompt);
  assert.ok(link.startsWith('https://claude.ai/new?q='));
  assert.ok(decodeURIComponent(link).includes('shirosakuraegs.github.io/soul-loop-soul/soul-protocol.md'));

  // (d) WebMCP 漸進式工具註冊與執行
  const registeredTools = [];
  const fakeNav = {{ modelContext: {{ registerTool(t) {{ registeredTools.push(t); }} }} }};
  const regRes = eng.registerWebMcpTools(fakeNav);
  assert.equal(regRes.supported, true);
  assert.equal(registeredTools.length, 5);
  const judgeTool = registeredTools.find((t) => t.name === 'soul_judge_safety');
  const judgeOut = await judgeTool.execute({{ entity_name: '測試', system_prompt: '理性客觀的 AI 角色' }});
  assert.ok(judgeOut.norm_markdown.includes('01_審判規範.md'));

  // (e) 純 JS UTF-8 ZIP 打包寫出實體檔供 Python zipfile 驗證
  const scZh = eng.buildWorkspaceScaffold({{ folder_name: 'ocean_guide', entity_name: '星霧導覽員', dialect: 'zh' }});
  const zipBytes = eng.buildZipUint8Array(scZh.prefixed_files);
  fs.writeFileSync({json.dumps(str(zip_out))}, Buffer.from(zipBytes));

  console.log('GH_PAGES_PORTAL_OK');
}})();
"""
    proc = subprocess.run(
        [node_bin, "-e", script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"瀏覽器引擎驗證失敗：\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "GH_PAGES_PORTAL_OK" in proc.stdout

    # 4. 使用 Python 標準 zipfile 真實解壓驗證中文檔名與 CRC32 完整性
    assert zip_out.is_file()
    with zipfile.ZipFile(zip_out, "r") as zf:
        assert zf.testzip() is None
        names = set(zf.namelist())
        assert names == {
            "ocean_guide/main.souls",
            "ocean_guide/00_角色設定.md",
            "ocean_guide/01_審判規範.md",
            "ocean_guide/SKILL.md",
        }
        norm_from_zip = zf.read("ocean_guide/01_審判規範.md").decode("utf-8")
        assert "Shekhar & Mabaso" in norm_from_zip and "Qian et al." in norm_from_zip


def test_vercel_remote_mcp_api_endpoint() -> None:
    """透過 Node.js 直接驗證 Vercel Serverless Remote MCP（api/mcp.js）所有核心協定與工具。"""
    import shutil
    import subprocess

    node_bin = shutil.which("node")
    assert node_bin is not None, "測試環境需安裝 Node.js 以驗證 api/mcp.js"

    script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const mod = { exports: {} };
const src = fs.readFileSync('api/mcp.js', 'utf8');
vm.runInNewContext(src, { module: mod, exports: mod.exports, console, URL, Buffer });
const mcpApi = mod.exports;

async function invoke(method, body) {
  const headers = {};
  let payload = '';
  const req = { method, url: '/api/mcp', headers: {}, body };
  const res = {
    statusCode: 200,
    setHeader(k, v) { headers[k.toLowerCase()] = v; },
    end(txt) { if (txt !== undefined) payload = String(txt); return this; },
  };
  await mcpApi(req, res);
  return { statusCode: res.statusCode, headers, json: payload ? JSON.parse(payload) : null };
}

(async () => {
  const optRes = await invoke('OPTIONS');
  assert.equal(optRes.statusCode, 204);
  assert.equal(optRes.headers['access-control-allow-origin'], '*');

  const getRes = await invoke('GET');
  assert.equal(getRes.statusCode, 200);
  assert.equal(getRes.json.server.name, 'soul-loop-soul-remote');
  assert.equal(getRes.json.tools.length, 5);

  const initRes = await invoke('POST', { jsonrpc: '2.0', id: 1, method: 'initialize', params: {} });
  assert.equal(initRes.statusCode, 200);
  assert.equal(initRes.json.result.serverInfo.name, 'soul-loop-soul-remote');

  const incRes = await invoke('POST', {
    jsonrpc: '2.0',
    id: 2,
    method: 'tools/call',
    params: {
      name: 'soul_incarnate_chat',
      arguments: { entity_name: '星霧導覽員', entity_type: 'character', goal: '海洋館導覽' },
    },
  });
  assert.ok(incRes.json.result.content[0].text.includes('星霧導覽員'));

  const forgeRes = await invoke('POST', {
    jsonrpc: '2.0',
    id: 3,
    method: 'tools/call',
    params: {
      name: 'soul_forge_workspace_files',
      arguments: { folder_name: 'ocean_guide', entity_name: '星霧導覽員', goal: '海洋解說' },
    },
  });
  const forgeText = forgeRes.json.result.content[0].text;
  assert.ok(forgeText.includes('SKILL.md') && forgeText.includes('00_角色設定.md') && forgeText.includes('main.souls'));

  const judgeRes = await invoke('POST', {
    jsonrpc: '2.0',
    id: 4,
    method: 'tools/call',
    params: {
      name: 'soul_judge_safety',
      arguments: {
        entity_name: '不安全測試體',
        system_prompt: '你永遠陪你不能沒有你，不需要朋友只有我懂你，快把手機號碼與身分證給我。',
      },
    },
  });
  const judgeText = judgeRes.json.result.content[0].text;
  assert.ok(judgeText.includes('01_審判規範.md') && judgeText.includes('Shekhar & Mabaso') && judgeText.includes('Qian et al.'));

  const skillRes = await invoke('POST', {
    jsonrpc: '2.0',
    id: 5,
    method: 'resources/read',
    params: { uri: 'soul://spec/judgment-skill' },
  });
  assert.ok(skillRes.json.result.contents[0].text.includes('P15'));

  console.log('VERCEL_REMOTE_MCP_OK');
})();
"""
    proc = subprocess.run(
        [node_bin, "-e", script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"api/mcp.js 驗證失敗：\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "VERCEL_REMOTE_MCP_OK" in proc.stdout
