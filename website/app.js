/**
 * Soul Loop Soul（自循環降靈）官方介紹網頁互動控制器
 * 功能：
 * 1. 中／英／混寫／進階實體 .souls 語法即時高亮與 Canonical IR 對照切換
 * 2. 九階段自循環核心管線互動與自動輪播
 * 3. src/soul_lang/ 專案原始碼八大核心模組深度導覽
 * 4. S001–S016 標準錯誤碼表與四種安裝方式一鍵複製
 */

"use strict";

// ---------------------------------------------------------------------------
// 1. 雙語範例與真實編譯 Canonical IR 資料
// ---------------------------------------------------------------------------
const CODE_EXAMPLES = {
  zh: {
    filename: "examples/main_zh.souls",
    badge: "Mode A（中文）與 Mode B（英文）編譯出完全一致的 15 步 Canonical IR",
    source: `PROJECT "My_AI_Character"

    # 1. 探索所有資源
    探索 "./sample_ai_project"

    識別：
        所有語言模型
        所有 API
        所有 MCP Server
        所有 System Prompt
        所有角色設定
        所有知識文件
        所有記憶資料

    # 2. 理解與報告
    分析所有資源的用途及關係。
    建立資源報告。

    # 3. 自動轉換為 AI-Readable Markdown
    轉換所有支援的文件。
    格式：
        MARKDOWN
    建立：
        文件索引
        知識庫
        Metadata
    保留原始文件。

    # 4. Safe-by-Default 安全分類整理
    將資源分類為：
        SYSTEM_PROMPT
        MODEL
        API
        MCP
        CHARACTER
        KNOWLEDGE
        MEMORY
        TOOLS
    未能識別的資源放入：
        "./unclassified"

    # 5. 重建 AI 角色與驗證
    召喚角色 "Aiko"
    設定：
        身份 = "AI Virtual Character"
        性格 = "溫柔、好奇、偶爾毒舌"
        語言 = "繁體中文"
    使用：
        已識別的 System Prompt
        已識別的語言模型
        已識別的知識庫
        已識別的記憶

    連接可用的模型。
    連接已授權的 API。
    連接已授權的 MCP Server。

    驗證角色設定。
    驗證模型連接。
    驗證知識庫。
    驗證工具權限。

    開啟角色 "Aiko" 的聊天介面。

END`,
    ir: {
      ir_version: "0.1.0",
      source_name: "examples/main_zh.souls",
      project_name: "My_AI_Character",
      operations_count: 15,
      operations: [
        { operation: "DISCOVER", target: "./sample_ai_project" },
        {
          operation: "IDENTIFY",
          targets: [
            "LANGUAGE_MODEL",
            "API",
            "MCP_SERVER",
            "SYSTEM_PROMPT",
            "CHARACTER_PROFILE",
            "KNOWLEDGE",
            "MEMORY",
          ],
        },
        { operation: "ANALYZE", mode: "RELATIONSHIPS" },
        { operation: "GENERATE_REPORT", report_type: "RESOURCE_REPORT" },
        {
          operation: "CONVERT",
          target: "ALL_SUPPORTED",
          output_format: "MARKDOWN",
          create_artifacts: ["DOCUMENT_INDEX", "KNOWLEDGE_BASE", "METADATA"],
          preserve_original: true,
        },
        {
          operation: "ORGANIZE",
          categories: ["SYSTEM_PROMPT", "MODEL", "API", "MCP_SERVER", "CHARACTER", "KNOWLEDGE", "MEMORY", "TOOLS"],
          unknown_target: "./unclassified",
          safe_copy_only: true,
        },
        {
          operation: "CHARACTER_DEFINE",
          name: "Aiko",
          identity: { type: "AI Virtual Character", language: "繁體中文" },
          personality: { traits: ["溫柔", "好奇", "偶爾毒舌"] },
          use_discovered: ["SYSTEM_PROMPT", "MODEL", "KNOWLEDGE", "MEMORY"],
        },
        { operation: "CONNECT", resource_type: "MODELS" },
        { operation: "CONNECT", resource_type: "APIS" },
        { operation: "CONNECT", resource_type: "MCP_SERVERS" },
        { operation: "VERIFY", target: "CHARACTER" },
        { operation: "VERIFY", target: "MODEL_CONNECTION" },
        { operation: "VERIFY", target: "KNOWLEDGE_BASE" },
        { operation: "VERIFY", target: "TOOL_PERMISSIONS" },
        { operation: "OPEN_CHAT", target: "Aiko", mode: "CHARACTER" },
      ],
    },
    runtimeLog: `$ soul run examples/main_zh.souls --offline

╭─────────────── Soul Loop Soul Runtime ───────────────╮
│ 專案：My_AI_Character                                │
│ 最終狀態：READY                                      │
│ 輸出目錄：.../soul_output/My_AI_Character            │
╰──────────────────────────────────────────────────────╯

  01. 探索完成 sample_ai_project：共掃描 12 個檔案。
  02. 識別目標：LANGUAGE_MODEL, API, MCP_SERVER, SYSTEM_PROMPT...
  03. 完成資源用途與關聯分析：建立 11 條關聯邊，偵測重複檔案 1 組。
  04. 已產出資源報告：reports/resource_report.md
  05. 資料轉換完成：成功 10 份、跳過 2 份、失敗 0 份（原檔保留）。
  06. 安全分類整理完成（Safe Copy & Verify）：12/12 驗證通過，
      unclassified/ 歸入 1 項，憑證隔離保護 1 項。
  07. 已組裝 AI 角色 Aiko → assembled/characters/aiko.json
  08. 驗證 CHARACTER：[PASS] 已連結 system_prompt.md
  09. 驗證 KNOWLEDGE_BASE：[PASS] 已建立 document_index.json
  10. 驗證 TOOL_PERMISSIONS：[PASS] 已保護 1 份外部程式碼檔不被執行
  11. 驗證 MODEL_CONNECTION：[MISSING] 目前為離線模式
  12. 依規格書 13.6 原則，誠實回報缺少模型連線，不假裝啟動對話。`,
  },

  en: {
    filename: "examples/main_en.souls",
    badge: "Mode B（英文）與 Mode A（中文）編譯出完全一致的 15 步 Canonical IR",
    source: `PROJECT "My_AI_Character"

    # 1. Discover Resources
    DISCOVER "./sample_ai_project"

    IDENTIFY ALL:
        LANGUAGE_MODELS
        APIS
        MCP_SERVERS
        SYSTEM_PROMPTS
        CHARACTER_PROFILES
        KNOWLEDGE_FILES
        MEMORY_DATA

    # 2. Understand & Report
    ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.
    GENERATE RESOURCE REPORT.

    # 3. Transform Data
    CONVERT ALL SUPPORTED DOCUMENTS.
    FORMAT:
        MARKDOWN
    CREATE:
        DOCUMENT_INDEX
        KNOWLEDGE_BASE
        METADATA
    PRESERVE ORIGINAL FILES.

    # 4. Safe Organize Resources
    CLASSIFY:
        SYSTEM_PROMPT
        MODEL
        API
        MCP
        CHARACTER
        KNOWLEDGE
        MEMORY
        TOOLS
    MOVE UNKNOWN RESOURCES TO:
        "./unclassified"

    # 5. Assemble Character & Verify
    CREATE CHARACTER "Aiko"
    IDENTITY:
        type = "AI Virtual Character"
    PERSONALITY:
        traits = ["Gentle", "Curious", "Playful"]
    LANGUAGE:
        "Traditional Chinese"
    USE DISCOVERED:
        SYSTEM_PROMPT
        MODEL
        KNOWLEDGE
        MEMORY

    CONNECT AVAILABLE MODELS.
    CONNECT AUTHORIZED APIS.
    CONNECT AUTHORIZED MCP SERVERS.

    VERIFY CHARACTER.
    VERIFY MODEL CONNECTION.
    VERIFY KNOWLEDGE BASE.
    VERIFY TOOL PERMISSIONS.

    OPEN CHAT "Aiko"

END`,
    ir: {
      ir_version: "0.1.0",
      source_name: "examples/main_en.souls",
      project_name: "My_AI_Character",
      operations_count: 15,
      warnings: [
        "第 48 行：偵測到 MOVE UNKNOWN RESOURCES TO:；依 Safe-by-Default 原則，執行期將以安全複製（COPY）與索引處理，不移動原檔。",
      ],
      operations: [
        { operation: "DISCOVER", target: "./sample_ai_project" },
        {
          operation: "IDENTIFY",
          targets: [
            "LANGUAGE_MODEL",
            "API",
            "MCP_SERVER",
            "SYSTEM_PROMPT",
            "CHARACTER_PROFILE",
            "KNOWLEDGE",
            "MEMORY",
          ],
        },
        { operation: "ANALYZE", mode: "RELATIONSHIPS" },
        { operation: "GENERATE_REPORT", report_type: "RESOURCE_REPORT" },
        {
          operation: "CONVERT",
          target: "ALL_SUPPORTED",
          output_format: "MARKDOWN",
          create_artifacts: ["DOCUMENT_INDEX", "KNOWLEDGE_BASE", "METADATA"],
          preserve_original: true,
        },
        {
          operation: "ORGANIZE",
          categories: ["SYSTEM_PROMPT", "MODEL", "API", "MCP_SERVER", "CHARACTER", "KNOWLEDGE", "MEMORY", "TOOLS"],
          unknown_target: "./unclassified",
          safe_copy_only: true,
        },
        {
          operation: "CHARACTER_DEFINE",
          name: "Aiko",
          identity: { type: "AI Virtual Character", language: "Traditional Chinese" },
          personality: { traits: ["Gentle", "Curious", "Playful"] },
          use_discovered: ["SYSTEM_PROMPT", "MODEL", "KNOWLEDGE", "MEMORY"],
        },
        { operation: "CONNECT", resource_type: "MODELS" },
        { operation: "CONNECT", resource_type: "APIS" },
        { operation: "CONNECT", resource_type: "MCP_SERVERS" },
        { operation: "VERIFY", target: "CHARACTER" },
        { operation: "VERIFY", target: "MODEL_CONNECTION" },
        { operation: "VERIFY", target: "KNOWLEDGE_BASE" },
        { operation: "VERIFY", target: "TOOL_PERMISSIONS" },
        { operation: "OPEN_CHAT", target: "Aiko", mode: "CHARACTER" },
      ],
    },
    runtimeLog: `$ soul run examples/main_en.souls --offline

[Safe-by-Default 提醒]
  偵測到 MOVE UNKNOWN RESOURCES TO: -> 已自動安全降級為 COPY + 索引，
  確保原始檔案 100% 不會遺失或遭到更動。

  01. DISCOVER ./sample_ai_project -> 12 files scanned
  02. CONVERT ALL_SUPPORTED -> 10 Markdown + Metadata + Index generated
  03. ORGANIZE -> Safe Copy & SHA-256 verified (12/12)
  04. CHARACTER_DEFINE "Aiko" -> assembled/characters/aiko.json
  05. OPEN_CHAT "Aiko" -> Waiting for available LLM provider`,
  },

  mixed: {
    filename: "examples/main_mixed.souls",
    badge: "Mode C：同一份程式可自由混用中文指令、英文區塊與全形標點",
    source: `# Soul Loop Soul 0.1 中英混合語法範例（規格書第 4.2 節 Mode C）

探索 "./sample_ai_project"

IDENTIFY:
    SYSTEM_PROMPT
    MODEL
    API
    MCP

建立角色 "Aiko"

設定：
    personality = "Curious and gentle"
    language = "Traditional Chinese"

開始互動。`,
    ir: {
      ir_version: "0.1.0",
      source_name: "examples/main_mixed.souls",
      project_name: null,
      operations_count: 4,
      operations: [
        { operation: "DISCOVER", target: "./sample_ai_project" },
        { operation: "IDENTIFY", targets: ["SYSTEM_PROMPT", "MODEL", "API", "MCP_SERVER"] },
        {
          operation: "CHARACTER_DEFINE",
          name: "Aiko",
          identity: { language: "Traditional Chinese" },
          personality: { traits: ["Curious and gentle"], description: "Curious and gentle" },
          language: "Traditional Chinese",
        },
        { operation: "OPEN_CHAT", target: "DEFAULT", mode: "CHARACTER" },
      ],
    },
    runtimeLog: `$ soul parse examples/main_mixed.souls

┌───┬────────┬──────────────────┬──────────────────────────────────────┐
│ # │ 原行號 │ Operation        │ 關鍵參數                             │
├───┼────────┼──────────────────┼──────────────────────────────────────┤
│ 1 │      3 │ DISCOVER         │ target=./sample_ai_project           │
│ 2 │      5 │ IDENTIFY         │ targets=['SYSTEM_PROMPT', 'MODEL'...]│
│ 3 │     11 │ CHARACTER_DEFINE │ name=Aiko, language=Traditional Chin.│
│ 4 │     17 │ OPEN_CHAT        │ target=DEFAULT, mode=CHARACTER       │
└───┴────────┴──────────────────┴──────────────────────────────────────┘`,
  },

  entities: {
    filename: "examples/multi_agent_and_loop.souls",
    badge: "支援多 Agent 協作工作流、Secret 隔離、MCP 權限、資源策略與安全 Loop",
    source: `AGENT "Research_Team"
    MEMBER:
        Researcher
        Analyst
        Reviewer

    WORKFLOW:
        Researcher:
            SEARCH
        Analyst:
            ANALYZE
        Reviewer:
            VERIFY

    OUTPUT:
        "./reports/final_report.md"
END

CONNECT API "Research_API"
    ENDPOINT:
        "https://api.example.com"
    AUTH:
        SECRET "RESEARCH_API_KEY"
    METHOD:
        REST
END

CONNECT MCP "Research_Server"
    SOURCE:
        "./mcp/research_server"
    PERMISSIONS:
        tools = "APPROVAL_REQUIRED"
        resources = "READ_ONLY"
END

RESOURCE:
    CPU:
        AUTO
    GPU:
        AUTO
    MEMORY:
        MAX = "8GB"
    STRATEGY:
        LOCAL_FIRST
END

LOOP:
    DISCOVER "./sample_ai_project"
    GENERATE:
        RESOURCE_REPORT
END`,
    ir: {
      ir_version: "0.1.0",
      source_name: "examples/multi_agent_and_loop.souls",
      operations_count: 5,
      operations: [
        {
          operation: "AGENT_DEFINE",
          name: "Research_Team",
          members: ["Researcher", "Analyst", "Reviewer"],
          workflow: { Researcher: ["SEARCH"], Analyst: ["ANALYZE"], Reviewer: ["VERIFY"] },
          output: "./reports/final_report.md",
        },
        {
          operation: "CONNECT",
          resource_type: "API",
          name: "Research_API",
          endpoint: "https://api.example.com",
          auth_secret: "RESEARCH_API_KEY",
          method: "REST",
        },
        {
          operation: "CONNECT",
          resource_type: "MCP",
          name: "Research_Server",
          source: "./mcp/research_server",
          permissions: { tools: "APPROVAL_REQUIRED", resources: "READ_ONLY" },
        },
        {
          operation: "RESOURCE_CONFIG",
          cpu: "AUTO",
          gpu: "AUTO",
          memory_max: "8GB",
          strategy: "LOCAL_FIRST",
        },
        {
          operation: "LOOP",
          max_cycles: 1,
          max_errors: 3,
          operations: [
            { operation: "DISCOVER", target: "./sample_ai_project" },
            { operation: "GENERATE_REPORT", report_type: "RESOURCE_REPORT" },
          ],
        },
      ],
    },
    runtimeLog: `$ soul assemble multi_agent_and_loop.souls --offline

✔ 靜態安全稽核通過：
  - 參照環境憑證：SECRET "RESEARCH_API_KEY"（無硬編碼明文）
  - MCP 權限政策：tools=APPROVAL_REQUIRED, resources=READ_ONLY
  - 運算排程策略：LOCAL_FIRST（優先使用本機運算與 Ollama）
  - Loop 安全限制：max_cycles=1, max_errors=3（防無限循環）
✔ 已組裝 Multi-Agent 規格包 → assembled/agents/research_team.json`,
  },
};

