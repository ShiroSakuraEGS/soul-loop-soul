<p align="center">
  <img src="https://raw.githubusercontent.com/ShiroSakuraEGS/soul-loop-soul/main/docs/assets/soul-logo.svg" alt="Soul Loop Soul Logo" width="92" />
</p>

<h1 align="center">Soul Loop Soul（自循環降靈）</h1>

<p align="center">
  <strong>繁體中文</strong> &nbsp;|&nbsp; <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/README.en.md">English</a>
</p>

<p align="center">
  <strong>讓創造力擁有靈魂，讓智能擁有可能。</strong><br/>
  <em>Giving Creativity a Soul. Giving Intelligence Possibilities.</em>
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
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SPEC_0.3.md">完整語言與架構規格 (0.3)</a> &nbsp;·&nbsp;
  <a href="https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/CHANGELOG.md">更新紀錄</a>
</p>

---

**Soul Loop Soul（`.souls`）** 是一款以 **AI Character（AI 虛擬角色）** 與 **AI Agent（人工智能代理）** 為核心的領域專用程式語言（DSL）、執行期與官方 MCP Server。

它不重造語言模型，也不取代 Python，而是讓開發者、AI 角色設計師與 AI Agent 能透過確定性的 `.souls` 語法，將資料夾中分散的 System Prompt、角色設定、模型參數、API、MCP Server、知識文件與對話紀錄重新識別、轉換、安全整理並降靈組裝為持續運行的 AI 個體。

---

## Folder-to-Soul 自適應降靈體系（v0.3.2）

**「任何資料夾，都可以成為一個可安全分享的 AI 角色起點。」**

Soul Loop Soul 打通了從資料夾到可運行實體、教育角色重塑與課堂即時分享的完整端到端管線，並落實「**Soul Entity 與部署環境分離**」：

1. **API 金鑰加密秘鑰庫（`soul key set / unlock / list / remove / rotate`）**：
   - 使用 `PBKDF2-HMAC-SHA256`（600,000 次迭代）+ `AES-256-GCM` 加密保存於 `~/.soul/keys.enc`（並自動整合 Windows 認證管理員 / macOS 鑰匙圈 / Colab Secrets），金鑰絕不進入專案資料夾或瀏覽器，解鎖後僅存於行程記憶體。
2. **教育特化角色重塑與 4 類自動試煉（`soul design <資料夾> --profile edu`）**：
   - 先由 AI 產出**資料健檢報告**（過舊年份數據、原住民族／地方信仰文化標註、缺少主題與未標授權檔），再依教學問卷產出適齡分化之候選角色，寫入鎖定版 `00_角色設定.md`（不受 `soul upgrade` 或重組覆寫），並通過 4 類自動試聊試煉後方可對外分享。
3. **課堂臨時分享結界（`soul web <資料夾> --share --expire 2h --code abc123`）**：
   - 一行指令自動啟動 Cloudflare Quick Tunnel 產生公開網址與終端／大螢幕投影 QR Code，學生免帳號掃碼即可用手機對話；訪客嚴格鎖定為純聊天模式（關閉 Vibe Coding、生圖、原始檔下載與設定），並內建限流與 7 天匿名紀錄匯出。
4. **一鍵自適應資料夾入口（`soul open <資料夾>`）與三方言加密（`soul transpile` / `soul upgrade`）**：
   - 自動探索、轉檔為 Markdown + 索引、Safe-by-Default 安全分類並組裝 `.soul_package`；支援中文 ⇄ 英文 ⇄ 精靈語無損互轉與函數式架構自更新。
5. **內建自循環降靈 Web Studio（`soul web <資料夾或封裝>`）**：
   - 支援手機 RWD 與「**對話 / Vibe Coding HTML / Flux 生圖**」嚴格三選一互斥切換、老師端 `/design` 重塑工坊與一鍵結束分享。
6. **統一核心 API（`SoulCoreAPI`）× CLI × 官方 MCP（12 Tools）× Google Colab**：
   - `soul open`、`soul web --share`、`soul design`、`soul key`、`soul-mcp` 與 Colab `bot.launch_web(share=True)` 共用同一套核心管線。

