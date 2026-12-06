# Soul Loop Soul v0.2 語言與架構規格書（SPEC_0.2）

> **Give a Folder a Soul.**  
> 任何資料夾，都可以成為一個 AI 個體的起點。

## 1. 定位與目標
Soul Loop Soul v0.2（Folder-to-Soul）以 AI Character 與 AI Agent 為核心，在完全向下相容 v0.1 語法的前提下，建立從「資料夾探索 → 證據導向人格與能力推導 → 使用者審閱覆寫 → `.souls` 生成 → 四層驗證與審批 → 可移植 Soul Entity 組裝 → 本機／雲端／實體裝置部署」的完整端到端流程。

## 2. 七層系統架構
1. **Layer 1 — User Interface**：CLI (`soul create/run/chat/deploy`)、MCP Server (`soul-mcp`)、Python SDK、未來 Web / Desktop UI（全部共用 Unified Soul Core API）。
2. **Layer 2 — Soul Language**：Normalizer、Lark LALR(1) Parser、AST、Semantic Checker、Canonical IR。
3. **Layer 3 — Soul Intelligence**：Discovery Engine + 五大 Evidence-Based 分析器（Identity / Personality / Knowledge / Capability / Relationship）。
4. **Layer 4 — Soul Generation & Assembly**：Soul Generator、Four-Layer Validator、Soul Entity Package Builder。
5. **Layer 5 — Soul Runtime**：Entity Lifecycle、Structured Personality Renderer、Knowledge Retrieval、Session & SQLite Persistent Memory。
6. **Layer 6 — Deployment Adapters**：Local Adapter、Cloud Adapter、Embodied Device Adapter（v0.2 含 Simulator）。
7. **Layer 7 — Security, Observability & Governance**：PermissionProfile、三態審批（`AUTO_APPROVED` / `USER_APPROVAL_REQUIRED` / `BLOCKED`）、Secret Redaction、Prompt Injection 防護與 Loop 強制上限。

## 3. v0.2 新增語言關鍵字與範例

```text
PROJECT "My_First_Soul"

    CREATE SOUL FROM "./my_project"

    MODE:
        GOAL_DRIVEN
    END

    GOAL:
        "建立一個熟悉香港文學的 AI 研究員"
    END

    INTERPRET:
        IDENTITY
        PERSONALITY
        KNOWLEDGE
        CAPABILITIES
        RELATIONSHIPS
    END

    REVIEW:
        REQUIRE_USER_CONFIRMATION
        SHOW_EVIDENCE
        ALLOW_OVERRIDE
    END

    CHARACTER:
        PERSONALITY = AUTO
        SPEAKING_STYLE = AUTO
        MEMORY = PERSISTENT
    END

    AGENT:
        ENABLE = TRUE
        AUTONOMY = SUPERVISED
    END

    MODEL:
        PROVIDER = AUTO
        FALLBACK = TRUE
    END

    DEPLOY:
        TARGET = LOCAL
    END

    SECURITY:
        FILE_ACCESS = READ_ONLY
        EXTERNAL_TOOLS = REQUIRE_APPROVAL
        CODE_EXECUTION = DISABLED
    END

    ASSEMBLE SOUL
    VERIFY SOUL
    OPEN CHAT

END
```

支援對應的繁體中文表面語法（如 `從「./my_project」建立靈魂`、`模式：`、`目標：`、`推導：`、`審閱：`、`部署：`、`安全：`、`組裝靈魂`、`驗證靈魂`），且中英文編譯後皆對應同一套 Canonical IR。