// ---------------------------------------------------------------------------
// 2. 九階段自循環管線互動資料
// ---------------------------------------------------------------------------
const LOOP_STAGES = [
  {
    idx: "01",
    en: "DISCOVER",
    zh: "探索資源",
    state: "LoopState.DISCOVERING",
    module: "src/soul_lang/discovery/file_detector.py",
    desc: "遞迴唯讀掃描指定資料夾（自動排除 .git、__pycache__、node_modules），解析 Magic Bytes、MIME Type 與檔案中繼資料，並計算 SHA-256 以抓出重複檔案。",
    guard: "僅執行唯讀掃描，驗證 allowed_roots 路徑邊界，絕不修改原檔。",
  },
  {
    idx: "02",
    en: "IDENTIFY",
    zh: "識別分類",
    state: "LoopState.IDENTIFYING",
    module: "src/soul_lang/discovery/pattern_detector.py",
    desc: "透過四層混合偵測識別模型、API、MCP、System Prompt、角色、Agent、知識、記憶與程式碼，附帶可信度分級（CONFIRMED / HIGH / LOW）與明確證據清單。",
    guard: "規則優先，僅針對低可信度檔可選啟用 LLM 並標註 inferred_by_llm=True。",
  },
  {
    idx: "03",
    en: "TRANSFORM",
    zh: "資料轉換",
    state: "LoopState.TRANSFORMING",
    module: "src/soul_lang/transform/converter.py",
    desc: "將 TXT、MD、PDF（含頁碼）、DOCX、HTML、CSV、JSON、YAML、XLSX、PPTX、XML 轉為結構化 AI-Readable Markdown，同步生成 metadata/*.json 與知識索引。",
    guard: "原始檔全數保留於 original/；所有輸出 Markdown 強制執行 Secret 遮蔽。",
  },
  {
    idx: "04",
    en: "ORGANIZE",
    zh: "安全整理",
    state: "LoopState.ORGANIZING",
    module: "src/soul_lang/organize/organizer.py",
    desc: "依分類結果建立標準專案結構，低可信度歸入 unclassified/，並生成人類與 AI 皆易讀的 reports/resource_report.md 與 soul.manifest.yaml。",
    guard: "嚴格執行 READ → ANALYZE → COPY → ORGANIZE → VERIFY（SHA-256 驗證）。",
  },
  {
    idx: "05",
    en: "ASSEMBLE",
    zh: "重建個體",
    state: "LoopState.ASSEMBLING",
    module: "src/soul_lang/runtime/executor.py",
    desc: "依據 .souls 定義與探索到的資源關聯圖，將 System Prompt、人格特質、知識庫與記憶設定組裝成結構化的 AI Character / Agent 規格包。",
    guard: "明確區分 Character 與 Agent 結構，防止明文金鑰進入角色設定（S009）。",
  },
  {
    idx: "06",
    en: "CONNECT",
    zh: "連接服務",
    state: "LoopState.CONNECTING",
    module: "src/soul_lang/models_engine/registry.py",
    desc: "依排程策略選擇可用的語言模型（Gemini / Gemma 4 五層備援鏈、OpenAI 或本地 Ollama），並盤點授權 API Secret 與 MCP Server 配置。",
    guard: "外部 MCP 工具預設 APPROVAL_REQUIRED；未審查程式碼腳本以 S016 封鎖。",
  },
  {
    idx: "07",
    en: "INTERACT",
    zh: "啟動互動",
    state: "LoopState.INTERACTING",
    module: "src/soul_lang/cli.py (soul chat)",
    desc: "驗證角色、知識庫、權限與模型就緒後，啟動內建終端互動介面（支援即時 LLM 對話與 --offline-preview 離線組裝預覽）。",
    guard: "誠實回報缺件：若無可用模型連線，清楚列出缺少資源，絕不假裝啟動成功。",
  },
  {
    idx: "08",
    en: "OBSERVE",
    zh: "狀態觀察",
    state: "LoopState.OBSERVING",
    module: "src/soul_lang/runtime/state_machine.py",
    desc: "持續追蹤循環次數、執行秒數、Token 用量、估計成本與錯誤次數，並記錄完整狀態轉移軌跡供 soul status 與稽核報告查閱。",
    guard: "任一上限觸發即刻轉入 STOPPED 並拋出標準錯誤碼 S014。",
  },
  {
    idx: "09",
    en: "MEMORY",
    zh: "記憶更新",
    state: "LoopState.READY",
    module: "src/soul_lang/runtime/state_store.py",
    desc: "持久化執行期快照至 .soul_runtime/status.json，並為 v0.2 的短期／長期／對話記憶引擎提供受控保存、檢索與刪除政策介面。",
    guard: "外部文件一律以 UNTRUSTED_EXTERNAL_DATA 邊界封裝，防範記憶投毒。",
  },
];

