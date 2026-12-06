"""Soul Loop Soul v0.2 — 內建 Web 對話介面與 REST API 伺服器（`soul web`）。

提供零額外依賴（複用 Starlette + Uvicorn）的本機網頁應用：
- `GET /`           內建單頁響應式聊天介面（顯示角色資訊、知識庫清單、模型狀態與來源引用）
- `GET /api/status` 回傳實體設定、知識庫數量、記憶統計與模型供應商連線狀態
- `POST /api/chat`  呼叫 `SoulEntityRuntime.chat()` 進行多輪對話（支援線上模型與離線知識檢索）

安全原則：API Key 僅從後端環境變數（`GEMINI_API_KEY` / `OPENAI_API_KEY`）讀取，絕不暴露至前端。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import anyio
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.security.secrets import DetectedApiKey, auto_discover_and_bind_api_keys


def resolve_package_dir(target: str | Path) -> Path:
    """解析目標路徑為有效的 `.soul_package` 目錄（支援直接傳入封裝目錄或上層專案資料夾）。"""
    candidate = Path(target).resolve()
    if (candidate / "entity.json").exists():
        return candidate
    if (candidate / ".soul_package" / "entity.json").exists():
        return (candidate / ".soul_package").resolve()
    raise SoulError(
        SoulErrorCode.S001,
        reason=f"找不到已組裝的 Soul Entity Package（缺少 entity.json）：`{candidate}`。",
        location="web_server.resolve_package_dir",
        resource=str(candidate),
        suggestion="請先執行 `soul open <資料夾>` 或 `soul create <資料夾>` 建立 `.soul_package`。",
    )


_WEB_UI_HTML = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Soul Loop Soul — Web Studio</title>
  <style>
    :root {
      --bg: #0b1020;
      --panel: #121933;
      --panel-2: #182244;
      --border: #27345e;
      --text: #eef2ff;
      --muted: #9aa7cc;
      --accent: #6c8cff;
      --accent-2: #38bdf8;
      --ok: #34d399;
      --warn: #fbbf24;
      --err: #f87171;
      --user-bg: #263973;
      --bot-bg: #151e3b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans TC", "Microsoft JhengHei", sans-serif;
      background: radial-gradient(circle at top right, #18254d 0%, var(--bg) 55%);
      color: var(--text);
      height: 100vh;
      display: flex;
      overflow: hidden;
    }
    /* 側邊欄 */
    .sidebar {
      width: 310px;
      background: rgba(18, 25, 51, 0.92);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      padding: 20px 18px;
      gap: 16px;
      overflow-y: auto;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--border);
    }
    .brand-dot {
      width: 12px;
      height: 12px;
      border-radius: 50%;
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      box-shadow: 0 0 12px var(--accent);
    }
    .brand h1 {
      margin: 0;
      font-size: 16px;
      letter-spacing: 0.4px;
    }
    .brand small {
      display: block;
      color: var(--muted);
      font-size: 11px;
    }
    .card {
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 14px;
    }
    .card-title {
      font-size: 12px;
      font-weight: 700;
      color: var(--accent-2);
      margin-bottom: 8px;
      text-transform: uppercase;
      letter-spacing: 0.6px;
    }
    .entity-name {
      font-size: 16px;
      font-weight: 700;
      margin-bottom: 4px;
      word-break: break-word;
    }
    .entity-role {
      font-size: 12px;
      color: var(--muted);
      margin-bottom: 8px;
    }
    .tags {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .tag {
      font-size: 11px;
      padding: 3px 8px;
      border-radius: 999px;
      background: rgba(108, 140, 255, 0.16);
      border: 1px solid rgba(108, 140, 255, 0.35);
      color: #dbeafe;
    }
    .status-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      margin-bottom: 6px;
    }
    .badge {
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 999px;
      font-weight: 600;
    }
    .badge-ok { background: rgba(52, 211, 153, 0.18); color: var(--ok); border: 1px solid rgba(52, 211, 153, 0.4); }
    .badge-warn { background: rgba(251, 191, 36, 0.18); color: var(--warn); border: 1px solid rgba(251, 191, 36, 0.4); }
    .source-list {
      list-style: none;
      padding: 0;
      margin: 0;
      max-height: 180px;
      overflow-y: auto;
      font-size: 12px;
      color: var(--muted);
    }
    .source-list li {
      padding: 4px 0;
      border-bottom: 1px dashed rgba(39, 52, 94, 0.6);
      word-break: break-all;
    }
    .source-list li:last-child { border-bottom: none; }
    .toggle-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      margin-top: 8px;
      gap: 8px;
    }
    .session-input {
      width: 100%;
      background: var(--bg);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 8px;
      font-size: 12px;
      margin-top: 6px;
    }

    /* 主聊天區域 */
    .main {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
    }
    .topbar {
      padding: 14px 22px;
      border-bottom: 1px solid var(--border);
      background: rgba(18, 25, 51, 0.72);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }
    .topbar-meta {
      font-size: 13px;
      color: var(--muted);
    }
    .messages {
      flex: 1;
      overflow-y: auto;
      padding: 22px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .msg {
      max-width: 82%;
      padding: 14px 16px;
      border-radius: 14px;
      line-height: 1.65;
      font-size: 14px;
      white-space: pre-wrap;
      word-break: break-word;
      border: 1px solid var(--border);
    }
    .msg.user {
      align-self: flex-end;
      background: var(--user-bg);
      border-color: rgba(108, 140, 255, 0.45);
    }
    .msg.bot {
      align-self: flex-start;
      background: var(--bot-bg);
    }
    .msg-meta {
      margin-top: 10px;
      padding-top: 8px;
      border-top: 1px solid rgba(39, 52, 94, 0.75);
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      font-size: 11px;
      color: var(--muted);
    }
    .cite-pill {
      padding: 2px 8px;
      border-radius: 6px;
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid rgba(56, 189, 248, 0.35);
      color: #bae6fd;
    }
    .quick-prompts {
      padding: 0 22px 10px;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .chip {
      background: var(--panel-2);
      color: #cbd5e1;
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 6px 12px;
      font-size: 12px;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .chip:hover {
      border-color: var(--accent);
      color: #fff;
    }
    .composer {
      padding: 14px 22px 18px;
      border-top: 1px solid var(--border);
      background: rgba(18, 25, 51, 0.85);
      display: flex;
      gap: 10px;
      align-items: flex-end;
    }
    .composer textarea {
      flex: 1;
      resize: none;
      min-height: 46px;
      max-height: 150px;
      background: var(--bg);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 14px;
      font-size: 14px;
      font-family: inherit;
      outline: none;
    }
    .composer textarea:focus {
      border-color: var(--accent);
    }
    .send-btn {
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      color: #061024;
      border: none;
      border-radius: 12px;
      padding: 12px 20px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
      min-width: 88px;
    }
    .send-btn:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
    @media (max-width: 820px) {
      .sidebar { display: none; }
      .msg { max-width: 94%; }
    }
  </style>
</head>
<body>
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-dot"></div>
      <div>
        <h1>Soul Loop Soul</h1>
        <small>自循環降靈 Web Studio</small>
      </div>
    </div>

    <div class="card">
      <div class="card-title">AI 個體資訊</div>
      <div class="entity-name" id="entityName">載入中...</div>
      <div class="entity-role" id="entityRole"></div>
      <div class="tags" id="traitTags"></div>
      <div id="appearanceBox" style="display:none; margin-top:10px; padding-top:8px; border-top:1px dashed var(--border); font-size:12px; color:var(--muted); line-height:1.55;"></div>
    </div>

    <div class="card">
      <div class="card-title">模型與執行模式</div>
      <div class="status-row">
        <span>後端模型連線</span>
        <span class="badge badge-warn" id="providerBadge">偵測中</span>
      </div>
      <div class="status-row">
        <span>知識片段 / 記憶</span>
        <span id="statsText">-</span>
      </div>
      <label class="toggle-row">
        <span>啟用線上／本地 LLM 回應</span>
        <input type="checkbox" id="useModelToggle" checked />
      </label>
      <label style="display:block; font-size:12px; color:var(--muted); margin-top:8px;">
        Session ID（持久化記憶分組）
        <input class="session-input" id="sessionInput" value="web_default" />
      </label>
    </div>

    <div class="card">
      <div class="card-title">已載入知識來源 (<span id="sourceCount">0</span>)</div>
      <ul class="source-list" id="sourceList"></ul>
    </div>
  </aside>

  <main class="main">
    <header class="topbar">
      <div>
        <strong id="topTitle">Soul Web 對話介面</strong>
        <div class="topbar-meta" id="topMeta">正在連線至本機 SoulEntityRuntime...</div>
      </div>
      <button class="chip" id="clearViewBtn" type="button">清空畫面</button>
    </header>

    <section class="messages" id="messages"></section>

    <div class="quick-prompts" id="quickPrompts">
      <button class="chip" type="button" data-q="請先幫我總覽這個資料夾所有文件的重點與關聯。">總覽資料夾所有重點</button>
      <button class="chip" type="button" data-q="請比較各份文件的主要目標、關鍵做法與差異。">跨文件比較與分析</button>
      <button class="chip" type="button" data-q="如果我是評審或決策者，最應該追問哪三個關鍵問題？">模擬評審關鍵提問</button>
    </div>

    <form class="composer" id="chatForm">
      <textarea id="msgInput" placeholder="輸入你的問題（Enter 送出，Shift+Enter 換行）..." rows="1"></textarea>
      <button class="send-btn" id="sendBtn" type="submit">送出</button>
    </form>
  </main>

  <script>
    const messagesEl = document.getElementById('messages');
    const msgInput = document.getElementById('msgInput');
    const sendBtn = document.getElementById('sendBtn');
    const useModelToggle = document.getElementById('useModelToggle');
    const sessionInput = document.getElementById('sessionInput');

    function appendMessage(role, text, meta = null) {
      const div = document.createElement('div');
      div.className = 'msg ' + role;
      div.textContent = text;

      if (meta) {
        const metaEl = document.createElement('div');
        metaEl.className = 'msg-meta';
        const modeLabel = meta.model ? `${meta.provider || 'llm'} / ${meta.model}` : meta.mode;
        const modeSpan = document.createElement('span');
        modeSpan.textContent = `模式：${modeLabel} ｜ 第 ${meta.turn_number} 輪`;
        metaEl.appendChild(modeSpan);

        if (Array.isArray(meta.citations) && meta.citations.length > 0) {
          meta.citations.forEach(c => {
            const pill = document.createElement('span');
            pill.className = 'cite-pill';
            pill.textContent = `來源：${c}`;
            metaEl.appendChild(pill);
          });
        }
        div.appendChild(metaEl);
      }

      messagesEl.appendChild(div);
      messagesEl.scrollTop = messagesEl.scrollHeight;
      return div;
    }

    async function loadStatus() {
      try {
        const res = await fetch('/api/status');
        const data = await res.json();
        document.getElementById('entityName').textContent = data.entity_name;
        document.getElementById('topTitle').textContent = data.entity_name;
        document.getElementById('entityRole').textContent = `${data.role}（${data.language}）`;
        document.getElementById('statsText').textContent =
          `${data.knowledge_chunks} 片段 / ${data.memory_stats.persistent_count || 0} 記憶`;

        const tagsEl = document.getElementById('traitTags');
        tagsEl.innerHTML = '';
        (data.traits || []).forEach(t => {
          const span = document.createElement('span');
          span.className = 'tag';
          span.textContent = t;
          tagsEl.appendChild(span);
        });

        const appBox = document.getElementById('appearanceBox');
        if (data.appearance) {
          appBox.style.display = 'block';
          appBox.textContent = (data.style_archetype ? `【${data.style_archetype}】` : '') + data.appearance;
        } else {
          appBox.style.display = 'none';
        }

        const badge = document.getElementById('providerBadge');
        if (data.active_provider) {
          badge.textContent = data.active_provider;
          badge.className = 'badge badge-ok';
          document.getElementById('topMeta').textContent =
            `已連接模型：${data.active_provider}（API Key 由後端安全管理）`;
        } else {
          badge.textContent = '離線檢索模式';
          badge.className = 'badge badge-warn';
          document.getElementById('topMeta').textContent =
            '未偵測到 GEMINI_API_KEY / OPENAI_API_KEY / Ollama，將以本機知識檢索回應';
        }
        useModelToggle.checked = Boolean(data.default_use_model && data.active_provider);

        const sources = data.knowledge_sources || [];
        document.getElementById('sourceCount').textContent = String(sources.length);
        const listEl = document.getElementById('sourceList');
        listEl.innerHTML = '';
        sources.forEach(s => {
          const li = document.createElement('li');
          li.textContent = s;
          listEl.appendChild(li);
        });

        appendMessage(
          'bot',
          `你好！我是「${data.entity_name}」，已載入 ${sources.length} 份知識來源（共 ${data.knowledge_chunks} 個檢索片段）。請直接輸入問題，或點選下方快速提問開始！`
        );
      } catch (err) {
        appendMessage('bot', '無法取得後端狀態：' + err);
      }
    }

    async function sendMessage(text) {
      const cleaned = text.trim();
      if (!cleaned) return;
      appendMessage('user', cleaned);
      msgInput.value = '';
      sendBtn.disabled = true;
      const thinkingEl = appendMessage('bot', '正在檢索知識並思考回覆中...');

      try {
        const res = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            message: cleaned,
            session_id: sessionInput.value.trim() || 'web_default',
            use_model: useModelToggle.checked,
          }),
        });
        const data = await res.json();
        thinkingEl.remove();
        if (!res.ok) {
          appendMessage('bot', '發生錯誤：' + (data.error || res.statusText));
        } else {
          appendMessage('bot', data.reply, data);
        }
      } catch (err) {
        thinkingEl.remove();
        appendMessage('bot', '連線失敗：' + err);
      } finally {
        sendBtn.disabled = false;
        msgInput.focus();
      }
    }

    document.getElementById('chatForm').addEventListener('submit', (e) => {
      e.preventDefault();
      sendMessage(msgInput.value);
    });

    msgInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage(msgInput.value);
      }
    });

    document.getElementById('quickPrompts').addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-q]');
      if (btn) sendMessage(btn.dataset.q);
    });

    document.getElementById('clearViewBtn').addEventListener('click', () => {
      messagesEl.innerHTML = '';
    });

    loadStatus();
  </script>
</body>
</html>
"""


