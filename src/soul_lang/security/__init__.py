"""Soul Loop Soul 安全、權限與 Secret 管理套件（規格書第 18 節）。"""

from soul_lang.security.permissions import PermissionPolicy, ToolPermissionLevel
from soul_lang.security.sanitizer import PromptInjectionReport, inspect_untrusted_text, wrap_untrusted_content
from soul_lang.security.secrets import SecretFinding, SecretManager, contains_secrets, redact_secrets

__all__ = [
    "PermissionPolicy",
    "ToolPermissionLevel",
    "PromptInjectionReport",
    "inspect_untrusted_text",
    "wrap_untrusted_content",
    "SecretFinding",
    "SecretManager",
    "contains_secrets",
    "redact_secrets",
]
