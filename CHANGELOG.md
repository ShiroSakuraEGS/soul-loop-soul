# 更新紀錄（Changelog）

本文件記錄 **Soul Loop Soul（自循環降靈）** 每次重要更新內容。

---

## 0.2.1（2026-12-07）

### 新增功能
- **`soul open <folder>` 自適應資料夾入口**：自動偵測資料夾是否已有 `.souls`；無則自動探索、轉檔、安全分類並建立封裝，已有則提供「運行 / 引導式修改 / 安全刪除（僅清 Soul 產物、絕不刪原始檔）」。
- **`soul web <package_or_folder>` 內建 Web Studio**：零額外依賴啟動自循環降靈網頁對話介面與 REST API（`GET /`、`GET /api/status`、`POST /api/chat`），支援動態星穹與法陣視覺、來源引用標籤與點擊檔案快速提問。
- **AI 角色自動風格性格與外貌 vs AI Agent 分流**：建立時可指定 `--type character`（依檔名與文字風格自動隨機生成性格、說話風格、外貌描寫與角色 System Prompt）或 `--type agent`（純任務與工具導向，不生成外貌人設）。
- **12+ 家主流 AI API 金鑰前綴自動安全綁定**：`auto_discover_and_bind_api_keys()` 自動辨識 Google AI（`AIza` / `AQ.`，自動啟用 Vertex Express）、OpenAI、Anthropic、OpenRouter、xAI、Groq、Perplexity、Fireworks、Replicate、Cerebras、Hugging Face 與 GitHub Models 金鑰並僅安全載入記憶體。
- **科幻降靈終端視覺主題**：新增 `cli_theme.py`，自動啟用 Windows CMD / PowerShell VT100 色彩、漸層星穹橫幅與雙線發光面板。

### 改進與修復
- **統一簡潔雙語語法**：整合無多餘 `END` 的純中文與純英文 `.souls` 語法，確保中英文編譯為完全等價的 Canonical IR。
- **多模型備援鏈更新**：調整為 `gemini-3.5-flash-lite → gemini-3.1-flash-lite → gemma-4-26b-a4b-it → gemma-4-31b-it`。
- **索引自癒機制**：載入 `.soul_package` 時若 `chunks.json` 為空但 `knowledge/converted/` 已有轉檔 Markdown，自動重建並保存檢索索引。
- **修復 `select_adapter` 參數呼叫**：修正 `cli.py` 與 `entity_runtime.py` 中 `preferred_provider` 參數名稱錯誤。

---

## 0.2.0（2026-12-06）

- 建立 Folder-to-Soul 七層系統架構與六階段端到端管線。
- 新增五大 Evidence-Based 分析器（Identity / Personality / Knowledge / Capability / Relationship）與 `user_override.json` 覆寫保留機制。
- 新增四層驗證與三態審批（`AUTO_APPROVED` / `USER_APPROVAL_REQUIRED` / `BLOCKED`）。
- 新增 Portable Soul Entity Package（SQLite 持久記憶）、Local / Cloud / Embodied Device 部署適配器與統一 `SoulCoreAPI`。

---

## 0.1.0（2026-12-05）

- 發佈確定性零衝突 LALR(1) 雙語 `.souls` 語法編譯器與 Canonical IR。
- 實作四層混合資源探索、10+ 格式轉 AI-Readable Markdown、Safe-by-Default 分類整理與官方雙語 MCP Server（`soul-mcp`）。
