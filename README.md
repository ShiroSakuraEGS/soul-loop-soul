<p align="center">
  <img src="docs/assets/soul-logo.svg" alt="Soul Loop Soul Logo" width="110" />
</p>

<h1 align="center">Soul Loop Soul（自循環降靈）v0.1</h1>

<p align="center">
  <em>Give intelligence a structure. Give structure a life.</em><br/>
  <strong>讓智能有形，讓角色有魂，讓任務持續運行。</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-22D3EE.svg" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB.svg" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Extension-.souls-818CF8.svg" alt=".souls" />
  <img src="https://img.shields.io/badge/Parser-LALR(1)%20Zero--Conflict-22C55E.svg" alt="LALR(1)" />
</p>

<p align="center">
  <img src="docs/assets/soul-hero-visual.jpg" alt="Soul Loop Soul Hero Artwork" width="100%" />
</p>

**Soul Loop Soul（`.souls`）** 是一款以 **AI Character（AI 虛擬角色）** 與 **AI Agent（人工智能代理）** 為核心的領域專用程式語言與執行架構。它讓開發者、AI 角色設計師與 AI Agent 能將既有資料夾中分散的 System Prompt、角色設定、模型設定、API、MCP Server、知識文件與對話紀錄，透過確定性語法探索、識別、轉換、安全整理並組裝為可運行的 AI 個體。

