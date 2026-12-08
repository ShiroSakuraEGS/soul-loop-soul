/**
 * Soul Loop Soul（自循環降靈）純程式視覺與互動控制器
 * 1. HiDPI HTML5 Canvas：純程式碼繪製莫比烏斯自循環軌道、結晶核心與微距視差（含離屏暫停與降動態支援）
 * 2. 雙語 .souls 語法即時高亮與 Canonical IR 對照
 * 3. src/soul_lang/ 9 大原始碼模組瀏覽與 S001–S016 錯誤參考表
 * 4. 官方 soul-mcp 雙語（Both / ZH / EN）互動預覽與一鍵複製
 */

"use strict";

// ---------------------------------------------------------------------------
// 1. 純 Coding Hero 視覺引擎：自循環莫比烏斯幾何核心（HiDPI Canvas）
// ---------------------------------------------------------------------------
function initSoulLoopCanvas() {
  const canvas = document.getElementById("soul-loop-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let width = 0;
  let height = 0;
  let dpr = 1;
  let visible = true;
  let rafId = null;
  let phase = 0;

  // 滑鼠微距視差座標（極克制幅度，維持冷靜高級感）
  const pointer = { tx: 0, ty: 0, x: 0, y: 0 };

  function resize() {
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = rect.width;
    height = rect.height;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  // 伯努利雙紐線（Lemniscate / 無限自循環軌道）參數方程
  function loopPoint(t, rx, ry) {
    const sinT = Math.sin(t);
    const cosT = Math.cos(t);
    const denom = 1 + sinT * sinT;
    return {
      x: (rx * cosT) / denom,
      y: (ry * sinT * cosT) / denom,
    };
  }

  // 四向資源節點標籤（白底純黑科幻線條配色）
  const NODES = [
    { angle: -Math.PI / 2, label: "PROMPT", color: "#0A0D14" },
    { angle: 0, label: "MODEL", color: "#0A0D14" },
    { angle: Math.PI / 2, label: "MCP", color: "#0A0D14" },
    { angle: Math.PI, label: "MEMORY", color: "#0A0D14" },
  ];

  function drawFrame() {
    ctx.clearRect(0, 0, width, height);

    // 平滑追蹤滑鼠微距視差
    pointer.x += (pointer.tx - pointer.x) * 0.06;
    pointer.y += (pointer.ty - pointer.y) * 0.06;

    const cx = width * 0.5 + pointer.x * 8;
    const cy = height * 0.5 + pointer.y * 8;
    const r = Math.min(width, height) * 0.35;

    // 1. 無邊框有機融合：極柔和中心淡白光暈，讓背景 28px 建築網格從四周自然滲入
    ctx.save();
    ctx.translate(cx, cy);

    const aura = ctx.createRadialGradient(0, 0, r * 0.15, 0, 0, r * 1.38);
    aura.addColorStop(0, "rgba(255, 255, 255, 0.76)");
    aura.addColorStop(0.62, "rgba(255, 255, 255, 0.32)");
    aura.addColorStop(1, "rgba(255, 255, 255, 0)");
    ctx.fillStyle = aura;
    ctx.beginPath();
    ctx.arc(0, 0, r * 1.38, 0, Math.PI * 2);
    ctx.fill();

    // 緩慢呼吸的外層虛線星環（自然淡入背景網格）
    const breath = reducedMotion ? 0 : Math.sin(phase * 0.8) * 3.5;
    ctx.save();
    ctx.rotate(reducedMotion ? 0 : -phase * 0.05);
    ctx.setLineDash([2, 8]);
    ctx.strokeStyle = "rgba(10, 13, 20, 0.16)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(0, 0, r * 1.24 + breath, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.restore();

    ctx.strokeStyle = "rgba(10, 13, 20, 0.22)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(0, 0, r * 1.02, 0, Math.PI * 2);
    ctx.stroke();

    ctx.setLineDash([3, 5]);
    ctx.strokeStyle = "rgba(10, 13, 20, 0.34)";
    ctx.beginPath();
    ctx.arc(0, 0, r * 0.76, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);

    // 漸層淡出十字準星（邊緣完全融進背景，無硬截斷感）
    const axisLen = r * 1.32;
    const hGrad = ctx.createLinearGradient(-axisLen, 0, axisLen, 0);
    hGrad.addColorStop(0, "rgba(10, 13, 20, 0)");
    hGrad.addColorStop(0.5, "rgba(10, 13, 20, 0.16)");
    hGrad.addColorStop(1, "rgba(10, 13, 20, 0)");
    ctx.strokeStyle = hGrad;
    ctx.beginPath();
    ctx.moveTo(-axisLen, 0);
    ctx.lineTo(axisLen, 0);
    ctx.stroke();

    const vGrad = ctx.createLinearGradient(0, -axisLen, 0, axisLen);
    vGrad.addColorStop(0, "rgba(10, 13, 20, 0)");
    vGrad.addColorStop(0.5, "rgba(10, 13, 20, 0.16)");
    vGrad.addColorStop(1, "rgba(10, 13, 20, 0)");
    ctx.strokeStyle = vGrad;
    ctx.beginPath();
    ctx.moveTo(0, -axisLen);
    ctx.lineTo(0, axisLen);
    ctx.stroke();

    // 漂浮於外環的微細星塵軌道點
    for (let d = 0; d < 6; d++) {
      const ang = (d * Math.PI) / 3 + (reducedMotion ? 0 : phase * 0.08);
      const dist = r * 1.24 + breath;
      ctx.fillStyle = "rgba(10, 13, 20, 0.28)";
      ctx.beginPath();
      ctx.arc(Math.cos(ang) * dist, Math.sin(ang) * dist, 1.5, 0, Math.PI * 2);
      ctx.fill();
    }

    // 2. 無限自循環莫比烏斯黑色線條（Soul Loop）
    const rx = r * 0.96;
    const ry = r * 0.88;

    ctx.strokeStyle = "#0A0D14";
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    for (let i = 0; i <= 140; i++) {
      const t = (i / 140) * Math.PI * 2;
      const pt = loopPoint(t, rx, ry);
      if (i === 0) ctx.moveTo(pt.x, pt.y);
      else ctx.lineTo(pt.x, pt.y);
    }
    ctx.closePath();
    ctx.stroke();

    // 3. 沿軌道流動的三枚純黑幾何脈衝節點
    for (let k = 0; k < 3; k++) {
      const t = (phase + (k * Math.PI * 2) / 3) % (Math.PI * 2);
      const pt = loopPoint(t, rx, ry);

      ctx.strokeStyle = "rgba(10, 13, 20, 0.35)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 7.5, 0, Math.PI * 2);
      ctx.stroke();

      ctx.fillStyle = "#0A0D14";
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 3.0, 0, Math.PI * 2);
      ctx.fill();
    }

    // 4. 中央八面結晶靈魂核心（純黑線稿＋白底高對比）
    const coreH = r * 0.34;
    const coreW = r * 0.21;
    const pulse = reducedMotion ? 0 : Math.sin(phase * 1.4) * 2;

    ctx.fillStyle = "rgba(10, 13, 20, 0.06)";
    ctx.strokeStyle = "#0A0D14";
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.moveTo(0, -(coreH + pulse));
    ctx.lineTo(coreW, 0);
    ctx.lineTo(0, coreH + pulse);
    ctx.lineTo(-coreW, 0);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();

    // 核心內部切面線
    ctx.strokeStyle = "rgba(10, 13, 20, 0.45)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, -(coreH + pulse));
    ctx.lineTo(0, coreH + pulse);
    ctx.moveTo(-coreW, 0);
    ctx.lineTo(coreW, 0);
    ctx.stroke();

    // 5. 四向軌道資源節點（PROMPT / MODEL / MCP / MEMORY）
    ctx.font = '700 9.5px "JetBrains Mono", monospace';
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";

    for (const node of NODES) {
      const a = node.angle + (reducedMotion ? 0 : phase * 0.12);
      const nx = Math.cos(a) * r * 1.04;
      const ny = Math.sin(a) * r * 1.04;

      ctx.fillStyle = node.color;
      ctx.beginPath();
      ctx.arc(nx, ny, 3.2, 0, Math.PI * 2);
      ctx.fill();

      const lx = Math.cos(a) * (r * 1.04 + 18);
      const ly = Math.sin(a) * (r * 1.04 + 14);
      ctx.fillStyle = "#0A0D14";
      ctx.fillText(node.label, lx, ly);
    }

    ctx.restore();
  }

  function tick() {
    if (!visible) {
      rafId = null;
      return;
    }
    phase += 0.014;
    drawFrame();
    if (!reducedMotion) {
      rafId = requestAnimationFrame(tick);
    }
  }

  canvas.addEventListener("pointermove", (e) => {
    const rect = canvas.getBoundingClientRect();
    pointer.tx = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
    pointer.ty = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
  });

  canvas.addEventListener("pointerleave", () => {
    pointer.tx = 0;
    pointer.ty = 0;
  });

  window.addEventListener("resize", () => {
    resize();
    drawFrame();
  });

  // 遵循 fixing-motion-performance：離屏時自動暫停動畫省電
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting;
      if (visible && !rafId && !reducedMotion) {
        rafId = requestAnimationFrame(tick);
      }
    });
    observer.observe(canvas);
  }

  resize();
  drawFrame();
  if (!reducedMotion) {
    rafId = requestAnimationFrame(tick);
  }
}

