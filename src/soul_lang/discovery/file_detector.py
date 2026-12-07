"""第一層偵測：檔案格式、Magic Bytes、MIME Type 與基本安全掃描（規格書第 6.4 節）。"""

from __future__ import annotations

import hashlib
import mimetypes
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import filetype

# 掃描時自動跳過的系統或建置雜訊目錄
IGNORED_DIR_NAMES = {
    ".git",
    ".svn",
    ".hg",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".idea",
    ".vscode",
    ".soul_package",
    ".soul_runtime",
    "soul_output",
}

# 常見純文字與結構化文件副檔名對應的標準格式名稱
TEXT_EXT_FORMATS: dict[str, tuple[str, str]] = {
    ".souls": ("SOULS", "text/x-souls"),
    ".md": ("MARKDOWN", "text/markdown"),
    ".markdown": ("MARKDOWN", "text/markdown"),
    ".txt": ("TXT", "text/plain"),
    ".json": ("JSON", "application/json"),
    ".jsonl": ("JSONL", "application/x-ndjson"),
    ".yaml": ("YAML", "application/x-yaml"),
    ".yml": ("YAML", "application/x-yaml"),
    ".toml": ("TOML", "application/toml"),
    ".ini": ("INI", "text/plain"),
    ".env": ("ENV", "text/plain"),
    ".csv": ("CSV", "text/csv"),
    ".tsv": ("TSV", "text/tab-separated-values"),
    ".html": ("HTML", "text/html"),
    ".htm": ("HTML", "text/html"),
    ".xml": ("XML", "application/xml"),
    ".py": ("PYTHON", "text/x-python"),
    ".js": ("JAVASCRIPT", "application/javascript"),
    ".mjs": ("JAVASCRIPT", "application/javascript"),
    ".ts": ("TYPESCRIPT", "application/typescript"),
    ".tsx": ("TYPESCRIPT", "application/typescript"),
    ".java": ("JAVA", "text/x-java-source"),
    ".cs": ("CSHARP", "text/plain"),
    ".sh": ("SHELL", "application/x-sh"),
    ".ps1": ("POWERSHELL", "text/plain"),
    ".bat": ("BATCH", "text/plain"),
    ".sql": ("SQL", "application/sql"),
    ".log": ("LOG", "text/plain"),
}

# 常見二進位與模型權重檔魔術位元組前綴
CUSTOM_MAGIC_HEADERS: list[tuple[bytes, str, str]] = [
    (b"%PDF-", "PDF", "application/pdf"),
    (b"SQLite format 3\x00", "SQLITE", "application/vnd.sqlite3"),
    (b"GGUF", "GGUF_MODEL", "application/octet-stream"),
]

# 常見可執行腳本副檔名（需標記為不可信程式碼）
EXECUTABLE_CODE_EXTENSIONS = {
    ".py",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".java",
    ".cs",
    ".sh",
    ".bash",
    ".ps1",
    ".bat",
    ".cmd",
}


@dataclass
class DetectedFileInfo:
    """第一層檔案偵測產出的低階檔案資訊。"""

    path: Path
    relative_path: str
    extension: str
    detected_format: str
    mime_type: str
    size_bytes: int
    sha256: str
    modified_at: str
    is_text: bool
    text_preview: str
    untrusted_executable: bool


def _compute_sha256(file_path: Path) -> str:
    """以串流方式計算檔案的 SHA-256 雜湊值，避免一次讀入過大檔案。"""
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _detect_format_and_mime(file_path: Path, header_bytes: bytes) -> tuple[str, str, bool]:
    """結合 Magic Bytes、副檔名與 MIME Type 判斷檔案格式。"""
    ext = file_path.suffix.lower()

    # 1. 檢查自訂魔術位元組（PDF、SQLite、GGUF 等）
    for magic, fmt, mime in CUSTOM_MAGIC_HEADERS:
        if header_bytes.startswith(magic):
            return fmt, mime, False

    # 2. Office OpenXML（ZIP 容器，須搭配副檔名區分 DOCX/XLSX/PPTX）
    if header_bytes.startswith(b"PK\x03\x04"):
        if ext == ".docx":
            return "DOCX", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", False
        if ext == ".xlsx":
            return "XLSX", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", False
        if ext == ".pptx":
            return "PPTX", "application/vnd.openxmlformats-officedocument.presentationml.presentation", False

    # 3. 使用 filetype 偵測圖片、音訊、影片等二進位格式
    kind = filetype.guess(header_bytes)
    if kind is not None:
        return kind.extension.upper(), kind.mime, False

    # 4. 依已知文字副檔名判斷
    if ext in TEXT_EXT_FORMATS:
        fmt, mime = TEXT_EXT_FORMATS[ext]
        return fmt, mime, True

    # 5. 特例無副檔名檔案（如 Modelfile、Dockerfile、README）
    lower_name = file_path.name.lower()
    if lower_name == "modelfile":
        return "OLLAMA_MODELFILE", "text/plain", True
    if lower_name in {"readme", "license", ".env"} or lower_name.startswith(".env."):
        return "TXT", "text/plain", True

    # 6. 依副檔名或二進位檢測做最後保底判斷
    if ext == ".safetensors":
        return "SAFETENSORS_MODEL", "application/octet-stream", False
    if ext in {".gguf", ".bin", ".pt", ".pth", ".onnx"}:
        return f"{ext.lstrip('.').upper()}_MODEL", "application/octet-stream", False
    if ext in {".db", ".sqlite", ".sqlite3"}:
        return "SQLITE", "application/vnd.sqlite3", False

    guessed_mime, _ = mimetypes.guess_type(str(file_path))
    # 若不含 NUL 位元組且可解碼為 UTF-8，視為純文字檔
    is_text = b"\x00" not in header_bytes
    if is_text:
        try:
            header_bytes.decode("utf-8")
        except UnicodeDecodeError:
            is_text = False

    fmt = ext.lstrip(".").upper() if ext else ("TXT" if is_text else "BINARY")
    return fmt, guessed_mime or ("text/plain" if is_text else "application/octet-stream"), is_text


def inspect_file(file_path: Path, root_path: Path, *, max_preview_chars: int = 32768) -> DetectedFileInfo:
    """執行單一檔案的第一層結構與格式偵測（唯讀）。"""
    stat = file_path.stat()
    with file_path.open("rb") as fh:
        header_bytes = fh.read(4096)

    ext = file_path.suffix.lower()
    detected_format, mime_type, is_text = _detect_format_and_mime(file_path, header_bytes)

    text_preview = ""
    if is_text and stat.st_size > 0:
        try:
            raw_text = file_path.read_text(encoding="utf-8", errors="replace")
            text_preview = raw_text[:max_preview_chars]
        except OSError:
            text_preview = ""

    modified_at = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
    rel = file_path.resolve().relative_to(root_path.resolve()).as_posix()

    return DetectedFileInfo(
        path=file_path.resolve(),
        relative_path=rel,
        extension=ext,
        detected_format=detected_format,
        mime_type=mime_type,
        size_bytes=stat.st_size,
        sha256=_compute_sha256(file_path),
        modified_at=modified_at,
        is_text=is_text,
        text_preview=text_preview,
        untrusted_executable=(ext in EXECUTABLE_CODE_EXTENSIONS),
    )


def scan_directory(root_path: Path) -> list[Path]:
    """遞迴掃描目標資料夾（唯讀），回傳排序後的檔案路徑清單。"""
    files: list[Path] = []
    for item in sorted(root_path.rglob("*")):
        if any(part in IGNORED_DIR_NAMES for part in item.parts):
            continue
        if item.is_file():
            files.append(item)
    return files
