# Soul Loop Soul（自循環降靈）官方 MCP Server（`soul-mcp`）接入指南
# Official MCP Server Guide (ZH / EN Bilingual)

> *Give intelligence a structure. Give structure a life.*  
> **讓智能有形，讓角色有魂，讓任務持續運行。**

---

## 一、定位與設計風格｜Overview

`soul-mcp` 是 **Soul Loop Soul（自循環降靈）** 的官方 **Model Context Protocol (MCP)** 伺服器，讓 **Antigravity、Claude Desktop、Cursor、Windsurf、Cline** 等所有標準 MCP 客戶端，直接依照本語言規範來探索資源、撰寫、編譯校驗並安全降靈組裝 `.souls`。

- **體驗風格（中英雙語，預設 `both`）**：維持「自循環降靈」冷靜精密的系統終端語氣，帶有一點點科幻與奇幻儀式感；可透過 `--lang both | zh | en` 切換。
- **工程底線（Safe by Default）**：強制鎖定 `--workspace` 路徑安全結界（越界觸發 `S009`）、遞迴執行 Secret 遮蔽（絕不將本機明文 API Key 外洩給外部 AI）、預設 `dry_run=true` 預演並嚴格採用安全複製。

---

## 二、快速接入設定｜Client Configuration

### A. 雲端公開 Remote MCP（免安裝，推薦給網頁版 Claude / Antigravity / Cursor）

官方公開端點（Streamable HTTP / JSON-RPC 2.0，24 小時在線）：

```text
https://soul-loop-soul.vercel.app/api/mcp
```

1. **Claude 網頁版（`claude.ai`）**：
   - 前往 **Settings → Connectors → Add custom connector**。
   - Name 填 `Soul Loop Soul`，URL 貼上 `https://soul-loop-soul.vercel.app/api/mcp` 並啟用。
   - 支援遠端工具：`soul_get_architecture`、`soul_incarnate_chat`、`soul_forge_workspace_files`、`soul_get_judgment_skill`、`soul_judge_safety`（內建 15 篇伴侶 AI 危害文獻 P01–P15 × 八大維度 D1–D8 審判法典與致謝）。
2. **Antigravity / Cursor / Windsurf**：
   ```json
   {
     "mcpServers": {
       "soul-loop-soul-remote": {
         "url": "https://soul-loop-soul.vercel.app/api/mcp",
         "transport": "streamable-http"
       }
     }
   }
   ```
3. **Claude Code CLI**：
   ```bash
   claude mcp add --transport http soul-loop-soul https://soul-loop-soul.vercel.app/api/mcp
   ```
4. **PowerShell 快速驗證**：
   ```powershell
   Invoke-RestMethod -Uri "https://soul-loop-soul.vercel.app/api/mcp"
   ```
5. **網頁版 Gemini（URL 降靈協議）**：直接於聊天框貼上 `https://soul-loop-soul.vercel.app/soul-protocol.md` 即可啟動化身、鍛造與審判。

---

### B. 本機官方 MCP Server（可授權直接讀寫本機資料夾）

請先安裝 `soul-loop-soul`：

```bash
pip install "soul-loop-soul[all]"
```

### Antigravity / Claude Desktop / Cursor / Windsurf 通用設定

#### 1. 中英雙語版（預設 `both`）
```json
{
  "mcpServers": {
    "soul-loop-soul": {
      "command": "soul-mcp",
      "args": [
        "--workspace",
        "C:/Users/YourName/My_AI_Project",
        "--lang",
        "both"
      ]
    }
  }
}
```

#### 2. 繁體中文版（`zh`） / English Version（`en`）
```json
{
  "mcpServers": {
    "soul-loop-soul": {
      "command": "soul",
      "args": ["mcp", "--workspace", "./", "--lang", "zh"]
    }
  }
}
```
*(若偏好純英文終端回應，將 `"zh"` 改為 `"en"` 即可。)*

---

## 三、MCP 原語總覽｜Primitives Catalog

### A. 規範與範例資源（8 Resources）

| Resource URI | 中文說明 | English Description |
|---|---|---|
| `soul://spec/overview` | 框架總綱、Character vs Agent 邊界與安全結界原則 | Framework architecture, Character vs Agent & Safe Wards |
| `soul://spec/grammar` | 零衝突 `grammar.lark` 文法與中英同義詞對照 | Zero-conflict LALR(1) grammar & bilingual keyword map |
| `soul://spec/ir-schema` | 18 種 Canonical IR 操作節點 JSON Schema | Complete Pydantic JSON Schema for `SoulIR` |
| `soul://spec/errors` | `S001–S016` 雙語標準錯誤與安全參考手冊 | Bilingual `S001–S016` Error & Ward Reference |
| `soul://examples/zh` | 完整繁體中文 `.souls` 範例（Mode A） | Complete Traditional Chinese `.souls` example |
| `soul://examples/en` | 完整英文 `.souls` 範例（Mode B） | Complete English `.souls` example |
| `soul://examples/mixed` | 中英混合 `.souls` 範例（Mode C） | Bilingual Mixed-Syntax `.souls` example |
| `soul://examples/multi-agent` | 多 Agent 協作、MCP 權限與受控 `LOOP` 範例 | Multi-Agent workflow with permissions & bounded `LOOP` |

### B. 核心安全工具（12 Tools：v0.1 + v0.2 Folder-to-Soul Core API）

| Tool Name | 功能說明 |
|---|---|
| `soul_discover` | 唯讀執行四層混合資源探索（模型／API／MCP／Prompt／角色／知識／記憶／重複檔／安全警報） |
| `soul_verify` | 零衝突 LALR(1) 編譯與靜態安全迴路校驗，回傳 Canonical IR 或精準行號錯誤 |
| `soul_forge_blueprint` | 依資料夾真實資源自動鍛造並通過編譯自檢的 `zh / en / mixed` 角色或 `AGENT` `.souls` 藍圖 |
| `soul_convert` | 10+ 格式文件轉為 AI-Readable Markdown，保留原檔並自動遮蔽明文憑證 |
| `soul_summon` | 執行 `.souls` 自循環降靈；預設 `dry_run=True` 預演，確認後設為 False 才安全落地組裝 |
| `soul_security_audit` | 專項檢查明文憑證、未授權外部腳本（`S016`）與 Prompt Injection 風險 |
| `soul_status` | 查詢目前執行期共鳴狀態、已組裝角色／代理與硬體資源概況 |
| `soul_interpret` | **[v0.2]** 對資料夾執行五面向證據導向人格與能力推導（`observed`/`inferred` + 澄清問題） |
| `soul_create` | **[v0.2]** 統一執行 Folder-to-Soul（`auto`/`guided`/`goal_driven`），預設 `dry_run=True` 預演並支援使用者覆寫 |
| `soul_deploy` | **[v0.2]** 檢查 Portable Entity Package 相容性或部署至 `local` / `cloud` / `device` 模擬器 |
| `soul_chat` | **[v0.2]** 與已組裝實體進行對話，檢索工作區知識並持久化寫入 SQLite 記憶 |
| `soul_stop` | **[v0.2]** 安全停止指定實體並持久化最終狀態快照 |

### C. 設計引導模板（4 Prompts）
1. `summon_character_zh` — 繁體中文：引導 AI 探索、起草、校驗並預演角色降靈
2. `summon_character_en` — English: guide AI through discovery, blueprint forging, circuit verification, and dry-run summoning
3. `design_agent_workflow` — 中英雙語：多 Agent 協作、最小權限與安全 Loop 藍圖設計
4. `audit_project_security` — 中英雙語：專案安全結界審計
