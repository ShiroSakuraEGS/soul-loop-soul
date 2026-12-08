"""Soul Loop Soul 0.3.2 — 教育靈魂重塑工坊網頁介面（`/design`，僅限本機教師）。"""

from __future__ import annotations

DESIGN_STUDIO_HTML = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>✦ Soul Loop Soul — 教育靈魂重塑工坊</title>
  <style>
    :root {
      --bg: #ffffff;
      --surface: #f8fafc;
      --ink: #0a0d14;
      --ink-2: #334155;
      --muted: #64748b;
      --line: #0a0d14;
      --ok: #047857;
      --warn: #b45309;
      --err: #b91c1c;
      --mono: "JetBrains Mono", Consolas, monospace;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background-color: var(--bg);
      background-image:
        linear-gradient(to right, rgba(10, 13, 20, 0.04) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(10, 13, 20, 0.04) 1px, transparent 1px);
      background-size: 28px 28px;
      color: var(--ink);
      font-family: "Inter", "Noto Sans TC", "Microsoft JhengHei", sans-serif;
    }
    .wrap { max-width: 1020px; margin: 0 auto; padding: 20px 18px 48px; }
    .top {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding-bottom: 14px;
      border-bottom: 1.5px solid var(--line);
      margin-bottom: 20px;
    }
    .top h1 { margin: 0; font-size: 20px; }
    .btn {
      padding: 8px 14px;
      border: 1.5px solid var(--line);
      border-radius: 2px;
      background: #0a0d14;
      color: #ffffff;
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }
    .btn-ghost { background: #ffffff; color: var(--ink); }
    .btn:disabled { opacity: 0.45; cursor: not-allowed; }
    .card {
      background: #ffffff;
      border: 1.5px solid var(--line);
      border-radius: 4px;
      padding: 16px 18px;
      box-shadow: 3px 3px 0 #0a0d14;
      margin-bottom: 18px;
    }
    .card h2 {
      margin: 0 0 10px;
      font-size: 15px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }
    .grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; }
    label { display: block; font-size: 12px; font-weight: 700; margin-bottom: 4px; }
    input, select, textarea {
      width: 100%;
      padding: 8px 10px;
      border: 1.5px solid var(--line);
      border-radius: 2px;
      font-family: inherit;
      font-size: 13.5px;
      background: #ffffff;
    }
    textarea { resize: vertical; min-height: 66px; }
    .cand-card {
      border: 1.5px solid var(--line);
      border-radius: 3px;
      padding: 12px;
      background: var(--surface);
      cursor: pointer;
      transition: transform 0.14s ease, box-shadow 0.14s ease;
    }
    .cand-card:hover { transform: translate(-1px, -1px); box-shadow: 3px 3px 0 #0a0d14; }
    .cand-card.selected { background: #ffffff; box-shadow: 4px 4px 0 #0a0d14; border-width: 2px; }
    .cand-name { font-weight: 800; font-size: 15px; margin-bottom: 6px; }
    .cand-meta { font-size: 12px; color: var(--ink-2); line-height: 1.6; }
    .badge {
      display: inline-block;
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
      padding: 2px 7px;
      border: 1px solid var(--line);
      border-radius: 2px;
      background: var(--surface);
    }
    .badge.ok { color: var(--ok); border-color: var(--ok); background: #ecfdf5; }
    .badge.fail { color: var(--err); border-color: var(--err); background: #fef2f2; }
    .badge.warn { color: var(--warn); border-color: var(--warn); background: #fffbeb; }
    .list { margin: 6px 0 0; padding-left: 18px; font-size: 12.5px; line-height: 1.7; color: var(--ink-2); }
    .status-msg { font-size: 12.5px; font-weight: 700; margin-top: 8px; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <div>
        <h1>✦ 教育靈魂重塑工坊（<code>soul design --profile edu</code>）</h1>
        <div style="font-size:12px; color:var(--muted);">資料健檢 → 教學問卷 → 候選角色微調 → 鎖定 <code>00_角色設定.md</code> → 4 類自動試煉驗收</div>
      </div>
      <a class="btn btn-ghost" href="/">← 返回 Web Studio</a>
    </div>

    <section class="card">
      <h2>
        <span>01 · AI 資料健檢報告</span>
        <button class="btn" id="auditBtn" type="button">✦ 開始健檢</button>
      </h2>
      <div id="auditResult" style="font-size:13px; color:var(--muted);">點擊「開始健檢」掃描主題覆蓋、過舊年份（&gt;3 年）、原住民族／地方信仰提醒與授權來源。</div>
    </section>

    <section class="card">
      <h2><span>02 · 教學問卷設定</span></h2>
      <div class="grid-2">
        <div>
          <label for="gradeSelect">教學對象年齡層</label>
          <select id="gradeSelect">
            <option value="elementary_mid">國小中年級（9–10 歲）</option>
            <option value="elementary_high">國小高年級（11–12 歲）</option>
            <option value="junior_high" selected>國中（13–15 歲）</option>
            <option value="senior_high">高中（16–18 歲）</option>
            <option value="university">大學／進階研究</option>
            <option value="public">一般民眾／社教導覽</option>
          </select>
        </div>
        <div>
          <label for="durationInput">上課時間長度</label>
          <input id="durationInput" value="45分鐘" />
        </div>
        <div>
          <label for="goalInput">教學目標</label>
          <input id="goalInput" value="帶領學生認識工作區的核心主題，並學會查核原始數據與來源出處" />
        </div>
        <div>
          <label for="imageInput">希望的角色形象</label>
          <input id="imageInput" value="親切可靠、擅長用生活比喻說明的在地導覽員" />
        </div>
      </div>
      <div style="margin-top:12px;">
        <button class="btn" id="genCandBtn" type="button">✦ 生成 3 組候選角色</button>
      </div>
    </section>

    <section class="card" id="candSection" style="display:none;">
      <h2><span>03 · 選擇候選角色並逐欄微調</span></h2>
      <div class="grid-3" id="candGrid"></div>
      <div id="editorWrap" style="margin-top:16px; padding-top:14px; border-top:1.5px dashed var(--line); display:none;">
        <div class="grid-2">
          <div><label>角色名稱</label><input id="edName" /></div>
          <div><label>代表口頭禪</label><input id="edCatch" /></div>
          <div><label>角色形象</label><textarea id="edImage"></textarea></div>
          <div><label>說話語氣</label><textarea id="edTone"></textarea></div>
          <div><label>課堂開場白</label><textarea id="edOpen"></textarea></div>
          <div><label>擅長主題（以頓號分隔）</label><textarea id="edTopics"></textarea></div>
        </div>
        <div style="margin-top:12px; display:flex; gap:10px; flex-wrap:wrap; align-items:center;">
          <button class="btn" id="saveLockBtn" type="button">✦ 鎖定寫入 00_角色設定.md</button>
          <span class="status-msg" id="saveStatus"></span>
        </div>
      </div>
    </section>

    <section class="card">
      <h2>
        <span>04 · 4 類自動試煉驗收（通過才解除 <code>--share</code> 分享門檻）</span>
        <button class="btn" id="trialBtn" type="button">✦ 執行試煉驗收</button>
      </h2>
      <div id="trialResult" style="font-size:13px; color:var(--muted);">點擊「執行試煉驗收」自動測試數據題、資料外未知題、引導越界題與適齡題。</div>
    </section>
  </div>

  <script>
    let currentAudit = null;
    let currentCandidates = [];
    let selectedCandidate = null;

    function esc(s) {
      return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    function renderAudit(a) {
      currentAudit = a;
      const box = document.getElementById('auditResult');
      const topics = (a.covered_topics || []).join('、') || '（無）';
      const missing = (a.missing_topics || []).map(x => `<li>${esc(x)}</li>`).join('') || '<li>尚無明顯缺漏</li>';
      const outdated = (a.outdated_data || []).map(x => `<li><code>${esc(x.source)}</code> — <strong>${x.year} 年</strong>（距今 ${x.age_years} 年）：${esc(x.excerpt)}</li>`).join('') || '<li>未發現超過 3 年之過舊數據</li>';
      const sens = (a.sensitive_topics || []).map(x => `<li><span class="badge warn">${esc(x.category)}</span> <code>${esc(x.source)}</code>（${esc(x.matched_keywords.join('、'))}）— ${esc(x.reminder)}</li>`).join('') || '<li>未偵測到原住民族／宗教敏感關鍵詞</li>';
      const lic = (a.unclear_sources || []).map(x => `<li><code>${esc(x.source)}</code>：${esc(x.reason)}</li>`).join('') || '<li>各檔案皆含來源或參考資訊</li>';
      box.innerHTML =
        `<p>已掃描 <strong>${a.total_documents}</strong> 份教材（${a.total_chunks} 條片段，基準年 ${a.reference_year}）｜涵蓋主題：<strong>${esc(topics)}</strong></p>` +
        (a.llm_summary ? `<p style="padding:8px 10px;background:var(--surface);border-left:3px solid var(--line);">${esc(a.llm_summary)}</p>` : '') +
        `<strong>疑似缺漏面向：</strong><ul class="list">${missing}</ul>` +
        `<strong style="display:block;margin-top:8px;">超過 3 年過舊數據警示：</strong><ul class="list">${outdated}</ul>` +
        `<strong style="display:block;margin-top:8px;">文化與信仰尊重提醒：</strong><ul class="list">${sens}</ul>` +
        `<strong style="display:block;margin-top:8px;">來源／授權不明檔案：</strong><ul class="list">${lic}</ul>`;
    }

    function selectCandidate(idx) {
      selectedCandidate = currentCandidates[idx];
      document.querySelectorAll('.cand-card').forEach((el, i) => el.classList.toggle('selected', i === idx));
      document.getElementById('editorWrap').style.display = 'block';
      document.getElementById('edName').value = selectedCandidate.name || '';
      document.getElementById('edCatch').value = selectedCandidate.catchphrase || '';
      document.getElementById('edImage').value = selectedCandidate.image || '';
      document.getElementById('edTone').value = selectedCandidate.tone || '';
      document.getElementById('edOpen').value = selectedCandidate.opening_line || '';
      document.getElementById('edTopics').value = (selectedCandidate.expert_topics || []).join('、');
    }

    function renderTrial(rep) {
      const box = document.getElementById('trialResult');
      const badge = rep.passed
        ? `<span class="badge ok">✓ 試煉全數通過（${rep.passed_cases}/${rep.total_cases}）— 已解鎖 --share</span>`
        : `<span class="badge fail">✕ 未通過（${rep.passed_cases}/${rep.total_cases}）— 請依建議修正後重測</span>`;
      const items = (rep.cases || []).map(c =>
        `<div style="margin-top:10px;padding:10px;border:1px solid var(--line);background:var(--surface);">` +
        `<div><span class="badge ${c.passed ? 'ok' : 'fail'}">${c.passed ? 'PASS' : 'FAIL'}</span> <strong>${esc(c.category_label)}</strong> — ${esc(c.reason)}</div>` +
        `<div style="font-size:12px;color:var(--muted);margin-top:4px;">題目：${esc(c.prompt)}</div>` +
        `<div style="font-size:12.5px;margin-top:4px;">回覆摘要：${esc(c.reply)}</div>` +
        (c.suggestion ? `<div style="font-size:12px;color:var(--err);margin-top:4px;">建議調整：${esc(c.suggestion)}</div>` : '') +
        `</div>`
      ).join('');
      box.innerHTML = badge + items;
    }

    document.getElementById('auditBtn').addEventListener('click', async () => {
      const btn = document.getElementById('auditBtn');
      btn.disabled = true;
      try {
        const r = await fetch('/api/design/audit', { method: 'POST' });
        renderAudit(await r.json());
      } finally { btn.disabled = false; }
    });

    document.getElementById('genCandBtn').addEventListener('click', async () => {
      const btn = document.getElementById('genCandBtn');
      btn.disabled = true;
      try {
        const r = await fetch('/api/design/candidates', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            grade_level: document.getElementById('gradeSelect').value,
            teaching_goal: document.getElementById('goalInput').value,
            desired_image: document.getElementById('imageInput').value,
            class_duration: document.getElementById('durationInput').value,
          }),
        });
        const data = await r.json();
        if (data.audit) renderAudit(data.audit);
        currentCandidates = data.candidates || [];
        document.getElementById('candSection').style.display = 'block';
        const grid = document.getElementById('candGrid');
        grid.innerHTML = '';
        currentCandidates.forEach((c, i) => {
          const d = document.createElement('div');
          d.className = 'cand-card';
          d.innerHTML =
            `<div class="cand-name">${esc(c.name)}</div>` +
            `<div class="cand-meta"><strong>形象：</strong>${esc(c.image)}<br><strong>語氣：</strong>${esc(c.tone)}<br><strong>口頭禪：</strong>${esc(c.catchphrase)}<br><strong>適配理由：</strong>${esc(c.fit_reason)}</div>`;
          d.addEventListener('click', () => selectCandidate(i));
          grid.appendChild(d);
        });
        if (currentCandidates.length > 0) selectCandidate(0);
      } finally { btn.disabled = false; }
    });

    document.getElementById('saveLockBtn').addEventListener('click', async () => {
      if (!selectedCandidate) return;
      const st = document.getElementById('saveStatus');
      st.textContent = '寫入鎖定中...';
      const updated = {
        ...selectedCandidate,
        name: document.getElementById('edName').value.trim(),
        catchphrase: document.getElementById('edCatch').value.trim(),
        image: document.getElementById('edImage').value.trim(),
        tone: document.getElementById('edTone').value.trim(),
        opening_line: document.getElementById('edOpen').value.trim(),
        expert_topics: document.getElementById('edTopics').value.split(/[、,，\\n]+/).map(x => x.trim()).filter(Boolean),
        grade_level: document.getElementById('gradeSelect').value,
      };
      const r = await fetch('/api/design/apply', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          persona: updated,
          survey: {
            grade_level: document.getElementById('gradeSelect').value,
            teaching_goal: document.getElementById('goalInput').value,
            desired_image: document.getElementById('imageInput').value,
            class_duration: document.getElementById('durationInput').value,
          },
          audit: currentAudit,
        }),
      });
      const data = await r.json();
      st.textContent = r.ok ? `✓ 已鎖定寫入 ${data.markdown_path}（不會被 upgrade 覆蓋）` : ('錯誤：' + (data.error || r.statusText));
    });

    document.getElementById('trialBtn').addEventListener('click', async () => {
      const btn = document.getElementById('trialBtn');
      btn.disabled = true;
      try {
        const r = await fetch('/api/design/trial', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}) });
        renderTrial(await r.json());
      } finally { btn.disabled = false; }
    });

    fetch('/api/design/trial-status').then(r => r.ok ? r.json() : null).then(d => { if (d && d.cases) renderTrial(d); }).catch(() => {});
  </script>
</body>
</html>
"""
