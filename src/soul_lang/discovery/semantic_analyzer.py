"""第三層偵測：可選 LLM 語義分析（規格書第 6.4 節）。

嚴格遵守「離線規則優先」與「Structure Before Intelligence」原則：
- 僅在明確啟用 `enable_llm=True` 且存在可用 Model Adapter 時執行。
- 僅處理第二層低可信度（UNKNOWN / LOW_CONFIDENCE）的純文字檔。
- 外部文件內容一律經由 `wrap_untrusted_content` 邊界封裝與 Secret 遮蔽後再送入模型。
- LLM 推論結果固定標記 `inferred_by_llm=True`、`human_confirmed=False`，不直接覆寫已確認事實。
"""

from __future__ import annotations

from typing import Any

from soul_lang.discovery.file_detector import DetectedFileInfo
from soul_lang.discovery.models import ConfidenceLevel, ResourceCategory, ResourceItem
from soul_lang.security.sanitizer import wrap_untrusted_content
from soul_lang.security.secrets import redact_secrets


def refine_with_llm(
    item: ResourceItem,
    info: DetectedFileInfo,
    *,
    model_adapter: Any | None = None,
) -> ResourceItem:
    """當規則層無法明確判斷時，透過可選模型適配器進行語義分類建議。"""
    # 若已達高可信度或無模型適配器，或非文字檔，直接原樣回傳（離線確定性行為）
    if model_adapter is None or not info.is_text or item.confidence >= 0.65:
        return item

    # 送往 LLM 前先執行 Secret 遮蔽與不可信資料邊界封裝
    safe_text, _ = redact_secrets(info.text_preview[:2500])
    wrapped = wrap_untrusted_content(info.relative_path, safe_text)

    prompt = (
        "請判斷以下外部檔案在 AI 角色與 Agent 系統中的資源分類，只回傳合法 JSON：\n"
        '{"category": "MODEL|API|MCP|SYSTEM_PROMPT|CHARACTER|AGENT|KNOWLEDGE|MEMORY|CODE|WORKFLOW|UNKNOWN", '
        '"confidence": 0.0~0.84, "summary": "一句繁體中文用途說明"}\n\n'
        f"檔案路徑：{info.relative_path}\n"
        f"{wrapped}"
    )

    try:
        parsed = model_adapter.generate_json(prompt)
    except Exception:
        # 模型失敗時靜默降級回離線規則結果，絕不讓探索流程崩潰
        return item

    if not isinstance(parsed, dict):
        return item

    raw_cat = str(parsed.get("category", "UNKNOWN")).upper().strip()
    valid_names = {c.value for c in ResourceCategory}
    if raw_cat not in valid_names or raw_cat == "UNKNOWN":
        return item

    # LLM 推測上限刻意限制在 0.82（HIGH_CONFIDENCE），不可直接自升為 CONFIRMED
    raw_conf = parsed.get("confidence", 0.70)
    try:
        llm_conf = max(0.50, min(0.82, float(raw_conf)))
    except (TypeError, ValueError):
        llm_conf = 0.70

    item.category = ResourceCategory(raw_cat)
    item.confidence = round(llm_conf, 3)
    item.confidence_level = ConfidenceLevel.HIGH_CONFIDENCE if llm_conf >= 0.65 else ConfidenceLevel.LOW_CONFIDENCE
    item.inferred_by_llm = True
    item.human_confirmed = False
    summary = str(parsed.get("summary", "")).strip()
    if summary:
        item.purpose_summary = f"{summary}（LLM 語義推測，待人工確認）"
    item.evidence.append(f"LLM 語義分析建議分類為 `{raw_cat}`（信心度 {item.confidence}）")
    return item