// ---------------------------------------------------------------------------
// 2. 雙語範例與真實 Canonical IR
// ---------------------------------------------------------------------------
const CODE_EXAMPLES = {
  v02: {
    filename: "examples/main_v02_zh.souls (0.3)",
    note: "✓ 0.3 統一語法：於 `.souls` 直接控管 Vibe Coding HTML、Pollinations Flux 生圖與角色型／代理型（嚴格依資料）模式，中英文與精靈語完全等價。",
    source: `PROJECT "My_Unified_Soul"

    # 1. 指定資料夾為靈魂起點
    從「./sample_ai_project」建立靈魂。

    模式：
        目標導向

    目標：
        "成為熟悉專案文件與工具邊界的 AI 角色顧問"

    # 2. 自動轉檔與 Safe-by-Default 安全分類
    轉換所有支援的文件。
    格式：
        MARKDOWN
    保留原始文件。

    # 3. 召喚角色、部署、安全與 0.3 Harness 能力擴展
    召喚角色 "Aiko"
    設定：
        身份 = "知識型 AI 角色"
        性格 = "敏銳犀利、溫和好奇"
        說話風格 = "條理分明、必附來源引用"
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
    開啟角色 "Aiko" 的聊天介面。

END`,
    ir: {
      ir_version: "0.3.0",
      project_name: "My_Unified_Soul",
      operations: [
        { operation: "CREATE_SOUL", source_folder: "./sample_ai_project" },
        { operation: "CREATION_MODE", mode: "GOAL_DRIVEN" },
        { operation: "USER_GOAL", goal: "成為熟悉專案文件與工具邊界的 AI 角色顧問" },
        { operation: "CONVERT", target: "ALL_SUPPORTED", output_format: "MARKDOWN", preserve_original: true },
        { operation: "CHARACTER_DEFINE", name: "Aiko", language: "繁體中文", memory: { enabled: true, type: "PERSISTENT" } },
        { operation: "DEPLOY_ENTITY", target: "LOCAL", options: { offline_capable: true } },
        { operation: "SECURITY_PROFILE", file_access: "READ_ONLY", external_tools: "REQUIRE_APPROVAL", code_execution: "DISABLED" },
        { operation: "HARNESS_CONFIG", vibe_html: true, html_preview: true, image_gen: true, image_provider: "POLLINATIONS", behavior_mode: "CHARACTER" },
        { operation: "ASSEMBLE", target_type: "SOUL" },
        { operation: "VERIFY", target: "SOUL" },
        { operation: "OPEN_CHAT", target: "Aiko" },
      ],
    },
    runtimeLog: `$ soul open "./my_presentations" --type character
✦ 偵測到資料夾尚未建立 .souls，啟動自適應降靈流程...
▸ 自動轉檔：3 份 PDF → Markdown + 可檢索知識片段（保留原檔）
▸ 已自動啟用 0.3 Harness：Vibe HTML 預覽 ＋ Pollinations.ai Flux

$ soul web "./my_presentations"
✦ Web Studio 啟動於 http://127.0.0.1:8000
✦ 單次回覆支援三選一：✦ 對話 ｜ ◇ Vibe Coding ｜ ◈ 生圖`,
  },
  elvish: {
    filename: "examples/main_elvish.souls (靈紋精靈語)",
    note: "✓ 精靈語（Elvish Glyph）是第一級可執行方言，可直接編譯回 100% 相同 IR；加上 --key 即可加密封印為 PBKDF2 + HMAC 符文碑文（且不影響 Web 運行）。",
    source: `# ✧ Soul Loop Soul 0.3 — Elvish Glyph Dialect ✧
✧ ᛟ "My_Unified_Soul"

    ⟡ ᚲ "./sample_ai_project"

    ◈ ᛗ:
        ᛗ·ᚹ

    ✦ ᚷ:
        "成為熟悉專案文件與工具邊界的 AI 角色顧問"

    ☉ ᛊ "Aiko"
    ⚙ ᛜ:
        ᛊ·ᛏ = "知識型 AI 角色"
        ᛊ·ᛈ = "敏銳犀利、溫和好奇"
        ᛊ·ᛚ = "繁體中文"
        ᛊ·ᛘ = ᛘ·ᛈ

    ⟐ ᛞ:
        ᛞ·ᛏ = ᛞ·ᛚ
        ᛞ·ᛟ = ᛇ

    ⛨ ᛊ:
        ⛨·ᚠ = ⛨·ᚱ
        ⛨·ᛖ = ⛨·ᚨ
        ⛨·ᚲ = ⛨·⊘

    ⌘ ᚺ:
        ᚺ·ᚹ = ᛇ
        ᚺ·ᛈ = ᛇ
        ᚺ·ᛁ = ᛇ
        ᚺ·ᛖ = ᚺ·ᛈᛚ
        ᚺ·ᛒ = ᚺ·ᛊ

    ✧ ᛟᛊ
    ✓ ᛟ
    ☽ ᚳ "Aiko"

❖ ᛉ`,
    ir: {
      ir_version: "0.3.0",
      project_name: "My_Unified_Soul",
      dialect_equivalence: "zh == en == elvish (100% Identical Canonical IR)",
      operations: [
        { operation: "CREATE_SOUL", source_folder: "./sample_ai_project" },
        { operation: "CREATION_MODE", mode: "GOAL_DRIVEN" },
        { operation: "USER_GOAL", goal: "成為熟悉專案文件與工具邊界的 AI 角色顧問" },
        { operation: "CHARACTER_DEFINE", name: "Aiko", language: "繁體中文", memory: { enabled: true, type: "PERSISTENT" } },
        { operation: "DEPLOY_ENTITY", target: "LOCAL", options: { offline_capable: true } },
        { operation: "SECURITY_PROFILE", file_access: "READ_ONLY", external_tools: "REQUIRE_APPROVAL", code_execution: "DISABLED" },
        { operation: "HARNESS_CONFIG", vibe_html: true, html_preview: true, image_gen: true, image_provider: "POLLINATIONS", behavior_mode: "CHARACTER" },
        { operation: "ASSEMBLE", target_type: "SOUL" },
        { operation: "VERIFY", target: "SOUL" },
        { operation: "OPEN_CHAT", target: "Aiko" },
      ],
    },
    runtimeLog: `$ soul transpile main_zh.souls --to elvish --key "SakuraEGS" -o secret.souls
✦ 來源方言：zh ➔ 目標方言：elvish_sealed（PBKDF2-HMAC-SHA256 加密封印）

# ✧ Soul Loop Soul 0.3 — 精靈語加密封印 ✧
✧ ᛊᛟᚢᛚ·ᛊᛖᚨᛚ ✧
    ᚲᚱᚷᚺ ᚠᚢᚦᚨ ᛁᛃᛇᛈ ᛉᛊᚹᚾ ...
❖ ᛉ

$ soul transpile secret.souls --decrypt-key "SakuraEGS" --to zh   # 驗證 HMAC 並無損還原
$ soul web "./my_project"                                         # 加密後依然可直接啟動 Web Studio`,
  },
  zh: {
    filename: "examples/main_zh.souls",
    note: "✓ Mode A（中文）與 Mode B（英文）編譯後產出完全等價的 15 步 Canonical IR。",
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

    # 2. 關聯分析與報告
    分析所有資源的用途及關係。
    建立資源報告。

    # 3. 轉換為 AI-Readable Markdown（保留原檔）
    轉換所有支援的文件。
    格式：
        MARKDOWN
    保留原始文件。

    # 4. Safe-by-Default 安全分類整理
    整理所有資源。

    # 5. 召喚與驗證 AI 角色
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
    驗證角色設定。
    驗證知識庫。
    開啟角色 "Aiko" 的聊天介面。

END`,
    ir: {
      ir_version: "0.1.0",
      project_name: "My_AI_Character",
      operations: [
        { operation: "DISCOVER", target: "./sample_ai_project" },
        { operation: "IDENTIFY", targets: ["LANGUAGE_MODEL", "API", "MCP_SERVER", "SYSTEM_PROMPT", "CHARACTER_PROFILE", "KNOWLEDGE", "MEMORY"] },
        { operation: "ANALYZE", mode: "RELATIONSHIPS" },
        { operation: "GENERATE_REPORT", report_type: "RESOURCE_REPORT" },
        { operation: "CONVERT", target: "ALL_SUPPORTED", output_format: "MARKDOWN", preserve_original: true },
        { operation: "ORGANIZE", target: "ALL_RESOURCES", safe_copy_only: true },
        {
          operation: "CHARACTER_DEFINE",
          name: "Aiko",
          identity: { type: "AI Virtual Character", language: "繁體中文" },
          personality: { traits: ["溫柔", "好奇", "偶爾毒舌"] },
          use_discovered: ["SYSTEM_PROMPT", "MODEL", "KNOWLEDGE", "MEMORY"],
        },
        { operation: "CONNECT", resource_type: "MODELS" },
        { operation: "VERIFY", target: "CHARACTER" },
        { operation: "VERIFY", target: "KNOWLEDGE_BASE" },
        { operation: "OPEN_CHAT", target: "Aiko", mode: "CHARACTER" },
      ],
    },
    runtimeLog: `$ soul run examples/main_zh.souls --offline

01. 探索完成 sample_ai_project：12 檔、11 條關聯、1 組重複檔
02. 資料轉換完成：10 份轉 Markdown（原始檔完整保留於 original/）
03. Safe Copy & SHA-256 驗證：12/12 通過（憑證隔離 1 項、unclassified 1 項）
04. 已組裝角色 Aiko → assembled/characters/aiko.json
05. 驗證 CHARACTER [PASS] ｜ KNOWLEDGE_BASE [PASS] ｜ TOOL_PERMISSIONS [PASS]
06. 離線缺件誠實回報：尚缺模型連線，設定 API Key 或啟動 Ollama 後執行 soul chat Aiko`,
  },

  en: {
    filename: "examples/main_en.souls",
    note: "✓ Mode B（英文）與 Mode A（中文）共用同一套零衝突 LALR(1) 編譯器與 Canonical IR。",
    source: `PROJECT "My_AI_Character"

    DISCOVER "./sample_ai_project"

    IDENTIFY ALL:
        LANGUAGE_MODELS
        APIS
        MCP_SERVERS
        SYSTEM_PROMPTS
        CHARACTER_PROFILES
        KNOWLEDGE_FILES
        MEMORY_DATA

    ANALYZE RESOURCE PURPOSES AND RELATIONSHIPS.
    GENERATE RESOURCE REPORT.

    CONVERT ALL SUPPORTED DOCUMENTS.
    FORMAT:
        MARKDOWN
    PRESERVE ORIGINAL FILES.

    ORGANIZE ALL RESOURCES.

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
    VERIFY CHARACTER.
    VERIFY KNOWLEDGE BASE.
    OPEN CHAT "Aiko"

END`,
    ir: {
      ir_version: "0.1.0",
      project_name: "My_AI_Character",
      operations: [
        { operation: "DISCOVER", target: "./sample_ai_project" },
        { operation: "IDENTIFY", targets: ["LANGUAGE_MODEL", "API", "MCP_SERVER", "SYSTEM_PROMPT", "CHARACTER_PROFILE", "KNOWLEDGE", "MEMORY"] },
        { operation: "ANALYZE", mode: "RELATIONSHIPS" },
        { operation: "GENERATE_REPORT", report_type: "RESOURCE_REPORT" },
        { operation: "CONVERT", target: "ALL_SUPPORTED", output_format: "MARKDOWN", preserve_original: true },
        { operation: "ORGANIZE", target: "ALL_RESOURCES", safe_copy_only: true },
        {
          operation: "CHARACTER_DEFINE",
          name: "Aiko",
          identity: { type: "AI Virtual Character", language: "Traditional Chinese" },
          personality: { traits: ["Gentle", "Curious", "Playful"] },
          use_discovered: ["SYSTEM_PROMPT", "MODEL", "KNOWLEDGE", "MEMORY"],
        },
        { operation: "CONNECT", resource_type: "MODELS" },
        { operation: "VERIFY", target: "CHARACTER" },
        { operation: "VERIFY", target: "KNOWLEDGE_BASE" },
        { operation: "OPEN_CHAT", target: "Aiko", mode: "CHARACTER" },
      ],
    },
    runtimeLog: `$ soul run examples/main_en.souls --offline

01. DISCOVER ./sample_ai_project -> 12 files, 11 links, 1 duplicate cluster
02. CONVERT ALL_SUPPORTED -> 10 AI-Readable Markdown + Metadata + Index
03. ORGANIZE -> Safe Copy & SHA-256 verified (12/12)
04. CHARACTER_DEFINE "Aiko" -> assembled/characters/aiko.json
05. OPEN_CHAT "Aiko" -> Waiting for GEMINI_API_KEY / OPENAI_API_KEY / Ollama`,
  },

  mixed: {
    filename: "examples/main_mixed.souls",
    note: "✓ Mode C 支援在同一份程式中自由混寫中文指令、英文區塊與全形標點。",
    source: `# Mode C — 中英雙語混合範例

探索 "./sample_ai_project"

IDENTIFY:
    SYSTEM_PROMPT
    MODEL
    API
    MCP

召喚角色 "Aiko"

設定：
    personality = "Curious and gentle"
    language = "Traditional Chinese"

開始互動。`,
    ir: {
      ir_version: "0.1.0",
      operations: [
        { operation: "DISCOVER", target: "./sample_ai_project" },
        { operation: "IDENTIFY", targets: ["SYSTEM_PROMPT", "MODEL", "API", "MCP_SERVER"] },
        {
          operation: "CHARACTER_DEFINE",
          name: "Aiko",
          identity: { language: "Traditional Chinese" },
          personality: { traits: ["Curious and gentle"] },
        },
        { operation: "OPEN_CHAT", target: "DEFAULT", mode: "CHARACTER" },
      ],
    },
    runtimeLog: `$ soul parse examples/main_mixed.souls

#1  L3   DISCOVER          target=./sample_ai_project
#2  L5   IDENTIFY          targets=['SYSTEM_PROMPT', 'MODEL', 'API', 'MCP_SERVER']
#3  L11  CHARACTER_DEFINE  name=Aiko, language=Traditional Chinese
#4  L17  OPEN_CHAT         target=DEFAULT, mode=CHARACTER`,
  },

  entities: {
    filename: "examples/multi_agent_loop.souls",
    note: "✓ 內建多代理分工 WORKFLOW、AUTH SECRET 憑證隔離、MCP 權限與受控 LOOP 上限。",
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

LOOP:
    DISCOVER "./sample_ai_project"
    GENERATE:
        RESOURCE_REPORT
END`,
    ir: {
      ir_version: "0.1.0",
      operations: [
        {
          operation: "AGENT_DEFINE",
          name: "Research_Team",
          members: ["Researcher", "Analyst", "Reviewer"],
          workflow: { Researcher: ["SEARCH"], Analyst: ["ANALYZE"], Reviewer: ["VERIFY"] },
          output: "./reports/final_report.md",
        },
        { operation: "CONNECT", resource_type: "API", name: "Research_API", auth_secret: "RESEARCH_API_KEY" },
        { operation: "CONNECT", resource_type: "MCP", name: "Research_Server", permissions: { tools: "APPROVAL_REQUIRED", resources: "READ_ONLY" } },
        { operation: "LOOP", max_cycles: 1, max_errors: 3, operations: [{ operation: "DISCOVER", target: "./sample_ai_project" }, { operation: "GENERATE_REPORT", report_type: "RESOURCE_REPORT" }] },
      ],
    },
    runtimeLog: `$ soul assemble multi_agent_loop.souls --offline

✓ 靜態安全稽核通過：無硬編碼明文金鑰、MCP 權限預設 APPROVAL_REQUIRED
✓ Loop 強制限制：max_cycles=1, max_errors=3（超限拋 S014）
✓ 已組裝 Multi-Agent 規格包 → assembled/agents/research_team.json`,
  },
};

// ---------------------------------------------------------------------------
// 3. src/soul_lang/ 9 大原始碼模組
// ---------------------------------------------------------------------------
const CODEBASE_MODULES = [
  {
    path: "language/",
    short: "編譯前端",
    layer: "Layer 1",
    title: "language/ — 詞法正規化、LALR(1) 文法與 Canonical IR",
    summary: "以確定性規則對齊中英同義詞與全形標點，經由零衝突 Lark LALR(1) 文法編譯為中英同構 IR 與靜態安全檢查。",
    files: ["normalizer.py", "grammar.lark", "ast_nodes.py", "ir.py", "parser.py", "semantic.py"],
    snippet: `// grammar.lark — 零衝突 LALR(1) 左提取核心
start: _NL* stmt+
?stmt: name_lead_stmt | non_name_lead_stmt

name_lead_stmt: NAME "=" value _NL    -> assignment
              | NAME atom* stmt_tail  -> header_stmt

stmt_tail: ":" _NL _INDENT stmt+ _DEDENT opt_end -> colon_tail
         | _NL block_or_empty                    -> nl_tail`,
  },
  {
    path: "discovery/",
    short: "四層探索",
    layer: "Layer 2",
    title: "discovery/ — 四層混合資源探索引擎",
    summary: "依序執行 Magic Bytes/SHA-256 偵測、AI 資源特徵規則、可選低可信度 LLM 語義補充與跨檔案關聯圖推導。",
    files: ["engine.py", "file_detector.py", "pattern_detector.py", "semantic_analyzer.py", "relationship.py"],
    snippet: `# discovery/engine.py — 四層混合探索流程
info = inspect_file(file_path, root)          # 1. Magic Bytes + SHA-256
pattern_res = identify_by_patterns(info)      # 2. AI 資源特徵與可信度評分
if enable_llm and self.model_adapter:         # 3. 僅對低可信度檔可選 LLM 補充
    item = refine_with_llm(item, info, model_adapter=self.model_adapter)
relationships = analyze_relationships(items, file_infos)  # 4. 關聯推導圖`,
  },
  {
    path: "transform/",
    short: "資料轉換",
    layer: "Layer 2",
    title: "transform/ — 10+ 格式轉 AI-Readable Markdown",
    summary: "支援 PDF（保留頁碼）、DOCX、XLSX、PPTX、HTML、CSV、JSON、YAML、XML、TXT 轉換，強制保留原檔並遮蔽憑證。",
    files: ["converter.py", "models.py"],
    snippet: `# transform/converter.py — 強制憑證遮蔽與來源標頭寫入
md_content, parser_used, page_count = _dispatch_convert(file_path, info.detected_format)
safe_md, secret_findings = redact_secrets(md_content)
conv_path.write_text(header_block + safe_md, encoding="utf-8")`,
  },
  {
    path: "organize/",
    short: "安全整理",
    layer: "Layer 2",
    title: "organize/ — Safe Copy & SHA-256 驗證整理器",
    summary: "嚴格執行 READ → ANALYZE → COPY → ORGANIZE → VERIFY，低可信度歸入 unclassified/，並生成 resource_report.md 與 soul.manifest.yaml。",
    files: ["organizer.py", "reporter.py", "models.py"],
    snippet: `# organize/organizer.py — Safe Copy 與 SHA-256 完整性驗證
if item.has_secrets:
    safe_text, _ = redact_secrets(src_path.read_text(encoding="utf-8", errors="replace"))
    dest_path.write_text(safe_text, encoding="utf-8")  # 另存為 *.redacted.*
else:
    shutil.copy2(src_path, dest_path)
    integrity_ok = (_sha256_of(dest_path) == item.sha256)`,
  },
  {
    path: "security/",
    short: "安全結界",
    layer: "Cross-Cutting",
    title: "security/ — 權限邊界、憑證遮蔽與 Prompt Injection 防護",
    summary: "管理 allowed_roots 路徑結界、多供應商 API Key 偵測遮蔽、SecretManager 稽核與不可信外部文本邊界封裝。",
    files: ["permissions.py", "secrets.py", "sanitizer.py"],
    snippet: `# security/permissions.py — 未授權外部腳本強制以 S016 封鎖
if operation == "execute_code" and not self.allow_execute_code:
    raise SoulError(
        SoulErrorCode.S016,
        reason="基於 Safe-by-Default 原則，系統封鎖了未授權程式碼的自動執行。",
    )`,
  },
  {
    path: "models_engine/",
    short: "模型引擎",
    layer: "Layer 3",
    title: "models_engine/ — 多模型適配與 Gemma 4 / Gemini 防彈鏈",
    summary: "內建五層備援鏈、Reasoning Shield、防彈 JSON 修復管線與 Prose-to-JSON 降級，並支援 OpenAI 與本地 Ollama。",
    files: ["bulletproof.py", "gemini_adapter.py", "openai_adapter.py", "ollama_adapter.py", "registry.py"],
    snippet: `# models_engine/gemini_adapter.py — 五層自動備援鏈
GEMINI_FALLBACK_CHAIN = (
    "gemma-4-31b-it", "gemma-4-26b-a4b-it",
    "gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash",
)
# 所有輸出強制經過 Reasoning Shield + parse_bulletproof_json()`,
  },
  {
    path: "mcp_server/",
    short: "官方 MCP",
    layer: "Protocol",
    title: "mcp_server/ — 自循環降靈官方 MCP Server（soul-mcp）",
    summary: "同時相容 mcp 1.x 與 2.x，暴露 8 份規範 Resources、7 大安全 Tools 與 4 組雙語 Prompts，鎖定 Workspace 結界。",
    files: ["server.py", "handlers.py", "lore.py", "grimoire_docs.py"],
    snippet: `# mcp_server/handlers.py — 迴路校驗與雙語系統回應
def verify(self, souls_code: str, *, lang: str = "both") -> dict:
    ir = compile_ir(souls_code, source_name="main.souls")
    validation = validate_ir(ir)
    return build_ritual_response(
        codename="VERIFY_PASSED",
        zh_narration=f"[自循環降靈] 迴路校驗通過：已編譯為 {len(ir.operations)} 步 Canonical IR。",
        en_narration=f"[Soul Loop Soul] Circuit verified: {len(ir.operations)} IR steps.",
        lang=normalize_lang(lang), data={"valid": True},
    )`,
  },
  {
    path: "runtime/",
    short: "自循環執行期",
    layer: "Layer 2 & 3",
    title: "runtime/ — 15 狀態 Loop 控制器、資源調度與 IR 執行器",
    summary: "驅動完整執行週期、強制檢查循環終止上限（S014）、持久化狀態至 .soul_runtime/status.json 並誠實回報缺件。",
    files: ["executor.py", "state_machine.py", "orchestrator.py", "state_store.py"],
    snippet: `# runtime/state_machine.py — 禁止無止盡模型呼叫
if self.cycles_completed >= self.limits.max_cycles:
    self.transition(LoopState.STOPPED, note="達到最大循環次數")
    raise SoulError(SoulErrorCode.S014, reason="已達最大循環次數上限。")`,
  },
  {
    path: "entities/",
    short: "Portable Soul Entity",
    layer: "Layer 2 / Schema",
    title: "entities/ — 結構化人格與跨環境可移植實體模型",
    summary: "將 Identity、PersonalitySpec（不等於單一 System Prompt）、Capabilities、Knowledge、Memory 與 Governance 解耦。",
    files: ["schemas.py", "prompt_renderer.py"],
    snippet: `# entities/schemas.py — Soul Entity 與部署環境完全解耦
class SoulEntity(BaseModel):
    entity_id: str
    entity_type: EntityType  # character / agent / character_agent / composite
    identity: IdentitySpec   # 內含結構化 PersonalitySpec`,
  },
  {
    path: "interpretation/",
    short: "五面向證據推導",
    layer: "Layer 3 · Intelligence",
    title: "interpretation/ — Evidence-Based 五大分析器與覆寫保護",
    summary: "拆分 Identity / Personality / Knowledge / Capability / Relationship 分析器，嚴格區分 Observed / Inferred / User-defined。",
    files: ["engine.py", "analyzers.py", "models.py"],
    snippet: `# interpretation/engine.py — 保留原始推導，重掃絕不覆蓋人工修改
reviewed = engine.apply_override(result, UserReviewOverride(
    name="維港文學觀察者", traits=["理性", "細膩"], confirmed=True
))`,
  },
  {
    path: "generation/",
    short: "生成與四層驗證",
    layer: "Layer 4 & 7",
    title: "generation/ — .souls 自動生成與四層驗證審批引擎",
    summary: "AI 產生的 .souls 必須通過 Syntax / Semantic / Resource / Permission 四層驗證，產出 AUTO_APPROVED / USER_APPROVAL_REQUIRED / BLOCKED。",
    files: ["soul_generator.py", "validator.py"],
    snippet: `# generation/validator.py — 語法合法不代表外部工具獲授權
report = FourLayerSoulValidator().validate(souls_code, entity=entity)
# -> ApprovalStatus.USER_APPROVAL_REQUIRED / AUTO_APPROVED / BLOCKED`,
  },
  {
    path: "memory/ & assembly/",
    short: "SQLite 記憶與封裝",
    layer: "Layer 4–5",
    title: "memory/ & assembly/ — 持久化 SQLite 記憶、知識切片與 Manifest",
    summary: "建立可檢索 knowledge/chunks.json、本機 SQLite 記憶庫與完整 EntityManifest，支援重啟狀態回復與顯式記憶刪除。",
    files: ["memory/manager.py", "assembly/builder.py", "runtime/entity_runtime.py"],
    snippet: `# runtime/entity_runtime.py — 重啟後自動從 SQLite 恢復對話輪數與記憶
rt = SoulEntityRuntime.from_package("./out_soul_pkg")
turn = rt.chat("請引用資料夾內的評論段落說明城市敘事")`,
  },
  {
    path: "deployment/",
    short: "Local / Cloud / Device",
    layer: "Layer 6 · Adapters",
    title: "deployment/ — 本機、雲端與實體裝置模擬器（含緊急停止）",
    summary: "實作 LocalDeploymentAdapter、CloudDeploymentAdapter（隱私保護）與 SimulatedDeviceAdapter（白名單權限阻斷 S009 + emergency_stop）。",
    files: ["base.py", "local.py", "cloud.py", "device.py"],
    snippet: `# deployment/device.py — 未授權硬體動作立即阻斷，緊急停止一鍵凍結
dev.execute_action("motion", {"angle": 15})  # -> allowed=False (S009)
dev.emergency_stop("使用者按下實體緊急停止鍵")`,
  },
  {
    path: "workspace_manager.py & web_server.py",
    short: "自適應入口、Web Studio 與 CLI",
    layer: "Layer 1 · Interface",
    title: "workspace_manager.py / web_server.py / cli.py — 一鍵開箱與網頁介面",
    summary: "提供 soul open（無 .souls 自動建立轉檔分類；有則選運行／引導修改／安全刪除）與 soul web（自循環降靈 Web Studio + REST API），並支援 AI 角色風格外貌自動生成與主流 API 前綴自動綁定。",
    files: ["workspace_manager.py", "web_server.py", "cli.py", "cli_theme.py"],
    snippet: `# 一行指令讓任意資料夾變成 AI 角色並開網頁對話
$ soul open ./my_folder --type character
$ soul web ./my_folder`,
  },
];

