<p align="center">
  <img src="https://raw.githubusercontent.com/ShiroSakuraEGS/soul-loop-soul/main/docs/assets/soul-logo.svg" alt="Soul Loop Soul Logo" width="92" />
</p>

<h1 align="center">Soul Loop Soul（自循環降靈）v0.2</h1>

<p align="center">
  <strong>繁體中文</strong> &nbsp;|&nbsp; <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/README.en.md">English</a>
</p>

<p align="center">
  <em>Give intelligence a structure. Give structure a life.</em><br/>
  <strong>讓智能有形，讓角色有魂，讓任務持續運行。</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/soul-loop-soul/"><img src="https://img.shields.io/pypi/v/soul-loop-soul?color=22D3EE&label=PyPI" alt="PyPI Version" /></a>
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-818CF8.svg" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB.svg" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Parser-LALR(1)%20Zero--Conflict-34D399.svg" alt="LALR(1)" />
</p>

<p align="center">
  <a href="https://shirosakuraegs.github.io/soul-loop-soul/">官方互動網頁</a> &nbsp;·&nbsp;
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/releases/latest/download/soul.exe">直接下載 soul.exe (Windows)</a> &nbsp;·&nbsp;
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/MCP_GUIDE.md">官方 MCP 指南</a> &nbsp;·&nbsp;
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SPEC_0.1.md">語言規格與 EBNF</a>
</p>

---

**Soul Loop Soul（`.souls`）** 是一款以 **AI Character（AI 虛擬角色）** 與 **AI Agent（人工智能代理）** 為核心的領域專用程式語言（DSL）、執行期與官方 MCP Server。

它不重造語言模型，也不取代 Python，而是讓開發者、AI 角色設計師與 AI Agent 能透過確定性的 `.souls` 語法，將資料夾中分散的 System Prompt、角色設定、模型參數、API、MCP Server、知識文件與對話紀錄重新識別、轉換、安全整理並降靈組裝為持續運行的 AI 個體。

---

## 核心特色

1. **中、英、混寫三模式 × 一致 Canonical IR**：
   - 支援中文（Mode A）、英文（Mode B）與中英混合（Mode C），自動正規化全形標點與引號（`「」`、`：`、`。`）。
   - 底層採用嚴格零衝突 **Lark LALR(1) + Indenter** 文法，中英文語法編譯為完全等價的內部語義表示（Canonical IR）。
2. **四層混合資源探索（Structure Before Intelligence）**：
   - **第一層**：Magic Bytes / MIME Type 格式偵測與 SHA-256 重複檔案檢測。
   - **第二層**：確定性 AI 資源規則識別（模型、API、MCP、System Prompt、角色、代理、知識、記憶、工作流、程式碼）。
   - **第三層**：離線規則優先，僅針對低可信度檔可選啟用 LLM 語義補充。
   - **第四層**：跨檔案顯式參照與組裝關聯圖推導（明確區分已確認參照與結構推測）。
3. **10+ 格式轉 AI-Readable Markdown**：
   - 支援 `TXT`、`MD`、`PDF`（保留頁碼）、`DOCX`（保留標題與表格）、`HTML`、`CSV/TSV`、`JSON`、`YAML`、`XLSX`、`PPTX`、`XML`。
   - 完整保留原檔於 `original/`，並產出 `converted/*.md`、`metadata/*.json`、`document_index.json` 與 `knowledge_index.md`。
4. **Safe-by-Default 安全結界**：
   - 嚴格執行 `READ → ANALYZE → COPY → ORGANIZE → VERIFY`（SHA-256 驗證），絕不覆蓋或刪除原始檔案。
   - 自動偵測疑似明文 API Key 並強制遮蔽（`[REDACTED:...]`），靜態掃描 Prompt Injection，並以 `S016` 預設封印外部未授權腳本。
5. **官方雙語 MCP Server（`soul-mcp`）**：
   - 讓 **Antigravity、Claude Desktop、Cursor、Windsurf** 等所有 AI 客戶端依本語言框架探索、鍛造藍圖、迴路校驗並安全降靈，支援 `--lang both | zh | en` 與強制 `--workspace` 結界鎖定。
6. **多模型適配與防彈解析**：
   - 支援 Google Gemini / Gemma 4（五層備援鏈、Reasoning Shield、防彈 JSON 修復與散文降級）、OpenAI 與本地 Ollama；離線時誠實回報缺件，絕不假裝啟動成功。

