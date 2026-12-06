# Soul Loop Soul 0.1 正式語言規格與 EBNF 附錄

**Version:** 0.1.0  
**Project Name:** Soul Loop Soul（自循環降靈）  
**File Extension:** `.souls`  
**Parser Backend:** Lark LALR(1) + Indenter（確定性零衝突文法）

---

## 1. 編譯管線總覽

```text
.souls 原始碼（中文 / 英文 / 中英混合）
        │
        ▼
[1] 詞法正規化層（normalizer.py）
    - 全形引號（「」『』“”）與標點（：＝，、。）正規化（不動字串內文）
    - 保留原始行號對照表（供錯誤精準定位）
    - 確定性中英指令與同義詞規則對齊
        │
        ▼
[2] 嚴格 LALR(1) 語法解析器（grammar.lark + SoulIndenter）
    - 零 Shift/Reduce、零 Reduce/Reduce 衝突
    - 輸出強型別 Pydantic AST（AssignmentNode / BlockNode / CommandNode）
        │
        ▼
[3] Canonical IR 編譯器（parser.py + ir.py）
    - 將中、英文與混寫語法映射至完全一致的標準操作序列（SoulIR）
    - 自動摺疊相鄰修飾子區塊（FORMAT / CREATE / CONFIG / IDENTITY / USE_DISCOVERED 等）
        │
        ▼
[4] 靜態語義與安全檢查器（semantic.py）
    - 驗證輸出格式、Loop 強制終止上限、禁止明文 Secret 硬編碼（S009）
        │
        ▼
[5] Soul Runtime & Resource Orchestrator（runtime/）
    - 15 狀態 Loop 狀態機 + Safe-by-Default 權限邊界執行
```

---

## 2. 正式 EBNF 文法（LALR(1) 左提取版）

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

---

## 3. 中英雙語核心語義映射範例

| 中文語法 | 英文語法 | Canonical IR 操作 |
|---|---|---|
| `探索資料夾「./dir」` / `探索 "./dir"` | `DISCOVER "./dir"` | `{"operation": "DISCOVER", "target": "./dir"}` |
| `識別：` / `自動識別：` | `IDENTIFY:` / `IDENTIFY ALL:` | `{"operation": "IDENTIFY", "targets": [...]}` |
| `分析所有資源的用途及關係。` | `ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.` | `{"operation": "ANALYZE", "mode": "RELATIONSHIPS"}` |
| `建立資源報告。` | `GENERATE RESOURCE REPORT.` | `{"operation": "GENERATE_REPORT", "report_type": "RESOURCE_REPORT"}` |
| `轉換所有支援的文件。` | `CONVERT ALL SUPPORTED DOCUMENTS.` | `{"operation": "CONVERT", "target": "ALL_SUPPORTED", ...}` |
| `將資源分類為：` | `CLASSIFY:` | `{"operation": "ORGANIZE", "categories": [...], "safe_copy_only": true}` |
| `召喚角色 "Aiko"` / `建立角色 "Aiko"` | `CREATE CHARACTER "Aiko"` | `{"operation": "CHARACTER_DEFINE", "name": "Aiko", ...}` |
| `驗證角色設定。` | `VERIFY CHARACTER.` | `{"operation": "VERIFY", "target": "CHARACTER"}` |
| `開啟角色「Aiko」的聊天介面。` | `OPEN CHAT "Aiko"` | `{"operation": "OPEN_CHAT", "target": "Aiko"}` |

---

## 4. 安全與不可妥協紅線（v0.1）

1. **Safe by Default**：所有資源分類與轉換預設僅執行 `READ → ANALYZE → COPY → ORGANIZE → VERIFY`，嚴禁未授權覆蓋、移動或刪除原始檔案。
2. **Secret 隔離保護**：所有轉換後的 Markdown、`resource_report.md`、`soul.manifest.yaml` 與送往 LLM 的內容皆強制執行憑證遮蔽（`[REDACTED:...]`）。
3. **不可信程式碼封鎖**：探索到的 `.py` / `.js` / `.sh` 等可執行碼預設標記為 `UNTRUSTED_CODE`，企圖未授權執行時強制拋出 `S016`。
4. **Loop 強制終止**：所有 `LOOP` 必須具備 `max_cycles`、`max_errors`、`max_seconds`、`max_tokens`、`max_cost_usd` 上限，超限拋出 `S014`。
5. **誠實狀態回報**：啟動聊天介面或模型驗證時，若缺少可用模型連線或必要資源，系統必須明確列出缺件清單，絕不假裝已成功啟動。
