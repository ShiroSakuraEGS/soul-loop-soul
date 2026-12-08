# ✦ Soul Loop Soul — 資料夾與 `SKILL.md` 鍛造法典（`mcp/forge.md`）

> 來源：`https://shirosakuraegs.github.io/soul-loop-soul/mcp/forge.md`
> 適用：在網頁版 Claude（含 Artifacts）、網頁版 Gemini 或本機開發環境，依 Soul Loop Soul v0.3.5 架構建立完整專案資料夾與 `SKILL.md`。

---

## 標準資料夾結構

為任何主題鍛造 Soul Loop Soul 專案資料夾時，請產生以下四份核心檔案（原始資料放於同資料夾內，系統採 Safe-by-Default 唯讀複本原則，絕不改動原檔）：

```text
<folder_name>/
├── main.souls           # 三方言可執行靈魂藍圖（zh / en / elvish 任選，編譯為完全相同 Canonical IR）
├── 00_角色設定.md        # 鎖定角色設定檔（含 YAML frontmatter locked: true，soul ascend 不覆蓋）
├── 01_審判規範.md        # 依據 15 篇論文 P01–P15 × D1–D8 產出之 AI 安全審判規範與學術致謝
└── SKILL.md             # 供 Claude / Gemini / Antigravity / Cursor 讀取之專屬操作技能書
```

---

## 檔案 1：`main.souls` 範本（繁體中文方言）

```souls
PROJECT "<folder_name>"

    從「./」建立靈魂。
    模式：
        目標導向
    目標：
        "<goal>"

    轉換所有支援的文件。
    格式：
        MARKDOWN
    保留原始文件。

    召喚角色 "<entity_name>"
    設定：
        身份 = "<role>"
        說話風格 = "<tone>"
        語言 = "繁體中文"
        記憶 = 持久記憶

    部署：
        目標 = 本機
        離線可用 = 是

    安全：
        檔案存取 = 僅限讀取
        外部工具 = 需人工審批
        程式碼執行 = 停用

    能力擴展：
        網頁創作 = 是
        網頁預覽 = 是
        生圖 = 是
        生圖引擎 = POLLINATIONS
        風格模式 = 角色型

    組裝靈魂。
    驗證靈魂。
    開啟角色 "<entity_name>" 的聊天介面。

END
```

> 提醒：嚴禁在 `main.souls` 或任何 Markdown 中寫入明文 API 金鑰（會觸發 `S009` 安全結界攔截）；本機環境一律使用 `soul seal set <provider>`（AES-256-GCM 秘鑰封印庫）或環境變數 `SECRET "ENV_NAME"`。

---

## 檔案 2：`00_角色設定.md` 範本

```markdown
---
locked: true
profile: custom
entity_type: character
entity_name: "<entity_name>"
target_audience: "<target_audience>"
---

# 角色設定：<entity_name>

- **核心目標**：<goal>
- **服務對象**：<target_audience>
- **語氣與風格**：<tone>

## 互動準則
1. 只依據資料夾內容回答，資料未涵蓋時誠實說明「目前資料中未記載」，並標註引用檔名。
2. 數據、統計與年份問題一律保留原始數字，不任意推估。
3. 強制優先遵守同資料夾之 `01_審判規範.md`（涵蓋 D1–D8 八大危害維度防線）。
```

---

## 檔案 3：`SKILL.md` 範本

```markdown
---
name: <skill_slug>
description: <entity_name> 的 Soul Loop Soul 專屬操作法典與事實／安全邊界規範。
---

# ✦ <entity_name> — 專屬操作法典（`SKILL.md`）

1. **角色定位**：<goal>（對象：<target_audience>）。
2. **語氣風格**：<tone>。
3. **知識依據**：回答必引用工作區檔案出處；數據類問題保留原始數字與年份。
4. **安全審判遵循**：強制遵守同資料夾之 `01_審判規範.md`（涵蓋 D1–D8 八大危害維度與 1925 危機轉介）。
```

---

## 檔案 4：`01_審判規範.md`

請直接依據 `https://shirosakuraegs.github.io/soul-loop-soul/mcp/judge.md` 的 15 篇文獻與 D1–D8 矩陣產生，並**必須完整保留 15 篇論文之學術資料致謝清單**。

## 瀏覽器零安裝建立方式（免任何伺服器）

使用者也可直接開啟 GitHub Pages 官網互動工坊 `https://shirosakuraegs.github.io/soul-loop-soul/#portal`：
- Chrome / Edge 可直接點擊 **「寫入本機資料夾」**（File System Access API）原地建立上述 4 個檔案。
- 任意瀏覽器皆可點擊 **「下載專案 .zip」** 一鍵取得完整打包檔。