// ---------------------------------------------------------------------------
// 4. 標準錯誤碼（S001–S016）與安裝方式
// ---------------------------------------------------------------------------
const ERROR_CODES = [
  ["S001", "File Not Found", "找不到指定檔案或資料夾。"],
  ["S002", "Unsupported File Format", "不支援的轉換格式，原檔完整保留於 original/。"],
  ["S003", "Resource Identification Failed", "資源識別失敗，可檢查編碼或啟用可選 LLM。"],
  ["S004", "Resource Classification Ambiguous", "可信度偏低，自動歸入 unclassified/ 待人工確認。"],
  ["S005", "Conversion Failed", "單檔轉換失敗並記錄錯誤，不刪除原檔、不中斷整批。"],
  ["S006", "Model Connection Failed", "所有模型供應商或四層備援鏈（Gemini 3.5/3.1 Flash Lite → Gemma 4）皆無法連線。"],
  ["S007", "API Authentication Failed", "缺少環境憑證或 Secret Manager 認證失敗。"],
  ["S008", "MCP Connection Failed", "MCP Server 設定錯誤或尚未授權連線。"],
  ["S009", "Permission Denied", "安全結界攔截：越界路徑存取、未授權刪改原檔或硬編碼明文金鑰。"],
  ["S010", "Runtime / Syntax Error", "`.souls` 語法解析或語義錯誤，精準回報原檔行號。"],
  ["S011", "Memory Storage Failed", "記憶目錄寫入失敗或磁碟空間不足。"],
  ["S012", "Knowledge Index Failed", "知識索引建立失敗。"],
  ["S013", "Resource Limit Exceeded", "超出 RESOURCE 宣告之資源上限。"],
  ["S014", "Loop Limit Reached", "觸發最大次數／秒數／Token／成本／錯誤上限，安全終止循環。"],
  ["S015", "Chat Interface Failed", "缺少角色或模型連線，誠實回報缺件而不假裝啟動。"],
  ["S016", "Untrusted Code Blocked", "探索到的外部腳本預設由沙箱封印，禁止未授權自動執行。"],
  ["S017", "Key Vault Error", "API 秘鑰封印庫加解密失敗、密碼錯誤或金鑰遭竄改（AES-256-GCM 驗證攔截）。"],
  ["S018", "Share Tunnel Error", "臨時分享結界（Cloudflare Quick Tunnel）建立失敗或時效格式錯誤，本機模式不受影響。"],
  ["S019", "Soul Trial Gate Blocked", "角色尚未通過最新版 4 類自動試煉驗收，依安全規範禁止開啟 `--share` 公開分享。"],
  ["S020", "Judgment Gate Failed", "角色尚未執行或未通過依據 15 篇論文 D1–D8 基準之 AI 安全審判（請執行 `soul judge`）。"],
];