---

## 安裝方式

### 方式 A：透過 PyPI 安裝（推薦，Python 3.11+）

```bash
# 基本版（核心語言引擎、探索、官方 soul-mcp 與純文字格式轉換）
pip install soul-loop-soul

# 完整版（加上 PDF/DOCX/XLSX/PPTX 轉換與 Gemini/OpenAI 支援）
pip install "soul-loop-soul[all]"
```

### 方式 B：Windows 免安裝單檔執行檔（無需 Python）

直接下載最新發佈版：[**下載 `soul.exe`**](https://github.com/ShiroSakuraEGS/soul-loop-soul/releases/latest/download/soul.exe)

```powershell
.\soul.exe version
.\soul.exe parse examples\main_zh.souls
.\soul.exe run examples\main_zh.souls --offline
```

### 方式 C：接入任何 AI 客戶端（官方 MCP Server）

在您的 MCP 設定檔（Antigravity / Claude Desktop / Cursor）中加入：

```json
{
  "mcpServers": {
    "soul-loop-soul": {
      "command": "soul-mcp",
      "args": ["--workspace", "./", "--lang", "both"]
    }
  }
}
```

完整原語清單（8 Resources、7 Tools、4 Prompts）請參閱 [docs/MCP_GUIDE.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/MCP_GUIDE.md)。

---

## 快速體驗（離線即可完整跑通）

```powershell
# 1. 初始化標準專案與範例 main.souls
soul init ./My_Soul_Project

# 2. 解析並檢視中文／英文 Canonical IR
soul parse examples/main_zh.souls
soul parse examples/main_en.souls

# 3. 唯讀探索任意資料夾並產出資源報告
soul discover examples/sample_ai_project --report ./resource_report.md

# 4. 完整執行（探索 → 轉 Markdown → 安全分類 → 組裝角色 → 驗證）
soul run examples/main_zh.souls --offline

# 5. 查看執行期狀態與離線預覽對話
soul status
soul chat Aiko --offline-preview
```

---

## CLI 指令總覽

| 指令 | 說明 |
|---|---|
| `soul init [dir]` | 建立標準專案目錄結構與範本 `main.souls` |
| `soul parse <file.souls>` | 解析 `.souls`、靜態安全檢查並輸出 Canonical IR（支援 `--json`） |
| `soul discover <folder>` | 執行四層混合資源探索、重複檢測與安全預警（支援 `--report` / `--llm`） |
| `soul convert <folder>` | 將 10+ 格式轉為 AI-Readable Markdown、Metadata 與知識索引 |
| `soul assemble <file.souls>` | 編譯並組裝 AI Character / Agent 規格包 |
| `soul run <file.souls>` | 完整執行探索 → 轉換 → 安全整理 → 組裝 → 驗證流程 |
| `soul chat <name>` | 開啟內建終端互動介面（缺件時誠實列出缺少資源） |
| `soul status` / `soul stop` | 檢查或安全停止執行期狀態 |
| `soul mcp` / `soul-mcp` | 啟動自循環降靈官方 MCP Server（支援 `--workspace`、`--lang both\|zh\|en`） |

---

## 專案結構

```text
src/soul_lang/
├── errors.py            # 標準錯誤碼 S001–S016 與六欄位結構化錯誤報告
├── language/            # Layer 1：詞法正規化、零衝突 LALR(1) 文法、AST、Canonical IR 與語義檢查
├── security/            # Safe-by-Default 權限結界、Secret 遮蔽與 Prompt Injection 防護
├── discovery/           # 四層混合資源探索與跨檔案關聯圖推導
├── transform/           # 10+ 格式文件轉 AI-Readable Markdown 與知識索引
├── organize/            # Safe Copy & SHA-256 驗證分類器、soul.manifest.yaml 與 resource_report.md
├── models_engine/       # Gemini/Gemma 4（五層備援 + 防彈解析）、OpenAI 與 Ollama 適配器
├── mcp_server/          # 官方 MCP Server（8 Resources、7 Tools、4 雙語 Prompts）
├── runtime/             # 15 狀態 Loop 控制器、資源調度器與執行期狀態持久化
└── cli.py               # Typer + Rich 命令列介面
```

---

## 開發與測試

```powershell
pip install -e ".[all,dev]"
pytest -v
```

## 授權條款

本專案採用 [MIT License](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/LICENSE) 開源授權。
