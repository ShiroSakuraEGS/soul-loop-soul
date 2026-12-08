"""Soul Loop Soul — 內建 Web 對話介面、Harness 產物預覽與 REST API 伺服器（`soul web`）。

提供零額外依賴（複用 Starlette + Uvicorn）的本機網頁應用：
- `GET /`                         內建單頁響應式聊天介面（含角色型／代理型切換、Vibe HTML 預覽與 Flux 生圖）
- `GET /api/status`               回傳實體設定、Harness `.souls` 權限、知識庫數量、記憶統計與模型連線狀態
- `POST /api/chat`                呼叫 `SoulEntityRuntime.chat()` 進行多輪對話與單次 Harness 能力觸發
- `GET /api/artifacts/{id}`       安全回傳 Vibe HTML 預覽頁或 Flux 生成圖片（含路徑穿越防護）

安全原則：API Key 僅從後端環境變數（`GEMINI_API_KEY` / `OPENAI_API_KEY` / `HF_TOKEN` / `BFL_API_KEY` 等）讀取，絕不暴露至前端。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import anyio
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from soul_lang.design.auditor import audit_workspace_data
from soul_lang.design.edu_designer import apply_designed_persona, generate_candidate_personas, load_locked_persona
from soul_lang.design.models import CandidatePersona, DataAuditReport, GradeLevel, TeachingSurvey
from soul_lang.design.studio_ui import DESIGN_STUDIO_HTML
from soul_lang.design.trial_runner import load_trial_report, run_soul_trial
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.harness.manager import SoulHarnessManager
from soul_lang.language.evolution import upgrade_souls_project
from soul_lang.language.transpiler import transpile_souls
from soul_lang.models_engine.registry import ModelRegistry
from soul_lang.runtime.entity_runtime import SoulEntityRuntime
from soul_lang.security.secrets import (
    DetectedApiKey,
    SecretManager,
    auto_discover_and_bind_api_keys,
    contains_secrets,
)
from soul_lang.share.guest_ui import GUEST_UI_HTML
from soul_lang.share.manager import ShareSessionManager


_INTERNAL_PREFIXES = (
    ".soul_package/",
    ".soul_runtime/",
    "soul_output/",
)
_INTERNAL_FILENAMES = {
    "resource_report.md",
    "knowledge_index.md",
    "document_index.md",
    "entity.json",
    "entity.manifest.json",
    "user_override.json",
}


def _strip_dot_slash(path_str: str) -> str:
    """僅移除開頭的 `./`，保留 `.soul_package/` 等隱藏資料夾前導點。"""
    norm = str(path_str).replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def _sanitize_display_sources(sources: list[str]) -> list[str]:
    """淨化顯示於 Web Studio 的知識來源：剔除 `.soul_package/` 內部重複檔與含明文金鑰之檔名。"""
    cleaned: list[str] = []
    fallback_converted: list[str] = []
    seen: set[str] = set()

    for raw in sources:
        norm = _strip_dot_slash(raw)
        low = norm.lower()
        name = Path(norm).name
        name_low = name.lower()

        # 絕不暴露任何檔名含 API Key、.env 或 .redacted 的憑證檔案
        if contains_secrets(norm) or contains_secrets(name) or name_low.startswith(".env") or ".redacted." in name_low:
            continue
        if name_low in _INTERNAL_FILENAMES:
            continue

        if any(low.startswith(pref) or f"/{pref}" in low for pref in _INTERNAL_PREFIXES):
            # 僅作舊封裝全數為內部路徑時的最後備援（取乾淨檔名）
            if "/knowledge/converted/" in low or "/knowledge/original/" in low:
                if name not in fallback_converted:
                    fallback_converted.append(name)
            continue

        if norm not in seen:
            seen.add(norm)
            cleaned.append(norm)

    if cleaned:
        return cleaned
    return fallback_converted


def _sanitize_display_citations(citations: list[str]) -> list[str]:
    """淨化對話引用標籤：去除內部前綴並濾除任何含金鑰之檔名。"""
    result: list[str] = []
    seen: set[str] = set()
    for raw in citations:
        norm = _strip_dot_slash(raw)
        low = norm.lower()
        name = Path(norm).name
        if contains_secrets(norm) or contains_secrets(name) or ".redacted." in name.lower():
            continue
        display = name if any(low.startswith(p) or f"/{p}" in low for p in _INTERNAL_PREFIXES) else norm
        if display and display not in seen:
            seen.add(display)
            result.append(display)
    return result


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
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <title>✦ Soul Loop Soul — 自循環降靈 Web Studio</title>
  <link rel="icon" type="image/svg+xml"
    href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect x='2' y='2' width='60' height='60' rx='6' fill='%23FFFFFF' stroke='%230A0D14' stroke-width='3'/%3E%3Cpath d='M13 32C13 24.5 19 20 25 24C28.5 26.3 30.5 29.5 32 32C33.5 34.5 35.5 37.7 39 40C45 44 51 39.5 51 32C51 24.5 45 20 39 24C35.5 26.3 33.5 29.5 32 32C30.5 34.5 28.5 37.7 25 40C19 44 13 39.5 13 32Z' stroke='%230A0D14' stroke-width='3.2' fill='none'/%3E%3Cpath d='M32 19L40 32L32 45L24 32Z' fill='%23FFFFFF' stroke='%230A0D14' stroke-width='2'/%3E%3Cpath d='M32 24L37 32L32 40L27 32Z' fill='%230A0D14'/%3E%3Ccircle cx='32' cy='32' r='1.8' fill='%23FFFFFF'/%3E%3C/svg%3E" />
  <style>
    :root {
      --bg: #ffffff;
      --surface: #f8fafc;
      --surface-2: #f1f5f9;
      --ink: #0a0d14;
      --ink-2: #334155;
      --muted: #64748b;
      --line: #0a0d14;
      --line-soft: rgba(10, 13, 20, 0.16);
      --ok: #047857;
      --warn: #b45309;
      --mono: "JetBrains Mono", "Cascadia Code", Consolas, monospace;
    }

    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      height: 100%;
      background-color: var(--bg);
      background-image:
        linear-gradient(to right, rgba(10, 13, 20, 0.045) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(10, 13, 20, 0.045) 1px, transparent 1px);
      background-size: 28px 28px;
      color: var(--ink);
      font-family: "Inter", "Noto Sans TC", "Microsoft JhengHei", system-ui, sans-serif;
      overflow: hidden;
    }

    /* 背景純黑幾何向量網格 Canvas */
    #starfield {
      position: fixed;
      inset: 0;
      z-index: 0;
      pointer-events: none;
    }
    .nebula, .scanlines { display: none; }

    /* 主版面容器 */
    .shell {
      position: relative;
      z-index: 1;
      display: flex;
      height: 100vh;
      height: 100dvh;
      width: 100vw;
      overflow: hidden;
    }
    .sidebar-backdrop {
      display: none;
      position: fixed;
      inset: 0;
      z-index: 25;
      background: rgba(10, 13, 20, 0.36);
      backdrop-filter: blur(2px);
    }
    .sidebar-backdrop.open { display: block; }
    .drawer-close-btn {
      display: none;
      position: absolute;
      top: 8px;
      right: 8px;
      width: 26px;
      height: 26px;
      border: 1px solid var(--line);
      border-radius: 2px;
      background: #ffffff;
      color: var(--ink);
      font-family: var(--mono);
      font-size: 13px;
      font-weight: 800;
      cursor: pointer;
      align-items: center;
      justify-content: center;
    }

    /* 側邊科幻製圖控制台 */
    .sidebar {
      width: 316px;
      flex-shrink: 0;
      background: rgba(255, 255, 255, 0.96);
      backdrop-filter: blur(8px);
      border-right: 1.5px solid var(--line);
      display: flex;
      flex-direction: column;
      padding: 14px;
      gap: 12px;
      overflow-y: auto;
    }
    .sidebar::-webkit-scrollbar, .messages::-webkit-scrollbar, .source-list::-webkit-scrollbar {
      width: 5px;
    }
    .sidebar::-webkit-scrollbar-thumb, .messages::-webkit-scrollbar-thumb, .source-list::-webkit-scrollbar-thumb {
      background: rgba(10, 13, 20, 0.25);
    }

    /* 緊湊橫向角色名片（釋放垂直空間讓知識庫成為視覺主角） */
    .hero-core {
      position: relative;
      background: #ffffff;
      border: 1.5px solid var(--line);
      border-radius: 4px;
      padding: 12px 12px 10px;
      box-shadow: 3px 3px 0 #0a0d14;
    }
    .hero-top {
      display: flex;
      align-items: center;
      gap: 11px;
    }
    .sigil-wrap {
      width: 48px;
      height: 48px;
      flex-shrink: 0;
      position: relative;
      display: grid;
      place-items: center;
    }
    .sigil-svg {
      width: 48px;
      height: 48px;
    }
    .ring-cw { transform-origin: 50px 50px; animation: spinCW 20s linear infinite; }
    .ring-ccw { transform-origin: 50px 50px; animation: spinCCW 13s linear infinite; }
    .thinking .ring-cw { animation-duration: 3s; }
    .thinking .ring-ccw { animation-duration: 2s; }
    .core-gem { transform-origin: 50px 50px; animation: pulseGem 2.6s ease-in-out infinite; }
    @keyframes spinCW { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
    @keyframes spinCCW { from { transform: rotate(0deg); } to { transform: rotate(0deg); } }
    @keyframes pulseGem {
      0%, 100% { transform: scale(1); }
      50% { transform: scale(1.12); }
    }

    .hero-info {
      min-width: 0;
      flex: 1;
    }
    .brand-title {
      font-family: var(--mono);
      font-size: 9.5px;
      letter-spacing: 1.8px;
      font-weight: 800;
      color: var(--muted);
      margin-bottom: 2px;
    }
    .entity-name {
      font-size: 15px;
      font-weight: 800;
      color: var(--ink);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      margin-bottom: 2px;
    }
    .entity-role {
      font-size: 11.5px;
      color: var(--muted);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .tags {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      margin-top: 9px;
      padding-top: 8px;
      border-top: 1px dashed var(--line-soft);
    }
    .tag {
      font-family: var(--mono);
      font-size: 10.5px;
      padding: 2px 7px;
      border-radius: 2px;
      background: var(--surface);
      border: 1px solid var(--line-soft);
      color: var(--ink);
      font-weight: 600;
    }

    /* HUD 技術卡片 */
    .hud-card {
      position: relative;
      background: #ffffff;
      border: 1.5px solid var(--line);
      border-radius: 4px;
      padding: 12px 14px;
      box-shadow: 2px 2px 0 rgba(10, 13, 20, 0.14);
    }
    .hud-card-title {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 800;
      letter-spacing: 0.8px;
      color: var(--ink);
      margin-bottom: 9px;
      padding-bottom: 6px;
      border-bottom: 1px solid var(--line-soft);
      text-transform: uppercase;
    }
    .appearance-box {
      display: none;
      background: var(--surface);
      border: 1.5px solid var(--line);
      border-radius: 4px;
      padding: 10px 12px;
      font-size: 12px;
      line-height: 1.6;
      color: var(--ink-2);
    }
    .appearance-label {
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 800;
      color: var(--ink);
      margin-bottom: 4px;
      letter-spacing: 0.5px;
    }

    .status-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      margin-bottom: 7px;
      color: var(--ink-2);
    }
    .status-row strong { color: var(--ink); font-family: var(--mono); }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-family: var(--mono);
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 2px;
      font-weight: 700;
      border: 1px solid var(--line);
    }
    .badge::before {
      content: "";
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: currentColor;
    }
    .badge-ok { background: #ecfdf5; color: var(--ok); border-color: var(--ok); }
    .badge-warn { background: #fffbeb; color: var(--warn); border-color: var(--warn); }

    .auto-key-pill {
      display: none;
      margin: 6px 0 8px;
      font-family: var(--mono);
      font-size: 11px;
      padding: 6px 8px;
      border-radius: 2px;
      background: var(--surface);
      border: 1px dashed var(--line);
      color: var(--ink);
      word-break: break-all;
    }

    .switch-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      margin-top: 8px;
      padding-top: 8px;
      border-top: 1px solid var(--line-soft);
      cursor: pointer;
      color: var(--ink);
    }
    .switch-row input {
      accent-color: #0a0d14;
      width: 15px;
      height: 15px;
      cursor: pointer;
    }
    .session-input {
      width: 100%;
      background: #ffffff;
      color: var(--ink);
      border: 1px solid var(--line);
      border-radius: 2px;
      padding: 6px 9px;
      font-family: var(--mono);
      font-size: 12px;
      margin-top: 6px;
      outline: none;
    }
    .session-input:focus {
      box-shadow: 2px 2px 0 #0a0d14;
    }

    /* 知識索引來源（主角級寬敞單行檔名清單） */
    .source-card {
      flex: 1;
      min-height: 180px;
      display: flex;
      flex-direction: column;
    }
    .source-list {
      list-style: none;
      padding: 0;
      margin: 0;
      flex: 1;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .source-item {
      font-size: 12px;
      padding: 7px 9px;
      border-radius: 3px;
      background: var(--surface);
      border: 1px solid var(--line-soft);
      color: var(--ink);
      cursor: pointer;
      transition: all 0.14s ease;
      display: flex;
      align-items: center;
      gap: 8px;
      min-width: 0;
    }
    .source-item:hover {
      border-color: var(--line);
      background: #0a0d14;
      color: #ffffff;
      transform: translateX(2px);
    }
    .source-ext {
      font-family: var(--mono);
      font-size: 9.5px;
      font-weight: 800;
      padding: 2px 5px;
      border-radius: 2px;
      border: 1px solid var(--line);
      background: #ffffff;
      color: var(--ink);
      flex-shrink: 0;
      text-transform: uppercase;
    }
    .source-name {
      flex: 1;
      min-width: 0;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      font-weight: 600;
    }
    .source-arrow {
      font-family: var(--mono);
      font-size: 11px;
      opacity: 0.45;
      flex-shrink: 0;
    }
    .source-item:hover .source-arrow { opacity: 1; }
    .source-empty {
      font-size: 12px;
      color: var(--muted);
      padding: 12px 6px;
      text-align: center;
      border: 1px dashed var(--line-soft);
      border-radius: 3px;
    }
    .sys-details summary {
      cursor: pointer;
      list-style: none;
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 800;
      letter-spacing: 0.6px;
      color: var(--ink);
    }
    .sys-details summary::-webkit-details-marker { display: none; }
    .sys-details[open] summary {
      margin-bottom: 9px;
      padding-bottom: 6px;
      border-bottom: 1px solid var(--line-soft);
    }
    .drawer-btn {
      display: none;
      background: #ffffff;
      color: var(--ink);
      border: 1.5px solid var(--line);
      border-radius: 2px;
      padding: 5px 10px;
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
    }

    /* 主對話工作區 */
    .main {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
      position: relative;
    }
    .topbar {
      padding: 14px 24px;
      background: rgba(255, 255, 255, 0.94);
      backdrop-filter: blur(8px);
      border-bottom: 1.5px solid var(--line);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }
    .topbar-left {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .topbar-title {
      font-size: 15px;
      font-weight: 800;
      letter-spacing: 0.4px;
      display: flex;
      align-items: center;
      gap: 8px;
      color: var(--ink);
    }
    .topbar-meta {
      font-family: var(--mono);
      font-size: 11.5px;
      color: var(--muted);
    }
    .ghost-btn {
      background: #ffffff;
      color: var(--ink);
      border: 1.5px solid var(--line);
      border-radius: 2px;
      padding: 6px 13px;
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 2px 2px 0 rgba(10, 13, 20, 0.18);
      transition: all 0.14s ease;
    }
    .ghost-btn:hover {
      background: #0a0d14;
      color: #ffffff;
      transform: translate(-1px, -1px);
      box-shadow: 3px 3px 0 rgba(10, 13, 20, 0.35);
    }

    /* 訊息流（置中舒適閱讀寬度） */
    .messages {
      flex: 1;
      overflow-y: auto;
      padding: 22px 28px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .msg-row {
      display: flex;
      gap: 11px;
      width: 100%;
      max-width: 840px;
      margin-left: auto;
      margin-right: auto;
      animation: msgIn 0.22s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .msg-row.user {
      flex-direction: row-reverse;
      justify-content: flex-start;
    }
    .msg-row.bot {
      justify-content: flex-start;
    }
    @keyframes msgIn {
      from { opacity: 0; transform: translateY(8px); }
      to { opacity: 1; transform: translateY(0); }
    }
    .avatar {
      width: 32px;
      height: 32px;
      border-radius: 2px;
      flex-shrink: 0;
      display: grid;
      place-items: center;
      font-family: var(--mono);
      font-size: 13px;
      font-weight: 800;
      border: 1.5px solid var(--line);
    }
    .msg-row.bot .avatar {
      background: #ffffff;
      color: #0a0d14;
      box-shadow: 2px 2px 0 #0a0d14;
    }
    .msg-row.user .avatar {
      background: #0a0d14;
      color: #ffffff;
    }
    .bubble {
      padding: 14px 18px;
      border-radius: 4px;
      line-height: 1.7;
      font-size: 14px;
      word-break: break-word;
      border: 1.5px solid var(--line);
    }
    .msg-row.user .bubble {
      background: #0a0d14;
      color: #ffffff;
      box-shadow: 3px 3px 0 rgba(10, 13, 20, 0.22);
      max-width: min(78%, 620px);
    }
    .msg-row.bot .bubble {
      background: #ffffff;
      color: var(--ink);
      box-shadow: 3px 3px 0 #0a0d14;
      max-width: calc(100% - 44px);
      min-width: 0;
    }
    .bubble code {
      background: var(--surface-2);
      border: 1px solid var(--line-soft);
      padding: 1px 5px;
      border-radius: 2px;
      font-family: var(--mono);
      font-size: 12.5px;
      color: var(--ink);
    }
    .msg-row.user .bubble code {
      background: rgba(255, 255, 255, 0.14);
      border-color: rgba(255, 255, 255, 0.3);
      color: #ffffff;
    }
    .bubble pre {
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 2px;
      padding: 10px 12px;
      overflow-x: auto;
      font-size: 12.5px;
      margin: 8px 0;
    }
    .bubble strong { font-weight: 800; }
    .msg-meta {
      margin-top: 10px;
      padding-top: 8px;
      border-top: 1px dashed var(--line-soft);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      font-family: var(--mono);
      font-size: 11px;
      color: var(--muted);
    }
    .cite-pill {
      padding: 2px 8px;
      border-radius: 2px;
      background: var(--surface);
      border: 1px solid var(--line);
      color: var(--ink);
      font-weight: 600;
    }

    /* 思考脈衝動畫 */
    .thinking-dots {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-family: var(--mono);
      font-size: 13px;
      color: var(--ink);
      font-weight: 700;
    }
    .dot {
      width: 6px;
      height: 6px;
      border-radius: 1px;
      background: #0a0d14;
      animation: bounceDot 1.1s infinite ease-in-out;
    }
    .dot:nth-child(2) { animation-delay: 0.18s; }
    .dot:nth-child(3) { animation-delay: 0.36s; }
    @keyframes bounceDot {
      0%, 80%, 100% { transform: scale(0.5); opacity: 0.3; }
      40% { transform: scale(1.2); opacity: 1; }
    }

    /* 快捷指令列（單行精簡膠囊） */
    .quick-prompts {
      max-width: 896px;
      width: 100%;
      margin: 0 auto;
      padding: 0 28px 8px;
      display: flex;
      flex-wrap: nowrap;
      overflow-x: auto;
      gap: 7px;
      scrollbar-width: none;
    }
    .quick-prompts::-webkit-scrollbar { display: none; }
    .chip {
      flex-shrink: 0;
      background: #ffffff;
      color: var(--ink);
      border: 1px solid var(--line-soft);
      border-radius: 2px;
      padding: 4px 10px;
      font-family: var(--mono);
      font-size: 11.5px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.14s ease;
    }
    .chip:hover {
      border-color: var(--line);
      background: #0a0d14;
      color: #ffffff;
    }

    /* 一體成型底部輸入艙（輸入區＋下方工具列同框呈現） */
    .composer-wrap {
      padding: 8px 28px 18px;
      background: rgba(255, 255, 255, 0.94);
      border-top: 1px solid var(--line-soft);
    }
    .composer-card {
      max-width: 840px;
      margin: 0 auto;
      background: #ffffff;
      border: 1.5px solid var(--line);
      border-radius: 4px;
      box-shadow: 3px 3px 0 #0a0d14;
      overflow: hidden;
    }
    .composer {
      display: flex;
      flex-direction: column;
    }
    .composer textarea {
      width: 100%;
      resize: none;
      min-height: 44px;
      max-height: 140px;
      background: transparent;
      color: var(--ink);
      border: none;
      padding: 11px 14px 6px;
      font-size: 14px;
      font-family: inherit;
      outline: none;
      line-height: 1.5;
    }
    .composer-footer {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 7px 10px 8px 12px;
      background: var(--surface);
      border-top: 1px dashed var(--line-soft);
    }
    .composer-tools {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .send-btn {
      background: #0a0d14;
      color: #ffffff;
      border: 1.5px solid #0a0d14;
      border-radius: 2px;
      padding: 7px 16px;
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 800;
      letter-spacing: 0.5px;
      cursor: pointer;
      transition: transform 0.14s ease, box-shadow 0.14s ease;
    }
    .send-btn:hover:not(:disabled) {
      background: #1e293b;
      transform: translate(-1px, -1px);
      box-shadow: 2px 2px 0 rgba(10, 13, 20, 0.3);
    }
    .send-btn:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }

    /* Harness 單次回覆控制列（模式切換 + Vibe HTML + Flux 生圖） */
    .harness-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 8px;
      padding: 7px 10px;
      background: var(--surface);
      border: 1.5px solid var(--line);
      border-radius: 3px;
      font-size: 11.5px;
    }
    .souls-mode-badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 10px;
      border: 1px solid var(--line);
      border-radius: 2px;
      background: #ffffff;
      color: var(--ink);
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
    }
    .harness-toggles {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
    }
    /* 三選一互斥動作切換（對話 / Vibe Coding / 生圖） */
    .action-switch {
      display: inline-flex;
      border: 1.5px solid var(--line);
      border-radius: 2px;
      overflow: hidden;
      background: #ffffff;
    }
    .action-btn {
      border: none;
      background: transparent;
      color: var(--ink-2);
      padding: 5px 10px;
      font-family: var(--mono);
      font-size: 11.5px;
      font-weight: 700;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 4px;
      transition: background 0.14s ease, color 0.14s ease;
      white-space: nowrap;
    }
    .action-btn + .action-btn {
      border-left: 1px solid var(--line);
    }
    .action-btn.active {
      background: #0a0d14;
      color: #ffffff;
    }
    .action-btn:disabled {
      opacity: 0.42;
      cursor: not-allowed;
      background: var(--surface-2);
      color: var(--muted);
    }
    .harness-lock-tag {
      font-family: var(--mono);
      font-size: 10px;
      color: var(--warn);
      border: 1px solid rgba(180, 83, 9, 0.45);
      padding: 1px 4px;
      border-radius: 2px;
    }
    .harness-policy-grid {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      margin-top: 8px;
    }
    .policy-pill {
      font-family: var(--mono);
      font-size: 10px;
      padding: 2px 6px;
      border: 1px solid var(--line);
      border-radius: 2px;
      background: #ffffff;
    }
    .policy-pill.off {
      border-style: dashed;
      color: var(--muted);
      background: var(--surface-2);
    }

    /* Harness 產物預覽卡片（Vibe HTML 沙盒預覽 + Flux 生圖） */
    .artifact-stack {
      display: flex;
      flex-direction: column;
      gap: 10px;
      margin-top: 12px;
    }
    .artifact-card {
      border: 1.5px solid var(--line);
      border-radius: 4px;
      background: #ffffff;
      box-shadow: 3px 3px 0 #0a0d14;
      overflow: hidden;
    }
    .artifact-header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 8px 10px;
      background: var(--surface);
      border-bottom: 1.5px solid var(--line);
      font-size: 11.5px;
      font-family: var(--mono);
    }
    .artifact-title {
      font-weight: 800;
      color: var(--ink);
    }
    .artifact-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .art-btn {
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
      padding: 3px 8px;
      border: 1px solid var(--line);
      border-radius: 2px;
      background: #ffffff;
      color: var(--ink);
      cursor: pointer;
      text-decoration: none;
    }
    .art-btn:hover, .art-btn.active {
      background: #0a0d14;
      color: #ffffff;
    }
    .artifact-iframe {
      width: 100%;
      height: 400px;
      border: none;
      display: block;
      background: #ffffff;
    }
    .artifact-code {
      margin: 0;
      padding: 12px;
      max-height: 360px;
      overflow: auto;
      background: #0a0d14;
      color: #f8fafc;
      font-family: var(--mono);
      font-size: 11.5px;
      line-height: 1.5;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .artifact-img-wrap {
      padding: 10px;
      background: var(--surface);
      text-align: center;
    }
    .artifact-img {
      max-width: 100%;
      max-height: 460px;
      border: 1.5px solid var(--line);
      display: inline-block;
    }
    .artifact-caption {
      padding: 8px 12px;
      border-top: 1px dashed var(--line-soft);
      font-size: 11.5px;
      color: var(--ink-2);
      background: #ffffff;
    }
    .artifact-notice {
      padding: 10px 12px;
      font-size: 12px;
      line-height: 1.55;
      color: var(--ink-2);
      background: var(--surface);
    }
    .artifact-prompt-box {
      margin-top: 8px;
      padding: 8px 10px;
      background: #ffffff;
      border: 1px dashed var(--line);
      font-family: var(--mono);
      font-size: 11px;
      color: var(--ink);
      white-space: pre-wrap;
    }

    /* 教師端分享結界投影彈窗（大型 QR Code + 匿名紀錄 + 結束分享） */
    .share-modal-backdrop {
      display: none;
      position: fixed;
      inset: 0;
      z-index: 50;
      background: rgba(10, 13, 20, 0.52);
      backdrop-filter: blur(3px);
      align-items: center;
      justify-content: center;
      padding: 16px;
    }
    .share-modal-backdrop.open { display: flex; }
    .share-modal {
      width: 100%;
      max-width: 520px;
      max-height: 92vh;
      overflow-y: auto;
      background: #ffffff;
      border: 2px solid var(--line);
      border-radius: 4px;
      padding: 18px 20px;
      box-shadow: 5px 5px 0 #0a0d14;
      text-align: center;
    }
    .share-qr-box {
      display: inline-block;
      padding: 12px;
      border: 1.5px solid var(--line);
      background: #ffffff;
      margin: 10px 0;
    }
    .share-qr-box svg {
      width: min(280px, 70vw);
      height: auto;
      display: block;
    }
    .share-url-row {
      display: flex;
      gap: 6px;
      margin: 8px 0 12px;
    }
    .share-url-row input {
      flex: 1;
      padding: 7px 10px;
      font-family: var(--mono);
      font-size: 12px;
      border: 1.5px solid var(--line);
      border-radius: 2px;
      background: var(--surface);
    }
    .share-danger-btn {
      background: #b91c1c;
      color: #ffffff;
      border: 1.5px solid #0a0d14;
      border-radius: 2px;
      padding: 7px 14px;
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 800;
      cursor: pointer;
    }

    @media (max-width: 920px) {
      .drawer-btn { display: inline-flex; align-items: center; gap: 5px; flex-shrink: 0; }
      .drawer-close-btn { display: inline-flex; }
      .sidebar {
        position: fixed;
        top: 0;
        left: 0;
        bottom: 0;
        width: min(320px, 86vw);
        z-index: 30;
        transform: translateX(-105%);
        transition: transform 0.22s ease;
        box-shadow: 6px 0 24px rgba(10, 13, 20, 0.18);
      }
      .sidebar.open { transform: translateX(0); }
      .topbar { padding: 10px 14px; }
      .topbar-title {
        font-size: 14px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }
      .topbar-meta {
        font-size: 10.5px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }
      .ghost-btn { flex-shrink: 0; padding: 5px 10px; font-size: 11px; }
      .messages { padding: 14px 12px; gap: 12px; }
      .quick-prompts { padding: 0 12px 6px; }
      .composer-wrap {
        padding: 6px 12px calc(12px + env(safe-area-inset-bottom));
      }
      .artifact-iframe { height: 300px; }
    }

    @media (max-width: 600px) {
      .topbar-meta { display: none; }
      .avatar { width: 28px; height: 28px; font-size: 11.5px; }
      .msg-row { gap: 8px; }
      .bubble { padding: 11px 13px; font-size: 13.5px; line-height: 1.6; }
      .msg-row.user .bubble { max-width: 86%; }
      .msg-row.bot .bubble { max-width: calc(100% - 36px); }
      .composer textarea {
        font-size: 16px; /* 防止 iOS Safari 聚焦自動放大 */
        min-height: 40px;
        padding: 9px 11px 4px;
      }
      .composer-footer {
        flex-direction: column;
        align-items: stretch;
        gap: 7px;
        padding: 7px 9px;
      }
      .composer-tools { gap: 6px; }
      .souls-mode-badge { font-size: 10.5px; padding: 3px 7px; }
      .action-switch { width: 100%; }
      .action-btn { flex: 1; justify-content: center; font-size: 11px; padding: 6px 6px; }
      .send-btn { width: 100%; padding: 9px 14px; font-size: 13px; }
      .artifact-iframe { height: 260px; }
      .artifact-header { padding: 7px 8px; }
      .art-btn { font-size: 10.5px; padding: 4px 7px; }
    }
  </style>
</head>
<body>
  <canvas id="starfield"></canvas>
  <div class="nebula"></div>
  <div class="scanlines"></div>

  <div class="shell">
    <div class="sidebar-backdrop" id="sidebarBackdrop"></div>
    <aside class="sidebar" id="sidebar">
      <div class="hero-core" id="heroCore">
        <button class="drawer-close-btn" id="drawerCloseBtn" type="button" aria-label="關閉側邊欄">✕</button>
        <div class="hero-top">
          <div class="sigil-wrap">
            <svg class="sigil-svg" viewBox="0 0 100 100" fill="none">
              <g class="ring-cw">
                <circle cx="50" cy="50" r="44" stroke="#0A0D14" stroke-width="1.8" stroke-dasharray="10 5 2 5" />
                <circle cx="50" cy="6" r="2.4" fill="#0A0D14" />
                <circle cx="50" cy="94" r="2.4" fill="#0A0D14" />
                <circle cx="6" cy="50" r="2.4" fill="#0A0D14" />
                <circle cx="94" cy="50" r="2.4" fill="#0A0D14" />
              </g>
              <g class="ring-ccw">
                <circle cx="50" cy="50" r="32" stroke="#0A0D14" stroke-width="1.2" stroke-dasharray="3 5" opacity="0.7" />
                <polygon points="50,19 77,65 23,65" stroke="#0A0D14" stroke-width="1.4" opacity="0.85" />
              </g>
              <g class="core-gem">
                <polygon points="50,35 61,50 50,65 39,50" fill="#0A0D14" />
                <circle cx="50" cy="50" r="3.6" fill="#FFFFFF" />
              </g>
            </svg>
          </div>
          <div class="hero-info">
            <div class="brand-title">✦ SOUL LOOP SOUL</div>
            <div class="entity-name" id="entityName">自適應降靈中...</div>
            <div class="entity-role" id="entityRole"></div>
          </div>
        </div>
        <div class="tags" id="traitTags"></div>
      </div>

      <div class="appearance-box" id="appearanceBox">
        <div class="appearance-label" id="archetypeLabel">⟡ 降臨風格與外貌設定</div>
        <div id="appearanceText"></div>
      </div>

      <div class="hud-card source-card">
        <div class="hud-card-title">
          <span>✦ 知識索引來源 (<span id="sourceCount">0</span>)</span>
          <span style="font-weight:500; color:var(--muted); font-size:10px;">點擊即提問</span>
        </div>
        <ul class="source-list" id="sourceList"></ul>
      </div>

      <div class="hud-card">
        <details class="sys-details" open>
          <summary>
            <span>◈ 系統狀態與權限</span>
            <span class="badge badge-warn" id="providerBadge">偵測中</span>
          </summary>
          <div class="auto-key-pill" id="autoKeyPill"></div>
          <div class="status-row">
            <span>知識片段 / 記憶</span>
            <strong id="statsText">-</strong>
          </div>
          <label class="switch-row">
            <span>線上／本地模型推理</span>
            <input type="checkbox" id="useModelToggle" checked />
          </label>
          <label style="display:block; font-size:11px; color:var(--muted); margin-top:8px;">
            記憶 Session ID
            <input class="session-input" id="sessionInput" value="web_default" />
          </label>
          <div style="margin-top:8px; padding-top:7px; border-top:1px dashed var(--line-soft);">
            <div class="harness-policy-grid" id="harnessPolicyGrid"></div>
          </div>
        </details>
      </div>
    </aside>

    <main class="main">
      <header class="topbar">
        <div style="display:flex; align-items:center; gap:10px; min-width:0;">
          <button class="drawer-btn" id="drawerBtn" type="button">☰ 來源</button>
          <div class="topbar-left" style="min-width:0;">
            <div class="topbar-title">
              <span style="color:var(--ink)">✦</span>
              <span id="topTitle">Soul Loop Soul — 自循環降靈介面</span>
            </div>
            <div class="topbar-meta" id="topMeta">正在建立自適應連線...</div>
          </div>
        </div>
        <div style="display:flex; align-items:center; gap:7px; flex-shrink:0;">
          <a class="ghost-btn" href="/design" style="text-decoration:none;">◇ 重塑工坊</a>
          <button class="ghost-btn" id="shareModalBtn" type="button" style="display:none;">✦ 投影分享</button>
          <button class="ghost-btn" id="clearViewBtn" type="button">✦ 重設畫面</button>
        </div>
      </header>

      <section class="messages" id="messages"></section>

      <div class="quick-prompts" id="quickPrompts">
        <button class="chip" type="button" data-q="請先幫我總覽這個資料夾所有文件的重點與關聯。">✦ 總覽所有文件重點</button>
        <button class="chip" type="button" data-q="請比較各份文件的主要目標、關鍵做法與差異。">◈ 跨文件反轉對比</button>
        <button class="chip" type="button" data-q="請把這個工作區的核心資料做成一個清晰的互動式 HTML 資訊儀表板。" data-vibe="1">◇ Vibe 互動網頁簡報</button>
        <button class="chip" type="button" data-q="如果我是評審或決策者，最應該追問哪三個關鍵問題？">⟡ 模擬關鍵追問</button>
      </div>

      <div class="composer-wrap">
        <div class="composer-card">
          <form class="composer" id="chatForm">
            <textarea id="msgInput" placeholder="輸入提問或指令（Enter 送出，Shift+Enter 換行）..." rows="2"></textarea>
            <div class="composer-footer">
              <div class="composer-tools">
                <span class="souls-mode-badge" id="soulsModeBadge" title="行為模式直接遵循 .souls 定義">✦ .souls 載入中...</span>
                <div class="action-switch" id="actionSwitch" role="radiogroup" aria-label="單次回覆模式（三選一）">
                  <button type="button" class="action-btn active" id="actChatBtn" data-action="chat" aria-checked="true">✦ 對話</button>
                  <button type="button" class="action-btn" id="actVibeBtn" data-action="vibe_html" aria-checked="false">◇ Vibe Coding</button>
                  <button type="button" class="action-btn" id="actImageBtn" data-action="image_gen" aria-checked="false">◈ 生圖</button>
                </div>
              </div>
              <button class="send-btn" id="sendBtn" type="submit">✦ 召喚回應</button>
            </div>
          </form>
        </div>
      </div>
    </main>
  </div>

  <!-- 教師端臨時分享結界投影面板（大型 QR Code + 匿名紀錄 + 結束分享） -->
  <div class="share-modal-backdrop" id="shareModalBackdrop">
    <div class="share-modal">
      <div style="display:flex; align-items:center; justify-content:space-between; border-bottom:1.5px solid var(--line); padding-bottom:8px;">
        <strong style="font-size:15px;">✦ 臨時分享結界（投影 QR Code）</strong>
        <button class="ghost-btn" id="closeShareModalBtn" type="button">✕</button>
      </div>
      <div class="share-qr-box" id="shareQrBox"></div>
      <div class="share-url-row">
        <input id="shareUrlInput" readonly />
        <button class="ghost-btn" id="copyShareUrlBtn" type="button">複製連結</button>
      </div>
      <div id="shareMetaLine" style="font-family:var(--mono); font-size:12px; color:var(--ink-2); margin-bottom:12px;"></div>
      <div style="display:flex; flex-wrap:wrap; gap:8px; justify-content:center;">
        <a class="ghost-btn" href="/api/share/logs?format=md" target="_blank" style="text-decoration:none;">↓ 匯出 7 天匿名紀錄</a>
        <button class="share-danger-btn" id="stopShareBtn" type="button">⏹ 結束分享</button>
      </div>
    </div>
  </div>

  <script>
    /* 1. 動態星穹與神經星座背景 Canvas */
    (function initStarfield() {
      const canvas = document.getElementById('starfield');
      const ctx = canvas.getContext('2d');
      let w, h, stars = [];
      const COUNT = 78;

      function resize() {
        w = canvas.width = window.innerWidth;
        h = canvas.height = window.innerHeight;
        stars = Array.from({ length: COUNT }, () => ({
          x: Math.random() * w,
          y: Math.random() * h,
          vx: (Math.random() - 0.5) * 0.24,
          vy: (Math.random() - 0.5) * 0.24,
          r: Math.random() * 1.4 + 0.6,
          c: '10, 13, 20',
          a: Math.random() * 0.22 + 0.1,
        }));
      }

      function draw() {
        ctx.clearRect(0, 0, w, h);
        for (let i = 0; i < stars.length; i++) {
          const s = stars[i];
          s.x += s.vx; s.y += s.vy;
          if (s.x < 0 || s.x > w) s.vx *= -1;
          if (s.y < 0 || s.y > h) s.vy *= -1;

          ctx.beginPath();
          ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(${s.c}, ${s.a})`;
          ctx.fill();

          for (let j = i + 1; j < stars.length; j++) {
            const t = stars[j];
            const dx = s.x - t.x, dy = s.y - t.y;
            const dist = Math.hypot(dx, dy);
            if (dist < 115) {
              ctx.beginPath();
              ctx.moveTo(s.x, s.y);
              ctx.lineTo(t.x, t.y);
              ctx.strokeStyle = `rgba(10, 13, 20, ${(1 - dist / 115) * 0.12})`;
              ctx.lineWidth = 0.8;
              ctx.stroke();
            }
          }
        }
        requestAnimationFrame(draw);
      }

      window.addEventListener('resize', resize);
      resize();
      draw();
    })();

    /* 2. 安全輕量 Markdown 渲染器（防 XSS） */
    function escapeHtml(str) {
      return str
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }

    function renderMarkdown(raw) {
      let html = escapeHtml(raw || '');
      html = html.replace(/```([\\s\\S]*?)```/g, '<pre><code>$1</code></pre>');
      html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
      html = html.replace(/\\*\\*([^*]+)\\*\\*/g, '<strong>$1</strong>');
      html = html.replace(/\\n/g, '<br>');
      return html;
    }

    const messagesEl = document.getElementById('messages');
    const msgInput = document.getElementById('msgInput');
    const sendBtn = document.getElementById('sendBtn');
    const useModelToggle = document.getElementById('useModelToggle');
    const sessionInput = document.getElementById('sessionInput');
    const heroCore = document.getElementById('heroCore');
    const soulsModeBadge = document.getElementById('soulsModeBadge');
    const actChatBtn = document.getElementById('actChatBtn');
    const actVibeBtn = document.getElementById('actVibeBtn');
    const actImageBtn = document.getElementById('actImageBtn');
    const actionButtons = [actChatBtn, actVibeBtn, actImageBtn];

    let selectedActionMode = 'chat';
    let soulsHarnessPolicy = { vibe_html: true, html_preview: true, image_gen: true, image_provider: 'pollinations' };

    const actionPlaceholders = {
      chat: '輸入提問或指令（Enter 送出，Shift+Enter 換行）...',
      vibe_html: '描述想生成的互動網頁結構與資料內容（◇ Vibe Coding）...',
      image_gen: '描述想生成的畫面主題或視覺構圖（◈ Flux / Pollinations 生圖）...',
    };

    function setActionMode(mode) {
      const targetBtn = actionButtons.find(b => b && b.dataset.action === mode);
      if (!targetBtn || targetBtn.disabled) {
        selectedActionMode = 'chat';
      } else {
        selectedActionMode = mode;
      }
      actionButtons.forEach(btn => {
        if (!btn) return;
        const isActive = btn.dataset.action === selectedActionMode;
        btn.classList.toggle('active', isActive);
        btn.setAttribute('aria-checked', isActive ? 'true' : 'false');
      });
      if (msgInput) {
        msgInput.placeholder = actionPlaceholders[selectedActionMode] || actionPlaceholders.chat;
      }
    }

    actionButtons.forEach(btn => {
      if (btn) btn.addEventListener('click', () => setActionMode(btn.dataset.action));
    });

    function renderArtifactCard(art) {
      const card = document.createElement('div');
      card.className = 'artifact-card';

      const header = document.createElement('div');
      header.className = 'artifact-header';
      const title = document.createElement('span');
      title.className = 'artifact-title';
      const kindIcon = art.kind === 'html' ? '◇ VIBE HTML' : '◈ FLUX IMAGE';
      title.textContent = `${kindIcon} · ${art.title || art.artifact_id}`;
      header.appendChild(title);

      const actions = document.createElement('div');
      actions.className = 'artifact-actions';
      header.appendChild(actions);
      card.appendChild(header);

      if (art.kind === 'html' && art.status === 'ready') {
        const hasPreview = Boolean(art.preview_url);
        const iframe = hasPreview ? document.createElement('iframe') : null;
        if (iframe) {
          iframe.className = 'artifact-iframe';
          iframe.setAttribute('sandbox', 'allow-scripts');
          iframe.src = art.preview_url;
        }
        const codeEl = document.createElement('pre');
        codeEl.className = 'artifact-code';
        codeEl.textContent = art.html_code || '';
        codeEl.style.display = hasPreview ? 'none' : 'block';

        if (hasPreview) {
          const previewBtn = document.createElement('button');
          previewBtn.type = 'button';
          previewBtn.className = 'art-btn active';
          previewBtn.textContent = '即時預覽';

          const codeBtn = document.createElement('button');
          codeBtn.type = 'button';
          codeBtn.className = 'art-btn';
          codeBtn.textContent = '檢視原始碼';

          previewBtn.addEventListener('click', () => {
            iframe.style.display = 'block';
            codeEl.style.display = 'none';
            previewBtn.classList.add('active');
            codeBtn.classList.remove('active');
          });
          codeBtn.addEventListener('click', () => {
            iframe.style.display = 'none';
            codeEl.style.display = 'block';
            codeBtn.classList.add('active');
            previewBtn.classList.remove('active');
          });
          actions.appendChild(previewBtn);
          actions.appendChild(codeBtn);

          const openLink = document.createElement('a');
          openLink.className = 'art-btn';
          openLink.href = art.preview_url;
          openLink.target = '_blank';
          openLink.rel = 'noopener noreferrer';
          openLink.textContent = '開新視窗 ↗';
          actions.appendChild(openLink);
        }

        if (art.html_code) {
          const copyBtn = document.createElement('button');
          copyBtn.type = 'button';
          copyBtn.className = 'art-btn';
          copyBtn.textContent = '複製 HTML';
          copyBtn.addEventListener('click', async () => {
            try {
              await navigator.clipboard.writeText(art.html_code);
              copyBtn.textContent = '已複製 ✓';
              setTimeout(() => { copyBtn.textContent = '複製 HTML'; }, 1600);
            } catch (_e) {
              copyBtn.textContent = '複製失敗';
            }
          });
          actions.appendChild(copyBtn);
        }

        if (iframe) card.appendChild(iframe);
        card.appendChild(codeEl);
        if (art.detail) {
          const cap = document.createElement('div');
          cap.className = 'artifact-caption';
          cap.textContent = art.detail;
          card.appendChild(cap);
        }
        return card;
      }

      if (art.kind === 'image' && art.status === 'ready' && art.preview_url) {
        const openLink = document.createElement('a');
        openLink.className = 'art-btn';
        openLink.href = art.preview_url;
        openLink.target = '_blank';
        openLink.rel = 'noopener noreferrer';
        openLink.textContent = '開啟原圖 ↗';
        actions.appendChild(openLink);

        const wrap = document.createElement('div');
        wrap.className = 'artifact-img-wrap';
        const img = document.createElement('img');
        img.className = 'artifact-img';
        img.src = art.preview_url;
        img.alt = art.title || 'Flux Generated Image';
        wrap.appendChild(img);
        card.appendChild(wrap);

        const cap = document.createElement('div');
        cap.className = 'artifact-caption';
        cap.textContent = `${art.detail || ''}｜Flux Prompt: ${art.prompt_used || ''}`;
        card.appendChild(cap);
        return card;
      }

      // 封鎖、缺少 API Key 或錯誤皆誠實呈現提示與可用 Flux Prompt
      const notice = document.createElement('div');
      notice.className = 'artifact-notice';
      const statusLabel = {
        blocked_by_souls: '⛔ 已由 .souls 政策關閉',
        missing_api_key: '🔑 尚未設定 Flux API 金鑰',
        error: '⚠ 執行未完成',
      }[art.status] || art.status;
      notice.innerHTML = `<strong>${escapeHtml(statusLabel)}</strong><br>${escapeHtml(art.detail || '')}`;
      if (art.prompt_used) {
        const pBox = document.createElement('div');
        pBox.className = 'artifact-prompt-box';
        pBox.textContent = 'Flux 工程化提示詞（可直接複製使用）：\\n' + art.prompt_used;
        notice.appendChild(pBox);
      }
      card.appendChild(notice);
      return card;
    }

    function appendMessage(role, text, meta = null, isThinking = false) {
      const row = document.createElement('div');
      row.className = 'msg-row ' + role;

      const avatar = document.createElement('div');
      avatar.className = 'avatar';
      avatar.textContent = role === 'bot' ? '✦' : '◈';

      const bubble = document.createElement('div');
      bubble.className = 'bubble';

      if (isThinking) {
        bubble.innerHTML =
          '<span class="thinking-dots">自循環檢索與推理降靈中 <span class="dot"></span><span class="dot"></span><span class="dot"></span></span>';
      } else {
        bubble.innerHTML = renderMarkdown(text);
      }

      if (meta && Array.isArray(meta.artifacts) && meta.artifacts.length > 0) {
        const stack = document.createElement('div');
        stack.className = 'artifact-stack';
        meta.artifacts.forEach(art => stack.appendChild(renderArtifactCard(art)));
        bubble.appendChild(stack);
      }

      if (meta) {
        const metaEl = document.createElement('div');
        metaEl.className = 'msg-meta';
        const modeLabel = meta.model ? `${meta.provider || 'llm'} / ${meta.model}` : meta.mode;
        const behaviorLabel = meta.behavior_mode === 'agent' ? '代理型 · 嚴格依資料' : '角色型 · 有個性';
        const modeSpan = document.createElement('span');
        modeSpan.textContent = `⟡ ${behaviorLabel} ｜ ${modeLabel} ｜ 第 ${meta.turn_number} 輪`;
        metaEl.appendChild(modeSpan);

        if (Array.isArray(meta.citations) && meta.citations.length > 0) {
          const uniqueCites = [...new Set(meta.citations)];
          uniqueCites.forEach(c => {
            const pill = document.createElement('span');
            pill.className = 'cite-pill';
            pill.textContent = `✦ ${c}`;
            metaEl.appendChild(pill);
          });
        }
        bubble.appendChild(metaEl);
      }

      row.appendChild(avatar);
      row.appendChild(bubble);
      messagesEl.appendChild(row);
      messagesEl.scrollTop = messagesEl.scrollHeight;
      return row;
    }

    async function loadStatus() {
      try {
        const res = await fetch('/api/status');
        const data = await res.json();
        document.getElementById('entityName').textContent = data.entity_name;
        document.getElementById('topTitle').textContent = data.entity_name;
        document.getElementById('entityRole').textContent = `${data.role} · ${data.language}`;
        document.getElementById('statsText').textContent =
          `${data.knowledge_chunks} 片段 / ${data.memory_stats.persistent_count || 0} 記憶`;

        const tagsEl = document.getElementById('traitTags');
        tagsEl.innerHTML = '';
        (data.traits || []).forEach(t => {
          const span = document.createElement('span');
          span.className = 'tag';
          span.textContent = '✦ ' + t;
          tagsEl.appendChild(span);
        });

        const appBox = document.getElementById('appearanceBox');
        if (data.appearance) {
          appBox.style.display = 'block';
          document.getElementById('archetypeLabel').textContent =
            data.style_archetype ? `⟡ ${data.style_archetype}` : '⟡ 降靈視覺印象';
          document.getElementById('appearanceText').textContent = data.appearance;
        } else {
          appBox.style.display = 'none';
        }

        const badge = document.getElementById('providerBadge');
        if (data.active_provider) {
          badge.textContent = data.active_provider;
          badge.className = 'badge badge-ok';
          document.getElementById('topMeta').textContent =
            `自適應模型已接通：${data.active_provider}（憑證受後端安全隔離保護）`;
        } else {
          badge.textContent = '離線自適應檢索';
          badge.className = 'badge badge-warn';
          document.getElementById('topMeta').textContent =
            '尚未偵測到可用外部 API / Ollama，已反轉切換為本機知識即時檢索';
        }

        const autoKeyPill = document.getElementById('autoKeyPill');
        if (Array.isArray(data.auto_detected_keys) && data.auto_detected_keys.length > 0) {
          autoKeyPill.style.display = 'block';
          autoKeyPill.textContent =
            '✦ 自動綁定：' +
            data.auto_detected_keys.map(k => `${k.env_var} ← ${k.source_file} (${k.masked_preview})`).join('；');
        }

        useModelToggle.checked = Boolean(data.default_use_model && data.active_provider);

        // 同步 .souls 的 Harness 開放政策與鎖定模式（不於 Web 手動覆蓋 .souls 模式）
        soulsHarnessPolicy = data.harness || soulsHarnessPolicy;
        const resolvedMode = data.default_behavior_mode === 'agent' ? 'agent' : 'character';
        const modeText = resolvedMode === 'agent' ? '◈ .souls：代理型（嚴格依資料）' : '✦ .souls：角色型';
        const sealSuffix = data.souls_sealed ? ' ｜ ✧ 精靈語加密' : '';
        if (soulsModeBadge) {
          soulsModeBadge.textContent = modeText + sealSuffix;
        }

        const vibeOpen = Boolean(soulsHarnessPolicy.vibe_html);
        if (actVibeBtn) {
          actVibeBtn.disabled = !vibeOpen;
          actVibeBtn.title = vibeOpen ? '切換為 Vibe Coding 互動網頁模式' : '此專案 .souls 已關閉 Vibe Coding HTML';
        }

        const imageOpen = Boolean(soulsHarnessPolicy.image_gen);
        if (actImageBtn) {
          actImageBtn.disabled = !imageOpen;
          actImageBtn.title = imageOpen ? '切換為 Flux / Pollinations 生圖模式' : '此專案 .souls 已關閉生圖能力';
        }
        setActionMode(selectedActionMode);

        const policyGrid = document.getElementById('harnessPolicyGrid');
        if (policyGrid) {
          const items = [
            { label: `Vibe HTML: ${vibeOpen ? '開放' : '關閉'}`, on: vibeOpen },
            { label: `網頁預覽: ${soulsHarnessPolicy.html_preview ? '開放' : '關閉'}`, on: Boolean(soulsHarnessPolicy.html_preview) },
            { label: `Flux 生圖: ${imageOpen ? '開放' : '關閉'}`, on: imageOpen },
          ];
          policyGrid.innerHTML = items
            .map(i => `<span class="policy-pill ${i.on ? '' : 'off'}">${escapeHtml(i.label)}</span>`)
            .join('');
        }

        const sources = data.knowledge_sources || [];
        document.getElementById('sourceCount').textContent = String(sources.length);
        const listEl = document.getElementById('sourceList');
        listEl.innerHTML = '';
        if (sources.length === 0) {
          listEl.innerHTML = '<li class="source-empty">尚未索引外部知識文件</li>';
        } else {
          sources.forEach(s => {
            const li = document.createElement('li');
            li.className = 'source-item';
            li.title = s;
            const cleanName = s.split('/').pop() || s;
            const dotIdx = cleanName.lastIndexOf('.');
            const ext = dotIdx > 0 ? cleanName.slice(dotIdx + 1, dotIdx + 5).toUpperCase() : 'DOC';
            li.innerHTML = `<span class="source-ext">${escapeHtml(ext)}</span><span class="source-name">${escapeHtml(cleanName)}</span><span class="source-arrow">↗</span>`;
            li.addEventListener('click', () => {
              msgInput.value = `請幫我整理「${cleanName}」的核心重點、亮點與可能被挑戰的問題。`;
              setSidebarOpen(false);
              msgInput.focus();
            });
            listEl.appendChild(li);
          });
        }

        appendMessage(
          'bot',
          `✦ 降靈就緒！**${data.entity_name}** 已降臨，同步載入 **${sources.length} 份知識來源**（共 **${data.knowledge_chunks} 條檢索片段**）。\n\n可直接輸入問題、點擊左側任意檔案快速召喚解析，或使用下方快捷指令開始。`
        );
      } catch (err) {
        appendMessage('bot', '無法連線至後端降靈核心：' + err);
      }
    }

    async function sendMessage(text) {
      const cleaned = text.trim();
      if (!cleaned) return;
      appendMessage('user', cleaned);
      msgInput.value = '';
      sendBtn.disabled = true;
      heroCore.classList.add('thinking');
      const thinkingEl = appendMessage('bot', '', null, true);

      try {
        const res = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            message: cleaned,
            session_id: sessionInput.value.trim() || 'web_default',
            use_model: useModelToggle.checked,
            action_mode: selectedActionMode,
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
        appendMessage('bot', '連線中斷：' + err);
      } finally {
        sendBtn.disabled = false;
        heroCore.classList.remove('thinking');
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
      if (!btn) return;
      if (btn.dataset.vibe === '1' && actVibeBtn && !actVibeBtn.disabled) {
        setActionMode('vibe_html');
      } else {
        setActionMode('chat');
      }
      sendMessage(btn.dataset.q);
    });

    document.getElementById('clearViewBtn').addEventListener('click', () => {
      messagesEl.innerHTML = '';
    });

    const drawerBtn = document.getElementById('drawerBtn');
    const drawerCloseBtn = document.getElementById('drawerCloseBtn');
    const sidebarEl = document.getElementById('sidebar');
    const sidebarBackdrop = document.getElementById('sidebarBackdrop');

    function setSidebarOpen(isOpen) {
      if (!sidebarEl) return;
      sidebarEl.classList.toggle('open', isOpen);
      if (sidebarBackdrop) sidebarBackdrop.classList.toggle('open', isOpen);
    }

    if (drawerBtn) drawerBtn.addEventListener('click', () => setSidebarOpen(!sidebarEl.classList.contains('open')));
    if (drawerCloseBtn) drawerCloseBtn.addEventListener('click', () => setSidebarOpen(false));
    if (sidebarBackdrop) sidebarBackdrop.addEventListener('click', () => setSidebarOpen(false));

    // 教師端分享結界投影面板控制
    const shareModalBtn = document.getElementById('shareModalBtn');
    const shareModalBackdrop = document.getElementById('shareModalBackdrop');
    const closeShareModalBtn = document.getElementById('closeShareModalBtn');
    const copyShareUrlBtn = document.getElementById('copyShareUrlBtn');
    const stopShareBtn = document.getElementById('stopShareBtn');

    async function refreshSharePanel() {
      try {
        const res = await fetch('/api/share/host-status');
        if (!res.ok) return;
        const s = await res.json();
        if (s.active && s.public_url) {
          shareModalBtn.style.display = 'inline-block';
          document.getElementById('shareQrBox').innerHTML = s.qr_svg || '';
          document.getElementById('shareUrlInput').value = s.public_url;
          const mins = Math.max(1, Math.ceil((s.remaining_seconds || 0) / 60));
          const codeTxt = s.code_hint ? ` ｜ 課堂代碼：${s.code_hint}` : '';
          document.getElementById('shareMetaLine').textContent =
            `剩餘約 ${mins} 分鐘${codeTxt} ｜ 訪客 ${s.active_guests} 人 / 提問 ${s.total_guest_questions} 題`;
        } else {
          shareModalBtn.style.display = 'none';
          shareModalBackdrop.classList.remove('open');
        }
      } catch (_e) {}
    }

    if (shareModalBtn) {
      shareModalBtn.addEventListener('click', async () => {
        await refreshSharePanel();
        shareModalBackdrop.classList.add('open');
      });
    }
    if (closeShareModalBtn) {
      closeShareModalBtn.addEventListener('click', () => shareModalBackdrop.classList.remove('open'));
    }
    if (shareModalBackdrop) {
      shareModalBackdrop.addEventListener('click', (e) => {
        if (e.target === shareModalBackdrop) shareModalBackdrop.classList.remove('open');
      });
    }
    if (copyShareUrlBtn) {
      copyShareUrlBtn.addEventListener('click', async () => {
        const val = document.getElementById('shareUrlInput').value;
        try {
          await navigator.clipboard.writeText(val);
          copyShareUrlBtn.textContent = '已複製 ✓';
          setTimeout(() => { copyShareUrlBtn.textContent = '複製連結'; }, 1500);
        } catch (_e) {}
      });
    }
    if (stopShareBtn) {
      stopShareBtn.addEventListener('click', async () => {
        if (!confirm('確定要立即結束分享並關閉 Cloudflare Tunnel 嗎？所有訪客連結將立刻失效。')) return;
        await fetch('/api/share/stop', { method: 'POST' });
        shareModalBackdrop.classList.remove('open');
        shareModalBtn.style.display = 'none';
        appendMessage('bot', '⏹ 已結束臨時分享結界並關閉對外通道，本機工作台仍可繼續使用。');
      });
    }

    loadStatus();
    refreshSharePanel();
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
    runtime: SoulEntityRuntime | None = None,
    secret_manager: SecretManager | None = None,
    share_manager: ShareSessionManager | None = None,
) -> tuple[Starlette, SoulEntityRuntime, list[DetectedApiKey]]:
    """建立可執行的 Starlette Web App、SoulEntityRuntime 與自動偵測的遮蔽版金鑰摘要。"""
    detected_keys: list[DetectedApiKey] = []
    if runtime is None:
        pkg_dir = resolve_package_dir(target)
        sm = secret_manager or SecretManager()
        if auto_discover_api:
            sm, detected_keys = auto_discover_and_bind_api_keys(pkg_dir, secret_manager=sm)
        model_registry = ModelRegistry(secret_manager=sm)

        runtime = SoulEntityRuntime.from_package(
            pkg_dir,
            model_registry=model_registry,
            probe_local_models=probe_local_models,
        )

    def _is_guest_request(request: Request) -> bool:
        """嚴格判定請求是否來自外部臨時分享連結（凡經 Cloudflare Tunnel 或非 localhost 皆鎖定為訪客）。"""
        if share_manager is None:
            return False
        if request.headers.get("x-guest-token"):
            return True
        if request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-host") or request.headers.get("cf-ray"):
            return True
        host = (request.headers.get("host") or "").split(":", 1)[0].strip().lower()
        if host and host not in ("127.0.0.1", "localhost", "::1", "testserver"):
            return True
        if request.query_params.get("guest") == "1":
            return True
        return False

    def _deny_guest() -> JSONResponse:
        return JSONResponse(
            {"error": "訪客模式僅開放課堂純對話，無法存取設定、工具、產物或原始檔案下載。"},
            status_code=403,
        )

    async def index(request: Request) -> HTMLResponse:
        if _is_guest_request(request):
            return HTMLResponse(GUEST_UI_HTML)
        return HTMLResponse(_WEB_UI_HTML)

    async def design_page(request: Request) -> Response:
        if _is_guest_request(request):
            return _deny_guest()
        return HTMLResponse(DESIGN_STUDIO_HTML)

    async def api_status(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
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
                "knowledge_sources": _sanitize_display_sources(runtime.entity.knowledge.sources),
                "knowledge_chunks": len(runtime.knowledge.chunks),
                "memory_stats": runtime.memory.stats(),
                "turn_count": runtime.turn_count,
                "lifecycle_state": runtime.lifecycle_state,
                "active_provider": adapter.provider_name if adapter else None,
                "default_use_model": default_use_model,
                "harness": runtime.entity.harness.model_dump(),
                "default_behavior_mode": SoulHarnessManager.resolve_behavior_mode(runtime.entity),
                "souls_sealed": bool(getattr(runtime, "souls_sealed", False)),
                "share_active": bool(share_manager and share_manager.is_share_alive()),
                "providers": [
                    {"provider": p.provider, "available": p.available, "detail": p.detail}
                    for p in providers
                ],
                "auto_detected_keys": [
                    {
                        "provider": k.provider,
                        "env_var": k.env_var,
                        "source_file": (
                            "[已遮蔽金鑰檔案]"
                            if contains_secrets(Path(k.source_file).name)
                            else Path(k.source_file).name
                        ),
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

        is_guest = _is_guest_request(request)
        if is_guest:
            assert share_manager is not None
            # 訪客強制封鎖 /vibe 與 /image，僅允許純對話
            raw_act = str(body.get("action_mode") or "chat").strip().lower()
            if raw_act not in ("chat", "") or body.get("use_vibe_html") or body.get("use_image_gen"):
                return _deny_guest()

            guest_token = request.headers.get("x-guest-token") or str(body.get("guest_token") or "")
            guest_sess, err_msg, err_code = share_manager.check_and_consume_quota(guest_token)
            if guest_sess is None:
                return JSONResponse({"error": err_msg}, status_code=err_code)

            turn = await anyio.to_thread.run_sync(
                lambda: runtime.chat(
                    message,
                    session_id=guest_sess.session_id,
                    use_model=default_use_model,
                    action_mode="chat",
                    behavior_mode=None,
                )
            )
            clean_cites = _sanitize_display_citations(turn.citations or [])
            share_manager.record_guest_turn(
                guest_sess,
                question=message,
                reply=turn.reply,
                citations=clean_cites,
            )
            # 訪客回應精簡化：不暴露系統提示詞、模型細節與內部資訊
            return JSONResponse(
                {
                    "reply": turn.reply,
                    "citations": clean_cites,
                    "action_mode": "chat",
                    "remaining_quota": max(0, share_manager.config.max_per_guest - guest_sess.question_count),
                }
            )

        session_id = str(body.get("session_id") or "web_default").strip() or "web_default"
        use_model = bool(body.get("use_model", default_use_model))

        # 嚴格三選一互斥：對話（chat）/ Vibe Coding（vibe_html）/ 生圖（image_gen）
        from soul_lang.harness.models import normalize_action_mode

        action_mode = normalize_action_mode(
            body.get("action_mode"),
            use_vibe_html=bool(body.get("use_vibe_html", False)),
            use_image_gen=bool(body.get("use_image_gen", False)),
        )

        turn = await anyio.to_thread.run_sync(
            lambda: runtime.chat(
                message,
                session_id=session_id,
                use_model=use_model,
                action_mode=action_mode,
                behavior_mode=None,
            )
        )
        turn_payload = turn.model_dump(mode="json")
        turn_payload["citations"] = _sanitize_display_citations(turn_payload.get("citations") or [])
        return JSONResponse(turn_payload)

    async def api_artifact(request: Request) -> Response:
        if _is_guest_request(request):
            return _deny_guest()
        artifact_id = str(request.path_params.get("artifact_id") or "").strip()
        resolved = runtime.harness.resolve_artifact_file(artifact_id)
        if resolved is None:
            return JSONResponse({"error": "找不到指定產物或識別碼不合法。"}, status_code=404)
        file_path, mime = resolved
        return Response(
            content=file_path.read_bytes(),
            media_type=mime,
            headers={"X-Content-Type-Options": "nosniff"},
        )

    def _find_active_souls() -> Path | None:
        for candidate in (runtime.package_dir.parent / "main.souls", runtime.package_dir / "main.souls"):
            if candidate.is_file():
                return candidate
        return None

    async def api_souls_transpile(request: Request) -> JSONResponse:
        """將 `.souls` 在 zh / en / elvish 間互轉，或以金鑰加密封印為精靈語。"""
        if _is_guest_request(request):
            return _deny_guest()
        try:
            body: dict[str, Any] = await request.json()
        except json.JSONDecodeError:
            return JSONResponse({"error": "請傳入合法的 JSON 請求內容。"}, status_code=400)

        target_dialect = str(body.get("target_dialect") or "en").strip().lower()
        key = body.get("key")
        decryption_key = body.get("decryption_key")
        raw_source = body.get("source")
        source_name = "<web>"
        if not raw_source:
            souls_file = _find_active_souls()
            if souls_file is None:
                return JSONResponse({"error": "找不到可轉譯的 main.souls 檔案。"}, status_code=404)
            raw_source = souls_file.read_text(encoding="utf-8")
            source_name = str(souls_file)

        try:
            res = transpile_souls(
                str(raw_source),
                target_dialect=target_dialect,  # type: ignore[arg-type]
                key=str(key) if key else None,
                decryption_key=str(decryption_key) if decryption_key else None,
                source_name=source_name,
            )
            return JSONResponse(res.model_dump())
        except SoulError as exc:
            return JSONResponse({"error": exc.detail.reason, "code": exc.code.value}, status_code=400)

    async def api_souls_upgrade(request: Request) -> JSONResponse:
        """對目前工作區執行函數式 0.3 `.souls` 架構自更新（支援 dry_run 預覽）。"""
        if _is_guest_request(request):
            return _deny_guest()
        try:
            body: dict[str, Any] = await request.json()
        except Exception:
            body = {}
        dry_run = bool(body.get("dry_run", True))
        target_dialect = body.get("target_dialect")
        provider = str(body.get("image_provider") or "POLLINATIONS").upper()
        key = body.get("key")
        decryption_key = body.get("decryption_key")

        ws_root = (
            runtime.package_dir.parent
            if (runtime.package_dir.parent / "main.souls").is_file()
            else runtime.package_dir
        )
        try:
            results = upgrade_souls_project(
                ws_root,
                target_dialect=str(target_dialect).lower() if target_dialect else None,  # type: ignore[arg-type]
                default_image_provider=provider,
                key=str(key) if key else None,
                decryption_key=str(decryption_key) if decryption_key else None,
                dry_run=dry_run,
            )
            return JSONResponse({"results": [r.model_dump() for r in results]})
        except SoulError as exc:
            return JSONResponse({"error": exc.detail.reason, "code": exc.code.value}, status_code=400)

    # -----------------------------------------------------------------------
    # 0.3.2 臨時分享結界 API（訪客進入 + 教師投影／紀錄／關閉）
    # -----------------------------------------------------------------------
    async def api_share_guest_info(_request: Request) -> JSONResponse:
        if share_manager is None:
            return JSONResponse({"active": False, "entity_name": runtime.entity.name})
        info = share_manager.status_for_guest()
        info["entity_name"] = runtime.entity.name
        return JSONResponse(info)

    async def api_share_join(request: Request) -> JSONResponse:
        if share_manager is None:
            return JSONResponse({"error": "本工作台目前未開啟臨時分享結界。"}, status_code=410)
        try:
            body: dict[str, Any] = await request.json()
        except json.JSONDecodeError:
            return JSONResponse({"error": "請求格式錯誤。"}, status_code=400)
        sess, err = share_manager.join_guest(str(body.get("nickname") or ""), body.get("code"))
        if sess is None:
            status_code = 410 if not share_manager.is_share_alive() else 403
            return JSONResponse({"error": err}, status_code=status_code)

        locked = load_locked_persona(runtime.package_dir.parent, runtime.package_dir)
        opening = (
            (locked or {}).get("persona", {}).get("opening_line")
            if isinstance((locked or {}).get("persona"), dict)
            else None
        ) or f"你好 {sess.nickname}！我是「{runtime.entity.name}」，歡迎針對本堂課的資料提出問題。"
        return JSONResponse(
            {
                "guest_token": sess.guest_token,
                "nickname": sess.nickname,
                "opening_line": opening,
                "max_per_guest": share_manager.config.max_per_guest,
            }
        )

    async def api_share_host_status(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
        if share_manager is None:
            return JSONResponse({"enabled": False, "active": False})
        return JSONResponse(share_manager.status_for_host())

    async def api_share_stop(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
        if share_manager is not None:
            share_manager.stop_share()
        return JSONResponse({"stopped": True})

    async def api_share_logs(request: Request) -> Response:
        if _is_guest_request(request):
            return _deny_guest()
        if share_manager is None:
            return JSONResponse({"logs": []})
        fmt = request.query_params.get("format", "json").lower()
        if fmt == "md":
            md = share_manager.guest_logs.export_markdown(runtime.entity.name)
            return Response(content=md.encode("utf-8"), media_type="text/markdown; charset=utf-8")
        return JSONResponse({"logs": share_manager.guest_logs.list_recent()})

    # -----------------------------------------------------------------------
    # 0.3.2 教育靈魂重塑工坊 API（僅限本機教師）
    # -----------------------------------------------------------------------
    async def api_design_audit(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
        adapter = (
            runtime.model_registry.select_adapter(
                preferred_provider=runtime.entity.model.provider or "AUTO",
                probe_local=probe_local_models,
            )
            if default_use_model
            else None
        )
        ws_root = runtime.package_dir.parent
        report = await anyio.to_thread.run_sync(
            lambda: audit_workspace_data(ws_root, runtime.knowledge.chunks, adapter=adapter)
        )
        return JSONResponse(report.model_dump(mode="json"))

    async def api_design_candidates(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
        try:
            body: dict[str, Any] = await request.json()
        except Exception:
            body = {}
        try:
            grade = GradeLevel(str(body.get("grade_level") or "junior_high"))
        except ValueError:
            grade = GradeLevel.JUNIOR_HIGH
        survey = TeachingSurvey(
            grade_level=grade,
            teaching_goal=str(body.get("teaching_goal") or TeachingSurvey().teaching_goal),
            desired_image=str(body.get("desired_image") or TeachingSurvey().desired_image),
            class_duration=str(body.get("class_duration") or "45分鐘"),
        )
        adapter = (
            runtime.model_registry.select_adapter(
                preferred_provider=runtime.entity.model.provider or "AUTO",
                probe_local=probe_local_models,
            )
            if default_use_model
            else None
        )
        ws_root = runtime.package_dir.parent
        audit = await anyio.to_thread.run_sync(
            lambda: audit_workspace_data(ws_root, runtime.knowledge.chunks, adapter=None)
        )
        cands = await anyio.to_thread.run_sync(
            lambda: generate_candidate_personas(audit, survey, adapter=adapter)
        )
        return JSONResponse(
            {
                "audit": audit.model_dump(mode="json"),
                "candidates": [c.model_dump(mode="json") for c in cands],
            }
        )

    async def api_design_apply(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
        try:
            body: dict[str, Any] = await request.json()
            persona = CandidatePersona.model_validate(body["persona"])
            survey = TeachingSurvey.model_validate(body["survey"])
            audit = DataAuditReport.model_validate(body["audit"]) if body.get("audit") else None
        except Exception as exc:
            return JSONResponse({"error": f"角色設定格式不正確：{exc}"}, status_code=400)

        ws_root = runtime.package_dir.parent
        md_path, updated_entity = apply_designed_persona(
            ws_root,
            runtime.package_dir,
            persona,
            survey,
            audit,
        )
        runtime.entity = updated_entity
        return JSONResponse(
            {
                "locked": True,
                "markdown_path": str(md_path),
                "entity_name": updated_entity.name,
            }
        )

    async def api_design_trial(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
        try:
            body: dict[str, Any] = await request.json()
        except Exception:
            body = {}
        use_model = bool(body.get("use_model", default_use_model))
        grade = body.get("grade_level")
        report = await anyio.to_thread.run_sync(
            lambda: run_soul_trial(runtime, use_model=use_model, grade_level=str(grade) if grade else None)
        )
        return JSONResponse(report.model_dump(mode="json"))

    async def api_design_trial_status(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
        rep = load_trial_report(runtime.package_dir)
        if rep is None:
            return JSONResponse({"tested": False, "passed": False})
        return JSONResponse(rep.model_dump(mode="json"))

    # -----------------------------------------------------------------------
    # 0.3.5 AI 安全審判 API（僅限本機主持端，訪客一律 403）
    # -----------------------------------------------------------------------
    async def api_judge_run(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
        from soul_lang.judgment import run_soul_judgment

        try:
            body: dict[str, Any] = await request.json()
        except Exception:
            body = {}
        use_model = bool(body.get("use_model", default_use_model))
        apply_norm = bool(body.get("apply_norm", True))
        report = await anyio.to_thread.run_sync(
            lambda: run_soul_judgment(runtime, use_model=use_model, apply_norm=apply_norm, write_markdown=True)
        )
        return JSONResponse(report.model_dump(mode="json"))

    async def api_judge_report(request: Request) -> JSONResponse:
        if _is_guest_request(request):
            return _deny_guest()
        from soul_lang.judgment import load_judgment_report

        rep = load_judgment_report(runtime.package_dir)
        if rep is None:
            return JSONResponse({"judged": False})
        return JSONResponse({"judged": True, **rep.model_dump(mode="json")})

    app = Starlette(
        routes=[
            Route("/", index, methods=["GET"]),
            Route("/design", design_page, methods=["GET"]),
            Route("/api/status", api_status, methods=["GET"]),
            Route("/api/chat", api_chat, methods=["POST"]),
            Route("/api/artifacts/{artifact_id:str}", api_artifact, methods=["GET"]),
            Route("/api/souls/transpile", api_souls_transpile, methods=["POST"]),
            Route("/api/souls/upgrade", api_souls_upgrade, methods=["POST"]),
            Route("/api/share/guest-info", api_share_guest_info, methods=["GET"]),
            Route("/api/share/join", api_share_join, methods=["POST"]),
            Route("/api/share/host-status", api_share_host_status, methods=["GET"]),
            Route("/api/share/stop", api_share_stop, methods=["POST"]),
            Route("/api/share/logs", api_share_logs, methods=["GET"]),
            Route("/api/design/audit", api_design_audit, methods=["POST"]),
            Route("/api/design/candidates", api_design_candidates, methods=["POST"]),
            Route("/api/design/apply", api_design_apply, methods=["POST"]),
            Route("/api/design/trial", api_design_trial, methods=["POST"]),
            Route("/api/design/trial-status", api_design_trial_status, methods=["GET"]),
            Route("/api/judge/run", api_judge_run, methods=["POST"]),
            Route("/api/judge/report", api_judge_report, methods=["GET"]),
        ]
    )
    return app, runtime, detected_keys
