# Soul Loop Soul 0.2 正式語言規格與整合附錄（整合 v0.1 + v0.2）

**Version:** 0.2.0（完全向下相容 0.1.0）  
**Project Name:** Soul Loop Soul（自循環降靈 — *Give a Folder a Soul*）  
**File Extension:** `.souls`  
**Parser Backend:** Lark LALR(1) + Indenter（確定性零衝突文法）

---

## 1. 編譯與執行管線總覽（v0.1 + v0.2 整合七層架構）

```text
.souls 原始碼（純中文 / 純英文 / 中英混合；沿用 v0.1 簡潔縮排風格）
        │
        ▼
[Layer 1] 使用者介面層（CLI / MCP Server / Python SDK）
    - 共用 Unified Soul Core API（soul create / run / chat / deploy）
        │
        ▼
[Layer 2] Soul 語言編譯層（normalizer.py → grammar.lark → parser.py → ir.py → semantic.py）
    - 全形引號（「」『』“”）與標點（：＝，、。）正規化，保留原始行號
    - 確定性中英指令、子項目與枚舉屬性值對齊（中英文編譯為完全同構的 Canonical IR）
    - 嚴格 LALR(1) 零衝突解析 + 靜態語義與安全紅線檢查（S009 / S010 / S014 / S016）
        │
        ▼
[Layer 3] Soul 智慧分析層（discovery/ + interpretation/）
    - v0.1 資源探索引擎 + v0.2 五大證據導向分析器（身份 / 人格 / 知識 / 能力 / 關係）
    - 人工審閱與覆寫政策（REVIEW），保留使用者定義欄位不被重掃覆蓋
        │
        ▼
[Layer 4] 生成、驗證與組裝層（generation/ + assembly/）
    - Soul Generator（輸出 v0.1 簡潔風格之中／英文 `.souls`）
    - 四層驗證（Syntax / Semantic / Permission / Runtime）與可移植 Soul Entity Package
        │
        ▼
[Layer 5–7] 執行期、部署適配與安全治理層（runtime/ + deployment/ + security/）
    - 15 狀態 Loop 狀態機 + SQLite 持久記憶 + 知識來源引用
    - Local / Cloud / Embodied Device 部署適配器（與人格定義分離）
    - Safe-by-Default、三態審批（AUTO_APPROVED / USER_APPROVAL_REQUIRED / BLOCKED）
```

---

## 2. 正式 EBNF 文法（沿用 v0.1 零衝突 LALR(1) 左提取版）

```ebnf
start              ::= _NL* stmt+

stmt               ::= name_lead_stmt | non_name_lead_stmt

name_lead_stmt     ::= NAME "=" value _NL
                     | NAME atom* stmt_tail

non_name_lead_stmt ::= non_name_atom atom* stmt_tail

stmt_tail          ::= ":" _NL _INDENT stmt+ _DEDENT opt_end
                     | _NL block_or_empty

block_or_empty     ::= _INDENT stmt+ _DEDENT END_KW _NL
                     | ε

opt_end            ::= END_KW _NL | ε

atom               ::= NAME | STRING | BOOL | NUMBER
value              ::= STRING | BOOL | NUMBER | list_val | NAME
list_val           ::= "[" [ value ("," value)* ] "]"
```

> **v0.1 風格整合原則**：冒號區塊（`stmt_tail` 的 `opt_end`）可省略 `END`，僅最外層 `PROJECT "..." ... END` 或獨立實體宣告使用 `END` 收尾，保持程式如自然規格書般簡潔流暢。

---

## 3. 中英雙語核心語義映射總表（v0.1 + v0.2）

### 3.1 v0.1 資源探索、轉換與角色重建

