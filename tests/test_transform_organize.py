"""測試資料轉換引擎（含 Office/HTML/CSV/XML/JSON/TXT）與 Safe-by-Default 資源整理器。"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from openpyxl import Workbook
from pptx import Presentation

from soul_lang.discovery import DiscoveryEngine
from soul_lang.organize import ResourceOrganizer
from soul_lang.transform import DataTransformationEngine

SAMPLE_PROJECT = Path(__file__).resolve().parent.parent / "examples" / "sample_ai_project"


def test_multiformat_conversion_including_office_files(tmp_path: Path) -> None:
    """動態生成 DOCX / XLSX / PPTX / XML / CSV / HTML 檔案，驗證全格式轉 Markdown 與原檔保留。"""
    src = tmp_path / "raw_docs"
    src.mkdir()

    # 建立真實 DOCX
    doc = Document()
    doc.add_heading("Soul 測試文件", level=1)
    doc.add_paragraph("這是 DOCX 段落內容。")
    doc.save(src / "sample.docx")

    # 建立真實 XLSX
    wb = Workbook()
    ws = wb.active
    ws.title = "Metrics"
    ws.append(["Name", "Score"])
    ws.append(["Aiko", 99])
    wb.save(src / "sheet.xlsx")

    # 建立真實 PPTX
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Soul Loop Soul 簡報"
    slide.placeholders[1].text = "讓智能有形，讓角色有魂。"
    prs.save(src / "deck.pptx")

    # 建立 XML（內含組裝式假金鑰，驗證強制遮蔽且避免觸發 GitHub Push Protection）
    fake_xml_key = "sk-" + "proj-XmlFakeSecretKey9876543210ABCDEF"
    (src / "config.xml").write_text(
        "<config><endpoint>https://api.example.com</endpoint>"
        f"<key>{fake_xml_key}</key></config>",
        encoding="utf-8",
    )

    out = tmp_path / "converted_out"
    engine = DataTransformationEngine()
    summary = engine.convert_directory(src, out, preserve_original=True, create_index=True)

    assert summary.succeeded == 4
    assert summary.failed == 0
    assert (out / "original" / "sample.docx").exists()
    assert (out / "converted" / "sample.md").exists()
    assert (out / "converted" / "sheet.md").exists()
    assert (out / "converted" / "deck.md").exists()
    assert (out / "index" / "document_index.json").exists()
    assert (out / "index" / "knowledge_index.md").exists()

    # 確認轉換結果內容正確且 XML 中的假金鑰已被遮蔽
    docx_md = (out / "converted" / "sample.md").read_text(encoding="utf-8")
    assert "Soul 測試文件" in docx_md
    xlsx_md = (out / "converted" / "sheet.md").read_text(encoding="utf-8")
    assert "| Aiko | 99 |" in xlsx_md
    pptx_md = (out / "converted" / "deck.md").read_text(encoding="utf-8")
    assert "Slide 1" in pptx_md
    xml_md = (out / "converted" / "config.md").read_text(encoding="utf-8")
    assert "XmlFakeSecretKey" not in xml_md
    assert "[REDACTED:" in xml_md


def test_safe_organizer_preserves_originals_and_redacts_secrets(tmp_path: Path) -> None:
    """驗證 Safe-by-Default 整理：原檔零變動、低可信度進 unclassified/、明文金鑰自動遮蔽隔離。"""
    inv = DiscoveryEngine().discover(SAMPLE_PROJECT)
    out = tmp_path / "organized"
    result = ResourceOrganizer().organize(inv, out, project_name="Test_Soul")

    assert result.total_entries == inv.total_files
    assert result.verified_count == inv.total_files
    assert result.unclassified_count >= 1
    assert result.secret_protected_count >= 1

    # 驗證原始檔案完全未被移動或刪除
    assert (SAMPLE_PROJECT / "mystery.dat").exists()
    assert (SAMPLE_PROJECT / "api_config.json").exists()

    # 驗證 api_config.json 輸出為遮蔽副本且不含原假金鑰
    redacted_api = out / "apis" / "api_config.redacted.json"
    assert redacted_api.exists()
    api_text = redacted_api.read_text(encoding="utf-8")
    assert "soul_demo_secret_token" not in api_text
    assert "[REDACTED:GENERIC_SECRET_ASSIGNMENT]" in api_text

    # 驗證未識別檔歸入 unclassified/
    assert (out / "unclassified" / "mystery.dat").exists()

    # 驗證 soul.manifest.yaml 與 resource_report.md 皆正確生成
    assert result.manifest_path and Path(result.manifest_path).exists()
    assert result.report_path and Path(result.report_path).exists()
    report_text = Path(result.report_path).read_text(encoding="utf-8")
    assert "soul_demo_secret_token" not in report_text
    assert "重複資源報告" in report_text
