"""Soul Loop Soul 安全、權限與 Secret 管理套件（規格書第 18 節 + v0.2 治理模型）。"""

from soul_lang.security.governance import (
    ApprovalStatus,
    DeviceGovernanceProfile,
    FilesystemProfile,
    PermissionProfile,
    ResourceLimitsProfile,
    evaluate_approval,
)
from soul_lang.security.permissions import PermissionPolicy, ToolPermissionLevel
from soul_lang.security.sanitizer import PromptInjectionReport, inspect_untrusted_text, wrap_untrusted_content
from soul_lang.security.secrets import SecretFinding, SecretManager, contains_secrets, redact_secrets
from soul_lang.security.vault import (
    PBKDF2_ITERATIONS,
    SoulKeyVault,
    VaultKeySummary,
    default_vault_path,
    mask_key_last4,
    resolve_provider_env,
)

__all__ = [
    "ApprovalStatus",
    "DeviceGovernanceProfile",
    "FilesystemProfile",
    "PermissionProfile",
    "ResourceLimitsProfile",
    "evaluate_approval",
    "PermissionPolicy",
    "ToolPermissionLevel",
    "PromptInjectionReport",
    "inspect_untrusted_text",
    "wrap_untrusted_content",
    "SecretFinding",
    "SecretManager",
    "contains_secrets",
    "redact_secrets",
    "PBKDF2_ITERATIONS",
    "SoulKeyVault",
    "VaultKeySummary",
    "default_vault_path",
    "mask_key_last4",
    "resolve_provider_env",
]
