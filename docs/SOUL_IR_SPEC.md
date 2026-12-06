# Soul Loop Soul — Canonical IR 正式規格（SOUL_IR_SPEC）

所有中文、英文與中英混合 `.souls` 原始碼，經由詞法正規化與零衝突 LALR(1) 解析器編譯後，皆統一映射為確定性 `SoulIR`（版本 `0.2.0`）。

## 1. v0.1 既有核心 IR 操作節點
- `DISCOVER`、`IDENTIFY`、`ANALYZE`、`GENERATE_REPORT`
- `CONVERT`、`ORGANIZE`
- `CHARACTER_DEFINE`、`AGENT_DEFINE`、`MODEL_DEFINE`、`MEMORY_DEFINE`、`KNOWLEDGE_DEFINE`
- `CONNECT`、`RESOURCE_CONFIG`、`ASSEMBLE`、`VERIFY`、`LOOP`、`OPEN_CHAT`、`CONTROL`

## 2. v0.2 Folder-to-Soul 新增 IR 操作節點
| IR Operation | 對應 `.souls` 語法 | 主要欄位 |
|---|---|---|
| `CREATE_SOUL` | `CREATE SOUL FROM "./dir"` / `從「./dir」建立靈魂` | `source_folder`, `mode`, `user_goal`, `interpret_targets`, `review_policy` |
| `CREATION_MODE` | `MODE: AUTO \| GUIDED \| GOAL_DRIVEN END` | `mode` |
| `USER_GOAL` | `GOAL: "..." END` | `goal` |
| `INTERPRET_SOUL` | `INTERPRET: IDENTITY PERSONALITY ... END` | `dimensions` (`IDENTITY`, `PERSONALITY`, `KNOWLEDGE`, `CAPABILITIES`, `RELATIONSHIPS`) |
| `REVIEW_INFERENCE` | `REVIEW: REQUIRE_USER_CONFIRMATION SHOW_EVIDENCE ... END` | `require_user_confirmation`, `show_evidence`, `allow_override` |
| `DEPLOY_ENTITY` | `DEPLOY: TARGET = LOCAL \| CLOUD \| DEVICE END` | `target`, `options` |
| `SECURITY_PROFILE` | `SECURITY: FILE_ACCESS = READ_ONLY ... END` | `file_access`, `external_tools`, `code_execution` |
| `ASSEMBLE` (`SOUL`) | `ASSEMBLE SOUL` / `組裝靈魂` | `target_type="SOUL"` |
| `VERIFY` (`SOUL`) | `VERIFY SOUL` / `驗證靈魂` | `target="SOUL"` |

完整 JSON Schema 可透過 `SoulIR.model_json_schema()` 或 MCP Resource `soul://spec/ir-schema` 即時讀取。
