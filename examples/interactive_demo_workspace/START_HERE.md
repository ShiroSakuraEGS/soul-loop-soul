# ✦ Soul Loop Soul 互動體驗示範資料夾（`interactive_demo_workspace`）

這個資料夾專為「**一步一步親手體驗 Soul Loop Soul 全部核心功能**」而設計。  
刻意**未預先放置 `main.souls`**，讓你可以從零開始感受「指定資料夾 → 自適應降靈 → 引導修改 → 網頁對話 → 跨環境部署 → 安全清除」的完整循環！

---

## 資料夾內含資源一覽（對應各項體驗功能）

| 檔案路徑 | 用途與可體驗的功能 |
|---|---|
| `knowledge/ai_workshop_brief.md` | 繁體中文商業轉型提案，觸發**語言偵測、風格推導與知識來源引用** |
| `knowledge/team_metrics.csv` | 門市營收與滿意度表格，體驗 **CSV 自動轉 Markdown 表格** |
| `knowledge/product_roadmap.html` | HTML 路線圖，體驗 **HTML 清洗轉 Markdown** |
| `knowledge/product_notes.txt` & `product_notes_copy.txt` | 內容完全相同的兩份檔案，體驗 **SHA-256 重複檔案群組偵測** |
| `config/model_config.yaml` | 模型策略設定，體驗 **MODEL 資源識別** |
| `config/demo_api_openapi.json` & `demo_mcp_server.json` | 外部 API 與 MCP 設定，體驗 **四層驗證與人工審批（`USER_APPROVAL_REQUIRED`）** |
| `config/device_manifest.json` | 實體裝置能力清單，體驗 **Device 模擬器部署與硬體動作權限把關** |
| `memory/past_conversations.json` | 歷史對話樣本，體驗 **MEMORY 資源識別** |
| `sandbox_test/untrusted_script.py` | 外部 Python 腳本，體驗 **`UNTRUSTED_CODE` 安全標記與 `S016` 預設隔離** |
| `sandbox_test/api_key_placeholder.env` | API Key 範例檔（貼入你的 `AIza...` / `sk-...` 即可體驗**自動偵測並僅載入記憶體**） |
| `misc/unknown_binary.dat` | 未知格式檔，體驗 **Safe-by-Default 安全分類至 `unclassified/` 且保留原檔** |

---

## 七步完整體驗流程（直接複製指令即可操作）

### 步驟 1：唯讀探索與安全掃描（不動任何檔案）
```powershell
soul discover "examples/interactive_demo_workspace"
```
👉 觀察輸出表格：系統會自動辨識 `KNOWLEDGE`、`MODEL`、`API`、`MCP_SERVER`、`MEMORY`、重複檔案群組，並將 `untrusted_script.py` 標記為 `UNTRUSTED_CODE`。

---

### 步驟 2：一鍵自適應建立（選擇 AI 角色 or AI Agent）
```powershell
soul open "examples/interactive_demo_workspace"
```
系統發現資料夾內尚無 `.souls`，會立即詢問：
- 選 **`1`（AI 角色）**：依資料夾檔名與文本氛圍（商務提案＋咖啡館營運），**自動隨機生成專屬性格、說話風格、外貌視覺印象與角色 System Prompt**。
- 選 **`2`（AI Agent）**：純任務與工具導向，不生成外貌人設。

同時自動完成：全支援格式轉 Markdown、知識切片索引、Safe-by-Default 安全分類、生成 `main.souls` 與組裝 `.soul_package`！

---

### 步驟 3：檢視並引導式修改 `.souls`
再次執行同一行指令：
```powershell
soul open "examples/interactive_demo_workspace"
```
因為已經有 `main.souls`，會出現互動選單：
- 選 **`2`（引導式修改精靈）**：可修改建角模式（`AUTO / GUIDED / GOAL_DRIVEN`）、任務目標、角色名稱／性格／語言、部署目標，或**一鍵切換純中文 ⇄ 純英文 `.souls` 語法**，儲存前自動通過 LALR(1) 與安全驗證。
- 選 **`1`（運行）**：編譯並執行修改後的 `main.souls`。

---

### 步驟 4：啟動白底純黑科幻線條 Web Studio 網頁對話
```powershell
# 若想接真實模型（擇一）：
# 1. 在終端設環境變數：$env:GEMINI_API_KEY = "AIza..."
# 2. 或直接把金鑰貼進 sandbox_test/api_key_placeholder.env（系統會自動安全載入記憶體）
# 3. 不設金鑰也能直接以離線知識檢索模式體驗！

soul web "examples/interactive_demo_workspace"
```
打開 `http://127.0.0.1:8000/` 試試看：
- 點擊左側「知識索引來源」中的 `ai_workshop_brief.md` 或 `team_metrics.csv` 快速提問。
- 問它：*「台北信義店與台中勤美店的營收和主打 AI 需求差在哪裡？耶加雪菲手沖粉水比是多少？」*
- 觀察下方自動附上的 **來源引用標籤** 與 **SQLite 持久記憶**！

---

### 步驟 5：終端機互動聊天（支援離線預覽）
```powershell
soul chat "examples/interactive_demo_workspace" --offline-preview --ask "星霧咖啡館試點預算上限是多少？"
```

---

### 步驟 6：跨環境部署檢查（本機 / 雲端 / 實體裝置）
```powershell
# 檢查本機、雲端與實體裝置（device_manifest.json）相容性
soul deploy "examples/interactive_demo_workspace/.soul_package" --target local
soul deploy "examples/interactive_demo_workspace/.soul_package" --target cloud --check-only
soul deploy "examples/interactive_demo_workspace/.soul_package" --target device --check-only
```

---

### 步驟 7：安全刪除 Soul 專案（還原成乾淨資料夾，不傷原始檔）
```powershell
soul open "examples/interactive_demo_workspace" --action delete
```
👉 系統只會移除 `main.souls`、`.soul_package/` 等 Soul 產物，所有示範原始檔案 100% 保留完好，你可以隨時重新選 `AI 角色` 或 `AI Agent` 再玩一次！
