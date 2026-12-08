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


# 常見 AI 供應商與通用憑證的正規表達式規則（由最具體的前綴到通用前綴依序比對）
_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ANTHROPIC_API_KEY", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{16,}\b")),
    ("OPENROUTER_API_KEY", re.compile(r"\bsk-or-v1-[A-Za-z0-9]{20,}\b")),
    ("OPENAI_API_KEY", re.compile(r"\bsk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{20,}\b")),
    ("GOOGLE_API_KEY", re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{30,}|AQ\.[A-Za-z0-9_\-]{30,})\b")),
    ("XAI_API_KEY", re.compile(r"\bxai-[A-Za-z0-9_\-]{20,}\b")),
    ("GROQ_API_KEY", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("PERPLEXITY_API_KEY", re.compile(r"\bpplx-[A-Za-z0-9]{20,}\b")),
    ("FIREWORKS_API_KEY", re.compile(r"\bfw_[A-Za-z0-9]{20,}\b")),
    ("REPLICATE_API_TOKEN", re.compile(r"\br8_[A-Za-z0-9]{20,}\b")),
    ("CEREBRAS_API_KEY", re.compile(r"\bcsk-[A-Za-z0-9]{20,}\b")),
    ("HUGGINGFACE_TOKEN", re.compile(r"\bhf_[A-Za-z0-9]{20,}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:github_pat_|ghp_|gho_|ghu_|ghs_|ghr_)[A-Za-z0-9_]{20,}\b")),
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

    def load_from_vault(
        self,
        vault: Any,
        password: str | None = None,
    ) -> dict[str, str]:
        """從加密秘鑰庫（SoulKeyVault）解鎖並將金鑰僅載入行程記憶體，回傳遮蔽後摘要。"""
        masked: dict[str, str] = {}
        if password is not None:
            masked = vault.unlock(password)
        for env_var, plain in vault.get_unlocked_secrets().items():
            self.set_runtime_secret(env_var, plain, source="key_vault")
            if env_var not in masked:
                masked[env_var] = _mask_token(plain)
        return masked

    @property
    def audit_log(self) -> list[dict[str, str]]:
        """取得僅含憑證名稱與狀態的稽核紀錄。"""
        return list(self._audit_log)


_AUTO_API_TEXT_EXTS: set[str] = {".txt", ".env", ".json", ".yaml", ".yml", ".ini", ".cfg", ".key", ".md"}
_AUTO_API_SKIP_DIRS: set[str] = {".soul_package", ".git", "soul_output", ".soul_runtime", "node_modules", "__pycache__"}

# 主流 AI 供應商裸金鑰前綴自動識別表：(provider, primary_env_var, alias_env_vars, pattern, exclude_prefixes)
# 依最具體前綴優先排列，確保 sk-ant- / sk-or-v1- 不會誤判為 OpenAI sk-
_PROVIDER_PREFIX_SPECS: list[tuple[str, str, tuple[str, ...], re.Pattern[str], tuple[str, ...]]] = [
    (
        "google_gemini",
        "GEMINI_API_KEY",
        ("GOOGLE_API_KEY",),
        re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{30,}|AQ\.[A-Za-z0-9_\-]{30,})\b"),
        (),
    ),
    (
        "anthropic",
        "ANTHROPIC_API_KEY",
        (),
        re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{16,}\b"),
        (),
    ),
    (
        "openrouter",
        "OPENROUTER_API_KEY",
        (),
        re.compile(r"\bsk-or-v1-[A-Za-z0-9]{20,}\b"),
        (),
    ),
    (
        "openai",
        "OPENAI_API_KEY",
        (),
        re.compile(r"\bsk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{20,}\b"),
        ("sk-ant-", "sk-or-"),
    ),
    ("xai", "XAI_API_KEY", (), re.compile(r"\bxai-[A-Za-z0-9_\-]{20,}\b"), ()),
    ("groq", "GROQ_API_KEY", (), re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b"), ()),
    ("perplexity", "PERPLEXITY_API_KEY", (), re.compile(r"\bpplx-[A-Za-z0-9]{20,}\b"), ()),
    ("fireworks", "FIREWORKS_API_KEY", (), re.compile(r"\bfw_[A-Za-z0-9]{20,}\b"), ()),
    ("replicate", "REPLICATE_API_TOKEN", (), re.compile(r"\br8_[A-Za-z0-9]{20,}\b"), ()),
    ("cerebras", "CEREBRAS_API_KEY", (), re.compile(r"\bcsk-[A-Za-z0-9]{20,}\b"), ()),
    ("huggingface", "HF_TOKEN", ("HUGGINGFACE_TOKEN",), re.compile(r"\bhf_[A-Za-z0-9]{20,}\b"), ()),
    (
        "github_models",
        "GITHUB_TOKEN",
        (),
        re.compile(r"\b(?:github_pat_|ghp_|gho_|ghu_|ghs_)[A-Za-z0-9_]{20,}\b"),
        (),
    ),
]

_ENV_PROVIDER_MAP: dict[str, str] = {
    "GEMINI_API_KEY": "google_gemini",
    "GOOGLE_API_KEY": "google_gemini",
    "OPENAI_API_KEY": "openai",
    "ANTHROPIC_API_KEY": "anthropic",
    "OPENROUTER_API_KEY": "openrouter",
    "XAI_API_KEY": "xai",
    "GROQ_API_KEY": "groq",
    "PERPLEXITY_API_KEY": "perplexity",
    "DEEPSEEK_API_KEY": "deepseek",
    "MISTRAL_API_KEY": "mistral",
    "COHERE_API_KEY": "cohere",
    "TOGETHER_API_KEY": "together",
    "FIREWORKS_API_KEY": "fireworks",
    "REPLICATE_API_TOKEN": "replicate",
    "CEREBRAS_API_KEY": "cerebras",
    "DASHSCOPE_API_KEY": "dashscope",
    "HF_TOKEN": "huggingface",
    "HUGGINGFACE_TOKEN": "huggingface",
    "BFL_API_KEY": "bfl_flux",
    "FAL_KEY": "fal_flux",
    "POLLINATIONS_API_KEY": "pollinations",
    "GITHUB_TOKEN": "github_models",
}

_ENV_ASSIGN_RE = re.compile(
    r"(?m)^\s*("
    + "|".join(_ENV_PROVIDER_MAP.keys())
    + r")\s*=\s*['\"]?([^\s'\"#]+)['\"]?"
)


def auto_discover_and_bind_api_keys(
    folder: str | Path,
    *,
    secret_manager: SecretManager | None = None,
    set_env: bool = False,
) -> tuple[SecretManager, list[DetectedApiKey]]:
    """一鍵掃描資料夾內含類似 API Key 的文字檔，依主流前綴安全綁定至記憶體中的 SecretManager。

    - 若傳入的是 `.soul_package` 目錄，會自動一併檢查其上層資料夾。
    - 支援 Google AI (`AIza...` / `AQ....`)、Anthropic (`sk-ant-...`)、OpenRouter (`sk-or-v1-...`)、
      OpenAI (`sk-...`)、xAI (`xai-...`)、Groq (`gsk_...`)、Perplexity (`pplx-...`)、
      Fireworks (`fw_...`)、Replicate (`r8_...`)、Cerebras (`csk-...`)、Hugging Face (`hf_...`)、
      GitHub Models (`github_pat_...` / `ghp_...`) 以及 `.env` 明確賦值格式。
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

            # 1. 優先比對明確的 ENV 賦值（如 DEEPSEEK_API_KEY=...、GEMINI_API_KEY=...）
            for m in _ENV_ASSIGN_RE.finditer(content):
                env_name, raw_val = m.group(1), m.group(2).strip()
                if raw_val.upper().startswith(("YOUR_", "REPLACE_", "EXAMPLE", "DUMMY")):
                    continue
                if env_name in bound_envs or sm.has_secret(env_name):
                    continue
                provider = _ENV_PROVIDER_MAP.get(env_name, "generic")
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

            # 2. 依主流供應商前綴表自動識別裸金鑰
            for provider, primary_env, aliases, pattern, exclude_prefixes in _PROVIDER_PREFIX_SPECS:
                if primary_env in bound_envs or sm.has_secret(primary_env):
                    continue
                if any(sm.has_secret(a) for a in aliases):
                    continue
                for match in pattern.finditer(content):
                    raw_val = match.group(0)
                    if exclude_prefixes and raw_val.startswith(exclude_prefixes):
                        continue
                    sm.set_runtime_secret(primary_env, raw_val, source=f"auto_api:{item.name}")
                    for alias in aliases:
                        sm.set_runtime_secret(alias, raw_val, source=f"auto_api:{item.name}")
                    if set_env:
                        os.environ[primary_env] = raw_val
                    bound_envs.add(primary_env)
                    bound_envs.update(aliases)
                    detected.append(
                        DetectedApiKey(
                            provider=provider,
                            env_var=primary_env,
                            source_file=str(item),
                            masked_preview=_mask_token(raw_val),
                        )
                    )
                    break

    return sm, detected


# 常見 AI 供應商別名 → 標準環境變數名稱（秘鑰庫與安全掃描單一真相來源）
PROVIDER_ENV_ALIASES: dict[str, str] = {
    "gemini": "GEMINI_API_KEY",
    "google": "GEMINI_API_KEY",
    "google_gemini": "GEMINI_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "xai": "XAI_API_KEY",
    "grok": "XAI_API_KEY",
    "groq": "GROQ_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "perplexity": "PERPLEXITY_API_KEY",
    "together": "TOGETHER_API_KEY",
    "fireworks": "FIREWORKS_API_KEY",
    "replicate": "REPLICATE_API_TOKEN",
    "cerebras": "CEREBRAS_API_KEY",
    "cohere": "COHERE_API_KEY",
    "dashscope": "DASHSCOPE_API_KEY",
    "hf": "HF_TOKEN",
    "huggingface": "HF_TOKEN",
    "bfl": "BFL_API_KEY",
    "fal": "FAL_KEY",
    "pollinations": "POLLINATIONS_API_KEY",
    "github": "GITHUB_TOKEN",
}


def scan_workspace_secret_files(workspace: str | Path, *, max_depth: int = 2) -> list[str]:
    """掃描專案資料夾內疑似含明文 API 金鑰的檔案名稱清單（供 CLI 警示與部署前安全檢查共用）。"""
    root = Path(workspace).resolve()
    if root.name == ".soul_package":
        root = root.parent
    if not root.is_dir():
        return []

    found: list[str] = []
    seen: set[str] = set()

    def _walk(cur: Path, depth: int) -> None:
        if depth > max_depth:
            return
        try:
            entries = sorted(cur.iterdir())
        except OSError:
            return
        for fp in entries:
            if fp.name in _AUTO_API_SKIP_DIRS or fp.name.startswith("."):
                continue
            if fp.is_dir():
                _walk(fp, depth + 1)
                continue
            if not fp.is_file():
                continue
            rel = fp.relative_to(root).as_posix()
            if rel in seen:
                continue
            if contains_secrets(fp.name):
                seen.add(rel)
                found.append(rel)
                continue
            if fp.suffix.lower() in _AUTO_API_TEXT_EXTS:
                try:
                    if fp.stat().st_size <= 256_000:
                        snippet = fp.read_text(encoding="utf-8", errors="ignore")[:8000]
                        if contains_secrets(snippet):
                            seen.add(rel)
                            found.append(rel)
                except OSError:
                    pass

    _walk(root, 0)
    return found