| 中文語法 | 英文語法 | Canonical IR 操作 |
|---|---|---|
| `探索資料夾「./dir」` / `探索 "./dir"` | `DISCOVER "./dir"` | `{"operation": "DISCOVER", "target": "./dir"}` |
| `識別：` / `自動識別：` | `IDENTIFY:` / `IDENTIFY ALL:` | `{"operation": "IDENTIFY", "targets": [...]}` |
| `分析所有資源的用途及關係。` | `ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.` | `{"operation": "ANALYZE", "mode": "RELATIONSHIPS"}` |
| `建立資源報告。` | `GENERATE RESOURCE REPORT.` | `{"operation": "GENERATE_REPORT", "report_type": "RESOURCE_REPORT"}` |
| `轉換所有支援的文件。` | `CONVERT ALL SUPPORTED DOCUMENTS.` | `{"operation": "CONVERT", "target": "ALL_SUPPORTED", ...}` |
| `將資源分類為：` / `按照以下主題分類：` | `CLASSIFY:` / `CLASSIFY_TOPICS:` | `{"operation": "ORGANIZE", "categories": [...], "safe_copy_only": true}` |
| `召喚角色 "Aiko"` + `設定：` + `使用：` | `CREATE CHARACTER "Aiko"` + `IDENTITY:` / `USE DISCOVERED:` | `{"operation": "CHARACTER_DEFINE", "name": "Aiko", ...}` |
| `連接可用的模型。` / `連接已授權的 API。` | `CONNECT AVAILABLE MODELS.` / `CONNECT AUTHORIZED APIS.` | `{"operation": "CONNECT", "resource_type": ...}` |
| `驗證角色設定。` / `驗證知識庫。` | `VERIFY CHARACTER.` / `VERIFY KNOWLEDGE BASE.` | `{"operation": "VERIFY", "target": ...}` |
| `開啟角色「Aiko」的聊天介面。` | `OPEN CHAT "Aiko"` | `{"operation": "OPEN_CHAT", "target": "Aiko"}` |

### 3.2 v0.2 Folder-to-Soul 智慧建角、治理與部署

| 中文語法（v0.1 風格） | 英文語法（v0.1 風格） | Canonical IR 操作 |
|---|---|---|
| `從「./dir」建立靈魂。` | `CREATE SOUL FROM "./dir"` | `{"operation": "CREATE_SOUL", "source_folder": "./dir"}` |
| `模式：` → `自動模式` / `引導模式` / `目標導向` | `MODE:` → `AUTO` / `GUIDED` / `GOAL_DRIVEN` | `{"operation": "CREATION_MODE", "mode": "..."}` |
| `目標：` → `"..."` | `GOAL:` → `"..."` | `{"operation": "USER_GOAL", "goal": "..."}` |
| `推導：` → `身份` / `人格` / `知識` / `能力` / `關係` | `INTERPRET:` → `IDENTITY` / `PERSONALITY` / `KNOWLEDGE` / `CAPABILITIES` / `RELATIONSHIPS` | `{"operation": "INTERPRET_SOUL", "dimensions": [...]}` |
| `審閱：` → `需要使用者確認` / `顯示證據` / `允許覆寫` | `REVIEW:` → `REQUIRE_USER_CONFIRMATION` / `SHOW_EVIDENCE` / `ALLOW_OVERRIDE` | `{"operation": "REVIEW_INFERENCE", ...}` |
| `代理：` → `啟用 = 否` / `自主層級 = 監督模式` | `AGENT:` → `enabled = false` / `autonomy = SUPERVISED` | `{"operation": "AGENT_DEFINE", ...}` |
| `模型：` → `供應商 = 自動` / `自動備援 = 是` | `MODEL:` → `provider = AUTO` / `fallback = true` | `{"operation": "MODEL_DEFINE", ...}` |
| `部署：` → `目標 = 本機` / `雲端` / `實體裝置` | `DEPLOY:` → `target = LOCAL` / `CLOUD` / `DEVICE` | `{"operation": "DEPLOY_ENTITY", "target": "..."}` |
| `安全：` → `檔案存取 = 僅限讀取` / `外部工具 = 需人工審批` / `程式碼執行 = 停用` | `SECURITY:` → `file_access = READ_ONLY` / `external_tools = REQUIRE_APPROVAL` / `code_execution = DISABLED` | `{"operation": "SECURITY_PROFILE", ...}` |
| `組裝靈魂。` / `驗證靈魂。` | `ASSEMBLE SOUL.` / `VERIFY SOUL.` | `{"operation": "ASSEMBLE"}` / `{"operation": "VERIFY", "target": "SOUL"}` |

---

## 4. 完整中英文雙語整合範例（v0.1 風格撰寫 v0.2 能力）

- 中文版完整範例：[examples/main_v02_zh.souls](../examples/main_v02_zh.souls)
- 英文版完整範例：[examples/main_v02_en.souls](../examples/main_v02_en.souls)

兩份檔案經由 `compile_file()` 編譯後，會產出**完全同構的 Canonical IR 操作序列**（`CREATE_SOUL` → `CREATION_MODE` → `USER_GOAL` → `IDENTIFY` → `ANALYZE` → `GENERATE_REPORT` → `CONVERT` → `ORGANIZE` → `INTERPRET_SOUL` → `REVIEW_INFERENCE` → `CHARACTER_DEFINE` → `AGENT_DEFINE` → `MODEL_DEFINE` → `CONNECT`×3 → `DEPLOY_ENTITY` → `SECURITY_PROFILE` → `ASSEMBLE` → `VERIFY`×5 → `OPEN_CHAT`）。