def create_soul_web_app(
    target: str | Path,
    *,
    probe_local_models: bool = True,
    default_use_model: bool = True,
    auto_discover_api: bool = True,
) -> tuple[Starlette, SoulEntityRuntime, list[DetectedApiKey]]:
    """建立可執行的 Starlette Web App、SoulEntityRuntime 與自動偵測的遮蔽版金鑰摘要。"""
    pkg_dir = resolve_package_dir(target)
    detected_keys: list[DetectedApiKey] = []
    model_registry: ModelRegistry | None = None
    if auto_discover_api:
        sm, detected_keys = auto_discover_and_bind_api_keys(pkg_dir)
        model_registry = ModelRegistry(secret_manager=sm)

    runtime = SoulEntityRuntime.from_package(
        pkg_dir,
        model_registry=model_registry,
        probe_local_models=probe_local_models,
    )

    async def index(_request: Request) -> HTMLResponse:
        return HTMLResponse(_WEB_UI_HTML)

    async def api_status(_request: Request) -> JSONResponse:
        providers = runtime.model_registry.check_providers(probe_local=probe_local_models)
        adapter = runtime.model_registry.select_adapter(
            preferred_provider=runtime.entity.model.provider or "AUTO",
            probe_local=probe_local_models,
        )
        return JSONResponse(
            {
                "entity_id": runtime.entity.entity_id,
                "entity_name": runtime.entity.name,
                "entity_type": runtime.entity.entity_type.value,
                "role": runtime.entity.identity.role,
                "language": runtime.entity.identity.language,
                "style_archetype": runtime.entity.identity.style_archetype,
                "appearance": runtime.entity.identity.appearance,
                "generated_system_prompt": runtime.entity.identity.generated_system_prompt,
                "traits": runtime.entity.identity.personality.traits,
                "speaking_style": runtime.entity.identity.personality.speaking_style,
                "knowledge_sources": runtime.entity.knowledge.sources,
                "knowledge_chunks": len(runtime.knowledge.chunks),
                "memory_stats": runtime.memory.stats(),
                "turn_count": runtime.turn_count,
                "lifecycle_state": runtime.lifecycle_state,
                "active_provider": adapter.provider_name if adapter else None,
                "default_use_model": default_use_model,
                "providers": [
                    {"provider": p.provider, "available": p.available, "detail": p.detail}
                    for p in providers
                ],
                "auto_detected_keys": [
                    {
                        "provider": k.provider,
                        "env_var": k.env_var,
                        "source_file": Path(k.source_file).name,
                        "masked_preview": k.masked_preview,
                    }
                    for k in detected_keys
                ],
            }
        )

    async def api_chat(request: Request) -> JSONResponse:
        try:
            body: dict[str, Any] = await request.json()
        except json.JSONDecodeError:
            return JSONResponse({"error": "請傳入合法的 JSON 請求內容。"}, status_code=400)

        message = str(body.get("message") or "").strip()
        if not message:
            return JSONResponse({"error": "message 不可為空。"}, status_code=400)

        session_id = str(body.get("session_id") or "web_default").strip() or "web_default"
        use_model = bool(body.get("use_model", default_use_model))

        # 於工作執行緒執行同步 LLM／檢索流程，避免阻塞 ASGI 事件迴圈
        turn = await anyio.to_thread.run_sync(
            lambda: runtime.chat(message, session_id=session_id, use_model=use_model)
        )
        return JSONResponse(turn.model_dump(mode="json"))

    app = Starlette(
        routes=[
            Route("/", index, methods=["GET"]),
            Route("/api/status", api_status, methods=["GET"]),
            Route("/api/chat", api_chat, methods=["POST"]),
        ]
    )
    return app, runtime, detected_keys
