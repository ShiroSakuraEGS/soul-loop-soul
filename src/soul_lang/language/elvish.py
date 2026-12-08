"""Soul Loop Soul 0.3 — 精靈語符號方言（Elvish Glyph Dialect）與加密封印引擎（Rune Seal）。

提供雙層精靈語能力：
1. **靈紋精靈語語法（Readable Elvish Dialect）**：
   將 `.souls` 所有指令、區段標題、屬性鍵與布林／枚舉值映射為優雅的星辰幾何與古符文符號，
   可直接被編譯器解碼執行，並與中文（`zh`）、英文（`en`）100% 無損互轉為相同 Canonical IR。
2. **精靈語加密封印（Sealed Elvish Cipher）**：
   當提供加密金鑰 `key` 時，使用純 Python 標準庫實作之
   `PBKDF2-HMAC-SHA256`（金鑰衍生）+ `SHA-256 CTR`（串流加密）+ `HMAC-SHA256`（防竄改驗證碼），
   將密文編碼為 16 符文精靈字母表（`ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃᛇᛈᛉᛊ`），
   未持正確金鑰無法讀取內容，任何單一符文遭竄改皆會於解密時即時攔截。
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re

from soul_lang.errors import SoulError, SoulErrorCode

# 16 個精靈古符文字母表（對應 4-bit nibble 0x0 ~ 0xF）
ELVISH_RUNE_ALPHABET = "ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃᛇᛈᛉᛊ"
_RUNE_TO_NIBBLE: dict[str, int] = {ch: idx for idx, ch in enumerate(ELVISH_RUNE_ALPHABET)}

# 封印封包常數
_SEAL_HEADER = "✧ ᛊᛟᚢᛚ·ᛊᛖᚨᛚ ✧"
_SEAL_FOOTER = "❖ ᛉ"
_SEAL_MAGIC = b"SL3E"  # Soul Loop 3.0 Elvish Seal
_PBKDF2_ITERATIONS = 120_000
_SALT_LEN = 16
_MAC_LEN = 32

# 可讀靈紋精靈語：標準指令前綴 / 整行對照表（Elvish -> Canonical Normalized Form）
ELVISH_LINE_TO_CANONICAL: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r'^✧\s*ᛟ\s*(".*")$'), r"PROJECT \1"),
    (re.compile(r'^⟡\s*ᚲ\s*(".*")$'), r"CREATE SOUL FROM \1"),
    (re.compile(r'^⌖\s*ᛞ\s*(".*")$'), r"DISCOVER \1"),
    (re.compile(r"^◈\s*ᛗ\s*:$"), "MODE:"),
    (re.compile(r"^✦\s*ᚷ\s*:$"), "GOAL:"),
    (re.compile(r"^⌖\s*ᛁ\s*:$"), "IDENTIFY:"),
    (re.compile(r"^⟁\s*ᚨ$"), "ANALYZE RELATIONSHIPS"),
    (re.compile(r"^▤\s*ᚱ$"), "GENERATE RESOURCE_REPORT"),
    (re.compile(r"^⇌\s*ᛏ$"), "CONVERT ALL_SUPPORTED"),
    (re.compile(r'^⇌\s*ᛏ\s*(".*")$'), r"CONVERT \1"),
    (re.compile(r"^◇\s*ᚠ\s*:$"), "FORMAT:"),
    (re.compile(r"^⊕\s*ᛒ\s*:$"), "CREATE:"),
    (re.compile(r"^⛨\s*ᛈ$"), "PRESERVE ORIGINAL_FILES"),
    (re.compile(r"^❖\s*ᛟ$"), "ORGANIZE ALL_RESOURCES"),
    (re.compile(r"^❖\s*ᚦ\s*:$"), "CLASSIFY:"),
    (re.compile(r"^⊘\s*ᚢ\s*:$"), "UNKNOWN_TO:"),
    (re.compile(r"^◉\s*ᛇ\s*:$"), "INTERPRET:"),
    (re.compile(r"^◎\s*ᚹ\s*:$"), "REVIEW:"),
    (re.compile(r'^☉\s*ᛊ\s*(".*")$'), r"CREATE CHARACTER \1"),
    (re.compile(r'^⬡\s*ᚾ\s*(".*")$'), r"CREATE AGENT \1"),
    (re.compile(r"^⚙\s*ᛜ\s*:$"), "CONFIG:"),
    (re.compile(r"^⟐\s*ᛃ\s*:$"), "USE_DISCOVERED:"),
    (re.compile(r"^⬡\s*ᛝ\s*:$"), "AGENT:"),
    (re.compile(r"^◈\s*ᛖ\s*:$"), "MODEL:"),
    (re.compile(r"^◬\s*ᛘ\s*:$"), "MEMORY:"),
    (re.compile(r"^◫\s*ᛚ\s*:$"), "KNOWLEDGE:"),
    (re.compile(r"^⛓\s*ᛗ$"), "CONNECT MODELS"),
    (re.compile(r"^⛓\s*ᚨ$"), "CONNECT APIS"),
    (re.compile(r"^⛓\s*ᛘ$"), "CONNECT MCP_SERVERS"),
    (re.compile(r"^⟐\s*ᛞ\s*:$"), "DEPLOY:"),
    (re.compile(r"^⛨\s*ᛊ\s*:$"), "SECURITY:"),
    (re.compile(r"^⌘\s*ᚺ\s*:$"), "HARNESS:"),
    (re.compile(r"^⚘\s*ᛖ\s*:$"), "EDUCATION:"),
    (re.compile(r"^⟐\s*ᛊ\s*:$"), "SHARE:"),
    (re.compile(r"^⚖\s*ᛃ\s*:$"), "JUDGMENT:"),
    (re.compile(r"^✧\s*ᛟᛊ$"), "ASSEMBLE SOUL"),
    (re.compile(r"^✧\s*ᛊᛊ$"), "ASSEMBLE CHARACTER"),
    (re.compile(r"^✧\s*ᚾᛊ$"), "ASSEMBLE AGENT"),
    (re.compile(r"^✓\s*ᛟ$"), "VERIFY SOUL"),
    (re.compile(r"^✓\s*ᛊ$"), "VERIFY CHARACTER"),
    (re.compile(r"^✓\s*ᛖ$"), "VERIFY MODEL_CONNECTION"),
    (re.compile(r"^✓\s*ᛚ$"), "VERIFY KNOWLEDGE_BASE"),
    (re.compile(r"^✓\s*ᛈ$"), "VERIFY TOOL_PERMISSIONS"),
    (re.compile(r'^☽\s*ᚳ\s*(".*")$'), r"OPEN CHAT \1"),
    (re.compile(r"^∞\s*ᛚ\s*:$"), "LOOP:"),
    (re.compile(r"^⏸\s*ᛈ$"), "PAUSE"),
    (re.compile(r"^⏹\s*ᛊ$"), "STOP"),
    (re.compile(r"^⏏\s*ᚱ$"), "RELEASE"),
    (re.compile(r"^❖\s*ᛉ$"), "END"),
]

# 單行列表項目精靈符文映射（Elvish -> Canonical）
ELVISH_ITEM_TO_CANONICAL: dict[str, str] = {
    "ᛒ·ᛗ": "LANGUAGE_MODEL",
    "ᛒ·ᚨ": "API",
    "ᛒ·ᛘ": "MCP_SERVER",
    "ᛒ·ᛊ": "SYSTEM_PROMPT",
    "ᛒ·ᚲ": "CHARACTER_PROFILE",
    "ᛒ·ᛚ": "KNOWLEDGE",
    "ᛒ·ᚾ": "MEMORY",
    "ᛒ·ᛏ": "TOOLS",
    "ᛒ·ᛖ": "MODEL",
    "ᛒ·ᚦ": "CHARACTER",
    "ᛒ·ᛝ": "AGENT",
    "ᛒ·ᛗᚲ": "MARKDOWN",
    "ᛒ·ᛁᛞ": "DOCUMENT_INDEX",
    "ᛒ·ᛚᛒ": "KNOWLEDGE_BASE",
    "ᛒ·ᛗᛏ": "METADATA",
    # 建角模式
    "ᛗ·ᚨ": "AUTO",
    "ᛗ·ᚷ": "GUIDED",
    "ᛗ·ᚹ": "GOAL_DRIVEN",
    # 推導維度
    "ᛇ·ᛁ": "IDENTITY",
    "ᛇ·ᛈ": "PERSONALITY",
    "ᛇ·ᛚ": "KNOWLEDGE",
    "ᛇ·ᚲ": "CAPABILITIES",
    "ᛇ·ᚱ": "RELATIONSHIPS",
    # 審閱規則
    "ᚹ·ᚲ": "REQUIRE_USER_CONFIRMATION",
    "ᚹ·ᛖ": "SHOW_EVIDENCE",
    "ᚹ·ᛟ": "ALLOW_OVERRIDE",
}

CANONICAL_ITEM_TO_ELVISH: dict[str, str] = {
    "LANGUAGE_MODEL": "ᛒ·ᛗ",
    "API": "ᛒ·ᚨ",
    "MCP_SERVER": "ᛒ·ᛘ",
    "MCP": "ᛒ·ᛘ",
    "SYSTEM_PROMPT": "ᛒ·ᛊ",
    "CHARACTER_PROFILE": "ᛒ·ᚲ",
    "CHARACTER": "ᛒ·ᚦ",
    "AGENT": "ᛒ·ᛝ",
    "KNOWLEDGE": "ᛒ·ᛚ",
    "MEMORY": "ᛒ·ᚾ",
    "TOOLS": "ᛒ·ᛏ",
    "MODEL": "ᛒ·ᛖ",
    "MARKDOWN": "ᛒ·ᛗᚲ",
    "DOCUMENT_INDEX": "ᛒ·ᛁᛞ",
    "KNOWLEDGE_BASE": "ᛒ·ᛚᛒ",
    "METADATA": "ᛒ·ᛗᛏ",
    "AUTO": "ᛗ·ᚨ",
    "GUIDED": "ᛗ·ᚷ",
    "GOAL_DRIVEN": "ᛗ·ᚹ",
    "IDENTITY": "ᛇ·ᛁ",
    "PERSONALITY": "ᛇ·ᛈ",
    "CAPABILITIES": "ᛇ·ᚲ",
    "RELATIONSHIPS": "ᛇ·ᚱ",
    "REQUIRE_USER_CONFIRMATION": "ᚹ·ᚲ",
    "SHOW_EVIDENCE": "ᚹ·ᛖ",
    "ALLOW_OVERRIDE": "ᚹ·ᛟ",
}

# 屬性鍵精靈符文映射（Elvish -> Canonical Key）
ELVISH_KEY_TO_CANONICAL: dict[str, str] = {
    "ᛊ·ᛏ": "type",
    "ᛊ·ᛈ": "personality",
    "ᛊ·ᚱ": "traits",
    "ᛊ·ᚹ": "speaking_style",
    "ᛊ·ᛚ": "language",
    "ᛊ·ᛘ": "memory",
    "ᛝ·ᛖ": "enabled",
    "ᛝ·ᚨ": "autonomy",
    "ᛖ·ᛈ": "provider",
    "ᛖ·ᚠ": "fallback",
    "ᛞ·ᛏ": "target",
    "ᛞ·ᛟ": "offline_capable",
    "⛨·ᚠ": "file_access",
    "⛨·ᛖ": "external_tools",
    "⛨·ᚲ": "code_execution",
    "ᚺ·ᚹ": "vibe_html",
    "ᚺ·ᛈ": "html_preview",
    "ᚺ·ᛁ": "image_gen",
    "ᚺ·ᛖ": "image_provider",
    "ᚺ·ᛒ": "behavior_mode",
    # v0.3.2 教育特化與臨時分享結界屬性鍵
    "ᛖ·ᛈᚱ": "profile",
    "ᛖ·ᚷ": "grade_level",
    "ᛖ·ᛚ": "locked",
    "ᛖ·ᛈᚠ": "persona_file",
    "ᛊ·ᛖ": "expire",
    "ᛊ·ᚲ": "require_code",
    "ᛊ·ᛗ": "max_per_guest",
    "ᛊ·ᚷᚱ": "global_rpm",
    # v0.3.5 AI 安全審判規範屬性鍵
    "ᛃ·ᚾ": "norm_file",
    "ᛃ·ᛈ": "require_pass",
    "ᛃ·ᛊ": "min_score",
}

CANONICAL_KEY_TO_ELVISH: dict[str, str] = {v: k for k, v in ELVISH_KEY_TO_CANONICAL.items()}

# 屬性枚舉與布林精靈符文映射
ELVISH_VAL_TO_CANONICAL: dict[str, str] = {
    "ᛇ": "true",
    "⊘": "false",
    "ᛞ·ᛚ": "LOCAL",
    "ᛞ·ᚲ": "CLOUD",
    "ᛞ·ᛞ": "DEVICE",
    "⛨·ᚱ": "READ_ONLY",
    "⛨·ᚨ": "REQUIRE_APPROVAL",
    "⛨·⊘": "DISABLED",
    "⛨·ᛊ": "SANDBOXED",
    "ᛝ·ᛊ": "SUPERVISED",
    "ᛝ·ᛗ": "MANUAL",
    "ᛘ·ᛈ": "PERSISTENT",
    "ᛗ·ᚨ": "AUTO",
    "ᚺ·ᛊ": "CHARACTER",
    "ᚺ·ᚾ": "AGENT",
    "ᚺ·ᚠ": "FLUX",
    "ᚺ·ᛈᛚ": "POLLINATIONS",
    # v0.3.2 教育配置與年級枚舉
    "ᛖ·ᛞ": "EDU",
    "ᚷ·ᛖᛗ": "ELEMENTARY_MID",
    "ᚷ·ᛖᚺ": "ELEMENTARY_HIGH",
    "ᚷ·ᛃᚺ": "JUNIOR_HIGH",
    "ᚷ·ᛊᚺ": "SENIOR_HIGH",
    "ᚷ·ᚢ": "UNIVERSITY",
    "ᚷ·ᛈ": "PUBLIC",
}

CANONICAL_VAL_TO_ELVISH: dict[str, str] = {
    "true": "ᛇ",
    "false": "⊘",
    "LOCAL": "ᛞ·ᛚ",
    "CLOUD": "ᛞ·ᚲ",
    "DEVICE": "ᛞ·ᛞ",
    "READ_ONLY": "⛨·ᚱ",
    "REQUIRE_APPROVAL": "⛨·ᚨ",
    "DISABLED": "⛨·⊘",
    "SANDBOXED": "⛨·ᛊ",
    "SUPERVISED": "ᛝ·ᛊ",
    "MANUAL": "ᛝ·ᛗ",
    "PERSISTENT": "ᛘ·ᛈ",
    "AUTO": "ᛗ·ᚨ",
    "CHARACTER": "ᚺ·ᛊ",
    "AGENT": "ᚺ·ᚾ",
    "FLUX": "ᚺ·ᚠ",
    "POLLINATIONS": "ᚺ·ᛈᛚ",
    "EDU": "ᛖ·ᛞ",
    "ELEMENTARY_MID": "ᚷ·ᛖᛗ",
    "ELEMENTARY_HIGH": "ᚷ·ᛖᚺ",
    "JUNIOR_HIGH": "ᚷ·ᛃᚺ",
    "SENIOR_HIGH": "ᚷ·ᛊᚺ",
    "UNIVERSITY": "ᚷ·ᚢ",
    "PUBLIC": "ᚷ·ᛈ",
}


def is_sealed_elvish(source: str) -> bool:
    """判斷輸入文字是否為精靈語加密封印格式（`✧ ᛊᛟᚢᛚ·ᛊᛖᚨᛚ ✧`）。"""
    return _SEAL_HEADER in source


def is_elvish_dialect(source: str) -> bool:
    """判斷輸入文字是否屬於可讀靈紋精靈語（或精靈語加密封印）。"""
    if is_sealed_elvish(source):
        return True
    markers = ("✧ ᛟ", "⟡ ᚲ", "⌘ ᚺ:", "⛨ ᛊ:", "☉ ᛊ", "❖ ᛉ", "⚘ ᛖ:", "⟐ ᛊ:", "⚖ ᛃ:")
    return any(m in source for m in markers)


def _derive_keys(passphrase: str, salt: bytes) -> tuple[bytes, bytes]:
    """透過 PBKDF2-HMAC-SHA256 衍生 32-byte 加密金鑰與 32-byte HMAC 驗證金鑰。"""
    material = hashlib.pbkdf2_hmac(
        "sha256",
        passphrase.encode("utf-8"),
        salt,
        _PBKDF2_ITERATIONS,
        dklen=64,
    )
    return material[:32], material[32:]


def _sha256_ctr_xor(data: bytes, enc_key: bytes, nonce: bytes) -> bytes:
    """以 SHA-256 CTR 模式產生確定性金鑰流並執行 XOR 加／解密。"""
    out = bytearray(len(data))
    counter = 0
    pos = 0
    while pos < len(data):
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(8, "big")).digest()
        chunk = data[pos : pos + len(block)]
        for i, b in enumerate(chunk):
            out[pos + i] = b ^ block[i]
        pos += len(block)
        counter += 1
    return bytes(out)


def _bytes_to_runes(payload: bytes) -> str:
    """將位元組序列編碼為 16 符文精靈字母表，每 4 個符文分組、每行 8 組。"""
    runes: list[str] = []
    for byte in payload:
        runes.append(ELVISH_RUNE_ALPHABET[(byte >> 4) & 0x0F])
        runes.append(ELVISH_RUNE_ALPHABET[byte & 0x0F])
    groups = ["".join(runes[i : i + 4]) for i in range(0, len(runes), 4)]
    lines = ["    " + " ".join(groups[i : i + 8]) for i in range(0, len(groups), 8)]
    return "\n".join(lines)


def _runes_to_bytes(rune_body: str) -> bytes:
    """將精靈符文區塊還原為原始位元組序列，若遇非法字元或奇數長度則拋錯。"""
    nibbles: list[int] = []
    for ch in rune_body:
        if ch.isspace():
            continue
        if ch not in _RUNE_TO_NIBBLE:
            raise SoulError(
                SoulErrorCode.S009,
                reason=f"精靈語封印內容遭到破壞，偵測到非法符文 `{ch}`。",
                location="elvish.unseal",
            )
        nibbles.append(_RUNE_TO_NIBBLE[ch])
    if len(nibbles) < 2 or len(nibbles) % 2 != 0:
        raise SoulError(
            SoulErrorCode.S009,
            reason="精靈語封印長度不完整，可能已被截斷或修改。",
            location="elvish.unseal",
        )
    out = bytearray(len(nibbles) // 2)
    for i in range(0, len(nibbles), 2):
        out[i // 2] = (nibbles[i] << 4) | nibbles[i + 1]
    return bytes(out)


def seal_souls_elvish(source: str, key: str, *, salt: bytes | None = None) -> str:
    """以指定密鑰將 `.souls` 原始碼加密封印為純精靈語符文碑文（Encrypt-then-MAC）。"""
    if not key or not key.strip():
        raise SoulError(
            SoulErrorCode.S009,
            reason="執行精靈語加密封印時必須提供非空密鑰（key）。",
            location="elvish.seal",
        )
    used_salt = salt if salt is not None else os.urandom(_SALT_LEN)
    if len(used_salt) != _SALT_LEN:
        raise ValueError(f"salt 必須為 {_SALT_LEN} 位元組。")

    enc_key, mac_key = _derive_keys(key, used_salt)
    plaintext = source.encode("utf-8")
    ciphertext = _sha256_ctr_xor(plaintext, enc_key, used_salt)
    body = _SEAL_MAGIC + used_salt + ciphertext
    tag = hmac.new(mac_key, body, hashlib.sha256).digest()
    rune_matrix = _bytes_to_runes(body + tag)

    return (
        "# ✧ Soul Loop Soul 0.3 — 精靈語加密封印（Elvish Rune Seal · PBKDF2-HMAC-SHA256）✧\n"
        "# 使用 `soul unseal <檔案> --key <密鑰>` 或 `transpile_souls(..., decryption_key=...)` 解封還原\n"
        f"{_SEAL_HEADER}\n"
        f"{rune_matrix}\n"
        f"{_SEAL_FOOTER}\n"
    )


def unseal_souls_elvish(sealed_source: str, key: str) -> str:
    """以密鑰驗證完整性並解密精靈語加密封印，還原原始 `.souls` 文字。"""
    if not is_sealed_elvish(sealed_source):
        return sealed_source
    if not key or not key.strip():
        raise SoulError(
            SoulErrorCode.S009,
            reason="此 `.souls` 檔案已受精靈語加密封印保護，請提供正確的解密金鑰（`--key`）。",
            location="elvish.unseal",
        )

    start_idx = sealed_source.find(_SEAL_HEADER)
    end_idx = sealed_source.rfind(_SEAL_FOOTER)
    if start_idx == -1 or end_idx == -1 or end_idx <= start_idx:
        raise SoulError(
            SoulErrorCode.S009,
            reason="精靈語封印邊界標記遺失（缺少開頭或結尾符文）。",
            location="elvish.unseal",
        )

    rune_section = sealed_source[start_idx + len(_SEAL_HEADER) : end_idx]
    raw = _runes_to_bytes(rune_section)

    min_len = len(_SEAL_MAGIC) + _SALT_LEN + _MAC_LEN
    if len(raw) < min_len or raw[: len(_SEAL_MAGIC)] != _SEAL_MAGIC:
        raise SoulError(
            SoulErrorCode.S009,
            reason="精靈語封印格式標頭無效，無法解密。",
            location="elvish.unseal",
        )

    body = raw[:-_MAC_LEN]
    received_tag = raw[-_MAC_LEN:]
    salt = body[len(_SEAL_MAGIC) : len(_SEAL_MAGIC) + _SALT_LEN]
    ciphertext = body[len(_SEAL_MAGIC) + _SALT_LEN :]

    enc_key, mac_key = _derive_keys(key, salt)
    expected_tag = hmac.new(mac_key, body, hashlib.sha256).digest()
    if not hmac.compare_digest(expected_tag, received_tag):
        raise SoulError(
            SoulErrorCode.S009,
            reason="精靈語封印解密失敗：密鑰不正確或封印符文已被竄改。",
            location="elvish.unseal",
        )

    plaintext = _sha256_ctr_xor(ciphertext, enc_key, salt)
    try:
        return plaintext.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SoulError(
            SoulErrorCode.S009,
            reason=f"精靈語解密後內容編碼異常：{exc}",
            location="elvish.unseal",
        ) from exc
