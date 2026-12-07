"""多格式文件轉 AI-Readable Markdown 引擎（規格書第 7 節）。

嚴格遵守規格書第 7.3 節的十項轉換原則：
保留原始檔、絕不覆蓋原始資料、保留標題/頁碼/表格結構、紀錄解析器與轉換時間、
遮蔽疑似敏感憑證、轉換失敗時回報標準錯誤且不刪除任何檔案。
"""

from __future__ import annotations

import csv
import io
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import html2text
from bs4 import BeautifulSoup

from soul_lang.discovery.file_detector import inspect_file, scan_directory
from soul_lang.errors import SoulError, SoulErrorCode
from soul_lang.security.permissions import PermissionPolicy
from soul_lang.security.secrets import contains_secrets, redact_secrets
from soul_lang.transform.models import ConversionRecord, ConversionSummary

# 第一階段支援直接轉換為 AI-Readable Markdown 的格式集合
CONVERTIBLE_FORMATS = {
    "TXT",
    "MARKDOWN",
    "PDF",
    "DOCX",
    "HTML",
    "CSV",
    "TSV",
    "JSON",
    "JSONL",
    "YAML",
    "XLSX",
    "PPTX",
    "XML",
}


def _extract_markdown_headings(md_text: str) -> list[str]:
    """從 Markdown 文本中萃取所有標題文字。"""
    return [m.group(2).strip() for m in re.finditer(r"^(#{1,6})\s+(.+)$", md_text, re.MULTILINE)]


def _rows_to_markdown_table(rows: list[list[str]], max_rows: int = 200) -> str:
    """將二維列資料轉換為標準 GitHub Flavored Markdown 表格。"""
    if not rows:
        return "_（空表格）_"
    col_count = max(len(r) for r in rows)
    normalized = [
        [str(cell).replace("|", "\\|").replace("\n", " ").strip() for cell in (row + [""] * (col_count - len(row)))]
        for row in rows[:max_rows]
    ]
    header = normalized[0]
    sep = ["---"] * col_count
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(sep) + " |",
    ]
    for row in normalized[1:]:
        lines.append("| " + " | ".join(row) + " |")
    if len(rows) > max_rows:
        lines.append(f"\n_（表格共 {len(rows)} 列，已於此預覽前 {max_rows} 列，完整資料保留於 `original/`）_")
    return "\n".join(lines)


def _convert_txt(path: Path) -> tuple[str, str, int | None]:
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    return f"# {path.stem}\n\n{text}\n", "builtin.txt", None


def _convert_markdown(path: Path) -> tuple[str, str, int | None]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return text, "builtin.markdown", None


def _convert_html(path: Path) -> tuple[str, str, int | None]:
    raw_html = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw_html, "html.parser")
    # 移除 script 與 style 雜訊
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    title = soup.title.string.strip() if soup.title and soup.title.string else path.stem
    converter = html2text.HTML2Text()
    converter.ignore_links = False
    converter.body_width = 0
    md_body = converter.handle(str(soup)).strip()
    return f"# {title}\n\n{md_body}\n", "beautifulsoup4+html2text", None


def _convert_csv(path: Path, delimiter: str = ",") -> tuple[str, str, int | None]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    reader = csv.reader(io.StringIO(raw), delimiter=delimiter)
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    table_md = _rows_to_markdown_table(rows)
    return f"# {path.stem}\n\n{table_md}\n", "builtin.csv", None


def _convert_json(path: Path) -> tuple[str, str, int | None]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    try:
        parsed = json.loads(raw)
        pretty = json.dumps(parsed, ensure_ascii=False, indent=2)
    except Exception:
        pretty = raw
    return f"# {path.stem}\n\n```json\n{pretty}\n```\n", "builtin.json", None


def _convert_yaml(path: Path) -> tuple[str, str, int | None]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    return f"# {path.stem}\n\n```yaml\n{raw.strip()}\n```\n", "builtin.yaml", None


