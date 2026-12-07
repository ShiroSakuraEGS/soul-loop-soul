"""Vibe Coding HTML 預覽頁面生成引擎（支援線上 LLM 創作與離線資料驅動互動頁面）。"""

from __future__ import annotations

import html
import re
import uuid
from pathlib import Path
from typing import Any

from soul_lang.entities.schemas import SoulEntity
from soul_lang.harness.models import HarnessArtifact
from soul_lang.models_engine.base import BaseModelAdapter

_HTML_FENCE_RE = re.compile(r"```(?:html|HTML)?\s*\n([\s\S]*?)```")


def _extract_html_document(raw_text: str) -> str | None:
    """從 LLM 回應安全擷取完整 HTML 文件（清除 Markdown 圍欄與前後散文）。"""
    text = raw_text.strip()
    fence = _HTML_FENCE_RE.search(text)
    if fence:
        text = fence.group(1).strip()
    lower = text.lower()
    doc_idx = lower.find("<!doctype html")
    html_idx = lower.find("<html")
    start = doc_idx if doc_idx != -1 else html_idx
    if start == -1:
        return None
    end = lower.rfind("</html>")
    if end != -1:
        return text[start : end + len("</html>")].strip()
    return text[start:].strip()


def _build_offline_vibe_html(
    entity: SoulEntity,
    user_message: str,
    knowledge_hits: list[dict[str, str]],
    *,
    behavior_mode: str,
) -> str:
    """離線或降級時，根據檢索資料與行為模式生成可即時互動預覽的單檔 HTML5 頁面。"""
    is_agent = behavior_mode == "agent"
    mode_badge = "AGENT // STRICT DATA-GROUNDED" if is_agent else "CHARACTER // CREATIVE PERSONA"
    safe_name = html.escape(entity.name)
    safe_role = html.escape(entity.identity.role)
    safe_prompt = html.escape(user_message)
    safe_appearance = html.escape(entity.identity.appearance)
    safe_archetype = html.escape(entity.identity.style_archetype or "自循環降靈風格")
    traits_html = "".join(
        f'<span class="pill">{html.escape(t)}</span>'
        for t in (entity.identity.personality.traits or ["理性", "清晰"])
    )

    cards_html_parts: list[str] = []
    for idx, hit in enumerate(knowledge_hits[:6], start=1):
        src = html.escape(hit.get("source", "workspace"))
        heading = html.escape(hit.get("heading", f"片段 #{idx}"))
        body = html.escape(hit.get("content", "")[:500]).replace("\n", "<br>")
        cards_html_parts.append(
            f"""
            <article class="data-card" data-search="{src.lower()} {heading.lower()}">
              <div class="card-head">
                <span class="idx">0{idx}</span>
                <strong>{heading}</strong>
                <span class="src">{src}</span>
              </div>
              <p class="card-body">{body}</p>
            </article>
            """
        )
    if not cards_html_parts:
        cards_html_parts.append(
            '<article class="data-card"><p class="card-body">目前工作區中未檢索到與此提問直接相符的文件片段。</p></article>'
        )

    persona_banner = ""
    if not is_agent and safe_appearance:
        persona_banner = f"""
        <section class="persona-strip">
          <div class="strip-label">✦ 角色視覺氣質 // {safe_archetype}</div>
          <p>{safe_appearance}</p>
          <div class="pills">{traits_html}</div>
        </section>
        """
    elif is_agent:
        persona_banner = """
        <section class="persona-strip agent-strip">
          <div class="strip-label">◈ 嚴格資料驗證模式 // STRICT GROUNDED REPORT</div>
          <p>本頁面內容嚴格依據工作區實際檢索資料生成，每一卡片皆附原始檔案出處，不加入未經證實之推論。</p>
        </section>
        """

    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_name} — Vibe HTML 預覽</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 24px;
      background-color: #ffffff;
      background-image:
        linear-gradient(to right, rgba(10,13,20,0.045) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(10,13,20,0.045) 1px, transparent 1px);
      background-size: 26px 26px;
      color: #0a0d14;
      font-family: "Inter", "Noto Sans TC", "Microsoft JhengHei", sans-serif;
    }}
    .wrap {{ max-width: 960px; margin: 0 auto; }}
    header {{
      background: #fff;
      border: 1.5px solid #0a0d14;
      box-shadow: 4px 4px 0 #0a0d14;
      padding: 20px 24px;
      margin-bottom: 18px;
    }}
    .kicker {{
      font-family: Consolas, monospace;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 1px;
      color: #475569;
      margin-bottom: 6px;
    }}
    h1 {{ margin: 0 0 6px; font-size: 22px; }}
    .req {{ margin: 0; font-size: 14px; color: #334155; }}
    .persona-strip {{
      background: #f8fafc;
      border: 1.5px solid #0a0d14;
      padding: 14px 18px;
      margin-bottom: 18px;
    }}
    .strip-label {{ font-family: Consolas, monospace; font-size: 11px; font-weight: 800; margin-bottom: 6px; }}
    .persona-strip p {{ margin: 0 0 8px; font-size: 13px; line-height: 1.65; color: #1e293b; }}
    .pills {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .pill {{
      font-family: Consolas, monospace;
      font-size: 11px;
      padding: 2px 8px;
      border: 1px solid #0a0d14;
      background: #fff;
      font-weight: 700;
    }}
    .toolbar {{
      display: flex;
      gap: 10px;
      margin-bottom: 16px;
    }}
    .toolbar input {{
      flex: 1;
      padding: 9px 12px;
      border: 1.5px solid #0a0d14;
      font-size: 13px;
      outline: none;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 14px;
    }}
    .data-card {{
      background: #fff;
      border: 1.5px solid #0a0d14;
      box-shadow: 3px 3px 0 rgba(10,13,20,0.16);
      padding: 14px 16px;
    }}
    .card-head {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      padding-bottom: 8px;
      margin-bottom: 8px;
      border-bottom: 1px solid rgba(10,13,20,0.14);
      font-size: 13px;
    }}
    .idx {{
      font-family: Consolas, monospace;
      font-weight: 800;
      background: #0a0d14;
      color: #fff;
      padding: 1px 6px;
      font-size: 11px;
    }}
    .src {{
      margin-left: auto;
      font-family: Consolas, monospace;
      font-size: 11px;
      color: #475569;
    }}
    .card-body {{ margin: 0; font-size: 13px; line-height: 1.65; color: #1e293b; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="kicker">✦ SOUL LOOP SOUL HARNESS // {mode_badge}</div>
      <h1>{safe_name} — {safe_role}</h1>
      <p class="req">任務需求：{safe_prompt}</p>
    </header>
    {persona_banner}
    <div class="toolbar">
      <input id="filterInput" type="search" placeholder="即時篩選頁面內的知識來源或關鍵字..." />
    </div>
    <section class="grid" id="cardGrid">
      {''.join(cards_html_parts)}
    </section>
  </div>
  <script>
    const input = document.getElementById('filterInput');
    const cards = Array.from(document.querySelectorAll('.data-card'));
    input.addEventListener('input', () => {{
      const q = input.value.trim().toLowerCase();
      cards.forEach(c => {{
        const match = !q || c.textContent.toLowerCase().includes(q);
        c.style.display = match ? '' : 'none';
      }});
    }});
  </script>
</body>
</html>
"""


class VibeHtmlEngine:
    """負責為 AI 角色與代理生成可預覽的單檔互動式 HTML 網頁產物。"""

    def __init__(self, artifacts_dir: Path) -> None:
        self.html_dir = artifacts_dir / "html"
        self.html_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        entity: SoulEntity,
        user_message: str,
        knowledge_hits: list[dict[str, str]],
        *,
        behavior_mode: str = "character",
        adapter: BaseModelAdapter | None = None,
    ) -> HarnessArtifact:
        """生成單檔 HTML5 並落盤至 `artifacts/html/` 以供預覽。"""
        artifact_id = f"html_{uuid.uuid4().hex[:10]}"
        html_code: str | None = None
        provider_used = "offline_template"

        if adapter is not None:
            is_agent = behavior_mode == "agent"
            facts_block = "\n".join(
                f"[{i}] 來源 `{h.get('source', '')}`: {h.get('content', '')[:450]}"
                for i, h in enumerate(knowledge_hits[:5], start=1)
            )
            mode_rule = (
                "你是嚴格資料導向的 AI Agent，頁面中所有數據、指標與文字必須嚴格來自下方資料來源並標註出處，不可杜撰任何資料外內容。"
                if is_agent
                else f"你是具鮮明個性的 AI 角色「{entity.name}」（風格：{entity.identity.style_archetype}；特質：{'、'.join(entity.identity.personality.traits)}），請在尊重資料事實的同時，把你的獨特美學與互動巧思融入這個網頁。"
            )
            prompt = (
                f"請根據使用者需求，直接輸出一個完整、獨立可執行（內嵌 CSS 與 JS，不依賴外部 CDN）的繁體中文 HTML5 網頁。\n"
                f"視覺設計建議採用高質感的白底純黑科幻線條（White-Canvas × Black Sci-Fi Linework）或切合主題的乾淨排版，並支援手機響應式 RWD。\n"
                f"{mode_rule}\n\n"
                f"【使用者需求】\n{user_message}\n\n"
                f"【工作區檢索資料】\n{facts_block or '（無額外檢索片段）'}\n\n"
                f"請直接輸出完整 `<!DOCTYPE html> ... </html>` 程式碼，不要附多餘解釋。"
            )
            try:
                resp = adapter.generate_text(prompt, system_prompt=mode_rule)
                extracted = _extract_html_document(resp.text)
                if extracted:
                    html_code = extracted
                    provider_used = f"{resp.provider}/{resp.model}"
            except Exception:
                html_code = None

        if not html_code:
            html_code = _build_offline_vibe_html(
                entity,
                user_message,
                knowledge_hits,
                behavior_mode=behavior_mode,
            )

        out_path = self.html_dir / f"{artifact_id}.html"
        out_path.write_text(html_code, encoding="utf-8")

        return HarnessArtifact(
            artifact_id=artifact_id,
            kind="html",
            title=f"Vibe HTML 預覽 — {entity.name}",
            status="ready",
            file_path=str(out_path),
            preview_url=f"/api/artifacts/{artifact_id}",
            mime_type="text/html; charset=utf-8",
            code=html_code,
            provider=provider_used,
            behavior_mode=behavior_mode,
            detail="已生成可互動預覽之單檔 HTML5 頁面。",
        )
