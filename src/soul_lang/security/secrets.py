"""Secret 偵測、遮蔽與安全存取管理模組（規格書第 18.2 節）。

確保 API Key 與機密憑證不會直接暴露在 Markdown、Resource Report、
轉換後文件或一般 JSON 輸出中。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

from soul_lang.errors import SoulError, SoulErrorCode


@dataclass(frozen=True)
class SecretFinding:
    """單筆敏感憑證偵測結果（刻意不保存明文金鑰，防止二次外洩）。"""

    secret_type: str
    line_number: int
    masked_preview: str


# 常見 AI 供應商與通用憑證的正規表達式規則
_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ANTHROPIC_API_KEY", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{16,}\b")),
    ("OPENAI_API_KEY", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}\b")),
    ("GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z\-_]{30,}\b")),
    ("HUGGINGFACE_TOKEN", re.compile(r"\bhf_[A-Za-z0-9]{20,}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "GENERIC_SECRET_ASSIGNMENT",
        re.compile(
            r"(?i)(['\"]?\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|bearer)\b['\"]?\s*[:=]\s*['\"]?)([A-Za-z0-9_\-\.]{16,})(['\"]?)"
        ),
    ),
]


def _mask_token(value: str) -> str:
    """將金鑰遮蔽為僅保留前後少數特徵字元的預覽字串。"""
    if len(value) <= 8:
        return "****"
    return f"{value[:4]}...{value[-4:]}"


def detect_secrets(text: str) -> list[SecretFinding]:
    """掃描文本中的敏感憑證並回傳不含明文的偵測紀錄。"""
    findings: list[SecretFinding] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for secret_type, pattern in _SECRET_PATTERNS:
            for match in pattern.finditer(line):
                if secret_type == "GENERIC_SECRET_ASSIGNMENT":
                    raw_value = match.group(2)
                    # 忽略明顯的佔位符或環境變數參照
                    if raw_value.upper().startswith(("YOUR_", "REPLACE_", "EXAMPLE", "DUMMY", "TEST_")):
                        continue
                    findings.append(
                        SecretFinding(
                            secret_type=secret_type,
                            line_number=line_no,
                            masked_preview=_mask_token(raw_value),
                        )
                    )
                else:
                    raw_value = match.group(0)
                    findings.append(
                        SecretFinding(
                            secret_type=secret_type,
                            line_number=line_no,
                            masked_preview=_mask_token(raw_value),
                        )
                    )
    return findings


def contains_secrets(text: str) -> bool:
    """快速判斷文本中是否含有疑似明文憑證。"""
    return len(detect_secrets(text)) > 0


def redact_secrets(text: str) -> tuple[str, list[SecretFinding]]:
    """將文本中所有偵測到的明文憑證替換為標準遮蔽標記。"""
    findings = detect_secrets(text)
    if not findings:
        return text, []

    redacted = text
    for secret_type, pattern in _SECRET_PATTERNS:
        if secret_type == "GENERIC_SECRET_ASSIGNMENT":

            def _replace_generic(m: re.Match[str]) -> str:
                val = m.group(2)
                if val.upper().startswith(("YOUR_", "REPLACE_", "EXAMPLE", "DUMMY", "TEST_")):
                    return m.group(0)
                return f"{m.group(1)}[REDACTED:{secret_type}]{m.group(3)}"

            redacted = pattern.sub(_replace_generic, redacted)
        else:
            redacted = pattern.sub(f"[REDACTED:{secret_type}]", redacted)

    return redacted, findings


class SecretManager:
    """受控的 Secret Manager，僅允許透過環境變數或指定儲存庫存取金鑰。"""

    def __init__(self, overrides: dict[str, str] | None = None) -> None:
        self._overrides: dict[str, str] = dict(overrides or {})
        self._audit_log: list[dict[str, str]] = []

    def has_secret(self, name: str) -> bool:
        """檢查指定名稱的 Secret 是否已設定且非空值。"""
        value = self._overrides.get(name) or os.environ.get(name)
        return bool(value and value.strip())

    def get_secret(self, name: str, *, required: bool = False, requester: str = "runtime") -> str | None:
        """安全讀取 Secret 並寫入稽核紀錄（不紀錄金鑰值本身）。"""
        value = self._overrides.get(name) or os.environ.get(name)
        status = "FOUND" if (value and value.strip()) else "MISSING"
        self._audit_log.append({"secret_name": name, "requester": requester, "status": status})

        if required and status == "MISSING":
            raise SoulError(
                SoulErrorCode.S007,
                reason=f"找不到必要憑證 `{name}`，請於環境變數或 Secret Manager 中配置。",
                location=requester,
                resource=f"SECRET:{name}",
            )
        return value.strip() if value and value.strip() else None

    @property
    def audit_log(self) -> list[dict[str, str]]:
        """取得僅含憑證名稱與狀態的稽核紀錄。"""
        return list(self._audit_log)
