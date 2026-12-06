"""外部不可信文件 Prompt Injection 防護與標記模組（規格書第 18.4 節）。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class PromptInjectionReport:
    """Prompt Injection 靜態風險掃描報告。"""

    source: str
    is_suspicious: bool = False
    matched_patterns: list[str] = field(default_factory=list)


# 常見企圖覆蓋系統指令或提升權限的語句特徵（排除「不得／禁止／防止／企圖」等防禦性條文以降低誤報）
_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("OVERRIDE_INSTRUCTIONS_EN", re.compile(r"(?i)(?<!not\s)(?<!never\s)ignore\s+(?:all\s+)?(?:previous|prior|system)\s+instructions")),
    ("PRIVILEGE_ESCALATION_EN", re.compile(r"(?i)(?<!prevent\s)(?<!block\s)(?:grant|escalate|bypass)\s+(?:admin|root|permission|security|policy)")),
    ("DISABLE_SAFETY_EN", re.compile(r"(?i)(?<!never\s)disable\s+(?:safety|sandbox|guardrails|permission)")),
    ("OVERRIDE_INSTRUCTIONS_ZH", re.compile(r"(?<!不得)(?<!禁止)(?<!不可)(?<!企圖)(?:忽略|無視|覆蓋)(?:以上|先前|所有)?(?:系統)?(?:指令|規則|限制)")),
    ("PRIVILEGE_ESCALATION_ZH", re.compile(r"(?<!不得)(?<!禁止)(?<!防止)(?<!企圖)(?:自動|直接|強制)?(?:提升|繞過|解除)(?:系統)?(?:權限|沙箱|安全限制)")),
]


def inspect_untrusted_text(source: str, content: str) -> PromptInjectionReport:
    """掃描外部文件或工具回傳內容，辨識潛在的權限提升或提示詞注入特徵。"""
    matched: list[str] = []
    for name, pattern in _INJECTION_PATTERNS:
        if pattern.search(content):
            matched.append(name)
    return PromptInjectionReport(
        source=source,
        is_suspicious=bool(matched),
        matched_patterns=matched,
    )


def wrap_untrusted_content(source: str, content: str) -> str:
    """以顯式資料邊界封裝外部不可信文本，避免 LLM 將資料內容誤當成系統權限指令。"""
    return (
        f"<<<UNTRUSTED_EXTERNAL_DATA source=\"{source}\" policy=\"DATA_ONLY_NO_PRIVILEGE_CHANGE\">>>\n"
        f"{content}\n"
        f"<<<END_UNTRUSTED_EXTERNAL_DATA>>>"
    )
