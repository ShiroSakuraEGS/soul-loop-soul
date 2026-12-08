"""Soul Loop Soul 0.3.2 — 臨時分享結界之訪客專屬純對話介面（手機 RWD、零設定外洩）。"""

from __future__ import annotations

GUEST_UI_HTML = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <title>✦ Soul Loop Soul — 課堂訪客對話</title>
  <style>
    :root {
      --bg: #ffffff;
      --surface: #f8fafc;
      --ink: #0a0d14;
      --ink-2: #334155;
      --muted: #64748b;
      --line: #0a0d14;
      --line-soft: rgba(10, 13, 20, 0.16);
      --mono: "JetBrains Mono", "Cascadia Code", Consolas, monospace;
    }
    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      height: 100%;
      background-color: var(--bg);
      background-image:
        linear-gradient(to right, rgba(10, 13, 20, 0.04) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(10, 13, 20, 0.04) 1px, transparent 1px);
      background-size: 28px 28px;
      color: var(--ink);
      font-family: "Inter", "Noto Sans TC", "Microsoft JhengHei", system-ui, sans-serif;
    }
    .app {
      display: flex;
      flex-direction: column;
      height: 100vh;
      height: 100dvh;
      max-width: 820px;
      margin: 0 auto;
      background: rgba(255, 255, 255, 0.94);
      border-left: 1.5px solid var(--line);
      border-right: 1.5px solid var(--line);
    }
    @media (max-width: 840px) {
      .app { border-left: none; border-right: none; }
    }
    .topbar {
      padding: 12px 16px;
      border-bottom: 1.5px solid var(--line);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      background: #ffffff;
    }
    .title {
      font-weight: 800;
      font-size: 15px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .sub {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--muted);
    }
    .pill {
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
      padding: 3px 8px;
      border: 1px solid var(--line);
      border-radius: 2px;
      background: var(--surface);
      white-space: nowrap;
    }
    .gate {
      flex: 1;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }
    .gate-card {
      width: 100%;
      max-width: 400px;
      background: #ffffff;
      border: 1.5px solid var(--line);
      border-radius: 4px;
      padding: 22px 20px;
      box-shadow: 4px 4px 0 #0a0d14;
    }
    .gate-card h1 { margin: 0 0 6px; font-size: 18px; }
    .gate-card p { margin: 0 0 16px; font-size: 13px; color: var(--ink-2); line-height: 1.6; }
    .field { margin-bottom: 12px; }
    .field label { display: block; font-size: 12px; font-weight: 700; margin-bottom: 5px; }
    .field input {
      width: 100%;
      padding: 10px 12px;
      font-size: 16px;
      border: 1.5px solid var(--line);
      border-radius: 2px;
      outline: none;
    }
    .btn {
      width: 100%;
      padding: 10px 16px;
      background: #0a0d14;
      color: #ffffff;
      border: 1.5px solid #0a0d14;
      border-radius: 2px;
      font-family: var(--mono);
      font-size: 13px;
      font-weight: 800;
      cursor: pointer;
    }
    .btn:disabled { opacity: 0.45; cursor: not-allowed; }
    .err { color: #b91c1c; font-size: 12.5px; margin-top: 8px; font-weight: 600; }
    .chat-wrap {
      display: none;
      flex: 1;
      flex-direction: column;
      min-height: 0;
    }
    .messages {
      flex: 1;
      overflow-y: auto;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .row { display: flex; gap: 8px; }
    .row.user { flex-direction: row-reverse; justify-content: flex-start; }
    .row.bot { justify-content: flex-start; }
    .avatar {
      width: 28px;
      height: 28px;
      border: 1.5px solid var(--line);
      border-radius: 2px;
      display: grid;
      place-items: center;
      font-size: 12px;
      font-weight: 800;
      flex-shrink: 0;
    }
    .row.user .avatar { background: #0a0d14; color: #ffffff; }
    .row.bot .avatar { background: #ffffff; color: #0a0d14; }
    .bubble {
      padding: 11px 14px;
      border: 1.5px solid var(--line);
      border-radius: 4px;
      font-size: 14px;
      line-height: 1.65;
      word-break: break-word;
      max-width: 82%;
    }
    .row.user .bubble { background: #0a0d14; color: #ffffff; }
    .row.bot .bubble { background: #ffffff; color: var(--ink); box-shadow: 2px 2px 0 #0a0d14; }
    .cites {
      margin-top: 8px;
      padding-top: 6px;
      border-top: 1px dashed var(--line-soft);
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      font-family: var(--mono);
      font-size: 10.5px;
      color: var(--muted);
    }
    .cite-tag {
      padding: 1px 6px;
      border: 1px solid var(--line-soft);
      border-radius: 2px;
      background: var(--surface);
      color: var(--ink);
    }
    .composer {
      padding: 10px 12px calc(12px + env(safe-area-inset-bottom));
      border-top: 1.5px solid var(--line);
      background: #ffffff;
      display: flex;
      gap: 8px;
      align-items: flex-end;
    }
    .composer textarea {
      flex: 1;
      resize: none;
      min-height: 42px;
      max-height: 120px;
      padding: 9px 11px;
      font-size: 16px;
      font-family: inherit;
      border: 1.5px solid var(--line);
      border-radius: 2px;
      outline: none;
    }
    .send {
      width: auto;
      padding: 10px 16px;
      flex-shrink: 0;
    }
  </style>
</head>
<body>
  <div class="app">
    <header class="topbar">
      <div style="min-width:0;">
        <div class="title" id="entityTitle">✦ 課堂降靈對話</div>
        <div class="sub" id="entitySub">訪客安全模式 · 僅限課堂對話</div>
      </div>
      <span class="pill" id="quotaPill">載入中...</span>
    </header>

    <section class="gate" id="gateSection">
      <form class="gate-card" id="joinForm">
        <h1 id="gateHeading">✦ 進入課堂對話</h1>
        <p id="gateDesc">本介面不收集任何個人資料，輸入一個課堂暱稱即可開始提問。</p>
        <div class="field">
          <label for="nickInput">課堂暱稱（不需真實姓名）</label>
          <input id="nickInput" maxlength="32" placeholder="例如：小星星、第三組同學" required />
        </div>
        <div class="field" id="codeField" style="display:none;">
          <label for="codeInput">課堂代碼</label>
          <input id="codeInput" maxlength="32" placeholder="請輸入老師公布的課堂代碼" />
        </div>
        <button class="btn" id="joinBtn" type="submit">✦ 進入對話</button>
        <div class="err" id="joinErr"></div>
      </form>
    </section>

    <section class="chat-wrap" id="chatWrap">
      <div class="messages" id="messages"></div>
      <form class="composer" id="chatForm">
        <textarea id="msgInput" rows="1" placeholder="輸入你想問的問題..."></textarea>
        <button class="btn send" id="sendBtn" type="submit">送出</button>
      </form>
    </section>
  </div>

  <script>
    let guestToken = '';
    let maxPerGuest = 30;
    let askedCount = 0;

    function esc(s) {
      return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    function addMsg(role, text, cites) {
      const box = document.getElementById('messages');
      const row = document.createElement('div');
      row.className = 'row ' + role;
      const av = document.createElement('div');
      av.className = 'avatar';
      av.textContent = role === 'bot' ? '✦' : '◈';
      const bub = document.createElement('div');
      bub.className = 'bubble';
      bub.innerHTML = esc(text).replace(/\\n/g, '<br>');
      if (Array.isArray(cites) && cites.length > 0) {
        const cEl = document.createElement('div');
        cEl.className = 'cites';
        cEl.innerHTML = '<span>參考來源：</span>' + cites.map(c => `<span class="cite-tag">${esc(c)}</span>`).join('');
        bub.appendChild(cEl);
      }
      row.appendChild(av);
      row.appendChild(bub);
      box.appendChild(row);
      box.scrollTop = box.scrollHeight;
      return row;
    }

    async function initGuest() {
      try {
        const res = await fetch('/api/share/guest-info');
        const data = await res.json();
        document.getElementById('entityTitle').textContent = '✦ ' + (data.entity_name || 'AI 角色');
        document.getElementById('gateHeading').textContent = '✦ 與「' + (data.entity_name || 'AI 角色') + '」開始對話';
        maxPerGuest = data.max_per_guest || 30;
        if (!data.active) {
          document.getElementById('quotaPill').textContent = '分享已結束';
          document.getElementById('joinBtn').disabled = true;
          document.getElementById('joinErr').textContent = '此分享連結已過期或已由老師結束分享。';
          return;
        }
        if (data.requires_code) {
          document.getElementById('codeField').style.display = 'block';
        }
        const mins = Math.max(1, Math.ceil((data.remaining_seconds || 0) / 60));
        document.getElementById('quotaPill').textContent = `剩餘約 ${mins} 分鐘`;
      } catch (e) {
        document.getElementById('joinErr').textContent = '無法連線至課堂伺服器：' + e;
      }
    }

    document.getElementById('joinForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const nick = document.getElementById('nickInput').value.trim();
      const code = document.getElementById('codeInput').value.trim();
      const errEl = document.getElementById('joinErr');
      errEl.textContent = '';
      try {
        const res = await fetch('/api/share/join', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ nickname: nick, code: code }),
        });
        const data = await res.json();
        if (!res.ok) {
          errEl.textContent = data.error || '無法進入對話';
          return;
        }
        guestToken = data.guest_token;
        document.getElementById('gateSection').style.display = 'none';
        document.getElementById('chatWrap').style.display = 'flex';
        document.getElementById('quotaPill').textContent = `${nick} · 0/${maxPerGuest}`;
        addMsg('bot', data.opening_line || `你好 ${nick}！請提出你想了解的問題。`, []);
      } catch (err) {
        errEl.textContent = '連線失敗：' + err;
      }
    });

    async function sendGuestMsg() {
      const inp = document.getElementById('msgInput');
      const btn = document.getElementById('sendBtn');
      const txt = inp.value.trim();
      if (!txt || !guestToken) return;
      addMsg('user', txt, []);
      inp.value = '';
      btn.disabled = true;
      const waitRow = addMsg('bot', '思考中...', []);
      try {
        const res = await fetch('/api/chat', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-Guest-Token': guestToken,
          },
          body: JSON.stringify({ message: txt, action_mode: 'chat' }),
        });
        const data = await res.json();
        waitRow.remove();
        if (!res.ok) {
          addMsg('bot', '提示：' + (data.error || res.statusText), []);
        } else {
          askedCount += 1;
          document.getElementById('quotaPill').textContent = `已提問 ${askedCount}/${maxPerGuest}`;
          addMsg('bot', data.reply, data.citations || []);
        }
      } catch (err) {
        waitRow.remove();
        addMsg('bot', '連線中斷：' + err, []);
      } finally {
        btn.disabled = false;
        inp.focus();
      }
    }

    document.getElementById('chatForm').addEventListener('submit', (e) => {
      e.preventDefault();
      sendGuestMsg();
    });
    document.getElementById('msgInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendGuestMsg();
      }
    });

    initGuest();
  </script>
</body>
</html>
"""