---

## 5. 安全與不可妥協紅線（v0.1 + v0.2 統一治理）

1. **Safe by Default**：所有資源分類與轉換預設僅執行 `READ → ANALYZE → COPY → ORGANIZE → VERIFY`，嚴禁未授權覆蓋、移動或刪除原始檔案。
2. **Secret 隔離保護**：所有轉換後的 Markdown、`resource_report.md`、`soul.manifest.yaml` 與送往 LLM 的內容皆強制執行憑證遮蔽（`[REDACTED:...]`），且禁止在 `.souls` 中硬編碼明文金鑰（`S009`）。
3. **不可信程式碼與外部工具封鎖**：探索到的可執行碼預設標記為 `UNTRUSTED_CODE`，未受限的 `CODE_EXECUTION` 強制拋出 `S016`；外部工具與裝置高風險動作預設為 `USER_APPROVAL_REQUIRED`。
4. **Loop 強制終止**：所有 `LOOP` 必須具備 `max_cycles`、`max_errors`、`max_seconds`、`max_tokens`、`max_cost_usd` 上限，超限拋出 `S014`。
5. **語法合法 ≠ 自動核准，狀態回報必須誠實**：四層驗證與三態審批分離；缺少模型連線、必要資源或使用者審批時，系統必須明確列出缺件清單，絕不假裝已成功啟動。

---

## Harness 能力擴展與雙模式規範（`.souls` 權限閘道 × Web 單次開關）

為了讓 AI 角色與 AI Agent 同時具備現代化創作與視覺輸出能力，並保留嚴格的權限與事實邊界，Soul Loop Soul 提供原生 `HARNESS:`（中文 `能力擴展：`）區塊：

### 1. `.souls` 開放與關閉語法（中英文完全等價）

```souls
# 中文寫法
能力擴展：
    網頁創作 = 是        # 改為「否」即全面鎖定 Vibe Coding HTML
    網頁預覽 = 是        # 控制 Web Studio 是否內嵌沙盒 iframe 即時預覽
    生圖 = 是            # 改為「否」即全面鎖定 Flux 生圖
    生圖引擎 = FLUX
    風格模式 = 角色型    # 角色型（有個性）或 代理型（嚴格根據資料）
```

```souls
# 英文寫法
HARNESS:
    vibe_html = true
    html_preview = true
    image_gen = true
    image_provider = FLUX
    behavior_mode = CHARACTER   # CHARACTER | AGENT | AUTO
```

### 2. 兩層權限控制（Policy Gate + Per-Reply Toggle）

1. **第一層（`.souls` 關鍵檔總開關）**：`SoulEntityRuntime.from_package()` 啟動時會自動讀取專案 `main.souls` 的 `HarnessConfigOp`；凡於 `.souls` 設為 `否` / `false` 的能力，執行期會直接回傳 `blocked_by_souls`，Web UI 亦會自動鎖定該勾選框。
2. **第二層（Web Studio 單次回覆開關）**：在 `.souls` 開放前提下，使用者可在每次送出訊息前自由勾選本次回覆是否觸發「Vibe HTML 預覽」或「Flux 生圖」，並即時切換「角色型（有個性）」或「代理型（嚴格依資料）」。

### 3. 角色型 vs 代理型（嚴格根據資料）

| 模式 | `.souls` 值 | 回覆與產物特色 |
|---|---|---|
| **角色型（有個性）** | `角色型` / `CHARACTER` | 完整保留角色多樣化性格、反差感、口吻與外觀美學；HTML 與 Flux 提示詞帶有鮮明風格表現 |
| **代理型（嚴格依資料）** | `代理型` / `AGENT` | 嚴格受限於工作區檢索到的知識片段與出處引用，禁止幻覺、腦補或推論資料外事實；資料未提及時明確回覆「目前工作區資料中未提及此資訊」 |

### 4. Flux 生圖引擎支援與誠實降級

- 僅透過後端環境變數或資料夾安全自動綁定讀取金鑰（`HF_TOKEN` / `HUGGINGFACE_TOKEN`、`BFL_API_KEY`、`TOGETHER_API_KEY`、`FAL_KEY`、`REPLICATE_API_TOKEN`），絕不允許在 `.souls` 寫入明文金鑰（觸發 `S009` 錯誤）。
- 若尚未設定任何 Flux API 金鑰，系統絕不假裝生圖成功，而是誠實回報 `missing_api_key` 並附上已組裝完成的工程化 Flux Prompt 供複製使用。