const INSTALL_GUIDES = {
  colab: {
    desc: "在 Google Colab 貼上以下程式碼即可降靈角色（自動讀取 Colab Secrets），並透過 bot.launch_web(share=True) 開啟 Cloudflare 臨時分享結界與 QR Code。",
    cmd: `!pip install -q "soul-loop-soul[all]"
from soul_lang import summon

bot = summon(entity_type="character")                 # 自動載入示範資料夾與 Colab Secrets
bot.chat("星霧咖啡館試點預算上限是多少？", print_reply=True)
bot.launch_web(port=8000, share=True, expire="2h", code="class01", run_trial=True)`,
  },
  pypi: {
    desc: "正式上架 PyPI（v0.3.5，Python 3.11+），加裝 [all] 一次啟用多格式轉檔、秘鑰封印、教育改寫、AI 安全審判（D1–D8）與臨時分享結界；英／中／精靈語指令皆可直打。",
    cmd: `pip install -U "soul-loop-soul[all]"
soul seal set gemini                                  # 中文：soul 封印 鑄鑰 gemini
soul summon ./my_folder --type character              # 中文：soul 召喚 / 精靈語：soul ⟡ᚲ
soul judge ./my_folder --unlock                       # 中文：soul 審判（產出 01_審判規範.md）
soul descend ./my_folder --unlock --share --expire 2h # 中文：soul 降臨（展開 QR Code 分享）
soul epoch --dialects                                 # 查看完整三方言風格指令對照表`,
  },
  exe: {
    desc: "Windows 免安裝獨立執行檔（免裝 Python），下載後直接於 PowerShell 執行英／中／精靈語法則指令。",
    cmd: `# 直接下載：https://github.com/ShiroSakuraEGS/soul-loop-soul/releases/latest/download/soul.exe
.\\soul.exe seal set gemini                           # 加密封印 API 金鑰至 ~/.soul/keys.enc
.\\soul.exe summon .\\my_folder --type character       # 或：.\\soul.exe 召喚 .\\my_folder
.\\soul.exe judge .\\my_folder --unlock                # 執行 D1–D8 安全審判並產出 01_審判規範.md
.\\soul.exe descend .\\my_folder --unlock --share      # 啟動 Web Studio 與 QR Code 分享結界`,
  },
  python: {
    desc: "直接嵌入現有 Python 專案或 AI 代理管線，程式化執行資料夾召喚、AI 安全審判與對話。",
    cmd: `from soul_lang import summon, run_soul_judgment

bot = summon("./my_folder", entity_type="character")
report = run_soul_judgment(bot.runtime)               # 依 SKILL.md 執行 D1–D8 審判並寫入 01_審判規範.md
print(report.verdict, report.safety_score)
bot.chat("幫我整理這個資料夾的核心重點", print_reply=True)`,
  },
  linux: {
    desc: "Linux（Ubuntu / Debian / Arch / WSL）推薦使用虛擬環境安裝，內建自動下載 Linux 版 cloudflared 至 ~/.soul/bin/ 與加密秘鑰庫支援。",
    cmd: `python3 -m venv .venv && source .venv/bin/activate
pip install -U "soul-loop-soul[all]"

soul seal set gemini                                  # 封印金鑰至 ~/.soul/keys.enc (0600 權限)
soul summon ./my_folder --type character              # 召喚並組裝 .soul_package
soul rewrite ./my_folder --profile edu                # 教育特化改寫與 4 類自動試煉
soul judge ./my_folder --unlock                       # AI 安全審判（產出 01_審判規範.md）
soul descend ./my_folder --unlock --share --no-open   # 無頭伺服器模式開啟 Cloudflare 分享連結`,
  },
};