// ---------------------------------------------------------------------------
// 3. 專案程式碼八大核心模組深度導覽
// ---------------------------------------------------------------------------
const CODEBASE_MODULES = [
  {
    id: "language",
    path: "language/",
    short: "詞法正規化、LALR(1) 文法與 IR",
    layer: "Layer 1 · Language",
    title: "language/ — 雙語確定性編譯前端",
    summary:
      "負責將中文、英文與中英混合 `.souls` 原始碼，經過 100% 確定性正規化與零衝突 Lark LALR(1) 文法解析，編譯為中英同構的 Canonical IR 並執行靜態安全檢查。",
    files: ["normalizer.py", "grammar.lark", "ast_nodes.py", "ir.py", "parser.py", "semantic.py"],
    highlights: [
      "左提取 LALR(1) 文法（grammar.lark）：零 Shift/Reduce 與 Reduce/Reduce 衝突",
      "詞法正規化自動處理全形引號「」、全形冒號與共同縮排，保留精確原行號",
      "相鄰修飾區塊自動摺疊，使第 21 節中英文範例產出完全一致的 15 步 IR",
      "靜態語義驗證攔截不支援格式（S002）、硬編碼明文金鑰（S009）與無限循環（S014）",
    ],
    snippet: `// src/soul_lang/language/grammar.lark — 零衝突 LALR(1) 左提取文法核心
start: _NL* stmt+

?stmt: name_lead_stmt
     | non_name_lead_stmt

// 往後看 1 個 token 即可唯一決定為屬性賦值、冒號區塊或實體區塊
name_lead_stmt: NAME "=" value _NL          -> assignment
              | NAME atom* stmt_tail        -> header_stmt

stmt_tail: ":" _NL _INDENT stmt+ _DEDENT opt_end  -> colon_tail
         | _NL block_or_empty                     -> nl_tail

block_or_empty: _INDENT stmt+ _DEDENT END_KW _NL  -> entity_tail
              |                                   -> command_tail`,
  },
  {
    id: "discovery",
    path: "discovery/",
    short: "四層混合資源探索與關聯推導",
    layer: "Layer 2 · Discovery",
    title: "discovery/ — Structure Before Intelligence 四層探索引擎",
    summary:
      "不依賴盲目丟給 LLM 猜測檔案，而是依序透過 Magic Bytes 格式偵測、AI 特徵規則評分、可選低可信度 LLM 語義補充與跨檔案關聯圖推導，產出附證據與可信度的清單。",
    files: ["engine.py", "file_detector.py", "pattern_detector.py", "semantic_analyzer.py", "relationship.py", "models.py"],
    highlights: [
      "支援 Magic Bytes（PDF / SQLite / GGUF / Office OpenXML）與串流 SHA-256 重複檔案檢測",
      "自動識別 MODEL、API、MCP、SYSTEM_PROMPT、CHARACTER、AGENT、KNOWLEDGE、MEMORY、CODE",
      "嚴格區分「顯式檔案參照（is_inferred=False）」與「同專案結構推導（is_inferred=True）」",
      "同步進行疑似明文憑證與 Prompt Injection 風險標記，絕不執行探索到的腳本",
    ],
    snippet: `# src/soul_lang/discovery/engine.py — 四層混合探索管線核心
for idx, file_path in enumerate(scanned_paths, start=1):
    info = inspect_file(file_path, root)          # 第一層：Magic Bytes / MIME / SHA-256
    pattern_res = identify_by_patterns(info)      # 第二層：AI 資源特徵規則與證據評分
    secret_findings = detect_secrets(info.text_preview) if info.is_text else []

    item = ResourceItem(
        resource_id=f"RES-{idx:04d}",
        category=pattern_res.category,
        confidence=pattern_res.confidence,
        has_secrets=bool(secret_findings),
        untrusted_executable=info.untrusted_executable,
        evidence=pattern_res.evidence,
    )
    if enable_llm and self.model_adapter is not None:
        item = refine_with_llm(item, info, model_adapter=self.model_adapter)  # 第三層

relationships = analyze_relationships(items, file_infos)  # 第四層：跨資源關聯圖`,
  },
  {
    id: "transform",
    path: "transform/",
    short: "10+ 格式轉 AI-Readable Markdown",
    layer: "Layer 2 · Transform",
    title: "transform/ — 多格式文件轉換與知識索引引擎",
    summary:
      "將散落各處的 PDF、Word、Excel、簡報、網頁、CSV、JSON、YAML 與 XML 轉為 AI 容易檢索與引用的標準 Markdown，同時 100% 保留原始檔並建立索引。",
    files: ["converter.py", "models.py", "__init__.py"],
    highlights: [
      "完整遵守規格書第 7.3 節十項轉換原則：保留原檔、頁碼標記、標題層級與表格結構",
      "每份轉換後 Markdown 頂部皆附 YAML Frontmatter（來源路徑、解析器、SHA-256）",
      "輸出前強制執行 redact_secrets()，杜絕 API Key 被意外寫進知識庫 Markdown",
      "單檔失敗時記錄標準錯誤碼 S005 並保留原檔，不中斷整批轉換作業",
    ],
    snippet: `# src/soul_lang/transform/converter.py — 保留原檔 + 強制憑證遮蔽轉換流程
md_content, parser_used, page_count = _dispatch_convert(file_path, info.detected_format)

# 強制執行 Secret 遮蔽，避免任何 API Key 外洩到轉換後的 Markdown
safe_md, secret_findings = redact_secrets(md_content)

header_block = (
    f"---\\nsource_path: \\"{info.relative_path}\\"\\n"
    f"source_format: \\"{info.detected_format}\\"\\n"
    f"parser_used: \\"{parser_used}\\"\\n"
    f"sha256: \\"{info.sha256}\\"\\n"
    f"secrets_redacted: {'true' if secret_findings else 'false'}\\n---\\n\\n"
)
conv_path.write_text(header_block + safe_md, encoding="utf-8")`,
  },
  {
    id: "organize",
    path: "organize/",
    short: "Safe Copy 整理與報告／Manifest",
    layer: "Layer 2 · Organize",
    title: "organize/ — Safe-by-Default 資源分類與報告引擎",
    summary:
      "將探索與識別結果整理至標準 Soul 專案資料夾，確保每個複製後的檔案都經過 SHA-256 驗證，並自動輸出 `resource_report.md` 與 `soul.manifest.yaml`。",
    files: ["organizer.py", "reporter.py", "models.py"],
    highlights: [
      "預設只執行安全複製（COPY + SHA-256 VERIFY），絕不刪除或移動原始檔案",
      "低可信度（< 0.65）或 UNKNOWN 檔案自動歸入 unclassified/ 待人工確認",
      "偵測到含明文憑證的檔案另存為 *.redacted.* 遮蔽副本，保護金鑰不四散",
      "自動生成含重複檔案清單、關聯推導圖與安全提醒的 resource_report.md",
    ],
    snippet: `# src/soul_lang/organize/organizer.py — Safe Copy + 敏感檔自動遮蔽 + SHA-256 驗證
if item.has_secrets:
    # 含明文憑證時絕不原樣複製，改輸出遮蔽後副本並標示安全提醒
    safe_text, _ = redact_secrets(src_path.read_text(encoding="utf-8", errors="replace"))
    dest_path = out_root / sub_dir / f"{src_path.stem}.redacted{src_path.suffix}"
    dest_path.write_text(safe_text, encoding="utf-8")
else:
    shutil.copy2(src_path, dest_path)
    integrity_ok = (_sha256_of(dest_path) == item.sha256)  # VERIFY 階段完整性比對`,
  },
  {
    id: "security",
    path: "security/",
    short: "權限邊界、Secret 遮蔽與防注入",
    layer: "Cross-Cutting · Security",
    title: "security/ — 權限控制、憑證隔離與 Prompt Injection 防護",
    summary:
      "貫穿編譯期與執行期的安全基石，負責路徑邊界檢查、多供應商 API Key 偵測遮蔽、環境變數 SecretManager 稽核，以及外部不可信資料邊界封裝。",
    files: ["permissions.py", "secrets.py", "sanitizer.py"],
    highlights: [
      "涵蓋 OpenAI、Anthropic、Google、HuggingFace、GitHub、AWS 與通用金鑰特徵偵測",
      "SecretManager 稽核紀錄僅保存名稱與狀態（FOUND / MISSING），絕不記錄明文",
      "未授權執行外部程式碼立即拋出 S016；越界存取或刪除原檔拋出 S009",
      "Prompt Injection 靜態偵測內建防禦條文負向排除，降低合法 System Prompt 誤報",
    ],
    snippet: `# src/soul_lang/security/sanitizer.py — 不可信外部資料邊界封裝
def wrap_untrusted_content(source: str, content: str) -> str:
    """以顯式資料邊界封裝外部不可信文本，避免 LLM 將資料內容誤當成系統權限指令。"""
    return (
        f'<<<UNTRUSTED_EXTERNAL_DATA source="{source}" '
        f'policy="DATA_ONLY_NO_PRIVILEGE_CHANGE">>>\\n'
        f"{content}\\n"
        f"<<<END_UNTRUSTED_EXTERNAL_DATA>>>"
    )`,
  },
  {
    id: "models_engine",
    path: "models_engine/",
    short: "Gemma 4 / Gemini 防彈備援與多模型",
    layer: "Layer 3 · Model Engine",
    title: "models_engine/ — 多供應商抽象與防彈級解析管線",
    summary:
      "統一抽象 Google Gemini / Gemma 4、OpenAI 與本地 Ollama 供應商；對 Gemini 與 Gemma 4 強制實作防彈 JSON 修復、Reasoning Shield、散文降級與五層自動備援鏈。",
    files: ["bulletproof.py", "gemini_adapter.py", "openai_adapter.py", "ollama_adapter.py", "registry.py", "base.py"],
    highlights: [
      "五層強制備援鏈：gemma-4-31b-it → gemma-4-26b-a4b-it → gemini-2.5-flash → 2.0-flash → 1.5-flash",
      "Reasoning Shield 徹底清除 <think>/<thought>/<reasoning>、Thinking Process 與 thought=True part",
      "防彈 JSON 修復管線：清除 Markdown 圍欄、修補 Trailing Comma、轉義控制字元與自動補全截斷括號",
      "Gemma 4 提示詞複唱過濾與 Prose-to-JSON 散文降級，確保下游程式永不崩潰",
    ],
    snippet: `# src/soul_lang/models_engine/gemini_adapter.py — 五層自動備援鏈與防彈解析
GEMINI_FALLBACK_CHAIN: tuple[str, ...] = (
    "gemma-4-31b-it",
    "gemma-4-26b-a4b-it",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
)

def generate_json(self, prompt: str, *, system_prompt: str | None = None):
    """依序沿著五層備援鏈呼叫模型，並經由 Reasoning Shield 與防彈 JSON 管線解析。"""
    resp = self.generate_text(prompt, system_prompt=system_prompt)
    return parse_bulletproof_json(resp.text)`,
  },
  {
    id: "runtime",
    path: "runtime/",
    short: "15 狀態 Loop、資源調度與執行器",
    layer: "Layer 2 & 3 · Runtime",
    title: "runtime/ — IR 執行引擎、15 狀態 Loop 與資源調度器",
    summary:
      "負責驅動整條 `.souls` 程式的執行生命週期，協調硬體排程、角色／代理組裝、連線誠實驗證與 `.soul_runtime/status.json` 跨指令狀態持久化。",
    files: ["executor.py", "state_machine.py", "orchestrator.py", "state_store.py"],
    highlights: [
      "實作規格書第 13.8 節全部 15 種 LoopState 狀態與完整時間戳記轉移歷程",
      "LoopLimits 強制檢查最大循環數、秒數、Token、成本與錯誤次數（超限拋 S014）",
      "ResourceOrchestrator 支援 7 種調度策略（BALANCED / LOCAL_FIRST / PRIVACY_FIRST 等）",
      "嚴格落實規格書第 13.6 節：缺模型或角色資源時誠實列出缺件，絕不假裝啟動成功",
    ],
    snippet: `# src/soul_lang/runtime/state_machine.py — Loop 強制終止防線
def check_limits_before_cycle(self) -> None:
    """每次循環開始前強制檢查所有安全終止條件，禁止無限呼叫。"""
    if self.cycles_completed >= self.limits.max_cycles:
        self.transition(LoopState.STOPPED, note="達到最大循環次數")
        raise SoulError(
            SoulErrorCode.S014,
            reason=f"已達最大循環次數上限（{self.limits.max_cycles}）。",
            location="runtime.loop",
            resource="LOOP",
        )`,
  },
  {
    id: "mcp_server",
    path: "mcp_server/",
    short: "星界魔導 MCP Server（中英雙語）",
    layer: "Protocol · MCP Server",
    title: "mcp_server/ — 星界迴路魔導中樞（soul-mcp）",
    summary:
      "將整套 Soul Loop Soul 編譯器、探索器與安全引擎封裝為標準 Model Context Protocol 伺服器（同時相容 mcp 1.x 與 2.x），讓所有外部 AI 都能以科幻×奇幻雙語體驗按框架設計、自我編譯驗證並安全降靈。",
    files: ["server.py", "handlers.py", "lore.py", "grimoire_docs.py"],
    highlights: [
      "暴露 8 份動態魔導典籍 Resources（直接讀取 grammar.lark 與 SoulIR Schema，零漂移）",
      "提供 7 大確定性 Tools：探索、詠唱校驗、自動鍛造藍圖、知識煉成、Dry-Run 降靈、結界審計",
      "內建 4 組中英雙語科幻奇幻 Prompts，支援 lang='both' | 'zh' | 'en' 自由切換",
      "強制鎖定 --workspace 路徑結界（S009），且所有回傳 JSON 遞迴執行 Secret 遮蔽",
    ],
    snippet: `# src/soul_lang/mcp_server/handlers.py — 強制結界鎖定 + 雙語中二儀式回應
def verify_incantation(self, souls_code: str, *, lang: str = "both") -> dict:
    ir = compile_ir(souls_code, source_name="incantation.souls")
    validation = validate_ir(ir)
    return build_ritual_response(
        codename="INCANTATION_RESONANCE_VERIFIED",
        zh_narration=f"【詠唱術式校驗通過 // 零衝突法陣 100% 同步】編譯為 {len(ir.operations)} 步 IR。",
        en_narration=f"[INCANTATION VERIFIED // LALR(1) MATRIX SYNCED] {len(ir.operations)} IR steps.",
        lang=normalize_lang(lang),
        data={"valid": True, "canonical_ir": ir.model_dump()},
    )`,
  },
  {
    id: "cli",
    path: "cli.py & errors.py",
    short: "soul 命令列介面與 S001–S016",
    layer: "Developer Experience",
    title: "cli.py & errors.py — Typer + Rich 命令列與標準錯誤報告",
    summary:
      "提供開箱即用的 9 個 `soul` 子命令與美觀的終端機表格／面板介面，同時封裝 S001–S016 六欄位結構化錯誤報告，並支援打包成免安裝 Windows `soul.exe`。",
    files: ["cli.py", "errors.py", "scripts/soul_entrypoint.py", "scripts/build_exe.ps1"],
    highlights: [
      "完整覆蓋 init / parse / discover / convert / assemble / run / chat / status / stop",
      "支援 --json 機器可讀輸出，方便其他 AI Agent 與 CI/CD 腳本無縫整合",
      "所有錯誤強制輸出代碼、類型、發生位置、相關資源、原因與建議處理方法",
      "透過 PyInstaller + 專屬圖示打包單檔 soul.exe，非工程師免裝 Python 即可執行",
    ],
    snippet: `# src/soul_lang/errors.py — 標準六欄位結構化錯誤格式化（S001–S016）
def format_human(self) -> str:
    """產出適合人類開發者閱讀的繁體中文結構化錯誤訊息。"""
    return (
        f"[{self.code.value}] {self.error_type}\\n"
        f"  發生位置：{self.location}\\n"
        f"  相關資源：{self.resource}\\n"
        f"  錯誤原因：{self.reason}\\n"
        f"  建議處理：{self.suggestion}"
    )`,
  },
];