def _convert_xml(path: Path) -> tuple[str, str, int | None]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    lines = [f"# {path.stem}\n"]
    try:
        root = ET.fromstring(raw)

        def _render(elem: ET.Element, depth: int = 0) -> None:
            indent = "  " * depth
            attrs = " ".join(f'{k}="{v}"' for k, v in elem.attrib.items())
            tag_label = f"`<{elem.tag}>`" + (f" ({attrs})" if attrs else "")
            text_val = (elem.text or "").strip()
            if text_val:
                lines.append(f"{indent}- {tag_label}: {text_val}")
            else:
                lines.append(f"{indent}- {tag_label}")
            for child in elem:
                _render(child, depth + 1)

        _render(root)
    except ET.ParseError:
        lines.append(f"```xml\n{raw.strip()}\n```")
    return "\n".join(lines) + "\n", "builtin.xml", None


def _convert_pdf(path: Path) -> tuple[str, str, int | None]:
    # 優先使用 pypdf；若未安裝則回退 pymupdf
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        sections = [f"# {path.stem}\n"]
        for idx, page in enumerate(reader.pages, start=1):
            page_text = (page.extract_text() or "").strip()
            sections.append(f"## Page {idx}\n\n<!-- Page {idx} -->\n{page_text or '_（此頁無可擷取文字）_'}\n")
        return "\n".join(sections), "pypdf", len(reader.pages)
    except ImportError:
        import pymupdf  # type: ignore[import-untyped]

        doc = pymupdf.open(str(path))
        sections = [f"# {path.stem}\n"]
        for idx, page in enumerate(doc, start=1):
            page_text = page.get_text("text").strip()
            sections.append(f"## Page {idx}\n\n<!-- Page {idx} -->\n{page_text or '_（此頁無可擷取文字）_'}\n")
        page_count = len(doc)
        doc.close()
        return "\n".join(sections), "pymupdf", page_count


def _convert_docx(path: Path) -> tuple[str, str, int | None]:
    from docx import Document

    doc = Document(str(path))
    parts: list[str] = [f"# {path.stem}\n"]
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name if para.style else "") or ""
        if style_name.startswith("Heading"):
            digits = "".join(ch for ch in style_name if ch.isdigit())
            level = min(6, max(2, int(digits) + 1)) if digits else 2
            parts.append(f"{'#' * level} {text}\n")
        else:
            parts.append(f"{text}\n")

    for t_idx, table in enumerate(doc.tables, start=1):
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        parts.append(f"\n### Table {t_idx}\n\n{_rows_to_markdown_table(rows)}\n")

    return "\n".join(parts), "python-docx", None


def _convert_xlsx(path: Path) -> tuple[str, str, int | None]:
    from openpyxl import load_workbook

    wb = load_workbook(filename=str(path), read_only=True, data_only=True)
    parts: list[str] = [f"# {path.stem}\n"]
    sheet_count = len(wb.sheetnames)
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows: list[list[str]] = []
        for row in ws.iter_rows(values_only=True):
            str_row = ["" if cell is None else str(cell) for cell in row]
            if any(c.strip() for c in str_row):
                rows.append(str_row)
        parts.append(f"## Sheet: {sheet_name}\n\n{_rows_to_markdown_table(rows)}\n")
    wb.close()
    return "\n".join(parts), "openpyxl", sheet_count


def _convert_pptx(path: Path) -> tuple[str, str, int | None]:
    from pptx import Presentation

    prs = Presentation(str(path))
    parts: list[str] = [f"# {path.stem}\n"]
    for idx, slide in enumerate(prs.slides, start=1):
        parts.append(f"## Slide {idx}\n\n<!-- Slide {idx} -->\n")
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                text = shape.text_frame.text.strip()
                if text:
                    parts.append(f"{text}\n")
            if getattr(shape, "has_table", False):
                rows = [[cell.text.strip() for cell in row.cells] for row in shape.table.rows]
                parts.append(f"\n{_rows_to_markdown_table(rows)}\n")
    return "\n".join(parts), "python-pptx", len(prs.slides)


