"""Secret 偵測、遮蔽與安全存取管理模組（規格書第 18.2 節）。

確保 API Key 與機密憑證不會直接暴露在 Markdown、Resource Report、
轉換後文件或一般 JSON 輸出中。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from soul_lang.errors import SoulError, SoulErrorCode


@dataclass(frozen=True)
class SecretFinding:
    """單筆敏感憑證偵測結果（刻意不保存明文金鑰，防止二次外洩）。"""

    secret_type: str
    line_number: int
    masked_preview: str


@dataclass(frozen=True)
class DetectedApiKey:
    """從資料夾自動偵測並載入記憶體的 API 金鑰摘要（不含明文）。"""

    provider: str
    env_var: str
    source_file: str
    masked_preview: str


# 常見 AI 供應商與通用憑證的正規表達式規則
_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ANTHROPIC_API_KEY", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{16,}\b")),
    ("OPENAI_API_KEY", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}\b")),
    ("GOOGLE_API_KEY", re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{30,}|AQ\.[A-Za-z0-9_\-]{30,})\b")),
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

    def set_runtime_secret(self, name: str, value: str, *, source: str = "runtime_bind") -> None:
        """僅於執行期記憶體中綁定憑證（絕不寫入磁碟或記錄明文）。"""
        cleaned = value.strip()
        if not cleaned:
            return
        self._overrides[name] = cleaned
        self._audit_log.append({"secret_name": name, "requester": source, "status": "BOUND_IN_MEMORY"})

    @property
    def audit_log(self) -> list[dict[str, str]]:
        """取得僅含憑證名稱與狀態的稽核紀錄。"""
        return list(self._audit_log)


_AUTO_API_TEXT_EXTS: set[str] = {".txt", ".env", ".json", ".yaml", ".yml", ".ini", ".cfg", ".key", ".md"}
_AUTO_API_SKIP_DIRS: set[str] = {".soul_package", ".git", "soul_output", ".soul_runtime", "node_modules", "__pycache__"}

_GOOGLE_KEY_RE = re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{30,}|AQ\.[A-Za-z0-9_\-]{30,})\b")
_OPENAI_KEY_RE = re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}\b")
_ENV_ASSIGN_RE = re.compile(
    r"(?m)^\s*(GEMINI_API_KEY|GOOGLE_API_KEY|OPENAI_API_KEY)\s*=\s*['\"]?([^\s'\"#]+)['\"]?"
)


def auto_discover_and_bind_api_keys(
    folder: str | Path,
    *,
    secret_manager: SecretManager | None = None,
    set_env: bool = False,
) -> tuple[SecretManager, list[DetectedApiKey]]:
    """一鍵掃描資料夾內含類似 API Key 的文字檔，安全綁定至記憶體中的 SecretManager。

    - 若傳入的是 `.soul_package` 目錄，會自動一併檢查其上層資料夾。
    - 支援 Google AI Studio（`AIza...`）、Google Vertex Express（`AQ....`）、
      OpenAI（`sk-...`）及 `.env` 賦值格式。
    - 僅載入至記憶體（預設不覆蓋已存在的環境變數，且絕不寫入 `.souls`、報告或前端）。
    """
    sm = secret_manager or SecretManager()
    root = Path(folder).resolve()
    search_roots: list[Path] = []
    if root.is_dir():
        search_roots.append(root)
        if root.name == ".soul_package" and root.parent.is_dir():
            search_roots.append(root.parent)

    detected: list[DetectedApiKey] = []
    bound_envs: set[str] = set()

    for base in search_roots:
        for item in sorted(base.iterdir()):
            if item.is_dir() or item.name in _AUTO_API_SKIP_DIRS:
                continue
            ext = item.suffix.lower()
            if ext not in _AUTO_API_TEXT_EXTS and not item.name.lower().startswith(".env"):
                continue
            try:
                if item.stat().st_size > 256 * 1024:
                    continue
                content = item.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            # 1. 優先比對明確的 ENV 賦值（如 GEMINI_API_KEY=...）
            for m in _ENV_ASSIGN_RE.finditer(content):
                env_name, raw_val = m.group(1), m.group(2).strip()
                if raw_val.upper().startswith(("YOUR_", "REPLACE_", "EXAMPLE", "DUMMY")):
                    continue
                if env_name in bound_envs or sm.has_secret(env_name):
                    continue
                provider = "google_gemini" if env_name in ("GEMINI_API_KEY", "GOOGLE_API_KEY") else "openai"
                sm.set_runtime_secret(env_name, raw_val, source=f"auto_api:{item.name}")
                if set_env:
                    os.environ[env_name] = raw_val
                bound_envs.add(env_name)
                detected.append(
                    DetectedApiKey(
                        provider=provider,
                        env_var=env_name,
                        source_file=str(item),
                        masked_preview=_mask_token(raw_val),
                    )
                )

            # 2. 自動偵測裸放的 Google AI / Vertex Express Key（AIza... 或 AQ....）
            if "GEMINI_API_KEY" not in bound_envs and not sm.has_secret("GEMINI_API_KEY") and not sm.has_secret("GOOGLE_API_KEY"):
                g_match = _GOOGLE_KEY_RE.search(content)
                if g_match:
                    raw_val = g_match.group(0)
                    sm.set_runtime_secret("GEMINI_API_KEY", raw_val, source=f"auto_api:{item.name}")
                    sm.set_runtime_secret("GOOGLE_API_KEY", raw_val, source=f"auto_api:{item.name}")
                    if set_env:
                        os.environ["GEMINI_API_KEY"] = raw_val
                    bound_envs.update({"GEMINI_API_KEY", "GOOGLE_API_KEY"})
                    detected.append(
                        DetectedApiKey(
                            provider="google_gemini",
                            env_var="GEMINI_API_KEY",
                            source_file=str(item),
                            masked_preview=_mask_token(raw_val),
                        )
                    )

            # 3. 自動偵測裸放的 OpenAI Key（排除 sk-ant-）
            if "OPENAI_API_KEY" not in bound_envs and not sm.has_secret("OPENAI_API_KEY"):
                for o_match in _OPENAI_KEY_RE.finditer(content):
                    raw_val = o_match.group(0)
                    if raw_val.startswith("sk-ant-"):
                        continue
                    sm.set_runtime_secret("OPENAI_API_KEY", raw_val, source=f"auto_api:{item.name}")
                    if set_env:
                        os.environ["OPENAI_API_KEY"] = raw_val
                    bound_envs.add("OPENAI_API_KEY")
                    detected.append(
                        DetectedApiKey(
                            provider="openai",
                            env_var="OPENAI_API_KEY",
                            source_file=str(item),
                            masked_preview=_mask_token(raw_val),
                        )
                    )
                    break

    return sm, detected
