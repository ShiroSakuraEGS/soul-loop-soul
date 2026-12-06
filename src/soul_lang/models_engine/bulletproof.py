"""Gemma 4 & Gemini 防彈級 JSON 解析、Reasoning Shield 與散文降級模組。

嚴格落實多層防護管線：
1. Reasoning Shield：濾除 `<think>` / `<thought>` / `<reasoning>` 區塊、`Thinking Process:` 前置段落與 `thought: true` part。
2. 防彈 JSON 修復管線：清除 Markdown 圍欄、修補 Trailing Comma、轉義控制字元與 raw 換行、自動補全截斷括號與引號。
3. 提示詞複唱過濾與散文降級（Prose-to-JSON）：當模型複唱提示詞或回傳一般散文時，安全封裝為標準結構，絕不讓下游崩潰。
"""

from __future__ import annotations

import json
import re
from typing import Any


# 思考標籤正則：包含成對標籤與意外未閉合的尾端標籤
_THINK_TAG_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL),
    re.compile(r"<thought>.*?</thought>", re.IGNORECASE | re.DOTALL),
    re.compile(r"<reasoning>.*?</reasoning>", re.IGNORECASE | re.DOTALL),
    re.compile(r"<(?:think|thought|reasoning)>.*$", re.IGNORECASE | re.DOTALL),
]

# 前置推理標題模式（如 `Thinking Process:\n...`）
_THINKING_PREFIX_RE = re.compile(
    r"^(?:Thinking\s+Process|Reasoning|Thought\s+Process)\s*:\s*.*?(?=(?:\n\s*[\{\[]|\n\s*```|\Z))",
    re.IGNORECASE | re.DOTALL,
)

# 偵測 Gemma 4 複唱 Prompt 的常見模式（如 `* 01-` 或 Schema Key 清單）
_PROMPT_ECHO_LINE_RE = re.compile(
    r"^\s*(?:\*\s*\d{2}-|-\s*(?:category|confidence|summary)\s*:|Schema\s+Key|Prompt\s*:)",
    re.IGNORECASE,
)


def extract_non_thought_text(parts: list[Any]) -> str:
    """從 API 回應的 parts 清單中優先過濾 `thought=True` 區段並合併正式文本。"""
    kept: list[str] = []
    for part in parts:
        # 支援物件屬性與字典兩種回應結構
        is_thought = getattr(part, "thought", False) if not isinstance(part, dict) else bool(part.get("thought", False))
        if is_thought:
            continue
        text = getattr(part, "text", None) if not isinstance(part, dict) else part.get("text")
        if isinstance(text, str) and text:
            kept.append(text)
    return "\n".join(kept)


def apply_reasoning_shield(raw_text: str) -> str:
    """Reasoning Shield：徹底清除思考標籤與前置推理段落。"""
    cleaned = raw_text or ""
    for pattern in _THINK_TAG_PATTERNS:
        cleaned = pattern.sub("", cleaned)

    cleaned = cleaned.strip()
    # 若前面帶有 `Thinking Process:` 或 `Reasoning:` 且後方存在 JSON / 圍欄，去除前置思考段落
    if re.match(r"^(?:Thinking\s+Process|Reasoning|Thought\s+Process)\s*:", cleaned, re.IGNORECASE):
        stripped = _THINKING_PREFIX_RE.sub("", cleaned).strip()
        if stripped:
            cleaned = stripped

    return cleaned.strip()


def _strip_markdown_fences(text: str) -> str:
    """清除 ```json ... ``` 或 ``` ... ``` Markdown 程式碼圍欄。"""
    fenced = re.search(r"```(?:json|JSON)?\s*\n?(.*?)```", text, re.DOTALL)
    if fenced:
        return fenced.group(1).strip()
    # 處理未閉合的開頭圍欄
    text = re.sub(r"^```(?:json|JSON)?\s*\n?", "", text.strip())
    text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def _escape_control_chars_in_strings(text: str) -> str:
    """自動轉義 JSON 字串字面值內的 raw 換行與 ASCII 控制字元（\\u0000-\\u001F）。"""
    out: list[str] = []
    in_string = False
    escaped = False

    for ch in text:
        code = ord(ch)
        if in_string:
            if escaped:
                out.append(ch)
                escaped = False
            elif ch == "\\":
                out.append(ch)
                escaped = True
            elif ch == '"':
                out.append(ch)
                in_string = False
            elif ch == "\n":
                out.append("\\n")
            elif ch == "\r":
                out.append("\\r")
            elif ch == "\t":
                out.append("\\t")
            elif code < 0x20:
                out.append(f"\\u{code:04x}")
            else:
                out.append(ch)
        else:
            if ch == '"':
                in_string = True
                out.append(ch)
            elif code < 0x20 and ch not in ("\n", "\r", "\t"):
                # 字串外的異常控制字元直接剔除
                continue
            else:
                out.append(ch)

    return "".join(out)


