# 更新紀錄（Changelog）

本文件記錄 **Soul Loop Soul（自循環降靈）** 每次重要更新內容。

---

## 0.3.2（2026-12-08）

### 新增功能
- **API 金鑰加密秘鑰庫（`soul key set / unlock / list / remove / rotate`）**：採用 `PBKDF2-HMAC-SHA256`（600,000 次迭代）+ `AES-256-GCM`（每筆隨機 Salt 與 Nonce），加密存放於 `~/.soul/keys.enc` 並同步嘗試作業系統金鑰庫（Windows 認證管理員 / macOS 鑰匙圈）與 Google Colab Secrets；解密後僅駐留行程記憶體，所有日誌、錯誤與列表皆遮蔽至末 4 碼，於 `soul create` / `soul deploy` 偵測到明文金鑰檔時主動警示。
- **課堂臨時分享結界（`soul web --share` / `bot.launch_web(share=True)`）**：自動尋找或下載 `cloudflared` 建立 Cloudflare Quick Tunnel 公開網址，於終端機輸出 Unicode QR Code 並於 Web Studio 顯示大螢幕投影 SVG QR 面板；嚴格隔離訪客模式（純對話、封鎖 `/vibe`、`/image`、檔案瀏覽、原始檔下載與設定），支援 `--code` 課堂代碼、`--expire` 自動關閉（預設 2 小時）、每人配額與全站 RPM 限流、以及 7 天自動清除之匿名訪客對話紀錄（支援 Markdown 匯出）。
- **教育特化角色重塑與 4 類自動試煉（`soul design --profile edu` 與 Web `/design`）**：AI 先進行資料健檢（涵蓋／缺少主題、超過 3 年之西元／民國過舊數據、原住民族與地方信仰文化尊重標註、來源／授權不明檔案），依老師教學問卷（年級別、教學目標、角色形象）產出 2–3 個語氣明顯分化的候選角色，寫入鎖定版 `00_角色設定.md`（防 `soul upgrade` 與重組覆寫），並以 4 類自動試煉（數據一致、越界拒答、未知誠實、適齡表達）作為全專案 `--share` 前的強制品質門檻（`S019`）。
- **三方言 DSL 擴充（`EDUCATION:` / `SHARE:`）與錯誤碼 `S017`–`S019`**：全面支援中文（`教育設定：` / `分享結界：`）、英文（`EDUCATION:` / `SHARE:`）與精靈語（`⚘ ᛖ:` / `⟐ ᛊ:`）100% 無損互轉。

---

## 0.3.1 / 0.3.0（2026-12-08）

- 新增函數式 `.souls` 架構自更新（`soul upgrade`）、三方言無損互轉（`zh ⇄ en ⇄ elvish`）與精靈語加密封印（`soul transpile` / `soul unseal`）。
- 新增 Harness 能力擴展（Vibe Coding HTML 沙盒預覽、Pollinations.ai / Flux 免費生圖）與 Web Studio / `soul chat` 嚴格三選一互斥模式及手機 RWD。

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