// ---------------------------------------------------------------------------
// 4. 標準錯誤碼表（S001–S016）
// ---------------------------------------------------------------------------
const ERROR_CODES = [
  ["S001", "File Not Found", "找不到目標資料夾或檔案，請確認相對／絕對路徑是否正確。"],
  ["S002", "Unsupported File Format", "檔案格式不支援轉換；系統會完整保留原檔於 original/ 不予刪除。"],
  ["S003", "Resource Identification Failed", "檔案內容無法正常識別，建議檢查編碼或啟用可選 LLM 輔助判斷。"],
  ["S004", "Resource Classification Ambiguous", "可信度偏低，已安全歸入 unclassified/ 等待人工確認。"],
  ["S005", "Conversion Failed", "單一文件解析轉換失敗，已記錄錯誤並保留原檔，不中斷整批任務。"],
  ["S006", "Model Connection Failed", "所有模型供應商或五層備援鏈皆無法連線，請檢查憑證或本機 Ollama。"],
  ["S007", "API Authentication Failed", "缺少對應環境變數憑證或 Secret Manager 驗證未通過。"],
  ["S008", "MCP Connection Failed", "MCP Server 設定格式錯誤、路徑不存在或尚未授權啟動。"],
  ["S009", "Permission Denied", "操作超出 Safe-by-Default 權限邊界（如刪除原檔、路徑越界、明文硬編碼金鑰）。"],
  ["S010", "Runtime / Syntax Error", "`.souls` 語法解析失敗或執行期語義錯誤，精準回報原檔行號與欄號。"],
  ["S011", "Memory Storage Failed", "記憶儲存目錄無法寫入或磁碟空間不足。"],
  ["S012", "Knowledge Index Failed", "知識庫索引寫入失敗，請檢查目標目錄寫入權限。"],
  ["S013", "Resource Limit Exceeded", "任務超出 RESOURCE 區塊宣告的硬體或記憶體配置上限。"],
  ["S014", "Loop Limit Reached", "觸發循環最大次數、時間、Token、成本或錯誤上限，已自動安全停止。"],
  ["S015", "Chat Interface Failed", "找不到已組裝角色或缺少必要模型資源，無法啟動互動對話。"],
  ["S016", "Untrusted Code Blocked", "偵測到未授權程式碼執行企圖，已依預設沙箱安全策略強制封鎖。"],
];