def auto_repair_truncated_json(text: str) -> str:
    """截斷自動補全：計算未閉合字串引號與括號堆疊並補齊結尾 `"`、`]`、`}`。"""
    s = text.strip()
    if not s:
        return "{}"

    stack: list[str] = []
    in_string = False
    escaped = False

    for ch in s:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == "{":
                stack.append("}")
            elif ch == "[":
                stack.append("]")
            elif ch in ("}", "]") and stack and stack[-1] == ch:
                stack.pop()

    repaired = s
    if in_string:
        # 避免結尾孤立反斜線破壞引號閉合
        if repaired.endswith("\\"):
            repaired = repaired[:-1]
        repaired += '"'

    # 移除結尾殘缺的冒號或逗號，再補上缺少的閉合括號
    repaired = re.sub(r"[,:]\s*$", "", repaired)
    repaired = re.sub(r",\s*([}\]])", r"\1", repaired)
    if stack:
        repaired += "".join(reversed(stack))
    return repaired


def _extract_json_candidate(text: str) -> str | None:
    """從混合文字中擷取第一個像 JSON 物件或陣列的子字串。"""
    obj_idx = text.find("{")
    arr_idx = text.find("[")
    candidates = [idx for idx in (obj_idx, arr_idx) if idx != -1]
    if not candidates:
        return None
    start = min(candidates)
    return text[start:].strip()


def convert_prose_to_json(raw_text: str, *, default_category: str = "UNKNOWN") -> dict[str, Any]:
    """提示詞複唱過濾與散文降級（Prose-to-JSON）：提取核心語意並封裝標準結構。"""
    cleaned = apply_reasoning_shield(raw_text)
    filtered_lines = [
        line.strip()
        for line in cleaned.splitlines()
        if line.strip() and not _PROMPT_ECHO_LINE_RE.match(line)
    ]
    prose = " ".join(filtered_lines).strip()

    # 嘗試從散文中擷取已知資源類別與信心度線索
    cat_match = re.search(
        r"\b(MODEL|API|MCP|SYSTEM_PROMPT|CHARACTER|AGENT|KNOWLEDGE|MEMORY|CODE|WORKFLOW|UNKNOWN)\b",
        prose.upper(),
    )
    detected_cat = cat_match.group(1) if cat_match else default_category

    conf_match = re.search(
        r"(?:confidence|信心度|可信度)\s*(?:[:=：]|約為|約|為|是)?\s*(0?\.\d+|1\.0)",
        prose,
        re.IGNORECASE,
    )
    confidence = float(conf_match.group(1)) if conf_match else 0.55

    summary = prose[:240] if prose else "模型回傳散文已安全降級封裝。"
    return {
        "category": detected_cat,
        "confidence": min(0.82, max(0.0, confidence)),
        "summary": summary,
        "raw_prose": prose,
        "_degraded_from_prose": True,
    }


def parse_bulletproof_json(raw_text: str) -> dict[str, Any] | list[Any]:
    """防彈級 JSON 解析管線：絕不直接使用未防護的 `json.loads`，且絕不因格式瑕疵崩潰。"""
    # Step 1: Reasoning Shield 過濾思考標籤與前置段落
    shielded = apply_reasoning_shield(raw_text)

    # Step 2: 清除 Markdown 程式碼圍欄
    unfenced = _strip_markdown_fences(shielded)

    # 嘗試擷取 JSON 起始位置
    candidate = _extract_json_candidate(unfenced)
    if candidate is None:
        return convert_prose_to_json(shielded)

    # Step 3: 轉義 ASCII 控制字元與 raw 換行 + 修補 Trailing Comma
    sanitized = _escape_control_chars_in_strings(candidate)
    sanitized = re.sub(r",\s*([}\]])", r"\1", sanitized)

    # 嘗試初次解析
    try:
        parsed = json.loads(sanitized)
        if isinstance(parsed, (dict, list)):
            return parsed
    except json.JSONDecodeError:
        pass

    # Step 4: 截斷自動補全再解析
    repaired = auto_repair_truncated_json(sanitized)
    repaired = re.sub(r",\s*([}\]])", r"\1", repaired)
    try:
        parsed = json.loads(repaired)
        if isinstance(parsed, (dict, list)):
            return parsed
    except json.JSONDecodeError:
        pass

    # Step 5: 最後保底 — 散文降級封裝，確保下游永不崩潰
    return convert_prose_to_json(shielded)
