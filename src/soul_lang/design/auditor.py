"""Soul Loop Soul 0.3.2 — 教育資料健檢引擎（主題覆蓋、過舊年份、文化尊重與授權檢查）。"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from soul_lang.assembly.builder import KnowledgeChunk
from soul_lang.design.models import (
    DataAuditReport,
    LicenseIssueItem,
    OutdatedDataItem,
    SensitiveTopicFlag,
)
from soul_lang.models_engine.base import BaseModelAdapter
from soul_lang.security.secrets import contains_secrets

_YEAR_AD_RE = re.compile(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)")
_YEAR_ROC_RE = re.compile(r"民國\s*(\d{2,3})\s*年")

_INDIGENOUS_KEYWORDS = (
    "原住民", "原住民族", "部落", "祖靈", "祭儀", "豐年祭", "矮靈祭", "飛魚祭",
    "阿美族", "泰雅族", "排灣族", "布農族", "魯凱族", "卑南族", "鄒族", "賽夏族",
    "達悟族", "雅美族", "邵族", "噶瑪蘭族", "太魯閣族", "撒奇萊雅族", "賽德克族",
    "拉阿魯哇族", "卡那卡那富族", "西拉雅", "平埔", "傳說", "口述歷史",
)

_RELIGION_FOLK_KEYWORDS = (
    "媽祖", "土地公", "王爺", "觀音", "關帝", "城隍", "宮廟", "廟宇", "佛寺",
    "寺廟", "教堂", "清真寺", "地方信仰", "民間信仰", "祭典", "遶境", "繞境",
    "宗教", "道教", "佛教", "基督教", "天主教", "伊斯蘭", "神明", "醮典",
)

_SOURCE_LICENSE_MARKERS = (
    "來源", "出處", "作者", "參考文獻", "參考資料", "授權", "版權", "cc by",
    "copyright", "license", "source:", "author:", "references", "citation", "doi:",
    "http://", "https://", "出版社", "期刊", "編著",
)

_TEACHING_DIMENSION_CHECKS: list[tuple[str, tuple[str, ...]]] = [
    ("背景與基礎定義", ("定義", "簡介", "起源", "歷史", "背景", "介紹", "overview", "introduction", "background")),
    ("具體案例與在地實例", ("案例", "例子", "故事", "實例", "調查", "訪談", "case", "example", "study")),
    ("量化數據或年表脈絡", ("統計", "比例", "人數", "%", "數據", "年表", "趨勢", "data", "statistics")),
    ("討論提問或課堂反思題", ("思考", "討論", "問題", "反思", "練習", "活動", "作業", "question", "activity")),
]


def _is_internal_or_secret(source: str) -> bool:
    norm = source.replace("\\", "/").lower()
    name = Path(norm).name
    if contains_secrets(norm) or contains_secrets(name):
        return True
    if name in ("00_角色設定.md", "01_審判規範.md", "resource_report.md", "knowledge_index.md", "document_index.md"):
        return True
    return False


def audit_workspace_data(
    workspace: str | Path,
    chunks: list[KnowledgeChunk],
    *,
    reference_year: int | None = None,
    adapter: BaseModelAdapter | None = None,
) -> DataAuditReport:
    """分析工作區知識庫，產出包含主題缺口、超過 3 年舊數據、文化尊重與授權不明之健檢報告。"""
    ref_year = reference_year or datetime.now(timezone.utc).year
    ws_str = str(Path(workspace).resolve())

    # 依來源文件分組彙整內容與標題
    doc_texts: dict[str, list[str]] = {}
    doc_headings: dict[str, list[str]] = {}
    for ch in chunks:
        if _is_internal_or_secret(ch.source):
            continue
        doc_texts.setdefault(ch.source, []).append(ch.content)
        if ch.heading and ch.heading.strip():
            doc_headings.setdefault(ch.source, []).append(ch.heading.strip())

    covered_topics: list[str] = []
    seen_topics: set[str] = set()
    outdated_items: list[OutdatedDataItem] = []
    seen_outdated: set[tuple[str, int]] = set()
    sensitive_flags: list[SensitiveTopicFlag] = []
    unclear_sources: list[LicenseIssueItem] = []

    all_combined_lower = ""

    for src, parts in sorted(doc_texts.items()):
        full_text = "\n\n".join(parts)
        low_text = full_text.lower()
        all_combined_lower += "\n" + low_text

        # 1. 萃取涵蓋主題（標題與檔名主幹）
        for h in doc_headings.get(src, [])[:4]:
            clean_h = h.strip("# ").strip()
            if clean_h and clean_h not in seen_topics and len(clean_h) <= 48:
                seen_topics.add(clean_h)
                covered_topics.append(clean_h)
        stem = Path(src).stem
        if stem and stem not in seen_topics and len(covered_topics) < 12:
            seen_topics.add(stem)
            covered_topics.append(stem)

        # 2. 偵測超過 3 年的過舊數據／年份（西元與民國）
        for m in _YEAR_AD_RE.finditer(full_text):
            yr = int(m.group(1))
            age = ref_year - yr
            if 3 < age <= 60 and (src, yr) not in seen_outdated:
                seen_outdated.add((src, yr))
                start = max(0, m.start() - 25)
                end = min(len(full_text), m.end() + 45)
                excerpt = full_text[start:end].replace("\n", " ").strip()
                outdated_items.append(
                    OutdatedDataItem(source=src, year=yr, age_years=age, excerpt=excerpt)
                )
        for m in _YEAR_ROC_RE.finditer(full_text):
            roc_yr = int(m.group(1))
            yr = roc_yr + 1911
            age = ref_year - yr
            if 3 < age <= 60 and (src, yr) not in seen_outdated:
                seen_outdated.add((src, yr))
                start = max(0, m.start() - 20)
                end = min(len(full_text), m.end() + 40)
                excerpt = full_text[start:end].replace("\n", " ").strip()
                outdated_items.append(
                    OutdatedDataItem(source=src, year=yr, age_years=age, excerpt=excerpt)
                )

        # 3. 文化敏感內容（原住民族、宗教與地方信仰）
        hit_indig = [kw for kw in _INDIGENOUS_KEYWORDS if kw in full_text]
        if hit_indig:
            sensitive_flags.append(
                SensitiveTopicFlag(
                    source=src,
                    category="原住民族文化",
                    matched_keywords=hit_indig[:6],
                    reminder="涉及原住民族文化或傳說，引用時請務必標明出處與族群名稱，切勿改編、杜撰或戲謔。",
                )
            )
        hit_rel = [kw for kw in _RELIGION_FOLK_KEYWORDS if kw in full_text]
        if hit_rel:
            sensitive_flags.append(
                SensitiveTopicFlag(
                    source=src,
                    category="宗教與地方信仰",
                    matched_keywords=hit_rel[:6],
                    reminder="涉及宗教或地方信仰脈絡，請以尊重客觀語氣說明並標明資料出處，避免價值評判或戲謔。",
                )
            )

        # 4. 來源或授權標示不明檢查
        if not any(marker in low_text for marker in _SOURCE_LICENSE_MARKERS):
            unclear_sources.append(
                LicenseIssueItem(
                    source=src,
                    reason="檔案內未偵測到明確作者、出處、參考連結或授權聲明，建議老師確認教材來源與引用規範。",
                )
            )

    # 5. 檢查教學常備面向缺口
    missing_topics: list[str] = []
    if not doc_texts:
        missing_topics.append("工作區目前缺少可檢索的知識文件，建議放入教材 PDF、Markdown 或筆記後重新健檢。")
    else:
        for dim_name, keywords in _TEACHING_DIMENSION_CHECKS:
            if not any(kw in all_combined_lower for kw in keywords):
                missing_topics.append(f"缺少「{dim_name}」相關教材內容，課堂中學生可能追問此面向。")
        if not outdated_items and "統計" not in all_combined_lower and "%" not in all_combined_lower:
            if not any("量化數據" in m for m in missing_topics):
                missing_topics.append("資料中較少具體數據與年份佐證，建議補充最新年度統計以利查證。")

    # 依年份由舊到新排序，限制輸出筆數保持報告聚焦
    outdated_items.sort(key=lambda x: (x.year, x.source))

    # 可選 LLM 深度補充摘要
    llm_summary: str | None = None
    if adapter is not None and doc_texts:
        try:
            brief_topics = "、".join(covered_topics[:8]) or "未命名教材"
            prompt = (
                f"你是一位資深課程設計師。資料夾共有 {len(doc_texts)} 份教材，主題涵蓋：{brief_topics}。\n"
                f"偵測到 {len(outdated_items)} 筆超過 3 年的舊年份、{len(sensitive_flags)} 筆文化／信仰提醒、"
                f"{len(unclear_sources)} 份來源不明檔案。\n"
                "請用 2–3 句繁體中文給老師一份精簡的教學教材健檢建議。"
            )
            resp = adapter.generate_text(prompt, temperature=0.3, max_tokens=220)
            llm_summary = resp.text.strip()
        except Exception:
            llm_summary = None

    return DataAuditReport(
        workspace=ws_str,
        reference_year=ref_year,
        total_documents=len(doc_texts),
        total_chunks=len(chunks),
        covered_topics=covered_topics[:12],
        missing_topics=missing_topics,
        outdated_data=outdated_items[:20],
        sensitive_topics=sensitive_flags,
        unclear_sources=unclear_sources,
        llm_summary=llm_summary,
    )
