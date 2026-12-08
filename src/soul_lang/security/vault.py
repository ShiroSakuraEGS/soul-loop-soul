"""Soul Loop Soul 0.3.2 — API 金鑰加密秘鑰庫（Key Vault / 秘鑰封印）。

安全設計原則：
1. 優先偵測環境儲存策略：
   - Google Colab：直接讀取 Colab Secrets（`google.colab.userdata`），不寫檔。
   - 本機加密秘鑰庫：存放於使用者主目錄 `~/.soul/keys.enc`（絕不進入專案資料夾），
     可選同步保存於作業系統金鑰庫（Windows 認證管理員 / macOS 鑰匙圈 `keyring`）。
2. 真實認證加密（Confidentiality + Integrity）：
   - 密碼推導：`PBKDF2-HMAC-SHA256`（600,000 次迭代 + 每筆獨立 16-byte 隨機 Salt）。
   - 加密演算法：`AES-256-GCM`（`cryptography` 套件，每筆獨立 12-byte 隨機 Nonce + AAD 綁定供應商名稱）。
3. 記憶體隔離：
   - 解鎖後的金鑰僅存於行程記憶體中，程式結束自動清除；
   - 所有輸出、列表與日誌一律僅顯示金鑰末 4 碼（`****xxxx`），絕不洩露明文。
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from soul_lang.errors import SoulError, SoulErrorCode

# 依 0.3.2 安全規格：PBKDF2-HMAC-SHA256 迭代次數為 600,000 次
PBKDF2_ITERATIONS = 600_000
_SALT_BYTES = 16
_NONCE_BYTES = 12
_KEY_BYTES = 32
_KEYRING_SERVICE = "soul-loop-soul-vault"

# 常見供應商別名 → 標準環境變數名稱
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


def resolve_provider_env(provider: str) -> tuple[str, str]:
    """將使用者輸入的供應商簡稱正規化為 `(provider_id, env_var)`。"""
    cleaned = provider.strip()
    if not cleaned:
        raise SoulError(
            SoulErrorCode.S017,
            reason="供應商名稱不可為空（例如 `gemini`、`openai`、`pollinations`）。",
            location="security.vault",
        )
    low = cleaned.lower()
    if low in PROVIDER_ENV_ALIASES:
        return low, PROVIDER_ENV_ALIASES[low]
    # 若直接輸入環境變數名稱（如 GEMINI_API_KEY），予以保留
    upper = cleaned.upper()
    if upper.endswith(("_KEY", "_TOKEN", "_SECRET")):
        return low, upper
    return low, f"{upper}_API_KEY"


def mask_key_last4(secret: str) -> str:
    """僅顯示金鑰末 4 碼，防止任何情境洩露完整金鑰。"""
    s = (secret or "").strip()
    if len(s) <= 4:
        return "****"
    return f"****{s[-4:]}"


def default_vault_path() -> Path:
    """回傳秘鑰庫檔案路徑（預設 `~/.soul/keys.enc`，可由 `SOUL_VAULT_PATH` 覆寫）。"""
    env_path = os.environ.get("SOUL_VAULT_PATH")
    if env_path:
        return Path(env_path).expanduser().resolve()
    return (Path.home() / ".soul" / "keys.enc").resolve()


def _derive_aes_key(password: str, salt: bytes, iterations: int = PBKDF2_ITERATIONS) -> bytes:
    """透過 PBKDF2-HMAC-SHA256 衍生 256-bit AES 金鑰。"""
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=_KEY_BYTES,
    )


def _encrypt_entry(
    provider_id: str,
    plaintext_key: str,
    password: str,
    *,
    iterations: int = PBKDF2_ITERATIONS,
) -> dict[str, Any]:
    """使用隨機 Salt + Nonce 與 AES-256-GCM 加密單筆 API 金鑰。"""
    salt = os.urandom(_SALT_BYTES)
    nonce = os.urandom(_NONCE_BYTES)
    aes_key = _derive_aes_key(password, salt, iterations=iterations)
    aad = f"soul-vault-v1:{provider_id}".encode("utf-8")
    ct = AESGCM(aes_key).encrypt(nonce, plaintext_key.encode("utf-8"), aad)
    return {
        "alg": "AES-256-GCM",
        "kdf": "PBKDF2-HMAC-SHA256",
        "iterations": iterations,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "nonce_b64": base64.b64encode(nonce).decode("ascii"),
        "ct_b64": base64.b64encode(ct).decode("ascii"),
        "last4": mask_key_last4(plaintext_key),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def _decrypt_entry(provider_id: str, entry: dict[str, Any], password: str) -> str:
    """驗證並解密單筆 AES-256-GCM 加密金鑰，若密碼錯誤或遭竄改拋出 S017。"""
    try:
        salt = base64.b64decode(entry["salt_b64"])
        nonce = base64.b64decode(entry["nonce_b64"])
        ct = base64.b64decode(entry["ct_b64"])
        iterations = int(entry.get("iterations", PBKDF2_ITERATIONS))
        aes_key = _derive_aes_key(password, salt, iterations=iterations)
        aad = f"soul-vault-v1:{provider_id}".encode("utf-8")
        plain = AESGCM(aes_key).decrypt(nonce, ct, aad)
        return plain.decode("utf-8")
    except InvalidTag as exc:
        raise SoulError(
            SoulErrorCode.S017,
            reason="秘鑰解鎖失敗：解鎖密碼錯誤，或加密檔案內容已遭竄改。",
            location="security.vault",
            resource=provider_id,
            suggestion="請重新確認解鎖密碼；若遺忘密碼無法救回，請執行 `soul key set <供應商>` 重新封印。",
        ) from exc
    except Exception as exc:
        raise SoulError(
            SoulErrorCode.S017,
            reason=f"秘鑰解密異常：{exc}",
            location="security.vault",
            resource=provider_id,
        ) from exc


def _try_load_colab_secret(env_var: str) -> str | None:
    """於 Google Colab 環境中直接讀取 Colab Secrets（不寫檔）。"""
    try:
        from google.colab import userdata  # type: ignore[import-not-found]

        val = userdata.get(env_var)
        return str(val).strip() if val else None
    except Exception:
        return None


def _try_keyring_set(provider_id: str, blob: str) -> bool:
    """嘗試將已加密封包同步存入作業系統金鑰庫（Windows 認證管理員 / macOS 鑰匙圈）。"""
    try:
        import keyring

        keyring.set_password(_KEYRING_SERVICE, provider_id, blob)
        return True
    except Exception:
        return False


def _try_keyring_get(provider_id: str) -> str | None:
    try:
        import keyring

        return keyring.get_password(_KEYRING_SERVICE, provider_id)
    except Exception:
        return None


def _try_keyring_delete(provider_id: str) -> None:
    try:
        import keyring

        keyring.delete_password(_KEYRING_SERVICE, provider_id)
    except Exception:
        pass


@dataclass(frozen=True)
class VaultKeySummary:
    """僅包含安全中繼資料的金鑰摘要（絕不含明文）。"""

    provider: str
    env_var: str
    masked_last4: str
    storage_backend: str
    updated_at: str


class SoulKeyVault:
    """管理本機加密秘鑰庫（`~/.soul/keys.enc` + 可選 OS Keyring + Colab Secrets）。

    解鎖後的金鑰僅存於 `self._unlocked_memory` 字典中，行程結束即自然清除。
    """

    def __init__(
        self,
        vault_path: str | Path | None = None,
        *,
        use_keyring: bool = True,
        iterations: int = PBKDF2_ITERATIONS,
    ) -> None:
        self.vault_path = Path(vault_path).expanduser().resolve() if vault_path else default_vault_path()
        self.use_keyring = use_keyring
        self.iterations = max(100_000, int(iterations))
        # 解鎖後的記憶體暫存：{env_var: plaintext_api_key}
        self._unlocked_memory: dict[str, str] = {}

    def _read_store(self) -> dict[str, Any]:
        if not self.vault_path.is_file():
            return {"version": "1", "entries": {}}
        try:
            data = json.loads(self.vault_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("entries"), dict):
                return data
        except Exception as exc:
            raise SoulError(
                SoulErrorCode.S017,
                reason=f"無法讀取秘鑰庫 `{self.vault_path}`：{exc}",
                location="security.vault",
                resource=str(self.vault_path),
            ) from exc
        return {"version": "1", "entries": {}}

    def _write_store(self, store: dict[str, Any]) -> None:
        self.vault_path.parent.mkdir(parents=True, exist_ok=True)
        self.vault_path.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            os.chmod(self.vault_path, 0o600)
        except Exception:
            pass

    def exists(self) -> bool:
        """秘鑰庫是否已保存至少一筆加密金鑰。"""
        if not self.vault_path.is_file():
            return False
        store = self._read_store()
        return bool(store.get("entries"))

    def set_key(self, provider: str, api_key: str, password: str) -> VaultKeySummary:
        """加密封印一筆供應商 API 金鑰至秘鑰庫（若庫內已有其他金鑰，先驗證同一解鎖密碼）。"""
        secret_clean = api_key.strip()
        if not secret_clean:
            raise SoulError(
                SoulErrorCode.S017,
                reason="API 金鑰不可為空。",
                location="security.vault.set_key",
            )
        if not password or len(password) < 4:
            raise SoulError(
                SoulErrorCode.S017,
                reason="解鎖密碼長度至少需 4 個字元。",
                location="security.vault.set_key",
            )

        provider_id, env_var = resolve_provider_env(provider)
        store = self._read_store()
        entries: dict[str, Any] = store["entries"]

        # 若秘鑰庫中已有其他金鑰，確認使用同一組主密碼（避免同一庫內混用不同密碼導致無法整庫解鎖）
        for existing_pid, existing_entry in entries.items():
            if existing_pid != provider_id:
                _decrypt_entry(existing_pid, existing_entry, password)
                break

        enc_entry = _encrypt_entry(provider_id, secret_clean, password, iterations=self.iterations)
        enc_entry["env_var"] = env_var

        backend = "encrypted_file"
        if self.use_keyring:
            if _try_keyring_set(provider_id, json.dumps(enc_entry, ensure_ascii=False)):
                backend = "os_keyring+encrypted_file"
        enc_entry["storage_backend"] = backend

        entries[provider_id] = enc_entry
        self._write_store(store)
        self._unlocked_memory[env_var] = secret_clean

        return VaultKeySummary(
            provider=provider_id,
            env_var=env_var,
            masked_last4=enc_entry["last4"],
            storage_backend=backend,
            updated_at=enc_entry["updated_at"],
        )

    def unlock(self, password: str) -> dict[str, str]:
        """以解鎖密碼解開秘鑰庫至行程記憶體，回傳 `{env_var: masked_last4}` 遮蔽摘要。"""
        if not password:
            raise SoulError(
                SoulErrorCode.S017,
                reason="請提供解鎖密碼。",
                location="security.vault.unlock",
            )
        store = self._read_store()
        entries: dict[str, Any] = store.get("entries", {})
        if not entries:
            raise SoulError(
                SoulErrorCode.S017,
                reason=f"秘鑰庫目前尚無已封印的金鑰（位置：`{self.vault_path}`）。",
                location="security.vault.unlock",
                suggestion="請先執行 `soul key set gemini` 封印你的 API 金鑰。",
            )

        decrypted: dict[str, str] = {}
        masked: dict[str, str] = {}
        for provider_id, entry in entries.items():
            # 若 OS keyring 有同步備份則優先嘗試讀取，否則直接從 keys.enc 讀取
            target_entry = entry
            if self.use_keyring and entry.get("storage_backend", "").startswith("os_keyring"):
                kr_blob = _try_keyring_get(provider_id)
                if kr_blob:
                    try:
                        target_entry = json.loads(kr_blob)
                    except Exception:
                        target_entry = entry

            plain = _decrypt_entry(provider_id, target_entry, password)
            env_var = str(entry.get("env_var") or resolve_provider_env(provider_id)[1])
            decrypted[env_var] = plain
            masked[env_var] = mask_key_last4(plain)

        self._unlocked_memory.update(decrypted)
        return masked

    def list_keys(self) -> list[VaultKeySummary]:
        """列出所有已封印金鑰之供應商與末 4 碼（不需解鎖，絕不露出明文）。"""
        store = self._read_store()
        out: list[VaultKeySummary] = []
        for provider_id, entry in sorted(store.get("entries", {}).items()):
            out.append(
                VaultKeySummary(
                    provider=provider_id,
                    env_var=str(entry.get("env_var") or resolve_provider_env(provider_id)[1]),
                    masked_last4=str(entry.get("last4") or "****"),
                    storage_backend=str(entry.get("storage_backend") or "encrypted_file"),
                    updated_at=str(entry.get("updated_at") or ""),
                )
            )
        return out

    def remove_key(self, provider: str) -> bool:
        """從秘鑰庫與作業系統金鑰庫移除指定供應商金鑰。"""
        provider_id, env_var = resolve_provider_env(provider)
        store = self._read_store()
        entries: dict[str, Any] = store.get("entries", {})
        removed = provider_id in entries
        if removed:
            del entries[provider_id]
            self._write_store(store)
        if self.use_keyring:
            _try_keyring_delete(provider_id)
        self._unlocked_memory.pop(env_var, None)
        return removed

    def rotate_password(self, old_password: str, new_password: str) -> int:
        """驗證舊密碼後，以全新隨機 Salt / Nonce 與新密碼重新加密整份秘鑰庫。"""
        if not new_password or len(new_password) < 4:
            raise SoulError(
                SoulErrorCode.S017,
                reason="新解鎖密碼長度至少需 4 個字元。",
                location="security.vault.rotate_password",
            )
        store = self._read_store()
        entries: dict[str, Any] = store.get("entries", {})
        if not entries:
            raise SoulError(
                SoulErrorCode.S017,
                reason="秘鑰庫目前沒有任何金鑰可輪換密碼。",
                location="security.vault.rotate_password",
            )

        # 1. 先全部驗證並解密（任何一筆驗證失敗皆不改寫原檔）
        plain_map: dict[str, tuple[str, str, str]] = {}
        for provider_id, entry in entries.items():
            plain = _decrypt_entry(provider_id, entry, old_password)
            env_var = str(entry.get("env_var") or resolve_provider_env(provider_id)[1])
            backend = str(entry.get("storage_backend") or "encrypted_file")
            plain_map[provider_id] = (plain, env_var, backend)

        # 2. 全部以新密碼與全新隨機 salt / nonce 重新加密
        new_entries: dict[str, Any] = {}
        for provider_id, (plain, env_var, _old_backend) in plain_map.items():
            enc_entry = _encrypt_entry(provider_id, plain, new_password, iterations=self.iterations)
            enc_entry["env_var"] = env_var
            backend = "encrypted_file"
            if self.use_keyring and _try_keyring_set(provider_id, json.dumps(enc_entry, ensure_ascii=False)):
                backend = "os_keyring+encrypted_file"
            enc_entry["storage_backend"] = backend
            new_entries[provider_id] = enc_entry
            self._unlocked_memory[env_var] = plain

        store["entries"] = new_entries
        self._write_store(store)
        return len(new_entries)

    def get_unlocked_secrets(self) -> dict[str, str]:
        """回傳目前行程記憶體中已解鎖的金鑰複本（含自動嘗試 Colab Secrets）。"""
        merged = dict(self._unlocked_memory)
        # 於 Colab 環境自動補充讀取 Colab Secrets（不寫檔）
        for env_var in set(PROVIDER_ENV_ALIASES.values()):
            if env_var not in merged:
                val = _try_load_colab_secret(env_var)
                if val:
                    merged[env_var] = val
        return merged

    def clear_memory(self) -> None:
        """主動清除行程記憶體中的所有明文金鑰。"""
        self._unlocked_memory.clear()