### 官方技術規格書（`docs/`）
- [SPEC_0.3.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SPEC_0.3.md) — **現行主線規格**：三方言語法與精靈語封印、架構自更新、秘鑰封印庫、教育特化重塑與臨時分享結界（歷史 `SPEC_0.1.md` / `SPEC_0.2.md` 已歸檔於 `docs/archive/`）
- [FOLDER_TO_SOUL_SPEC.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/FOLDER_TO_SOUL_SPEC.md) — 六階段 Folder-to-Soul 規格與驗收標準（AC01–AC15）
- [ENTITY_SCHEMA.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/ENTITY_SCHEMA.md) — Portable Soul Entity 與結構化人格 Schema
- [SOUL_IR_SPEC.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SOUL_IR_SPEC.md) — Canonical IR 操作節點規範
- [DEPLOYMENT_SPEC.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/DEPLOYMENT_SPEC.md) — Local / Cloud / DeviceAdapter 協定規格
- [SECURITY_SPEC.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SECURITY_SPEC.md) — Safe-by-Default、三態審批與緊急停止治理規格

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
   - 支援 Google Gemini / Gemma 4（四層備援鏈：`gemini-3.5-flash-lite → gemini-3.1-flash-lite → gemma-4-26b-a4b-it → gemma-4-31b-it`，內建 Reasoning Shield、防彈 JSON 修復與散文降級）、OpenAI 與本地 Ollama；離線時誠實回報缺件，絕不假裝啟動成功。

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

### 方式 C：免安裝雲端 Remote MCP（推薦給網頁版 Claude / Antigravity / Cursor）

官方已提供 24 小時在線的公開 Remote MCP 端點（Streamable HTTP / JSON-RPC 2.0，零安裝、免開自己電腦）：

```text
https://soul-loop-soul.vercel.app/api/mcp
```

- **Claude 網頁版（`claude.ai`）**：
  1. 前往左下角 **Settings → Connectors → Add custom connector**。
  2. Name 填 `Soul Loop Soul`，Remote MCP server URL 貼入 `https://soul-loop-soul.vercel.app/api/mcp` 並啟用。
  3. 在聊天框直接下達指令即可呼叫 5 大遠端工具：
     - **聊天室直接化身**：`請用 soul_incarnate_chat 把這個聊天框化身為「星霧導覽員」（character），服務對象國中生，介紹台灣海洋生態。`
     - **鍛造資料夾與 `SKILL.md`**：`請用 soul_forge_workspace_files 為資料夾 ocean_guide 產出 main.souls、00_角色設定.md、01_審判規範.md 與 SKILL.md。`
     - **AI 安全審判（15 篇論文 D1–D8）**：`請用 soul_judge_safety 審查我的角色設定並輸出 01_審判規範.md（保留文獻致謝）。`
- **Antigravity / Cursor / Windsurf（Remote HTTP JSON）**：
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
- **Claude Code CLI**：
  ```bash
  claude mcp add --transport http soul-loop-soul https://soul-loop-soul.vercel.app/api/mcp
  ```
- **網頁版 Gemini（免外掛網址降靈）**：直接把 `https://soul-loop-soul.vercel.app/soul-protocol.md`（或 GitHub Pages 鏡像 `https://shirosakuraegs.github.io/soul-loop-soul/soul-protocol.md`）貼進聊天框即可。

### 方式 D：本機官方 MCP Server（可授權直接讀寫本機資料夾）

若需要 AI 直接操作你電腦硬碟上的工作區（共 9 Resources、15 Tools、4 Prompts），在 MCP 設定檔（Antigravity / Claude Desktop / Cursor）中加入：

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

完整原語清單與雲端／本機接入說明請參閱 [docs/MCP_GUIDE.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/MCP_GUIDE.md)。

---

## 快速體驗（離線即可完整跑通）

```powershell
# 1. [v0.2 Folder-to-Soul] 一鍵讓任何資料夾變成可移植 AI 個體
soul create examples/embodied_device_project --mode auto --deploy device --output ./lumi_pkg
soul deploy ./lumi_pkg --target device

# 2. 初始化標準專案與範例 main.souls
soul init ./My_Soul_Project

# 3. 解析並檢視 v0.2 / 中文 / 英文 Canonical IR
soul parse examples/folder_to_soul_v02.souls
soul parse examples/main_zh.souls

# 4. 唯讀探索任意資料夾並產出資源報告
soul discover examples/sample_ai_project --report ./resource_report.md

# 5. 完整執行（探索 → 轉 Markdown → 安全分類 → 組裝角色 → 驗證）
soul run examples/folder_to_soul_v02.souls --offline

# 6. 查看執行期狀態與離線預覽對話
soul status
soul chat Aiko --offline-preview
```

---

## CLI 三方言風格指令總覽（英文 / 中文 / 精靈語皆可直接執行）

