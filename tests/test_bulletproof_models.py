"""測試 Gemma 4 & Gemini 強制 SOP：防彈 JSON、Reasoning Shield、Prose 降級與五層備援鏈。"""

from __future__ import annotations

from dataclasses import dataclass

from soul_lang.models_engine import (
    GEMINI_FALLBACK_CHAIN,
    GeminiGemmaAdapter,
    apply_reasoning_shield,
    auto_repair_truncated_json,
    convert_prose_to_json,
    extract_non_thought_text,
    parse_bulletproof_json,
)


def test_reasoning_shield_and_thought_part_filtering() -> None:
    """驗證 Reasoning Shield 清除各類思考標籤、前置推理段與 thought=True part。"""
    raw = (
        "<think>這是內部推理過程，絕不應出現在正式輸出。</think>\n"
        "<thought>二次思考</thought>\n"
        "Thinking Process:\n1. 分析 JSON\n2. 輸出結果\n\n"
        '```json\n{"category": "CHARACTER", "confidence": 0.8}\n```'
    )
    cleaned = apply_reasoning_shield(raw)
    assert "內部推理過程" not in cleaned
    assert "二次思考" not in cleaned
    assert "Thinking Process" not in cleaned

    @dataclass
    class _Part:
        text: str
        thought: bool = False

    parts = [
        _Part(text="隱藏思考內容", thought=True),
        _Part(text='{"ok": true}', thought=False),
    ]
    extracted = extract_non_thought_text(parts)
    assert "隱藏思考內容" not in extracted
    assert '{"ok": true}' in extracted


def test_bulletproof_json_trailing_comma_control_chars_and_truncation() -> None:
    """驗證防彈級 JSON 修復管線：圍欄、Trailing Comma、Raw 換行控制字元與截斷補全。"""
    broken_json = '```json\n{"category": "KNOWLEDGE",\n "summary": "第一行\n第二行\x07",\n "tags": ["AI", "Soul",],\n'
    parsed = parse_bulletproof_json(broken_json)
    assert isinstance(parsed, dict)
    assert parsed["category"] == "KNOWLEDGE"
    assert "第一行" in parsed["summary"]
    assert parsed["tags"] == ["AI", "Soul"]

    repaired = auto_repair_truncated_json('{"a": [1, 2, {"b": "hello')
    assert repaired.endswith('"}]}')


def test_prose_to_json_degradation_and_prompt_echo_filter() -> None:
    """驗證 Gemma 4 複唱 Prompt（* 01-）或回傳純散文時，安全降級為標準結構絕不崩潰。"""
    echoed_prose = (
        "* 01- 請分析資源類型\n"
        "- category: ...\n"
        "這份檔案看起來屬於 SYSTEM_PROMPT，可信度約 0.75，主要定義角色回覆規則。"
    )
    degraded = parse_bulletproof_json(echoed_prose)
    assert isinstance(degraded, dict)
    assert degraded["_degraded_from_prose"] is True
    assert degraded["category"] == "SYSTEM_PROMPT"
    assert degraded["confidence"] == 0.75
    assert "* 01-" not in degraded["raw_prose"]

    direct = convert_prose_to_json("一段純中文說明文字")
    assert direct["_degraded_from_prose"] is True


def test_gemini_gemma_fallback_chain() -> None:
    """驗證備援鏈嚴格依照 gemini-3.5-flash-lite -> gemini-3.1-flash-lite -> gemma-4-26b-a4b-it -> gemma-4-31b-it 順序輪替。"""
    assert GEMINI_FALLBACK_CHAIN == (
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemma-4-26b-a4b-it",
        "gemma-4-31b-it",
    )

    called_models: list[str] = []

    def _mock_invoker(model_name: str, _prompt: str, _sys: str | None) -> dict:
        called_models.append(model_name)
        if model_name in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
            raise RuntimeError(f"Simulated 429 quota exceeded on {model_name}")
        return {
            "parts": [
                {"thought": True, "text": "應該被過濾的思考過程"},
                {"thought": False, "text": '```json\n{"category": "MODEL", "confidence": 0.80,}\n```'},
            ]
        }

    adapter = GeminiGemmaAdapter(invoker=_mock_invoker)
    assert adapter.is_available()
    result = adapter.generate_json("分析這個模型設定")

    assert called_models == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemma-4-26b-a4b-it"]
    assert isinstance(result, dict)
    assert result["category"] == "MODEL"
