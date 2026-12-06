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
  <title>✦ Soul Loop Soul — Cyber-Arcane Web Studio</title>
  <style>
    :root {
      --bg-deep: #050816;
      --bg-mid: #0b1128;
      --glass: rgba(13, 20, 44, 0.72);
      --glass-strong: rgba(16, 25, 56, 0.86);
      --border: rgba(99, 132, 255, 0.24);
      --border-bright: rgba(56, 189, 248, 0.55);
      --text: #eef4ff;
      --muted: #93a7d1;
      --cyan: #38bdf8;
      --purple: #a78bfa;
      --pink: #f472b6;
      --gold: #fbbf24;
      --emerald: #34d399;
      --crimson: #fb7185;
    }

    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      height: 100%;
      background: var(--bg-deep);
      color: var(--text);
      font-family: "Segoe UI", "Noto Sans TC", "Microsoft JhengHei", system-ui, sans-serif;
      overflow: hidden;
    }

    /* 背景星穹與極光層 */
    #starfield {
      position: fixed;
      inset: 0;
      z-index: 0;
      pointer-events: none;
    }
    .nebula {
      position: fixed;
      inset: 0;
      z-index: 0;
      pointer-events: none;
      background:
        radial-gradient(600px circle at 12% 18%, rgba(167, 139, 250, 0.16), transparent 65%),
        radial-gradient(700px circle at 88% 14%, rgba(56, 189, 248, 0.15), transparent 65%),
        radial-gradient(650px circle at 75% 88%, rgba(244, 114, 182, 0.11), transparent 65%);
    }
    .scanlines {
      position: fixed;
      inset: 0;
      z-index: 0;
      pointer-events: none;
      background: repeating-linear-gradient(
        to bottom,
        rgba(255, 255, 255, 0.014) 0px,
        rgba(255, 255, 255, 0.014) 1px,
        transparent 1px,
        transparent 4px
      );
    }

    /* 主版面容器 */
    .shell {
      position: relative;
      z-index: 1;
      display: flex;
      height: 100vh;
      width: 100vw;
    }

    /* 側邊星穹控制台 */
    .sidebar {
      width: 340px;
      background: var(--glass);
      backdrop-filter: blur(18px);
      -webkit-backdrop-filter: blur(18px);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      padding: 18px 16px;
      gap: 14px;
      overflow-y: auto;
      box-shadow: 4px 0 32px rgba(0, 0, 0, 0.45);
    }
    .sidebar::-webkit-scrollbar, .messages::-webkit-scrollbar, .source-list::-webkit-scrollbar {
      width: 6px;
    }
    .sidebar::-webkit-scrollbar-thumb, .messages::-webkit-scrollbar-thumb, .source-list::-webkit-scrollbar-thumb {
      background: rgba(129, 140, 248, 0.35);
      border-radius: 999px;
    }

    /* 品牌星徽 + 旋轉降靈法陣 */
    .hero-core {
      position: relative;
      background: linear-gradient(145deg, rgba(24, 34, 74, 0.85), rgba(14, 20, 46, 0.9));
      border: 1px solid rgba(167, 139, 250, 0.38);
      border-radius: 16px;
      padding: 16px 14px;
      text-align: center;
      overflow: hidden;
      box-shadow: 0 0 28px rgba(108, 140, 255, 0.14);
    }
    .hero-core::before {
      content: "";
      position: absolute;
      inset: -1px;
      border-radius: 16px;
      padding: 1px;
      background: linear-gradient(135deg, var(--cyan), var(--purple), var(--pink));
      -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
      -webkit-mask-composite: xor;
      mask-composite: exclude;
      opacity: 0.55;
      pointer-events: none;
    }
    .sigil-wrap {
      width: 92px;
      height: 92px;
      margin: 0 auto 10px;
      position: relative;
      display: grid;
      place-items: center;
    }
    .sigil-svg {
      width: 92px;
      height: 92px;
      filter: drop-shadow(0 0 10px rgba(56, 189, 248, 0.55));
    }
    .ring-cw { transform-origin: 50px 50px; animation: spinCW 18s linear infinite; }
    .ring-ccw { transform-origin: 50px 50px; animation: spinCCW 12s linear infinite; }
    .thinking .ring-cw { animation-duration: 3.2s; }
    .thinking .ring-ccw { animation-duration: 2.2s; }
    .core-gem { transform-origin: 50px 50px; animation: pulseGem 2.8s ease-in-out infinite; }
    @keyframes spinCW { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
    @keyframes spinCCW { from { transform: rotate(360deg); } to { transform: rotate(0deg); } }
    @keyframes pulseGem {
      0%, 100% { transform: scale(1); opacity: 0.9; }
      50% { transform: scale(1.16); opacity: 1; }
    }

    .brand-title {
      font-size: 12px;
      letter-spacing: 2.6px;
      font-weight: 800;
      background: linear-gradient(90deg, var(--cyan), var(--purple), var(--pink));
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      margin-bottom: 4px;
    }
    .entity-name {
      font-size: 17px;
      font-weight: 800;
      color: #ffffff;
      text-shadow: 0 0 14px rgba(56, 189, 248, 0.35);
      word-break: break-word;
      margin-bottom: 4px;
    }
    .entity-role {
      font-size: 12px;
      color: var(--muted);
      margin-bottom: 10px;
    }
    .tags {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 6px;
    }
    .tag {
      font-size: 11px;
      padding: 3px 9px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.12);
      border: 1px solid rgba(56, 189, 248, 0.36);
      color: #e0f2fe;
      box-shadow: 0 0 8px rgba(56, 189, 248, 0.12);
    }

    /* HUD 卡片 */
    .hud-card {
      position: relative;
      background: var(--glass-strong);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 12px 14px;
    }
    .hud-card-title {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 11px;
      font-weight: 800;
      letter-spacing: 1px;
      color: var(--cyan);
      margin-bottom: 9px;
      text-transform: uppercase;
    }
    .appearance-box {
      display: none;
      background: linear-gradient(135deg, rgba(251, 191, 36, 0.08), rgba(167, 139, 250, 0.10));
      border: 1px solid rgba(251, 191, 36, 0.32);
      border-radius: 12px;
      padding: 10px 12px;
      font-size: 12px;
      line-height: 1.6;
      color: #fef3c7;
    }
    .appearance-label {
      font-size: 11px;
      font-weight: 700;
      color: var(--gold);
      margin-bottom: 4px;
      letter-spacing: 0.6px;
    }

    .status-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      margin-bottom: 7px;
      color: var(--muted);
    }
    .status-row strong { color: var(--text); }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      padding: 3px 9px;
      border-radius: 999px;
      font-weight: 700;
    }
    .badge::before {
      content: "";
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: currentColor;
      box-shadow: 0 0 8px currentColor;
    }
    .badge-ok { background: rgba(52, 211, 153, 0.14); color: var(--emerald); border: 1px solid rgba(52, 211, 153, 0.45); }
    .badge-warn { background: rgba(251, 191, 36, 0.14); color: var(--gold); border: 1px solid rgba(251, 191, 36, 0.45); }

    .auto-key-pill {
      display: none;
      margin: 6px 0 8px;
      font-size: 11px;
      padding: 6px 9px;
      border-radius: 8px;
      background: rgba(52, 211, 153, 0.09);
      border: 1px dashed rgba(52, 211, 153, 0.38);
      color: #a7f3d0;
      word-break: break-all;
    }

    /* 霓虹切換開關 */
    .switch-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      margin-top: 8px;
      padding-top: 8px;
      border-top: 1px solid rgba(99, 132, 255, 0.16);
      cursor: pointer;
    }
    .switch-row input {
      accent-color: var(--cyan);
      width: 16px;
      height: 16px;
      cursor: pointer;
    }
    .session-input {
      width: 100%;
      background: rgba(5, 8, 22, 0.78);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 7px 10px;
      font-size: 12px;
      margin-top: 6px;
      outline: none;
      transition: border-color 0.2s, box-shadow 0.2s;
    }
    .session-input:focus {
      border-color: var(--cyan);
      box-shadow: 0 0 12px rgba(56, 189, 248, 0.22);
    }

    /* 知識魔導書清單（可點擊快速提問） */
    .source-list {
      list-style: none;
      padding: 0;
      margin: 0;
      max-height: 190px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .source-item {
      font-size: 12px;
      padding: 6px 9px;
      border-radius: 8px;
      background: rgba(15, 23, 52, 0.72);
      border: 1px solid rgba(99, 132, 255, 0.16);
      color: #cbd5e1;
      cursor: pointer;
      transition: all 0.18s ease;
      display: flex;
      align-items: center;
      gap: 7px;
      word-break: break-all;
    }
    .source-item:hover {
      border-color: var(--cyan);
      background: rgba(56, 189, 248, 0.12);
      color: #ffffff;
      transform: translateX(3px);
    }
    .source-item span.glyph { color: var(--purple); font-size: 11px; }

    /* 主星艦對話艙 */
    .main {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
      position: relative;
    }
    .topbar {
      padding: 14px 24px;
      background: rgba(11, 17, 40, 0.76);
      backdrop-filter: blur(14px);
      border-bottom: 1px solid var(--border);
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
      letter-spacing: 0.5px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .topbar-meta {
      font-size: 12px;
      color: var(--muted);
    }
    .ghost-btn {
      background: rgba(24, 34, 74, 0.7);
      color: #cbd5e1;
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 7px 14px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.18s ease;
    }
    .ghost-btn:hover {
      border-color: var(--cyan);
      color: #fff;
      box-shadow: 0 0 14px rgba(56, 189, 248, 0.22);
    }

    /* 訊息流 */
    .messages {
      flex: 1;
      overflow-y: auto;
      padding: 24px 28px;
      display: flex;
      flex-direction: column;
      gap: 18px;
    }
    .msg-row {
      display: flex;
      gap: 12px;
      max-width: 84%;
      animation: msgIn 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .msg-row.user {
      align-self: flex-end;
      flex-direction: row-reverse;
    }
    .msg-row.bot {
      align-self: flex-start;
    }
    @keyframes msgIn {
      from { opacity: 0; transform: translateY(10px) scale(0.985); }
      to { opacity: 1; transform: translateY(0) scale(1); }
    }
    .avatar {
      width: 34px;
      height: 34px;
      border-radius: 10px;
      flex-shrink: 0;
      display: grid;
      place-items: center;
      font-size: 14px;
      font-weight: 800;
    }
    .msg-row.bot .avatar {
      background: linear-gradient(135deg, rgba(56, 189, 248, 0.25), rgba(167, 139, 250, 0.35));
      border: 1px solid rgba(167, 139, 250, 0.55);
      color: var(--cyan);
      box-shadow: 0 0 14px rgba(167, 139, 250, 0.25);
    }
    .msg-row.user .avatar {
      background: linear-gradient(135deg, rgba(251, 191, 36, 0.22), rgba(244, 114, 182, 0.28));
      border: 1px solid rgba(251, 191, 36, 0.5);
      color: var(--gold);
    }
    .bubble {
      padding: 14px 18px;
      border-radius: 16px;
      line-height: 1.7;
      font-size: 14px;
      word-break: break-word;
      backdrop-filter: blur(12px);
    }
    .msg-row.user .bubble {
      background: linear-gradient(135deg, rgba(38, 59, 132, 0.85), rgba(66, 46, 128, 0.85));
      border: 1px solid rgba(129, 140, 248, 0.5);
      box-shadow: 0 6px 24px rgba(30, 41, 107, 0.35);
      color: #ffffff;
    }
    .msg-row.bot .bubble {
      background: rgba(14, 22, 48, 0.84);
      border: 1px solid rgba(56, 189, 248, 0.26);
      box-shadow: 0 6px 24px rgba(2, 6, 23, 0.45);
      color: #e2e8f0;
    }
    .bubble code {
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid rgba(56, 189, 248, 0.25);
      padding: 1px 6px;
      border-radius: 6px;
      font-family: Consolas, "Cascadia Code", monospace;
      font-size: 12.5px;
      color: #bae6fd;
    }
    .bubble pre {
      background: rgba(4, 7, 18, 0.9);
      border: 1px solid rgba(99, 132, 255, 0.3);
      border-radius: 10px;
      padding: 10px 12px;
      overflow-x: auto;
      font-size: 12.5px;
      margin: 8px 0;
    }
    .bubble strong { color: #ffffff; }
    .msg-meta {
      margin-top: 10px;
      padding-top: 8px;
      border-top: 1px dashed rgba(99, 132, 255, 0.25);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      color: var(--muted);
    }
    .cite-pill {
      padding: 2px 9px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.13);
      border: 1px solid rgba(56, 189, 248, 0.38);
      color: #bae6fd;
    }

    /* 思考光波動畫 */
    .thinking-dots {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      color: var(--cyan);
      font-weight: 600;
    }
    .dot {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: var(--purple);
      box-shadow: 0 0 8px var(--purple);
      animation: bounceDot 1.2s infinite ease-in-out;
    }
    .dot:nth-child(2) { animation-delay: 0.18s; background: var(--cyan); }
    .dot:nth-child(3) { animation-delay: 0.36s; background: var(--pink); }
    @keyframes bounceDot {
      0%, 80%, 100% { transform: scale(0.6); opacity: 0.45; }
      40% { transform: scale(1.25); opacity: 1; }
    }

    /* 快速星穹指令列 */
    .quick-prompts {
      padding: 0 28px 10px;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .chip {
      background: rgba(18, 28, 62, 0.78);
      color: #dbeafe;
      border: 1px solid rgba(129, 140, 248, 0.35);
      border-radius: 999px;
      padding: 6px 13px;
      font-size: 12px;
      cursor: pointer;
      transition: all 0.18s ease;
    }
    .chip:hover {
      border-color: var(--cyan);
      background: rgba(56, 189, 248, 0.18);
      color: #ffffff;
      transform: translateY(-1px);
      box-shadow: 0 0 16px rgba(56, 189, 248, 0.25);
    }

    /* 底部輸入艙 */
    .composer-wrap {
      padding: 12px 28px 20px;
      background: linear-gradient(to top, rgba(5, 8, 22, 0.96), rgba(11, 17, 40, 0.75));
      border-top: 1px solid var(--border);
    }
    .composer {
      display: flex;
      gap: 10px;
      align-items: flex-end;
      background: rgba(8, 13, 32, 0.92);
      border: 1px solid rgba(129, 140, 248, 0.42);
      border-radius: 16px;
      padding: 8px 10px 8px 14px;
      box-shadow: 0 0 24px rgba(56, 189, 248, 0.1);
      transition: border-color 0.2s, box-shadow 0.2s;
    }
    .composer:focus-within {
      border-color: var(--cyan);
      box-shadow: 0 0 28px rgba(56, 189, 248, 0.24);
    }
    .composer textarea {
      flex: 1;
      resize: none;
      min-height: 36px;
      max-height: 140px;
      background: transparent;
      color: var(--text);
      border: none;
      padding: 6px 0;
      font-size: 14px;
      font-family: inherit;
      outline: none;
      line-height: 1.5;
    }
    .send-btn {
      background: linear-gradient(135deg, var(--cyan), var(--purple));
      color: #040817;
      border: none;
      border-radius: 11px;
      padding: 10px 20px;
      font-size: 13px;
      font-weight: 800;
      letter-spacing: 0.6px;
      cursor: pointer;
      min-width: 92px;
      box-shadow: 0 0 18px rgba(56, 189, 248, 0.35);
      transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    .send-btn:hover:not(:disabled) {
      transform: translateY(-1px);
      box-shadow: 0 0 24px rgba(167, 139, 250, 0.55);
    }
    .send-btn:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }

    @media (max-width: 860px) {
      .sidebar { display: none; }
      .messages, .quick-prompts, .composer-wrap { padding-left: 14px; padding-right: 14px; }
      .msg-row { max-width: 95%; }
    }
  </style>
</head>
<body>
  <canvas id="starfield"></canvas>
  <div class="nebula"></div>
  <div class="scanlines"></div>

  <div class="shell">
    <aside class="sidebar">
      <div class="hero-core" id="heroCore">
        <div class="sigil-wrap">
          <svg class="sigil-svg" viewBox="0 0 100 100" fill="none">
            <defs>
              <linearGradient id="gArc" x1="0" y1="0" x2="100" y2="100">
                <stop offset="0%" stop-color="#38bdf8" />
                <stop offset="50%" stop-color="#a78bfa" />
                <stop offset="100%" stop-color="#f472b6" />
              </linearGradient>
            </defs>
            <g class="ring-cw">
              <circle cx="50" cy="50" r="44" stroke="url(#gArc)" stroke-width="1.5" stroke-dasharray="10 5 2 5" />
              <circle cx="50" cy="6" r="2.2" fill="#38bdf8" />
              <circle cx="50" cy="94" r="2.2" fill="#f472b6" />
              <circle cx="6" cy="50" r="2.2" fill="#a78bfa" />
              <circle cx="94" cy="50" r="2.2" fill="#fbbf24" />
            </g>
            <g class="ring-ccw">
              <circle cx="50" cy="50" r="33" stroke="#a78bfa" stroke-width="1.2" stroke-dasharray="4 6" opacity="0.85" />
              <polygon points="50,19 77,65 23,65" stroke="url(#gArc)" stroke-width="1.2" opacity="0.7" />
              <polygon points="50,81 77,35 23,35" stroke="#38bdf8" stroke-width="1" opacity="0.45" />
            </g>
            <g class="core-gem">
              <polygon points="50,35 61,50 50,65 39,50" fill="url(#gArc)" opacity="0.92" />
              <circle cx="50" cy="50" r="4.2" fill="#ffffff" />
            </g>
          </svg>
        </div>
        <div class="brand-title">✦ SOUL LOOP SOUL ✦</div>
        <div class="entity-name" id="entityName">星穹核心喚醒中...</div>
        <div class="entity-role" id="entityRole"></div>
        <div class="tags" id="traitTags"></div>
      </div>

      <div class="appearance-box" id="appearanceBox">
        <div class="appearance-label" id="archetypeLabel">⟡ 降靈風格與視覺印象</div>
        <div id="appearanceText"></div>
      </div>

      <div class="hud-card">
        <div class="hud-card-title">
          <span>◈ 神經星鏈狀態</span>
          <span style="color:var(--purple)">CYBER-ARCANE</span>
        </div>
        <div class="status-row">
          <span>模型連線引擎</span>
          <span class="badge badge-warn" id="providerBadge">掃描中</span>
        </div>
        <div class="auto-key-pill" id="autoKeyPill"></div>
        <div class="status-row">
          <span>知識片段 / 持久記憶</span>
          <strong id="statsText">-</strong>
        </div>
        <label class="switch-row">
          <span>啟用線上／本地模型推理</span>
          <input type="checkbox" id="useModelToggle" checked />
        </label>
        <label style="display:block; font-size:11px; color:var(--muted); margin-top:10px;">
          記憶星軌 Session ID
          <input class="session-input" id="sessionInput" value="web_default" />
        </label>
      </div>

      <div class="hud-card" style="flex:1; min-height:130px;">
        <div class="hud-card-title">
          <span>✦ 知識魔導書 (<span id="sourceCount">0</span>)</span>
          <span style="font-weight:500; color:var(--muted); font-size:10px;">點擊即提問</span>
        </div>
        <ul class="source-list" id="sourceList"></ul>
      </div>
    </aside>

    <main class="main">
      <header class="topbar">
        <div class="topbar-left">
          <div class="topbar-title">
            <span style="color:var(--cyan)">✦</span>
            <span id="topTitle">Soul Loop Soul — Cyber-Arcane Web Studio</span>
          </div>
          <div class="topbar-meta" id="topMeta">正在建立星穹安全通道...</div>
        </div>
        <button class="ghost-btn" id="clearViewBtn" type="button">✦ 清空星軌畫面</button>
      </header>

      <section class="messages" id="messages"></section>

      <div class="quick-prompts" id="quickPrompts">
        <button class="chip" type="button" data-q="請先幫我總覽這個資料夾所有文件的重點與關聯。">✦ 總覽所有文件重點與關聯</button>
        <button class="chip" type="button" data-q="請比較各份文件的主要目標、關鍵做法與差異。">◈ 跨文件深度比較</button>
        <button class="chip" type="button" data-q="如果我是評審或決策者，最應該追問哪三個關鍵問題？">⟡ 模擬評審關鍵追問</button>
      </div>

      <div class="composer-wrap">
        <form class="composer" id="chatForm">
          <textarea id="msgInput" placeholder="向星穹靈魂提問（Enter 送出，Shift+Enter 換行）..." rows="1"></textarea>
          <button class="send-btn" id="sendBtn" type="submit">✦ 召喚回應</button>
        </form>
      </div>
    </main>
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
          r: Math.random() * 1.6 + 0.5,
          c: Math.random() > 0.45 ? '56, 189, 248' : '167, 139, 250',
          a: Math.random() * 0.55 + 0.25,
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
              ctx.strokeStyle = `rgba(129, 140, 248, ${(1 - dist / 115) * 0.14})`;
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
          '<span class="thinking-dots">正在星穹知識庫中檢索與詠唱推理 <span class="dot"></span><span class="dot"></span><span class="dot"></span></span>';
      } else {
        bubble.innerHTML = renderMarkdown(text);
      }

      if (meta) {
        const metaEl = document.createElement('div');
        metaEl.className = 'msg-meta';
        const modeLabel = meta.model ? `${meta.provider || 'llm'} / ${meta.model}` : meta.mode;
        const modeSpan = document.createElement('span');
        modeSpan.textContent = `⟡ ${modeLabel} ｜ 第 ${meta.turn_number} 輪`;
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
            `神經星鏈已接通：${data.active_provider}（金鑰受後端記憶體結界保護）`;
        } else {
          badge.textContent = '離線魔導檢索';
          badge.className = 'badge badge-warn';
          document.getElementById('topMeta').textContent =
            '尚未偵測到可用外部 API / Ollama，已啟用本機知識片段即時檢索';
        }

        const autoKeyPill = document.getElementById('autoKeyPill');
        if (Array.isArray(data.auto_detected_keys) && data.auto_detected_keys.length > 0) {
          autoKeyPill.style.display = 'block';
          autoKeyPill.textContent =
            '✦ 自動綁定：' +
            data.auto_detected_keys.map(k => `${k.env_var} ← ${k.source_file} (${k.masked_preview})`).join('；');
        }

        useModelToggle.checked = Boolean(data.default_use_model && data.active_provider);

        const sources = data.knowledge_sources || [];
        document.getElementById('sourceCount').textContent = String(sources.length);
        const listEl = document.getElementById('sourceList');
        listEl.innerHTML = '';
        sources.forEach(s => {
          const li = document.createElement('li');
          li.className = 'source-item';
          li.innerHTML = `<span class="glyph">◈</span><span>${escapeHtml(s)}</span>`;
          li.addEventListener('click', () => {
            msgInput.value = `請幫我整理「${s}」的核心重點、亮點與可能被挑戰的問題。`;
            msgInput.focus();
          });
          listEl.appendChild(li);
        });

        appendMessage(
          'bot',
          `✦ 降靈連線完成！我是 **${data.entity_name}**，已載入 **${sources.length} 份知識來源**（共 **${data.knowledge_chunks} 條檢索片段**）。\n\n你可以直接輸入問題、點擊左側任意檔案快速發問，或選擇下方星穹指令開始！`
        );
      } catch (err) {
        appendMessage('bot', '無法連線至後端星穹核心：' + err);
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
        appendMessage('bot', '星穹連線中斷：' + err);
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