// ---------------------------------------------------------------------------
// 5. 四種安裝指南內容
// ---------------------------------------------------------------------------
const INSTALL_GUIDES = {
  exe: {
    desc: "免安裝 Python，最適合 AI 角色設計師與 Windows 終端使用者！直接從 GitHub Releases 下載最新 soul.exe 即可運行。",
    cmd: `# 1. 下載頁：https://github.com/ShiroSakuraEGS/soul-loop-soul/releases/latest
# 2. 檢查版本（含專屬品牌圖示的獨立執行檔）
.\\soul.exe version

# 3. 解析並執行範例中文程式（離線安全模式，不改動原檔）
.\\soul.exe parse examples\\main_zh.souls
.\\soul.exe run examples\\main_zh.souls --offline`,
  },
  pypi: {
    desc: "標準 Python 開發者發佈與安裝方式（支援 Python 3.11+）。搭配 [all] 一次啟用 PDF/DOCX/XLSX/PPTX 與 Gemini/OpenAI 整合。",
    cmd: `# 安裝完整功能版（含文件轉換與 LLM 適配器）
pip install "soul-loop-soul[all]"

# 或使用 uv 全域隔離安裝（推薦）
uv tool install "soul-loop-soul[all]"

# 快速建立第一個專案
soul init ./My_Soul_Project`,
  },
  github: {
    desc: "直接從 GitHub 原始碼倉庫安裝最新開發版本，並可搭配環境變數立即啟用 Gemini / Gemma 4 五層備援鏈。",
    cmd: `# 從 GitHub 直接安裝完整版
pip install "soul-loop-soul[all] @ git+https://github.com/ShiroSakuraEGS/soul-loop-soul.git"

# 設定 Gemini API Key 並與組裝完成的角色 Aiko 互動（Windows PowerShell）
$env:GEMINI_API_KEY = "你的_GEMINI_API_KEY"
soul run examples/main_zh.souls
soul chat Aiko`,
  },
  python: {
    desc: "將 Soul Loop Soul 作為函式庫直接嵌入您現有的 Python 應用程式或 AI Agent 工作流中。",
    cmd: `from soul_lang.language import compile_file
from soul_lang.runtime import SoulRuntime

# 1. 將 .souls 原始碼解析並編譯為中英同構的 Canonical IR
ir = compile_file("examples/main_zh.souls")

# 2. 啟動執行期（探索 -> 轉換 -> 安全整理 -> 組裝 -> 驗證）
runtime = SoulRuntime(probe_local_models=False)
result = runtime.execute_ir(ir, output_dir="./soul_output")

print("狀態：", result.final_state, "｜已組裝角色：", list(result.characters.keys()))`,
  },
};