- **官方互動展示網頁**：[ShiroSakuraEGS.github.io/soul-loop-soul](https://shirosakuraegs.github.io/soul-loop-soul/)（或本機直接開啟 `website/index.html`）即可體驗中英雙語語法 × 即時 Canonical IR 編譯對照、自循環引擎視覺化與原始碼導覽。
- **官方星界魔導 MCP Server（`soul-mcp`）**：讓 Antigravity、Claude Desktop、Cursor 等所有 AI 以中英雙語科幻奇幻儀式體驗依框架設計、驗證與安全降靈 `.souls`，詳見 [docs/MCP_GUIDE.md](docs/MCP_GUIDE.md)。
- **Windows 免安裝下載**：前往 [GitHub Releases](https://github.com/ShiroSakuraEGS/soul-loop-soul/releases/latest) 直接下載 `soul.exe`。
- **正式文法與語言規格**：詳見 [docs/SPEC_0.1.md](docs/SPEC_0.1.md)。

---

## 核心特色（v0.1）

1. **中英雙語共構 Canonical IR**：
   - 支援中文語法（Mode A）、英文語法（Mode B）與中英混合語法（Mode C），自動正規化全形引號（`「」`）與標點（`：`、`。`）。
   - 底層採用嚴格零衝突 **Lark LALR(1) + Indenter** 文法，中英文範例編譯出完全一致的內部語義表示（Canonical IR）。
2. **四層混合資源探索引擎（Structure Before Intelligence）**：
   - **第一層**：Magic Bytes / MIME Type / 副檔名格式偵測與 SHA-256 重複資源檢查。
   - **第二層**：確定性 AI 特徵 Pattern 辨識（模型、API、MCP、System Prompt、角色、Agent、記憶、知識、程式碼）。
   - **第三層**：離線規則優先，僅針對低可信度檔案可選擇性掛接 LLM 語義分析（標記 `inferred_by_llm=True`）。
   - **第四層**：跨檔案顯式參照與組裝鏈關聯圖推導（區分已確認參照與結構推測）。
3. **多格式資料轉換引擎（AI-Readable Markdown）**：
   - 支援 `TXT`、`MD`、`PDF`（保留頁碼）、`DOCX`（保留標題與表格）、`HTML`、`CSV/TSV`、`JSON`、`YAML`、`XLSX`、`PPTX`、`XML`。
   - 完整保留原檔於 `original/`、自動生成 `converted/*.md`、`metadata/*.json`、`document_index.json` 與 `knowledge_index.md`。
4. **Safe-by-Default 安全整理與權限防護**：
   - 嚴格執行 `READ → ANALYZE → COPY → ORGANIZE → VERIFY`（不移動、不覆蓋、不刪除原檔）。
   - 自動偵測疑似明文 API Key 並強制遮蔽（`[REDACTED:...]`），禁止外洩至 Markdown 或資源報告。
   - 靜態掃描 Prompt Injection 特徵並封鎖外部未授權程式碼自動執行（`S016`）。
5. **多模型適配與防彈解析機制**：
   - 支援 Google Gemini / Gemma 4（內建五層備援鏈：`gemma-4-31b-it` → `gemma-4-26b-a4b-it` → `gemini-2.5-flash` → `gemini-2.0-flash` → `gemini-1.5-flash`、Reasoning Shield、防彈 JSON 修復與 Prose-to-JSON 降級）、OpenAI 與本地 Ollama。
   - 無 API Key 時預設純離線執行，並對缺少模型連線誠實回報（絕不假裝啟動成功）。

---

## 安裝與使用方式

### 方式 A：Windows 免安裝單檔執行檔（推薦給非工程師）
無需安裝 Python，直接執行專案打包好的 `dist/soul.exe`（或從 GitHub Releases 下載）：

```powershell
.\dist\soul.exe version
.\dist\soul.exe parse examples\main_zh.souls
.\dist\soul.exe run examples\main_zh.souls --offline
```

如需自行從原始碼重新打包單檔執行檔：

```powershell
.\scripts\build_exe.ps1
```

### 方式 B：透過 pip / uv 安裝（Python 3.11+）

```bash
# 安裝完整功能版（含 PDF/DOCX/XLSX/PPTX 與 Gemini/OpenAI 支援）
pip install "soul-loop-soul[all]"

# 或於本專案目錄開發模式安裝
pip install -e ".[all,dev]"
```

---

## 快速體驗（離線即可跑通）

```powershell
# 1. 解析並檢視中文版與英文版 Canonical IR
soul parse examples/main_zh.souls
soul parse examples/main_en.souls

# 2. 唯讀探索範例資料夾並產出資源報告
soul discover examples/sample_ai_project --report ./resource_report.md

# 3. 完整執行中文版主程式（離線模式，不修改任何原始檔）
soul run examples/main_zh.souls --offline

# 4. 查看執行期狀態與離線預覽對話介面
soul status
soul chat Aiko --offline-preview

# 5. 安全停止執行期狀態
soul stop
```

---

## CLI 指令總覽

| 指令 | 說明 |
|---|---|
| `soul init [dir]` | 建立標準 Soul Loop Soul 專案目錄結構與範本 `main.souls` |
| `soul parse <file.souls>` | 解析 `.souls` 程式、靜態檢查並輸出 Canonical IR（支援 `--json`） |
| `soul discover <folder>` | 執行四層混合資源探索、重複檢測與安全預警（支援 `--report` / `--llm`） |
| `soul convert <folder>` | 將支援格式轉換為 AI-Readable Markdown、Metadata 與知識索引 |
| `soul assemble <file.souls>` | 編譯並組裝 AI Character / Agent 規格包 |
| `soul run <file.souls>` | 完整執行探索 → 轉換 → 安全整理 → 組裝 → 驗證流程 |
| `soul chat <name>` | 開啟內建互動終端聊天介面（缺件時誠實列出缺少資源） |
| `soul status` | 檢查目前 Runtime 狀態、已組裝個體與硬體運算資源 |
| `soul stop` | 安全送出停止指令並更新 Runtime 狀態為 `STOPPED` |
| `soul mcp` / `soul-mcp` | 啟動官方星界魔導 MCP Server（支援 `--workspace`、`--lang both\|zh\|en`） |

---

## 專案架構

```text
自循環降靈/
├── LICENSE                  # MIT 開源授權條款
├── pyproject.toml           # 標準 PyPI 套件配置與 soul CLI 入口
├── .github/workflows/       # CI 測試、PyPI + soul.exe Release、GitHub Pages 自動部署
├── docs/                    # 語言規格書（SPEC_0.1.md）與品牌資產（Logo SVG / ICO）
├── website/                 # 官方互動展示網頁（雙語對照、自循環視覺化、程式碼導覽）
├── scripts/                 # Windows 免安裝 soul.exe 打包入口與腳本
├── examples/                # 中／英／混寫 .souls 範例與擬真 AI 素材資料夾
├── tests/                   # 全套 pytest 自動化測試
└── src/soul_lang/
    ├── errors.py            # 標準錯誤碼 S001–S016 與六欄位結構化錯誤報告
    ├── language/            # Layer 1：詞法正規化、嚴格 LALR(1) EBNF 文法、AST、IR 與語義檢查
    ├── security/            # Safe-by-Default 權限策略、Secret Manager/遮蔽器、Prompt Injection 防護
    ├── discovery/           # 四層混合資源探索與跨檔案關聯圖推導引擎
    ├── transform/           # 多格式文件轉 AI-Readable Markdown、Metadata 與索引引擎
    ├── organize/            # Safe Copy & SHA-256 驗證分類器、soul.manifest.yaml 與 resource_report.md
    ├── models_engine/       # Gemini/Gemma 4（五層備援 + 防彈解析）、OpenAI、Ollama 適配器
    ├── mcp_server/          # 官方星界魔導 MCP Server（8 Resources、7 Tools、4 雙語 Prompts）
    ├── runtime/             # Layer 2 & 3：15 狀態 Loop 引擎、資源調度器、IR 執行器與狀態持久化
    └── cli.py               # Typer + Rich 命令列介面
```

---

## 執行自動化測試與打包

```powershell
# 執行全套測試
pytest -v

# 建置 PyPI sdist + wheel 封裝檔
python -m build
```

---

## 授權條款

本專案採用 [MIT License](LICENSE) 開源授權，歡迎自由使用、修改與二次分發。