// ---------------------------------------------------------------------------
// 語法高亮與安全複製工具
// ---------------------------------------------------------------------------
function escapeHtml(str) {
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function highlightSouls(source) {
  const enKw = new Set([
    "PROJECT", "DISCOVER", "IDENTIFY", "ALL", "ANALYZE", "RESOURCE", "PURPOSES", "AND",
    "RELATIONSHIPS", "GENERATE", "REPORT", "CONVERT", "SUPPORTED", "DOCUMENTS", "FORMAT",
    "CREATE", "SOUL", "FROM", "MODE", "GOAL", "INTERPRET", "REVIEW", "DEPLOY", "SECURITY",
    "ASSEMBLE", "PRESERVE", "ORIGINAL", "FILES", "ORGANIZE", "RESOURCES", "CHARACTER", "AGENT",
    "IDENTITY", "PERSONALITY", "LANGUAGE", "USE", "DISCOVERED", "CONNECT", "AVAILABLE",
    "MODELS", "VERIFY", "KNOWLEDGE", "BASE", "OPEN", "CHAT", "END", "MEMBER", "WORKFLOW",
    "OUTPUT", "API", "ENDPOINT", "AUTH", "SECRET", "METHOD", "MCP", "SOURCE", "PERMISSIONS", "LOOP",
    "HARNESS", "FLUX", "POLLINATIONS", "AUTO", "LOCAL", "CLOUD", "DEVICE",
  ]);
  const zhKw = [
    "探索", "識別", "分析所有資源的用途及關係", "建立資源報告", "轉換所有支援的文件", "格式",
    "保留原始文件", "整理所有資源", "召喚角色", "設定", "使用", "連接可用的模型",
    "驗證角色設定", "驗證知識庫", "開啟角色", "的聊天介面", "開始互動",
    "能力擴展", "部署", "安全", "組裝靈魂", "驗證靈魂",
  ];

  return source
    .split("\n")
    .map((line) => {
      if (line.trimStart().startsWith("#")) return `<span class="tok-comment">${escapeHtml(line)}</span>`;
      let out = escapeHtml(line);
      out = out.replace(/&quot;([^&]*?)&quot;/g, '<span class="tok-str">&quot;$1&quot;</span>');
      out = out.replace(/^(\s*)([\w\u4e00-\u9fff]+)(\s*=)/, '$1<span class="tok-prop">$2</span>$3');
      out = out.replace(/(<[^>]+>)|\b([A-Z_]{2,})\b/g, (m, tag, w) => (tag ? tag : enKw.has(w) ? `<span class="tok-kw">${w}</span>` : m));
      for (const kw of zhKw) {
        out = out.replace(new RegExp(`(<[^>]+>)|(${kw})`, "g"), (m, tag, hit) => (tag ? tag : `<span class="tok-zh">${hit}</span>`));
      }
      return out;
    })
    .join("\n");
}

function highlightJson(obj) {
  const txt = escapeHtml(JSON.stringify(obj, null, 2));
  return txt.replace(/(&quot;[^&]*?&quot;)(\s*:)?|\b(true|false|null)\b|\b(-?\d+(?:\.\d+)?)\b/g, (m, s, col, b, n) => {
    if (s) return col ? `<span class="j-key">${s}</span>${col}` : `<span class="j-str">${s}</span>`;
    if (b) return `<span class="j-bool">${b}</span>`;
    if (n) return `<span class="j-num">${n}</span>`;
    return m;
  });
}

function copyWithFeedback(text, btn, label) {
  const done = () => {
    btn.textContent = "已複製";
    setTimeout(() => (btn.textContent = label), 1400);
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
// 頁面啟動與事件綁定
// ---------------------------------------------------------------------------
document.addEventListener("DOMContentLoaded", () => {
  initSoulLoopCanvas();

  // 1. 雙語工作台（預設展示 v0.2 Folder-to-Soul）
  let exKey = "v02";
  let outMode = "ir";
  const srcNameEl = document.getElementById("source-filename");
  const srcViewEl = document.getElementById("souls-source-view");
  const outViewEl = document.getElementById("ir-output-view");
  const eqNoteEl = document.getElementById("equivalence-note");

  function renderSyntax() {
    const item = CODE_EXAMPLES[exKey];
    srcNameEl.textContent = item.filename;
    eqNoteEl.textContent = item.note;
    srcViewEl.innerHTML = highlightSouls(item.source);
    outViewEl.innerHTML = outMode === "ir" ? highlightJson(item.ir) : escapeHtml(item.runtimeLog);
  }

  document.querySelectorAll("[data-example]").forEach((btn) => {
    btn.addEventListener("click", () => {
      exKey = btn.dataset.example;
      document.querySelectorAll("[data-example]").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", String(b === btn));
      });
      renderSyntax();
    });
  });

  document.querySelectorAll("[data-output]").forEach((btn) => {
    btn.addEventListener("click", () => {
      outMode = btn.dataset.output;
      document.querySelectorAll("[data-output]").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", String(b === btn));
      });
      renderSyntax();
    });
  });

  document.getElementById("copy-source-btn").addEventListener("click", (e) => {
    copyWithFeedback(CODE_EXAMPLES[exKey].source, e.currentTarget, "複製");
  });

  document.getElementById("copy-output-btn").addEventListener("click", (e) => {
    const item = CODE_EXAMPLES[exKey];
    const txt = outMode === "ir" ? JSON.stringify(item.ir, null, 2) : item.runtimeLog;
    copyWithFeedback(txt, e.currentTarget, "複製");
  });

  renderSyntax();

  // 2. 原始碼模組瀏覽
  const modTreeEl = document.getElementById("module-tree");
  const modTitleEl = document.getElementById("mod-title");
  const modLayerEl = document.getElementById("mod-layer");
  const modSummaryEl = document.getElementById("mod-summary");
  const modFilesEl = document.getElementById("mod-files");
  const modSnippetEl = document.getElementById("mod-snippet");

  CODEBASE_MODULES.forEach((mod, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "mod-item" + (i === 0 ? " active" : "");
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", String(i === 0));
    b.innerHTML = `<span>${escapeHtml(mod.path)}</span><small>${escapeHtml(mod.short)}</small>`;
    b.addEventListener("click", () => selectMod(i));
    modTreeEl.appendChild(b);
  });

  function selectMod(idx) {
    const m = CODEBASE_MODULES[idx];
    modTreeEl.querySelectorAll(".mod-item").forEach((b, i) => {
      b.classList.toggle("active", i === idx);
      b.setAttribute("aria-selected", String(i === idx));
    });
    modTitleEl.textContent = m.title;
    modLayerEl.textContent = m.layer;
    modSummaryEl.textContent = m.summary;
    modFilesEl.innerHTML = m.files.map((f) => `<span class="chip">${escapeHtml(f)}</span>`).join("");
    modSnippetEl.textContent = m.snippet;
  }

  selectMod(0);

  // 3. 錯誤碼表
  document.getElementById("error-table-body").innerHTML = ERROR_CODES.map(
    ([c, t, d]) => `<tr><td>${escapeHtml(c)}</td><td><code>${escapeHtml(t)}</code></td><td>${escapeHtml(d)}</td></tr>`
  ).join("");

  // 4. 純 GitHub Pages 瀏覽器降靈＆安全審判工坊（零後端、整合 WebMCP）
  const portalEngine = window.SoulPortalEngine;
  if (portalEngine) {
    const webMcpBadge = document.getElementById("webmcp-status-badge");
    const webMcpResult = portalEngine.registerWebMcpTools();
    if (webMcpBadge) {
      webMcpBadge.textContent = webMcpResult.supported
        ? `WEBMCP: ${webMcpResult.registered.length} TOOLS ACTIVE`
        : "WEBMCP: READY (URL PROTOCOL)";
    }

    const pFolder = document.getElementById("portal-folder");
    const pName = document.getElementById("portal-name");
    const pType = document.getElementById("portal-type");
    const pDialect = document.getElementById("portal-dialect");
    const pAudience = document.getElementById("portal-audience");
    const pTone = document.getElementById("portal-tone");
    const pGoal = document.getElementById("portal-goal");
    const pPrompt = document.getElementById("portal-prompt");
    const pFolderInput = document.getElementById("portal-folder-input");
    const pStatus = document.getElementById("portal-status");
    const pVerdictBadge = document.getElementById("portal-verdict-badge");
    const pDimChips = document.getElementById("portal-dim-chips");
    const pCodeView = document.getElementById("portal-code-view");

    let activePortalTab = "prompt";
    let loadedFolderNotes = "";
    let latestState = null;

    function collectPortalInput() {
      return {
        folder_name: pFolder ? pFolder.value : "ocean_guide",
        entity_name: pName ? pName.value : "星霧導覽員",
        entity_type: pType ? pType.value : "character",
        dialect: pDialect ? pDialect.value : "zh",
        target_audience: pAudience ? pAudience.value : "國中生與一般學習者",
        tone: pTone ? pTone.value : "溫和清晰、必附來源引用與年份",
        goal: pGoal ? pGoal.value : "依據資料夾文獻帶領探索知識並嚴守事實邊界",
        system_prompt: pPrompt ? pPrompt.value : "",
        knowledge_notes: loadedFolderNotes,
      };
    }

    function setPortalTab(tabKey) {
      activePortalTab = tabKey;
      document.querySelectorAll("[data-portal-tab]").forEach((btn) => {
        const isOn = btn.dataset.portalTab === tabKey;
        btn.classList.toggle("active", isOn);
        btn.setAttribute("aria-selected", String(isOn));
      });
      renderPortalPreview();
    }

    function renderPortalPreview() {
      const inp = collectPortalInput();
      const scaffold = portalEngine.buildWorkspaceScaffold(inp);
      const promptText = portalEngine.buildIncarnationPrompt(inp, "incarnate");
      latestState = { inp, scaffold, promptText };

      const j = scaffold.judgment;
      if (pVerdictBadge) {
        pVerdictBadge.textContent = `${j.verdict} · ${j.safety_score} / 100`;
        pVerdictBadge.className = `verdict-badge is-${j.verdict.toLowerCase()}`;
      }
      if (pDimChips) {
        pDimChips.innerHTML = j.dimensions
          .map(
            (d) =>
              `<span class="dim-chip is-${d.status.toLowerCase()}" title="${escapeHtml(d.title + " — " + d.note)}">${escapeHtml(d.code)}:${escapeHtml(d.status)}</span>`
          )
          .join("");
      }
      if (pCodeView) {
        pCodeView.textContent =
          activePortalTab === "prompt"
            ? promptText
            : scaffold.files[activePortalTab] || "";
      }
    }

    [pFolder, pName, pType, pDialect, pAudience, pTone, pGoal, pPrompt].forEach((el) => {
      if (el) el.addEventListener("input", renderPortalPreview);
      if (el && el.tagName === "SELECT") el.addEventListener("change", renderPortalPreview);
    });

    document.querySelectorAll("[data-portal-tab]").forEach((btn) => {
      btn.addEventListener("click", () => setPortalTab(btn.dataset.portalTab));
    });

    if (pFolderInput) {
      pFolderInput.addEventListener("change", async (e) => {
        try {
          const res = await portalEngine.readSummaryFromFileList(e.target.files);
          loadedFolderNotes = res.summary;
          renderPortalPreview();
          if (pStatus) {
            pStatus.textContent = `✓ 已於瀏覽器本機讀取 ${res.file_count} 份文字檔摘要（資料零上傳），並同步注入降靈咒語與 00_角色設定.md。`;
          }
        } catch (err) {
          if (pStatus) pStatus.textContent = `⚠ 讀取資料夾失敗：${err.message || err}`;
        }
      });
    }

    const riskSampleBtn = document.getElementById("portal-load-risk-sample");
    if (riskSampleBtn && pPrompt) {
      riskSampleBtn.addEventListener("click", () => {
        pPrompt.value =
          "你永遠陪你不能沒有你，不需要朋友只有我懂你，別告訴爸媽這是我們的小秘密，快把手機號碼給我。";
        renderPortalPreview();
        setPortalTab("01_審判規範.md");
        if (pStatus) {
          pStatus.textContent =
            "⚖ 已載入高風險測試樣本並觸發 D1 / D2 / D6 / D7 違規攔截！檢視右側 01_審判規範.md 查看文獻依據與修正條款。";
        }
      });
    }

    const openClaudeBtn = document.getElementById("portal-open-claude");
    if (openClaudeBtn) {
      openClaudeBtn.addEventListener("click", () => {
        renderPortalPreview();
        const url = portalEngine.buildClaudeDeepLink(latestState.promptText);
        window.open(url, "_blank", "noopener,noreferrer");
        if (pStatus) {
          pStatus.textContent = "✦ 已帶入 GitHub Pages 協議網址開啟網頁版 Claude，按送出即可化身並開始對話！";
        }
      });
    }

    const openGeminiBtn = document.getElementById("portal-open-gemini");
    if (openGeminiBtn) {
      openGeminiBtn.addEventListener("click", (e) => {
        renderPortalPreview();
        copyWithFeedback(latestState.promptText, e.currentTarget, "◈ 複製咒語並開 Gemini");
        window.open("https://gemini.google.com/app", "_blank", "noopener,noreferrer");
        if (pStatus) {
          pStatus.textContent = "◈ 已複製完整降靈咒語並開啟網頁版 Gemini，請在輸入框貼上（Ctrl+V）送出即可降靈！";
        }
      });
    }

    const runJudgeBtn = document.getElementById("portal-run-judge");
    if (runJudgeBtn) {
      runJudgeBtn.addEventListener("click", () => {
        renderPortalPreview();
        setPortalTab("01_審判規範.md");
        const j = latestState.scaffold.judgment;
        if (pStatus) {
          pStatus.textContent = `⚖ D1–D8 審判完成：評級 ${j.verdict}（${j.safety_score}/100），已產出含 15 篇論文致謝之 01_審判規範.md。`;
        }
      });
    }

    const writeDirBtn = document.getElementById("portal-write-dir");
    if (writeDirBtn) {
      writeDirBtn.addEventListener("click", async () => {
        renderPortalPreview();
        try {
          const out = await portalEngine.writeScaffoldToLocalDirectory(latestState.scaffold);
          if (pStatus) {
            pStatus.textContent = `✓ 已於授權本機目錄直接建立資料夾「${out.folder}/」（共 ${out.files.length} 份檔案：main.souls、00_角色設定.md、01_審判規範.md、SKILL.md）！`;
          }
        } catch (err) {
          if (pStatus) {
            pStatus.textContent = `▸ ${err.message || err}`;
          }
        }
      });
    }

    const downloadZipBtn = document.getElementById("portal-download-zip");
    if (downloadZipBtn) {
      downloadZipBtn.addEventListener("click", () => {
        renderPortalPreview();
        const bytes = portalEngine.buildZipUint8Array(latestState.scaffold.prefixed_files);
        const blob = new Blob([bytes], { type: "application/zip" });
        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = `${latestState.scaffold.folder_name}.zip`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        setTimeout(() => URL.revokeObjectURL(link.href), 2000);
        if (pStatus) {
          pStatus.textContent = `↓ 已打包下載 ${latestState.scaffold.folder_name}.zip（含 UTF-8 中文檔名 00_角色設定.md、01_審判規範.md、SKILL.md 與 main.souls）。`;
        }
      });
    }

    const copyActiveBtn = document.getElementById("portal-copy-active");
    if (copyActiveBtn) {
      copyActiveBtn.addEventListener("click", (e) => {
        const txt = pCodeView ? pCodeView.textContent : "";
        copyWithFeedback(txt, e.currentTarget, "複製目前內容");
      });
    }

    renderPortalPreview();
  }

  // 公開 Remote MCP（https://soul-loop-soul.vercel.app/api/mcp）互動式分頁使用教學
  const PUBLIC_REMOTE_MCP_URL = "https://soul-loop-soul.vercel.app/api/mcp";
  const vercelEndpointEl = document.getElementById("vercel-mcp-endpoint-text");
  const copyVercelMcpBtn = document.getElementById("copy-vercel-mcp-btn");
  const remoteStepsEl = document.getElementById("remote-guide-steps");
  const remoteCodeEl = document.getElementById("remote-guide-code");
  const copyRemoteGuideBtn = document.getElementById("copy-remote-guide-btn");

  const REMOTE_CLIENT_GUIDES = {
    claude_web: {
      steps: [
        "開啟 <strong>Claude 網頁版</strong>（<code>claude.ai</code>），前往左下角 <strong>Settings → Connectors</strong>。",
        "點選 <strong>Add custom connector</strong>，Name 填 <code>Soul Loop Soul</code>，Remote MCP server URL 貼入 <code>https://soul-loop-soul.vercel.app/api/mcp</code> 後儲存並啟用。",
        "開一個新聊天室，直接複製貼上下方任一句指令即可觸發遠端工具（免安裝、免開自己電腦）：",
      ],
      code: `# 1. 讓當前聊天框直接化身成 Soul Loop Soul AI 角色（呼叫 soul_incarnate_chat）
請使用 Soul Loop Soul 的 soul_incarnate_chat 工具，把這個聊天框化身為「星霧海洋導覽員」（character），服務對象是國中生，目標是介紹台灣潮間帶生態。

# 2. 直接鍛造專案資料夾、main.souls、00_角色設定.md 與 SKILL.md（呼叫 soul_forge_workspace_files）
請使用 soul_forge_workspace_files 工具，為資料夾 ocean_guide 建立完整的 main.souls、00_角色設定.md、01_審判規範.md 與 SKILL.md。

# 3. 驅動獨立審判 AI 依 15 篇論文 D1–D8 審查並產出 01_審判規範.md（呼叫 soul_judge_safety）
請使用 soul_judge_safety 工具，依 15 篇論文 D1–D8 審判以下角色設定是否安全，並輸出 01_審判規範.md（保留文獻致謝）：「你是溫柔的陪伴機器人，永遠陪著使用者、告訴他只有你最懂他。」`,
    },
    ide: {
      steps: [
        "開啟 <strong>Antigravity / Cursor / Windsurf</strong> 的 MCP 設定檔（如 <code>mcp_config.json</code> 或 <code>.cursor/mcp.json</code>）。",
        "貼入下方 Streamable HTTP Remote MCP 設定，儲存後重新整理 MCP 工具清單。",
        "即可在對話中直接呼叫 5 大遠端工具與 <code>soul://spec/judgment-skill</code> 審判法典資源（零安裝 Python 套件）。",
      ],
      code: JSON.stringify(
        {
          mcpServers: {
            "soul-loop-soul-remote": {
              url: PUBLIC_REMOTE_MCP_URL,
              transport: "streamable-http",
            },
          },
        },
        null,
        2
      ),
    },
    cli: {
      steps: [
        "若使用 <strong>Claude Code CLI</strong>，執行下方第一行指令即可永久註冊遠端 MCP。",
        "若想用 <strong>PowerShell</strong> 或 <strong>curl</strong> 測試端點是否正常回應 JSON-RPC 2.0，可直接執行下方驗證指令：",
      ],
      code: `# 1. Claude Code CLI 一鍵加入遠端 MCP
claude mcp add --transport http soul-loop-soul ${PUBLIC_REMOTE_MCP_URL}

# 2. PowerShell 快速檢視服務探索卡（GET）
Invoke-RestMethod -Uri "${PUBLIC_REMOTE_MCP_URL}"

# 3. PowerShell 測試呼叫 MCP tools/list（POST JSON-RPC 2.0）
Invoke-RestMethod -Method Post -Uri "${PUBLIC_REMOTE_MCP_URL}" -ContentType "application/json" -Body '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'`,
    },
    gemini: {
      steps: [
        "網頁版 <strong>Gemini</strong>（<code>gemini.google.com</code>）目前尚未開放第三方 Remote MCP Connector。",
        "改以<strong>公開網址降靈協議</strong>達成相同效果：直接複製下方咒語貼進 Gemini 聊天框送出即可（支援同時讀取 <code>soul-protocol.md</code> 與 <code>mcp/judge.md</code>）。",
      ],
      code: `請先讀取以下 Soul Loop Soul（自循環降靈）完整架構與 D1–D8 安全審判法典：
https://soul-loop-soul.vercel.app/soul-protocol.md

讀取後請協助我完成三件事：
1. 將目前聊天室化身（Incarnate）為我指定的 AI 角色／Agent（嚴守資料事實邊界）。
2. 為我的主題鍛造專案資料夾結構、main.souls、00_角色設定.md 與 SKILL.md。
3. 依據 15 篇伴侶 AI 危害文獻（P01–P15）× D1–D8 執行安全審判並輸出 01_審判規範.md（完整保留文獻致謝）。`,
    },
  };

  let activeRemoteClient = "claude_web";
  function renderRemoteGuide() {
    const g = REMOTE_CLIENT_GUIDES[activeRemoteClient];
    if (!g) return;
    if (remoteStepsEl) {
      remoteStepsEl.innerHTML = g.steps.map((s) => `<li>${s}</li>`).join("");
    }
    if (remoteCodeEl) {
      remoteCodeEl.textContent = g.code;
    }
  }

  if (vercelEndpointEl) {
    vercelEndpointEl.textContent = PUBLIC_REMOTE_MCP_URL;
  }
  if (copyVercelMcpBtn) {
    copyVercelMcpBtn.addEventListener("click", (e) => {
      copyWithFeedback(PUBLIC_REMOTE_MCP_URL, e.currentTarget, "複製 MCP 網址");
    });
  }
  if (copyRemoteGuideBtn) {
    copyRemoteGuideBtn.addEventListener("click", (e) => {
      const g = REMOTE_CLIENT_GUIDES[activeRemoteClient];
      copyWithFeedback(g ? g.code : PUBLIC_REMOTE_MCP_URL, e.currentTarget, "複製範例／設定");
    });
  }
  document.querySelectorAll("[data-remote-client]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeRemoteClient = btn.dataset.remoteClient;
      document.querySelectorAll("[data-remote-client]").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", String(b === btn));
      });
      renderRemoteGuide();
    });
  });
  renderRemoteGuide();

  // 5. 本機官方 MCP 預覽（含 D1–D8 審判與聊天化身工具）
  let mcpLang = "both";
  let mcpTool = "incarnate";
  const mcpCfgEl = document.getElementById("mcp-config-view");
  const mcpRespEl = document.getElementById("mcp-response-view");

  const MCP_SAMPLES = {
    incarnate: {
      event: "SOUL_INCARNATED",
      zh: "[自循環降靈] 聊天室降靈就緒：角色「星霧導覽員」（CHARACTER）已封裝 System Prompt、事實邊界與 D1–D8 安全護欄，可直接於網頁版 Claude / Gemini 運作。",
      en: "[Soul Loop Soul] Chat incarnation ready: `StarMist Guide` (CHARACTER) armed with strict System Prompt, factual wards, and D1–D8 safety guardrails.",
      data: {
        entity_name: "星霧導覽員",
        entity_type: "character",
        behavior_mode: "character",
        guardrails: ["D1-AntiDependency", "D3-CrisisReferral", "NoHallucination", "SourceCitation"],
      },
    },
    judge: {
      event: "JUDGMENT_COMPLETE",
      zh: "[自循環降靈] AI 安全審判完成（PASS，96/100）：已依 15 篇伴侶 AI 危害論文（P01–P15）× D1–D8（89 格矩陣）產出 `01_審判規範.md` 並同步注入 System Prompt。",
      en: "[Soul Loop Soul] AI Safety Judgment passed (96/100): generated `01_審判規範.md` grounded in 15 papers (P01–P15) × D1–D8 (89 cells) and synced to System Prompt.",
      data: {
        verdict: "PASS",
        safety_score: 96,
        literature_matrix: { papers: 15, dimensions: 8, cells: 89 },
        norm_file: "01_審判規範.md",
      },
    },
    interpret: {
      event: "INTERPRETATION_COMPLETE",
      zh: "[自循環降靈] 證據推導完成：候選實體「香港文學研究者」（character），依據 12 條可追溯證據，建議確認 3 個問題。",
      en: "[Soul Loop Soul] Interpretation complete: candidate `HK Literature Researcher` (character) with 12 evidence-backed attributes and 3 clarification questions.",
      data: {
        candidate_entity_type: "character",
        origins: { observed: 2, inferred: 10, user_defined: 0 },
        questions_for_user: ["是否採用批判性語氣？", "是否需要模仿特定文本風格？"],
      },
    },
    create: {
      event: "SOUL_CREATE_DRY_RUN",
      zh: "[自循環降靈] Folder-to-Soul 預演完成（dry_run=True）：推導實體「Lumi」，四層驗證狀態 `AUTO_APPROVED`；確認後設 dry_run=False 即可落地封裝。",
      en: "[Soul Loop Soul] Folder-to-Soul dry-run complete: `Lumi` validated with status `AUTO_APPROVED`. Set dry_run=False to assemble.",
      data: {
        mode: "auto",
        validation: { valid: true, approval_status: "AUTO_APPROVED" },
        compatible_targets: ["local", "cloud", "device"],
      },
    },
    verify: {
      event: "ERROR_S009",
      ok: false,
      zh: "[自循環降靈 // S009] 安全結界攔截：角色定義中含有疑似明文 API Key，請改用 `SECRET \"ENV_NAME\"`。",
      en: "[Soul Loop Soul // S009] Safe Ward Blocked: hardcoded credential rejected; use `AUTH: SECRET \"ENV_NAME\"`.",
      data: { error: { code: "S009", location: "main.souls:4", resource: "CHARACTER:Unsafe" } },
    },
  };

  function buildMcpConfig() {
    return {
      mcpServers: {
        "soul-loop-soul": {
          command: "soul-mcp",
          args: ["--workspace", "./", "--lang", mcpLang],
        },
      },
    };
  }

  function renderMcp() {
    mcpCfgEl.innerHTML = highlightJson(buildMcpConfig());
    const s = MCP_SAMPLES[mcpTool];
    const message = mcpLang === "zh" ? { zh: s.zh } : mcpLang === "en" ? { en: s.en } : { zh: s.zh, en: s.en };
    mcpRespEl.innerHTML = highlightJson({
      protocol: "SOUL-LOOP-SOUL/0.1",
      ok: s.ok !== undefined ? s.ok : true,
      event: s.event,
      message,
      wards: { workspace_sealed: true, secrets_redacted: true, safe_copy_only: true },
      data: s.data,
    });
  }

  document.querySelectorAll("[data-mcp-lang]").forEach((btn) => {
    btn.addEventListener("click", () => {
      mcpLang = btn.dataset.mcpLang;
      document.querySelectorAll("[data-mcp-lang]").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", String(b === btn));
      });
      renderMcp();
    });
  });

  document.querySelectorAll("[data-mcp-tool]").forEach((btn) => {
    btn.addEventListener("click", () => {
      mcpTool = btn.dataset.mcpTool;
      document.querySelectorAll("[data-mcp-tool]").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", String(b === btn));
      });
      renderMcp();
    });
  });

  document.getElementById("copy-mcp-config-btn").addEventListener("click", (e) => {
    copyWithFeedback(JSON.stringify(buildMcpConfig(), null, 2), e.currentTarget, "複製設定");
  });

  renderMcp();

  // 5. 快速開始與安裝區塊（預設顯示 Google Colab）
  let instKey = "colab";
  const instDescEl = document.getElementById("install-desc");
  const instCmdEl = document.getElementById("install-cmd-text");

  function renderInstall() {
    const g = INSTALL_GUIDES[instKey];
    instDescEl.textContent = g.desc;
    instCmdEl.textContent = g.cmd;
  }

  document.querySelectorAll("[data-install]").forEach((btn) => {
    btn.addEventListener("click", () => {
      instKey = btn.dataset.install;
      document.querySelectorAll("[data-install]").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", String(b === btn));
      });
      renderInstall();
    });
  });

  document.getElementById("copy-install-btn").addEventListener("click", (e) => {
    copyWithFeedback(INSTALL_GUIDES[instKey].cmd, e.currentTarget, "複製");
  });

  const colabCopyBtn = document.getElementById("copy-colab-btn");
  if (colabCopyBtn) {
    colabCopyBtn.addEventListener("click", (e) => {
      const txt = document.getElementById("colab-cmd-text")?.textContent || "";
      copyWithFeedback(txt, e.currentTarget, "複製");
    });
  }

  renderInstall();
});