def _dispatch_convert(path: Path, fmt: str) -> tuple[str, str, int | None]:
    """依偵測到的檔案格式分派至對應解析器。"""
    if fmt == "TXT":
        return _convert_txt(path)
    if fmt == "MARKDOWN":
        return _convert_markdown(path)
    if fmt == "HTML":
        return _convert_html(path)
    if fmt == "CSV":
        return _convert_csv(path, delimiter=",")
    if fmt == "TSV":
        return _convert_csv(path, delimiter="\t")
    if fmt in ("JSON", "JSONL"):
        return _convert_json(path)
    if fmt == "YAML":
        return _convert_yaml(path)
    if fmt == "XML":
        return _convert_xml(path)
    if fmt == "PDF":
        return _convert_pdf(path)
    if fmt == "DOCX":
        return _convert_docx(path)
    if fmt == "XLSX":
        return _convert_xlsx(path)
    if fmt == "PPTX":
        return _convert_pptx(path)
    raise SoulError(
        SoulErrorCode.S002,
        reason=f"檔案格式 `{fmt}` 尚未支援轉換為 Markdown。",
        location="transform.converter",
        resource=str(path),
    )


class DataTransformationEngine:
    """Soul Loop Soul 資料轉換引擎（建立 original/、converted/、metadata/ 與 index/）。"""

    def __init__(self, *, policy: PermissionPolicy | None = None) -> None:
        self.policy = policy or PermissionPolicy()

    def convert_directory(
        self,
        source_dir: str | Path,
        output_dir: str | Path,
        *,
        preserve_original: bool = True,
        create_index: bool = True,
        only_files: list[Path] | None = None,
    ) -> ConversionSummary:
        """將資料夾中所有支援格式轉換為 AI-Readable Markdown 並產出索引與中繼資料。"""
        src_root = Path(source_dir).resolve()
        if not src_root.exists():
            raise SoulError(
                SoulErrorCode.S001,
                reason=f"找不到要轉換的來源路徑：`{source_dir}`。",
                location="transform.converter",
                resource=str(source_dir),
            )

        out_root = Path(output_dir).resolve()
        original_dir = out_root / "original"
        converted_dir = out_root / "converted"
        metadata_dir = out_root / "metadata"
        index_dir = out_root / "index"

        for d in (original_dir, converted_dir, metadata_dir, index_dir):
            d.mkdir(parents=True, exist_ok=True)

        target_files = only_files if only_files is not None else (
            [src_root] if src_root.is_file() else scan_directory(src_root)
        )
        base_root = src_root.parent if src_root.is_file() else src_root

        records: list[ConversionRecord] = []
        succeeded = 0
        failed = 0
        skipped = 0

        for file_path in target_files:
            # 安全防線：若檔名本身即為明文 API Key（如 AIzaSy...txt），絕不複製或轉入知識庫
            if contains_secrets(file_path.name):
                skipped += 1
                continue

            info = inspect_file(file_path, base_root)
            rel_path = Path(info.relative_path)

            # 原則 1 & 2：完整保留原始檔案副本（不移動、不覆蓋原資料）
            orig_copy_path: Path | None = None
            if preserve_original:
                self.policy.require_operation("copy", resource=str(file_path))
                orig_copy_path = original_dir / rel_path
                orig_copy_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file_path, orig_copy_path)

            if info.detected_format not in CONVERTIBLE_FORMATS:
                skipped += 1
                records.append(
                    ConversionRecord(
                        source_path=str(file_path),
                        relative_path=info.relative_path,
                        detected_format=info.detected_format,
                        status="SKIPPED",
                        parser_used="none",
                        original_copy_path=str(orig_copy_path) if orig_copy_path else None,
                        error_code=SoulErrorCode.S002.value,
                        error_message=f"格式 `{info.detected_format}` 暫不屬於文字轉換格式，已完整保留原檔。",
                    )
                )
                continue

            try:
                md_content, parser_used, page_count = _dispatch_convert(file_path, info.detected_format)
                # 強制執行 Secret 遮蔽，避免任何 API Key 外洩到轉換後的 Markdown
                safe_md, secret_findings = redact_secrets(md_content)
                headings = _extract_markdown_headings(safe_md)
                title = headings[0] if headings else file_path.stem

                # 在轉換後的 Markdown 頂部附加結構化來源標頭（YAML Frontmatter）
                header_block = (
                    "---\n"
                    f"source_path: \"{info.relative_path}\"\n"
                    f"source_format: \"{info.detected_format}\"\n"
                    f"parser_used: \"{parser_used}\"\n"
                    f"sha256: \"{info.sha256}\"\n"
                    f"secrets_redacted: {'true' if secret_findings else 'false'}\n"
                    "---\n\n"
                )
                final_md = header_block + safe_md

                # 寫入 converted/*.md（以安全扁平／相對路徑避免同名檔案衝突）
                conv_rel = rel_path.with_suffix(".md")
                conv_path = converted_dir / conv_rel
                conv_path.parent.mkdir(parents=True, exist_ok=True)
                conv_path.write_text(final_md, encoding="utf-8")

                # 寫入 metadata/*.json
                meta_rel = rel_path.with_suffix(".json")
                meta_path = metadata_dir / meta_rel
                meta_path.parent.mkdir(parents=True, exist_ok=True)

                record = ConversionRecord(
                    source_path=str(file_path),
                    relative_path=info.relative_path,
                    detected_format=info.detected_format,
                    status="SUCCESS",
                    parser_used=parser_used,
                    original_copy_path=str(orig_copy_path) if orig_copy_path else None,
                    converted_path=str(conv_path),
                    metadata_path=str(meta_path),
                    title=title,
                    headings=headings[:20],
                    page_count=page_count,
                    word_count=len(safe_md.split()),
                    secrets_redacted=bool(secret_findings),
                )
                meta_path.write_text(
                    json.dumps(record.model_dump(), ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                records.append(record)
                succeeded += 1

            except Exception as exc:
                failed += 1
                records.append(
                    ConversionRecord(
                        source_path=str(file_path),
                        relative_path=info.relative_path,
                        detected_format=info.detected_format,
                        status="FAILED",
                        parser_used="error",
                        original_copy_path=str(orig_copy_path) if orig_copy_path else None,
                        error_code=SoulErrorCode.S005.value,
                        error_message=str(exc),
                    )
                )

        summary = ConversionSummary(
            source_root=str(src_root),
            output_root=str(out_root),
            total_processed=len(records),
            succeeded=succeeded,
            failed=failed,
            skipped=skipped,
            records=records,
        )

        # 建立 document_index.json 與 knowledge_index.md（規格書 7.4 節）
        if create_index:
            doc_index_path = index_dir / "document_index.json"
            doc_index_path.write_text(
                json.dumps(summary.model_dump(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            summary.document_index_path = str(doc_index_path)

            kb_index_path = index_dir / "knowledge_index.md"
            kb_lines = [
                "# Soul Loop Soul 知識文件索引（Knowledge Index）\n",
                f"- **來源目錄**：`{src_root}`",
                f"- **轉換時間**：`{summary.converted_at}`",
                f"- **處理總數**：{summary.total_processed}（成功 {succeeded}｜跳過 {skipped}｜失敗 {failed}）\n",
                "## 文件清單\n",
                "| 狀態 | 原始相對路徑 | 格式 | 解析器 | 轉換後 Markdown | 遮蔽敏感資訊 |",
                "|---|---|---|---|---|---|",
            ]
            for rec in records:
                conv_display = Path(rec.converted_path).relative_to(out_root).as_posix() if rec.converted_path else "-"
                kb_lines.append(
                    f"| {rec.status} | `{rec.relative_path}` | `{rec.detected_format}` | "
                    f"`{rec.parser_used}` | `{conv_display}` | {'是' if rec.secrets_redacted else '否'} |"
                )
            kb_index_path.write_text("\n".join(kb_lines) + "\n", encoding="utf-8")
            summary.knowledge_index_path = str(kb_index_path)

        return summary