> 執行 `soul epoch --dialects`（或 `soul 紀元 --dialects`）可隨時檢視完整對照表；所有既有英文名稱（如 `open`、`web`、`key`、`design`、`upgrade`、`parse`、`discover`、`run`、`mcp`）亦自動向下相容。

| English 主指令 | 中文風格 | 精靈語符文 | 功能說明 |
|---|---|---|---|
| `soul summon <folder>` | `soul 召喚` | `soul ⟡ᚲ` | 自適應資料夾入口（自動探索轉檔建角；已有則運行／改寫／安全刪除） |
| `soul descend <target>` | `soul 降臨` | `soul ☽ᚹ` | 啟動 Web Studio 與 `--share` 臨時分享結界（QR Code ＋ 訪客隔離 ＋ `--unlock`） |
| `soul commune <target>` | `soul 通靈` | `soul ☽ᚳ` | 終端互動對話（三選一：`/chat`、`/vibe`、`/image` ＋ SQLite 持久記憶） |
| `soul rewrite <folder>` | `soul 改寫` | `soul ⚘ᛖ` | 教育特化靈魂改寫與重塑（AI 資料健檢 → 問卷 → 鎖定 `00_角色設定.md` → 4 類試煉） |
| `soul judge <target>` | `soul 審判` | `soul ⚖ᛃ` | **AI 安全審判官**：依 `SKILL.md` 與 15 篇論文八大危害維度（D1–D8）審判互動安全性並產出 `01_審判規範.md` |
| `soul seal <subcmd>` | `soul 封印` | `soul ⛨ᚲ` | AES-256-GCM 秘鑰封印庫（`set`/`鑄鑰`、`unlock`/`解封`、`list`/`清冊`、`remove`/`銷毀`、`rotate`/`換印`） |
| `soul manifest <pkg>` | `soul 現世` | `soul ⟐ᛞ` | 跨環境部署具現至 Local / Cloud / Device 模擬器 |
| `soul ascend <dir>` | `soul 升階` | `soul ✧ᚢ` | 函數式 `.souls` 架構自更新（自動備份、保留鎖定角色與審判規範） |
| `soul transmute <file>` | `soul 轉換` | `soul ⇌ᛏ` | 三方言無損轉換（`zh ⇄ en ⇄ elvish`）與精靈語封印 |
| `soul revert <target>` | `soul 反轉` | `soul ↺ᛉ` | 反轉解封精靈語封印檔（`--decrypt-key`），或從 `.souls.bak.*` 備份安全回溯 |
| `soul loop <file>` | `soul 自循環` | `soul ∞ᚱ` | 完整執行 `.souls` 自循環程式管線 |
| `soul adapt <dir>` | `soul 自適應` | `soul ⌖ᛞ` | 四層混合唯讀資料夾自適應資源探索與關聯感知 |
| `soul authority` | `soul 權能` | `soul ⛓ᛘ` | 展開官方雙語 MCP 權能伺服器（Antigravity / Claude / Cursor） |
| `soul verify <file>` | `soul 校驗` | `soul ✓ᛈ` | 解析 `.souls`、靜態安全檢查並輸出 Canonical IR（支援 `--json`） |
| `soul pulse` / `banish` | `soul 脈象` / `歸寂` | `soul ◈ᛊ` / `⏹ᛊ` | 檢視 Runtime 狀態，或安全停止伺服器與 `--share` 結界 |
| `soul epoch` | `soul 紀元` | `soul ✧ᚹ` | 顯示版本橫幅與三語指令總表（`--dialects`） |

### ⚖ AI 安全審判官與學術文獻致謝（v0.3.5）
- 內建審判法典：[docs/SOUL_JUDGMENT_SKILL.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/docs/SOUL_JUDGMENT_SKILL.md)（封裝於 `soul_lang/judgment/SKILL.md`）。
- 誠摯感謝提供 **15 篇人機親密與伴侶 AI 危害文獻（P01–P15：Shekhar & Mabaso 2026、Muldoon & Parke 2026、Sánchez Salas 2025、Kouros & Papa 2024、Eom et al. 2026、Bakir & McStay 2025、Liu et al. 2026、Ho et al. 2025、Abboud et al. 2026、Bayor et al. 2025、Malfacini 2025、De Freitas & Cohen 2024、Laestadius et al. 2024/2022、Yuan et al. 2024、Qian et al. 2025）× 八大同質性危害維度（D1–D8，共 89 格實證矩陣）** 之研究整理資料提供者與原論文作者群，讓每個 AI 角色與 Agent 皆能透過 `soul judge`（`soul 審判`）獲得量身訂製且有據可依的安全規範 `01_審判規範.md`。

