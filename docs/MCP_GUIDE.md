# Soul Loop Soul — 星界迴路魔導中樞（`soul-mcp`）接入指南
# Astral Circuit Grimoire MCP Server Guide (ZH / EN Bilingual)

> **「展開星界結界，讓一切人工智能依律法編織靈魂術式。」**  
> *"Unfurl the Astral Ward — empower every AI agent to design, verify, and invoke `.souls` with deterministic precision."*

---

## 一、定位與體驗設計｜Concept & Dual-Tone Architecture

`soul-mcp` 是 **Soul Loop Soul（自循環降靈）** 的官方 **Model Context Protocol (MCP)** 伺服器，支援 **Antigravity、Claude Desktop、Cursor、Windsurf、Cline** 等任何標準 MCP 客戶端。

- **表層體驗（科幻 × 奇幻中二儀式感，支援中／英／雙語）**：透過 `--lang both | zh | en` 切換，所有回應皆附帶星界魔導敘事日誌（`ritual_narration`），賦予 AI 代理與使用者極具沉浸感的降靈協作體驗。
- **底層工程（100% 確定性與零妥協安全）**：每個回應的 `data` 欄位均為嚴格結構化 JSON；強制綁定 `--workspace` 路徑結界（越界觸發 `S009`）、遞迴執行 Secret 遮蔽（絕不外洩明文 API Key）、預設 `dry_run=true` 預演與 Safe Copy 保護。

---

## 二、快速接入設定｜Client Configuration

請先安裝 `soul-loop-soul`：

```bash
pip install "soul-loop-soul[all]"
```

### Antigravity / Claude Desktop / Cursor / Windsurf 通用設定

在您的 MCP 設定檔中加入以下區塊（支援 `soul-mcp` 或 `soul mcp` 兩種啟動方式）：

#### 1. 中英雙語共鳴版（預設 `both`）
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

#### 2. 純繁體中文儀式版（`zh`）
```json
{
  "mcpServers": {
    "soul-loop-soul-zh": {
      "command": "soul",
      "args": ["mcp", "--workspace", "./", "--lang", "zh"]
    }
  }
}
```

#### 3. English Sci-Fi Arcane Edition (`en`)
```json
{
  "mcpServers": {
    "soul-loop-soul-en": {
      "command": "soul",
      "args": ["mcp", "--workspace", "./", "--lang", "en"]
    }
  }
}
```

---

## 三、完整原語清冊｜MCP Primitives Catalog

### A. 魔導典籍資源（8 Resources）
外部 AI 設計 `.souls` 前可直接讀取唯一真相來源，徹底消除語法幻覺：

| Resource URI | 中文說明 | English Description |
|---|---|---|
| `soul://grimoire/overview` | 框架總綱、角色 vs 代理邊界與四大安全律法 | Framework architecture, Character vs Agent & Four Safe Wards |
| `soul://grimoire/grammar` | 零衝突 `grammar.lark` EBNF 文法與中英對照表 | Live zero-conflict LALR(1) grammar & bilingual alias table |
| `soul://grimoire/ir-schema` | 18 種 Canonical IR 操作節點 JSON Schema | Complete Pydantic JSON Schema for `SoulIR` |
| `soul://grimoire/errors` | `S001–S016` 雙語結界警報與排除指南 | Bilingual `S001–S016` Ward Alert & Error Codex |
| `soul://grimoire/examples/zh` | 繁體中文 Mode A 標準範例 | Standard Traditional Chinese `.souls` incantation |
| `soul://grimoire/examples/en` | 英文 Mode B 標準範例 | Standard English `.souls` incantation |
| `soul://grimoire/examples/mixed` | 中英混合 Mode C 標準範例 | Bilingual Mixed-Syntax `.souls` incantation |
| `soul://grimoire/examples/multi-agent` | 星界多代理軍團 + MCP + Loop 範例 | Multi-Agent Legion with permissions & bounded `LOOP` |

### B. 星界魔導工具（7 Tools）

| Tool Name | 雙語稱號 | 核心功能與安全防線 |
|---|---|---|
| `soul_astral_discover` | 星域探索 / Astral Discovery | 唯讀四層混合資源掃描、關聯推導、重複檔與 Secret/S016 預警 |
| `soul_verify_incantation` | 詠唱術式校驗 / Verify Incantation | 零衝突 LALR(1) 編譯 + 靜態安全檢查，回傳 IR 或精準行號錯誤 |
| `soul_forge_blueprint` | 靈魂術式鍛造 / Forge Blueprint | 依資料夾真實檔案自動生成並自檢通過的 `zh/en/mixed` `.souls` 藍圖 |
| `soul_transmute_knowledge` | 知識煉成 / Transmute Knowledge | 10+ 格式轉 AI-Readable Markdown、保留原檔、強制 Secret 遮蔽 |
| `soul_invoke_ritual` | 自循環降靈啟動 / Invoke Ritual | 預設 `dry_run=True` 預演；授權後執行 Safe Copy 整理與角色組裝 |
| `soul_security_ward_audit` | 安全結界審計 / Security Ward Audit | 專項稽核明文憑證外洩、禁忌腳本（S016）與 Prompt Injection 風險 |
| `soul_resonance_status` | 星核共鳴監測 / Core Resonance | 檢視 Runtime 狀態快照、已組裝角色／代理與硬體算力概況 |

### C. 降靈儀式提示模板（4 Prompts）
1. `ritual_summon_character_zh` — 繁體中文科幻奇幻角色降靈四步儀式引導
2. `ritual_summon_character_en` — English Sci-Fi Techno-Arcane Character Summoning Ritual
3. `ritual_forge_agent_legion` — 中英雙語多代理軍團協作藍圖設計引導
4. `ritual_ward_security_audit` — 中英雙語安全結界全域審計引導

---

## 四、標準 AI 協作流程示例｜Sample AI Dialogue Flow

當任何 AI 接入 `soul-mcp` 後，使用者只需說：

> **中文**：「啟動星界降靈儀式，掃描 `./sample_ai_project`，幫我用 Soul Loop Soul 框架鍛造角色 Aiko 的 `.souls` 並先預演！」  
> **English**: *"Initiate the Astral Summoning Ritual on `./sample_ai_project`, forge a verified `.souls` blueprint for Aiko, and run a dry-run preview."*

AI 會自動依序執行：
1. `soul_astral_discover("./sample_ai_project")` → 掌握 12 份真實檔案與安全警報。
2. `soul_forge_blueprint("./sample_ai_project", entity_name="Aiko", syntax_mode="zh")` → 生成已通過 LALR(1) 驗證的 `.souls`。
3. `soul_verify_incantation(...)` → 確認零錯誤、無硬編碼明文憑證。
4. `soul_invoke_ritual(..., dry_run=True)` → 呈現預演執行清單，待人類確認後再正式落地！