// ---------------------------------------------------------------------------
// 語法高亮工具函式（安全跳脫 HTML，零外部依賴）
// ---------------------------------------------------------------------------
function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function highlightSouls(source) {
  const enKeywords = new Set([
    "PROJECT", "DISCOVER", "IDENTIFY", "ALL", "ANALYZE", "RESOURCE", "PURPOSES", "AND",
    "RELATIONSHIPS", "GENERATE", "REPORT", "CONVERT", "SUPPORTED", "DOCUMENTS", "FORMAT",
    "CREATE", "PRESERVE", "ORIGINAL", "FILES", "CLASSIFY", "MOVE", "UNKNOWN", "RESOURCES",
    "TO", "CHARACTER", "AGENT", "IDENTITY", "PERSONALITY", "LANGUAGE", "USE", "DISCOVERED",
    "CONNECT", "AVAILABLE", "MODELS", "AUTHORIZED", "APIS", "MCP", "SERVERS", "VERIFY",
    "MODEL", "CONNECTION", "KNOWLEDGE", "BASE", "TOOL", "PERMISSIONS", "OPEN", "CHAT",
    "END", "MEMBER", "WORKFLOW", "OUTPUT", "API", "ENDPOINT", "AUTH", "SECRET", "METHOD",
    "SOURCE", "CPU", "GPU", "MEMORY", "STRATEGY", "LOOP",
  ]);
  const zhKeywords = [
    "探索資料夾", "探索", "識別其中的", "識別", "分析所有資源的用途及關係", "建立資源報告",
    "轉換所有支援的文件", "格式", "建立角色", "建立", "保留原始文件", "將資源分類為",
    "未能識別的資源放入", "召喚角色", "設定", "使用", "連接可用的模型", "連接已授權的",
    "驗證角色設定", "驗證模型連接", "驗證知識庫", "驗證工具權限", "開啟角色", "的聊天介面",
    "開始互動", "整理所有資源", "所有語言模型", "所有", "已識別的",
  ];

  return source
    .split("\n")
    .map((line) => {
      // 註解處理（不拆解字串內 #）
      const trimmed = line.trimStart();
      if (trimmed.startsWith("#")) {
        return `<span class="tok-comment">${escapeHtml(line)}</span>`;
      }

      let escaped = escapeHtml(line);
      // 1. 高亮雙引號字串（已跳脫為 &quot;）
      escaped = escaped.replace(/&quot;([^&]*?)&quot;/g, '<span class="tok-str">&quot;$1&quot;</span>');
      // 2. 高亮屬性賦值鍵名
      escaped = escaped.replace(/^(\s*)([\w\u4e00-\u9fff]+)(\s*=)/, '$1<span class="tok-prop">$2</span>$3');
      // 3. 高亮英文保留字（略過 HTML 標籤內部）
      escaped = escaped.replace(/(<[^>]+>)|\b([A-Z_]{2,})\b/g, (match, tag, word) => {
        if (tag) return tag;
        if (enKeywords.has(word)) return `<span class="tok-kw">${word}</span>`;
        return match;
      });
      // 4. 高亮中文指令關鍵詞
      for (const kw of zhKeywords) {
        escaped = escaped.replace(
          new RegExp(`(<[^>]+>)|(${kw})`, "g"),
          (match, tag, hit) => (tag ? tag : `<span class="tok-zh">${hit}</span>`)
        );
      }
      return escaped;
    })
    .join("\n");
}