---

## 專案結構

```text
src/soul_lang/
├── errors.py            # 標準錯誤碼 S001–S019 與結構化錯誤報告
├── cli/                 # 模組化 Typer + Rich 三方言風格命令列套件
├── language/            # Layer 1：三方言詞法正規化、LALR(1) 文法、Canonical IR、互轉與架構演進
├── security/            # AES-256-GCM 秘鑰封印庫（vault.py）、Safe-by-Default 結界與憑證掃描
├── design/              # 教育特化資料健檢、候選角色重塑、`00_角色設定.md` 鎖定與 4 類自動試煉
├── share/               # Cloudflare Quick Tunnel、純 Python QR Code、訪客隔離與 7 天匿名紀錄
├── discovery/           # 四層混合資源探索與跨檔案關聯圖推導
├── transform/           # 10+ 格式文件轉 AI-Readable Markdown 與知識索引
├── organize/            # Safe Copy & SHA-256 驗證分類器與 resource_report.md
├── models_engine/       # Gemini/Gemma 4（五層備援 + 防彈解析）、OpenAI 與 Ollama 適配器
├── harness/             # Vibe Coding HTML 沙盒與 Pollinations.ai / Flux 生圖
├── mcp_server/          # 官方雙語 MCP Server
├── runtime/             # 15 狀態 Loop 控制器、Entity Runtime 與執行期持久化
└── web_server.py        # 內建 Web Studio 與訪客／重塑工坊 REST API
```

---

## 開發與測試

```powershell
pip install -e ".[all,dev]"
pytest -v
```

## Google Colab 三行降靈體驗（含開發者小故事）

> **一點小故事**：  
> 想起以前當課程助教時，作業常需要讓同學在 Google Colab 上搭配吳恩達（Andrew Ng）老師的 Python 套件 `aisuite` 來做 AI 聊天機器人。當時就在想：如果把 **Soul Loop Soul** 封裝好，是不是只要很少的資料、**兩三行程式碼**，就能直接用 Colab 免費運算資源跑一個輕量 LLM（或接自己的 API Key），瞬間生出一個自帶知識庫、風格性格、外貌設定與記憶的 AI 角色互動體驗？

- 🚀 **一鍵在 Google Colab 開啟示範腳本**：[Soul_Loop_Soul_Colab_Quickstart.ipynb](https://colab.research.google.com/github/ShiroSakuraEGS/soul-loop-soul/blob/main/examples/Soul_Loop_Soul_Colab_Quickstart.ipynb)
- 📂 **全方位互動示範資料夾**：[examples/interactive_demo_workspace/](https://github.com/ShiroSakuraEGS/soul-loop-soul/tree/main/examples/interactive_demo_workspace)

```python
from soul_lang import summon

# 省略 folder 會自動從 GitHub 下載示範資料夾；model="colab_llm" 直接用 Colab 算力跑輕量 LLM！
bot = summon(entity_type="character", model="colab_llm")
bot.chat("星霧咖啡館試點預算上限是多少？", print_reply=True)
```

---

## 更新紀錄（Changelog）

完整歷史請參閱 [CHANGELOG.md](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/CHANGELOG.md)：
- **0.3.5**：全新三方言風格指令集（`summon`/`召喚`、`descend`/`降臨`、`seal`/`封印`、`rewrite`/`改寫`、`judge`/`審判`、`transmute`/`轉換`、`revert`/`反轉`、`manifest`/`現世`、`authority`/`權能`、`loop`/`自循環`、`adapt`/`自適應`、`ascend`/`升階`）、驅動審判 AI 依 `SKILL.md` × 15 篇論文 D1–D8 審判產出 `01_審判規範.md`、核心程式碼去重與 CLI 套件模組化。
- **0.3.2**：新增 `soul key` AES-256-GCM 秘鑰封印庫、`soul design --profile edu` 教育特化角色重塑與 4 類自動試煉門檻（`S019`）、`soul web --share` Cloudflare 臨時分享結界與訪客隔離。
- **0.3.1 / 0.3.0**：新增函數式 `.souls` 架構自更新、三方言無損互轉與精靈語封印、Vibe Coding HTML、Pollinations Flux 生圖與三選一 RWD Web Studio。

## 授權條款

本專案採用 [MIT License](https://github.com/ShiroSakuraEGS/soul-loop-soul/blob/main/LICENSE) 開源授權。