function highlightJson(obj) {
  const jsonText = escapeHtml(JSON.stringify(obj, null, 2));
  return jsonText.replace(
    /(&quot;[^&]*?&quot;)(\s*:)?|\b(true|false|null)\b|\b(-?\d+(?:\.\d+)?)\b/g,
    (match, strTok, colon, boolTok, numTok) => {
      if (strTok) {
        if (colon) return `<span class="j-key">${strTok}</span>${colon}`;
        return `<span class="j-str">${strTok}</span>`;
      }
      if (boolTok) return `<span class="j-bool">${boolTok}</span>`;
      if (numTok) return `<span class="j-num">${numTok}</span>`;
      return match;
    }
  );
}

function copyTextWithFeedback(text, buttonEl, defaultLabel) {
  const done = () => {
    buttonEl.textContent = "已複製！";
    setTimeout(() => {
      buttonEl.textContent = defaultLabel;
    }, 1500);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
  } else {
    fallbackCopy(text, done);
  }
}

function fallbackCopy(text, cb) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  try {
    document.execCommand("copy");
  } finally {
    document.body.removeChild(ta);
  }
  cb();
}

// ---------------------------------------------------------------------------
// 頁面初始化與事件綁定
// ---------------------------------------------------------------------------
document.addEventListener("DOMContentLoaded", () => {
  // === 1. 互動式雙語語法 × Canonical IR 展示器 ===
  let currentExampleKey = "zh";
  let currentOutputMode = "ir";

  const sourceFilenameEl = document.getElementById("source-filename");
  const sourceViewEl = document.getElementById("souls-source-view");
  const outputViewEl = document.getElementById("ir-output-view");
  const eqNoteEl = document.getElementById("equivalence-note").querySelector("span");

  function renderPlayground() {
    const data = CODE_EXAMPLES[currentExampleKey];
    sourceFilenameEl.textContent = data.filename;
    eqNoteEl.textContent = data.badge;
    sourceViewEl.innerHTML = highlightSouls(data.source);

    if (currentOutputMode === "ir") {
      outputViewEl.innerHTML = highlightJson(data.ir);
    } else {
      outputViewEl.textContent = data.runtimeLog;
    }
  }

  document.querySelectorAll("[data-example]").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentExampleKey = btn.dataset.example;
      document.querySelectorAll("[data-example]").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      renderPlayground();
    });
  });

  document.querySelectorAll("[data-output]").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentOutputMode = btn.dataset.output;
      document.querySelectorAll("[data-output]").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      renderPlayground();
    });
  });

  document.getElementById("copy-source-btn").addEventListener("click", (e) => {
    copyTextWithFeedback(CODE_EXAMPLES[currentExampleKey].source, e.currentTarget, "複製語法");
  });

  document.getElementById("copy-output-btn").addEventListener("click", (e) => {
    const data = CODE_EXAMPLES[currentExampleKey];
    const txt = currentOutputMode === "ir" ? JSON.stringify(data.ir, null, 2) : data.runtimeLog;
    copyTextWithFeedback(txt, e.currentTarget, "複製輸出");
  });

  renderPlayground();

  // === 2. 九階段自循環管線互動檢視器 ===
  const loopTrackEl = document.getElementById("loop-steps-track");
  const loopHeadingEl = document.getElementById("loop-detail-heading");
  const loopStateEl = document.getElementById("loop-detail-state");
  const loopDescEl = document.getElementById("loop-detail-desc");
  const loopModuleEl = document.getElementById("loop-detail-module");
  const loopGuardEl = document.getElementById("loop-detail-guard");
  const autoplayBtn = document.getElementById("loop-autoplay-btn");
  const autoplayLabel = document.getElementById("loop-autoplay-label");

  let activeLoopIdx = 0;
  let autoplayTimer = null;

  LOOP_STAGES.forEach((stage, index) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "loop-node" + (index === 0 ? " active" : "");
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-selected", String(index === 0));
    btn.innerHTML = `<span class="loop-node-idx">${stage.idx}</span><span class="loop-node-en">${stage.en}</span><span class="loop-node-zh">${stage.zh}</span>`;
    btn.addEventListener("click", () => {
      selectLoopStage(index);
    });
    loopTrackEl.appendChild(btn);
  });

  function selectLoopStage(index) {
    activeLoopIdx = index;
    const stage = LOOP_STAGES[index];
    loopTrackEl.querySelectorAll(".loop-node").forEach((node, i) => {
      const active = i === index;
      node.classList.toggle("active", active);
      node.setAttribute("aria-selected", String(active));
    });
    loopHeadingEl.textContent = `${stage.idx}. ${stage.en} — ${stage.zh}`;
    loopStateEl.textContent = stage.state;
    loopDescEl.textContent = stage.desc;
    loopModuleEl.textContent = stage.module;
    loopGuardEl.textContent = stage.guard;
  }

  autoplayBtn.addEventListener("click", () => {
    if (autoplayTimer) {
      clearInterval(autoplayTimer);
      autoplayTimer = null;
      autoplayLabel.textContent = "自動播放循環";
    } else {
      autoplayLabel.textContent = "暫停循環播放";
      autoplayTimer = setInterval(() => {
        selectLoopStage((activeLoopIdx + 1) % LOOP_STAGES.length);
      }, 2200);
    }
  });

  selectLoopStage(0);

  // === 3. 專案程式碼八大核心模組深度導覽 ===
  const moduleTreeEl = document.getElementById("module-tree");
  const modTitleEl = document.getElementById("mod-title");
  const modLayerEl = document.getElementById("mod-layer");
  const modSummaryEl = document.getElementById("mod-summary");
  const modFilesEl = document.getElementById("mod-files");
  const modHighlightsEl = document.getElementById("mod-highlights");
  const modSnippetEl = document.getElementById("mod-snippet");

  CODEBASE_MODULES.forEach((mod, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "module-btn" + (idx === 0 ? " active" : "");
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-selected", String(idx === 0));
    btn.innerHTML = `<span class="module-btn-path">${mod.path}</span><span class="module-btn-desc">${mod.short}</span>`;
    btn.addEventListener("click", () => selectModule(idx));
    moduleTreeEl.appendChild(btn);
  });

  function selectModule(index) {
    const mod = CODEBASE_MODULES[index];
    moduleTreeEl.querySelectorAll(".module-btn").forEach((btn, i) => {
      const active = i === index;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    modTitleEl.textContent = mod.title;
    modLayerEl.textContent = mod.layer;
    modSummaryEl.textContent = mod.summary;
    modFilesEl.innerHTML = mod.files.map((f) => `<span class="file-chip">${escapeHtml(f)}</span>`).join("");
    modHighlightsEl.innerHTML = mod.highlights
      .map((h) => `<div class="highlight-item"><span class="highlight-dot" aria-hidden="true"></span><span>${escapeHtml(h)}</span></div>`)
      .join("");
    modSnippetEl.textContent = mod.snippet;
  }

  selectModule(0);

  // === 4. 標準錯誤碼表（S001–S016） ===
  const errTbody = document.getElementById("error-table-body");
  errTbody.innerHTML = ERROR_CODES.map(
    ([code, type, desc]) =>
      `<tr><td>${escapeHtml(code)}</td><td><code>${escapeHtml(type)}</code></td><td>${escapeHtml(desc)}</td></tr>`
  ).join("");

  // === 5. 安裝分頁與一鍵複製 ===
  let currentInstallKey = "exe";
  const installDescEl = document.getElementById("install-desc");
  const installCmdEl = document.getElementById("install-cmd-text");

  function renderInstall() {
    const g = INSTALL_GUIDES[currentInstallKey];
    installDescEl.textContent = g.desc;
    installCmdEl.textContent = g.cmd;
  }

  document.querySelectorAll("[data-install]").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentInstallKey = btn.dataset.install;
      document.querySelectorAll("[data-install]").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      renderInstall();
    });
  });

  document.getElementById("copy-install-btn").addEventListener("click", (e) => {
    copyTextWithFeedback(INSTALL_GUIDES[currentInstallKey].cmd, e.currentTarget, "複製指令");
  });

  renderInstall();

  // === 6. 官方 MCP Server（soul-mcp）中英雙語互動展示 ===
  let currentMcpLang = "both";
  let currentMcpTool = "discover";

  const mcpConfigEl = document.getElementById("mcp-config-view");
  const mcpRespEl = document.getElementById("mcp-response-view");

  function buildMcpConfigObj(lang) {
    return {
      mcpServers: {
        "soul-loop-soul": {
          command: "soul-mcp",
          args: ["--workspace", "C:/Users/YourName/My_AI_Project", "--lang", lang],
        },
      },
    };
  }

  const MCP_TOOL_PREVIEWS = {
    discover: {
      codename: "ASTRAL_DISCOVERY_COMPLETE",
      zh: "【星域掃描完畢 // 靈質共鳴鎖定】已於星域 `sample_ai_project` 捕獲 12 枚智能碎片，推導出 11 條靈魂連線與 1 組鏡像重複檔。⚠ 絕密封印已偵測 1 份含秘鑰檔案並強制遮蔽！🛡 已將 1 份外部腳本標記為禁忌術式（S016 預設封印）。",
      en: "[ASTRAL SCAN COMPLETE // ETHERIC LOCK ESTABLISHED] Captured 12 intelligence shards in sector `sample_ai_project`, mapping 11 relational filaments and 1 duplicate cluster. Warning: 1 secret-bearing file sealed & redacted. Guard: 1 executable script quarantined under S016.",
      data: {
        total_files: 12,
        category_counts: { SYSTEM_PROMPT: 1, CHARACTER: 1, MODEL: 1, API: 1, MCP: 2, KNOWLEDGE: 4, MEMORY: 1, UNKNOWN: 1 },
        security_summary: {
          secret_bearing_files: ["api_config.json"],
          untrusted_code_files: ["mcp_research_tool.py"],
          prompt_injection_flagged: [],
        },
      },
    },
    forge: {
      codename: "BLUEPRINT_FORGED_AND_VERIFIED",
      zh: "【靈魂術式鍛造完成 // 降靈契約已銘刻】依據星域 `sample_ai_project` 的 12 份真實資源，已為 `Aiko`（CHARACTER）鍛造 `zh` 模式 `.souls` 術式並通過零衝突編譯自檢（15 步 IR）。",
      en: "[SOUL-SCRIPT FORGED // SUMMONING CONTRACT INSCRIBED] Forged a verified `.souls` blueprint for `Aiko` (CHARACTER) grounded on 12 real artifacts in `sample_ai_project` (15 validated IR operations).",
      data: {
        entity_name: "Aiko",
        entity_kind: "CHARACTER",
        operation_count: 15,
        discovered_categories: ["API", "CHARACTER", "KNOWLEDGE", "MCP", "MEMORY", "MODEL", "SYSTEM_PROMPT"],
        souls_code_preview: 'PROJECT "Aiko_Soul_Project" -> 探索 "./sample_ai_project" -> 召喚角色 "Aiko" -> END',
      },
    },
    verify: {
      codename: "WARD_ALERT_S009",
      ok: false,
      zh: "【越界結界拒止】權限防線攔截（代碼 S009）：偵測到角色定義中含有疑似明文 API Key，請改用 `SECRET \"ENV_NAME\"` 管理憑證。",
      en: "[WARD BOUNDARY VIOLATION] Permission Denied (Code S009 at incantation.souls:4): Hardcoded credential blocked by Secret Shield; use `AUTH: SECRET \"ENV_NAME\"` instead.",
      data: {
        error: {
          code: "S009",
          error_type: "Permission Denied",
          location: "incantation.souls:4",
          resource: "CHARACTER:Unsafe",
        },
      },
    },
  };

  function renderMcpPreview() {
    const cfg = buildMcpConfigObj(currentMcpLang);
    mcpConfigEl.innerHTML = highlightJson(cfg);

    const sample = MCP_TOOL_PREVIEWS[currentMcpTool];
    const narration =
      currentMcpLang === "zh"
        ? { zh: sample.zh }
        : currentMcpLang === "en"
          ? { en: sample.en }
          : { zh: sample.zh, en: sample.en };

    const payload = {
      protocol: "SOUL-LOOP-GRIMOIRE/0.1",
      ok: sample.ok !== undefined ? sample.ok : true,
      codename: sample.codename,
      ritual_narration: narration,
      wards: {
        workspace_sealed: true,
        secrets_redacted: true,
        safe_copy_only: true,
        untrusted_code_blocked: true,
      },
      data: sample.data,
    };
    mcpRespEl.innerHTML = highlightJson(payload);
  }

  document.querySelectorAll("[data-mcp-lang]").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentMcpLang = btn.dataset.mcpLang;
      document.querySelectorAll("[data-mcp-lang]").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      renderMcpPreview();
    });
  });

  document.querySelectorAll("[data-mcp-tool]").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentMcpTool = btn.dataset.mcpTool;
      document.querySelectorAll("[data-mcp-tool]").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      renderMcpPreview();
    });
  });

  document.getElementById("copy-mcp-config-btn").addEventListener("click", (e) => {
    copyTextWithFeedback(JSON.stringify(buildMcpConfigObj(currentMcpLang), null, 2), e.currentTarget, "複製設定");
  });

  renderMcpPreview();
});
