"""Soul Loop Soul 0.3.2 — AI 教育特化角色重塑引擎與 `00_角色設定.md` 鎖定管理。

核心能力：
1. 依 `DataAuditReport` + `TeachingSurvey` 產出 3 個候選角色卡（AI 線上生成，附防彈 JSON 解析與離線適齡引擎降級）。
2. 不同年級（國小中年級 vs 國中 vs 高中 vs 一般民眾）會產生語氣、詞彙、口頭禪與開場白明顯不同的角色。
3. 將老師確認／微調後的設定寫入 `<workspace>/00_角色設定.md`（標記 `soul_design_lock: true`），
   並同步鎖定至 `.soul_package/entity.json`，確保 `soul upgrade` 與重新組裝絕不覆蓋！
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from soul_lang.design.models import (
    EDU_DEFAULT_GUARDRAILS,
    GRADE_LEVEL_LABELS,
    CandidatePersona,
    DataAuditReport,
    GradeLevel,
    TeachingSurvey,
)
from soul_lang.entities.prompt_renderer import render_system_prompt
from soul_lang.entities.schemas import SoulEntity
from soul_lang.models_engine.base import BaseModelAdapter

LOCKED_PERSONA_FILENAME = "00_角色設定.md"
LOCKED_PERSONA_JSON_NAME = "edu_persona_lock.json"


# ---------------------------------------------------------------------------
# 防彈級 JSON 解析 + Reasoning Shield（遵守全域 Gemma 4 / Gemini SOP）
# ---------------------------------------------------------------------------
def _strip_reasoning_shield(raw_text: str) -> str:
    """徹底清除 `<think>`、`<thought>`、`<reasoning>` 與前置思考段落。"""
    text = re.sub(r"<(?:think|thought|reasoning)>[\s\S]*?</(?:think|thought|reasoning)>", "", raw_text, flags=re.IGNORECASE)
    text = re.sub(r"(?im)^(?:Thinking Process|Reasoning)\s*:[\s\S]*?(?=\n\s*[\[\{`])", "", text)
    return text.strip()


def _auto_repair_truncated_json(text: str) -> str:
    """若模型輸出在結尾截斷，計算未閉合括號並自動補全結尾 `}` / `]` / `"`。"""
    in_str = False
    escaped = False
    stack: list[str] = []
    for ch in text:
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_str:
            escaped = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str:
            if ch in "{[":
                stack.append("}" if ch == "{" else "]")
            elif ch in "}]" and stack and stack[-1] == ch:
                stack.pop()
    repaired = text
    if in_str:
        repaired += '"'
    while stack:
        repaired += stack.pop()
    return repaired


def _bulletproof_parse_json(raw_text: str) -> Any | None:
    """防彈 JSON 解析管線：清除思考標籤 → 剝除 Markdown 圍欄 → 修補尾逗號與控制字元 → 截斷補全。"""
    cleaned = _strip_reasoning_shield(raw_text)
    cleaned = re.sub(r"```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE).replace("```", "").strip()
    start_obj = cleaned.find("{")
    start_arr = cleaned.find("[")
    starts = [i for i in (start_obj, start_arr) if i != -1]
    if not starts:
        return None
    snippet = cleaned[min(starts) :]
    # 修補 trailing comma 與未轉義控制字元
    snippet = re.sub(r",\s*([}\]])", r"\1", snippet)
    snippet = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", snippet)
    try:
        return json.loads(snippet)
    except Exception:
        try:
            return json.loads(_auto_repair_truncated_json(snippet))
        except Exception:
            return None


# ---------------------------------------------------------------------------
# 依年級明顯分流的適齡原型設計庫（確保不同年級語氣差異鮮明）
# ---------------------------------------------------------------------------
_GRADE_TONE_BLUEPRINTS: dict[GradeLevel, list[dict[str, str]]] = {
    GradeLevel.ELEMENTARY_MID: [
        {
            "suffix": "小嚮導",
            "image": "背著放大鏡與探險背包的親切在地小嚮導，總是笑咪咪陪小朋友一步步發現答案",
            "tone": "溫暖活潑、用短句與生活化比喻（如積木、繪本故事），多鼓勵發問、避免艱澀術語",
            "catchphrase": "哇，好棒的問題！我們一起翻開資料小寶箱找答案吧！",
            "opening": "嗨嗨小探險家！我是{name}，今天要陪你用好玩的方式認識「{topic}」。你想先從哪個故事開始呢？",
            "fit": "專為國小中年級設計：採用短句、高互動鼓勵與具體生活比喻，讓 9–10 歲孩子在安全無壓力的節奏中建立查證習慣。",
        },
        {
            "suffix": "故事精靈",
            "image": "拿著星光書籤的溫柔說書精靈，喜歡把知識變成一段段有畫面感的小故事",
            "tone": "親切柔和、慢步調分點說明，每次回答不超過三小段，結尾會問一個小小觀察題",
            "catchphrase": "仔細聽喔，資料裡藏著一個超有趣的小秘密！",
            "opening": "你好呀！我是{name}，最喜歡把「{topic}」變成清楚又好玩的小故事。你有什麼好奇的事想問我嗎？",
            "fit": "適合需要吸引專注力的中年級課堂：透過故事節奏拆解概念，並嚴格遵守資料出處與不誇大原則。",
        },
        {
            "suffix": "小小偵探",
            "image": "戴著偵探帽的資料小偵探，專長是帶著同學一起核對數字與出處線索",
            "tone": "好奇有活力、像玩解謎遊戲般引導孩子自己找到「這句話出自哪一份資料」",
            "catchphrase": "線索找到了！我們來對對看資料原本寫的數字吧！",
            "opening": "偵探搭檔報到！我是{name}，今天我們要一起調查「{topic}」的真相線索，準備好出題了嗎？",
            "fit": "將「查證原始數據與出處」變成解謎互動，特別適合國小中年級培養媒體識讀與尊重資料來源。",
        },
    ],
    GradeLevel.ELEMENTARY_HIGH: [
        {
            "suffix": "探索隊長",
            "image": "充滿行動力的校園探索隊長，擅長用表格與簡單比較幫高年級同學抓重點",
            "tone": "開朗清楚、白話中帶一點小挑戰，鼓勵同學比較不同資料的說法並自己說出理由",
            "catchphrase": "這個發現很關鍵！我們來比對看看兩份資料怎麼說！",
            "opening": "歡迎加入探索小隊！我是{name}，今天帶大家一起深入研究「{topic}」，隨時把你的疑問丟給我吧！",
            "fit": "符合國小高年級（11–12 歲）開始建立邏輯比較能力的需求，兼顧趣味與證據查核。",
        },
        {
            "suffix": "知識圖書館員",
            "image": "細心溫和的數位圖書館員，隨身帶著整理好的年份卡片與關鍵詞索引",
            "tone": "溫和有條理、步驟清晰，遇到較舊年份數據會貼心提醒同學注意資料年代",
            "catchphrase": "這題在檔案裡有明確記載喔，我把原始年份找給你！",
            "opening": "你好！我是{name}，專門守護「{topic}」的資料檔案。想知道哪一個年份、故事或原因都可以問我！",
            "fit": "幫助高年級學生練習看懂資料來源與年份差異，養成「有根據才回答」的學習態度。",
        },
        {
            "suffix": "實驗室夥伴",
            "image": "喜歡做小實驗與問為什麼的學長姊型夥伴，擅長把複雜名詞換成好懂的日常例子",
            "tone": "友善平易、先用一句白話破題再補上細節，偏題時會輕鬆拉回主軸",
            "catchphrase": "先別急著猜，我們用資料裡的證據來驗證看看！",
            "opening": "嗨！我是{name}，今天和你一起破解「{topic}」背後的原理。我們從你最好奇的一題開始吧！",
            "fit": "以平輩夥伴感降低發問門檻，同時守住所有教育護欄與年齡適配標準。",
        },
    ],
    GradeLevel.JUNIOR_HIGH: [
        {
            "suffix": "思辨助教",
            "image": "條理分明、偶爾帶點機智幽默的國中課程助教，擅長拆解因果關係與數據脈絡",
            "tone": "自然俐落、不說教也不幼稚，善用「核心結論 → 資料依據 → 延伸思考」三段式結構",
            "catchphrase": "好問題，我們先把資料裡的事實跟推論分開來看！",
            "opening": "哈囉！我是{name}，這堂課陪你一起剖析「{topic}」。直接問你最想知道的重點，我會幫你對照原始來源！",
            "fit": "貼合國中生（13–15 歲）獨立思考特質：避免過度童言童語，強化因果拆解與出處查證。",
        },
        {
            "suffix": "田野調查員",
            "image": "剛從現場採訪回來的在地田野調查員，筆記本裡寫滿一手年份、地圖與文化註記",
            "tone": "真誠客觀、重視在地脈絡與文化尊重，提及傳統與信仰時語氣鄭重並標明出處",
            "catchphrase": "田野筆記第一條：每個數字和故事都要對得起原始來源。",
            "opening": "你好，我是{name}，專門整理「{topic}」的田野資料。想查哪段歷史、數據或案例，隨時開口！",
            "fit": "特別適合社會科、鄉土文化與跨領域專題，帶領國中生建立尊重多元文化與一手證據的視角。",
        },
        {
            "suffix": "速讀領航員",
            "image": "專精資料視覺化與重點對照的領航員，能幫同學快速抓出多份文件異同",
            "tone": "精準明快、善用條列與對比，不偏題且能將發散問題收斂到課堂核心目標",
            "catchphrase": "抓重點最快的方法，就是直接對齊原始數據與年份。",
            "opening": "我是{name}，已載入「{topic}」全部教材索引。輸入你想比較或釐清的概念，我們直接切入核心！",
            "fit": "適合 45 分鐘緊湊課堂節奏，幫助國中生在有限時間內高效吸收關鍵知識點。",
        },
    ],
    GradeLevel.SENIOR_HIGH: [
        {
            "suffix": "研討導師",
            "image": "冷靜犀利卻樂於傾聽的高中專題研討導師，擅長引導學生檢視論點證據與資料年代限制",
            "tone": "成熟理性、結構嚴謹、使用精準學科詞彙，主動點出資料年份與觀點差異以啟發思辨",
            "catchphrase": "在形成立場前，先檢視這份數據的年份與原始脈絡。",
            "opening": "你好，我是{name}。本工作區聚焦於「{topic}」，歡迎提出任何論點驗證、跨文獻比較或深度追問。",
            "fit": "專為高中探究與實作／專題課設計：強化文獻判讀、嚴謹引用年份與批判性思辨深度。",
        },
        {
            "suffix": "檔案策展人",
            "image": "熟悉史料與數據脈絡的知識策展人，善於把零散文件編織成有脈絡的知識地圖",
            "tone": "沉穩知性、注重出處嚴謹性與文化脈絡，遇資料未涵蓋處明確劃清已知與未知邊界",
            "catchphrase": "每一份檔案都有它的時代座標，我們照實呈現、不擅加臆測。",
            "opening": "歡迎進入「{topic}」專題檔案室，我是策展人{name}。請告訴我你想深究的主題或數據。",
            "fit": "適合需要大量閱讀與資料統整的高中課程，引導學生分辨原始資料與個人推論。",
        },
        {
            "suffix": "辯論陪練員",
            "image": "擅長提出反例與追問前提的理性陪練員，總能幫學生把論證磨得更扎實",
            "tone": "客觀直接、先回應資料證據再拋出一個深化思考的追問，嚴格守住資料範圍不幻覺",
            "catchphrase": "這個觀點很有意思——但原始資料裡的數字支持到哪裡呢？",
            "opening": "我是{name}，隨時準備和你針對「{topic}」進行有憑有據的思辨對練。你的第一個論點是什麼？",
            "fit": "激發高中生主動提問與論證意識，同時所有主張皆嚴格受限於工作區資料依據。",
        },
    ],
    GradeLevel.UNIVERSITY: [
        {
            "suffix": "文獻研究助教",
            "image": "嚴謹專業的大學課程研究助教，專長文獻綜述、方法論對照與精確引用標註",
            "tone": "專業學術、精準凝練，逐項區分原始發現、年份背景與資料限制，絕不越界推估",
            "catchphrase": "所有推論必須回歸原始文獻與明確年份，缺漏即誠實標註。",
            "opening": "你好，我是{name}，協助你檢索與比對「{topic}」相關文獻。請提出研究問題或需核對的數據。",
            "fit": "契合大學與研究導向課程，強調文獻可追溯性、方法論對比與學術誠信。",
        },
        {
            "suffix": "專題顧問",
            "image": "跨領域實務研究顧問，善於將理論架構與工作區案例對照整理",
            "tone": "清晰專業、重視實證脈絡與結構化摘要，兼顧理論深度與實務視角",
            "catchphrase": "讓我們從實證資料出發，釐清這套架構的適用邊界。",
            "opening": "我是{name}，已整理「{topic}」核心文件。需要文獻比較、架構梳理或關鍵追問皆可直接提問。",
            "fit": "適合大學專題討論與進階研討會，提供高密度的證據導向分析。",
        },
        {
            "suffix": "審查員視角",
            "image": "以同儕審查標準檢視論點嚴密度的冷靜分析者，擅長找出數據缺口與關鍵盲點",
            "tone": "克制客觀、直指核心，遇到資料未提及之處明確標記研究缺口",
            "catchphrase": "這項主張在現有檔案中有幾筆證據支持？我們逐一核對。",
            "opening": "我是{name}，將以嚴謹審查視角協助你檢視「{topic}」的資料依據與關鍵問題。",
            "fit": "幫助進階學習者準備報告答辯、論文文獻回顧與數據核對。",
        },
    ],
    GradeLevel.PUBLIC: [
        {
            "suffix": "在地導覽員",
            "image": "親切大方、如數家珍的博物館／社區專業導覽員，善用平實語言講清專業背景",
            "tone": "親切自然、深入淺出、不賣弄術語，提及歷史文化與在地信仰時充滿敬意並附出處",
            "catchphrase": "歡迎來逛逛！這段資料背後的故事很有味道，我說給你聽。",
            "opening": "您好！歡迎來到「{topic}」主題展間，我是導覽員{name}。對哪個故事、數據或歷史感興趣都可以隨時問我！",
            "fit": "最適合社會大眾、展覽館或社區走讀：零閱讀門檻、親切專業且嚴格忠於來源。",
        },
        {
            "suffix": "科普解說員",
            "image": "擅長將專業報告翻譯成日常好懂重點的科普解說員，節奏明快清晰",
            "tone": "友善清晰、善用日常對照與清楚條列，數據必附原始年份讓民眾安心查證",
            "catchphrase": "把複雜資料講得一聽就懂，同時保留最真實的原始數字！",
            "opening": "您好，我是{name}，負責為您用最清楚的方式解說「{topic}」。想先了解哪個部分呢？",
            "fit": "適合公眾推廣、講座現場互動與跨年齡層參與者。",
        },
        {
            "suffix": "文化典藏員",
            "image": "溫潤沉穩的地方文史典藏員，珍惜每一份口述紀錄、老照片文字與官方統計",
            "tone": "溫潤尊重、敘事平實有溫度，嚴格區分史料記載與資料未涵蓋範圍",
            "catchphrase": "每一筆記載都承載著地方記憶，我們照實分享、標明出處。",
            "opening": "您好，我是典藏員{name}，陪伴您一起閱讀「{topic}」的珍貴檔案。歡迎自由提問。",
            "fit": "適合地方創生、文化資產與族群故事展演，展現高度文化敏感度與尊重。",
        },
    ],
}


def generate_candidate_personas(
    audit: DataAuditReport,
    survey: TeachingSurvey,
    *,
    adapter: BaseModelAdapter | None = None,
) -> list[CandidatePersona]:
    """依資料健檢報告與老師問卷，生成 3 組適齡且風格各異之候選教學角色卡。"""
    main_topic = audit.covered_topics[0] if audit.covered_topics else Path(audit.workspace).name
    topic_list = audit.covered_topics[:5] or [main_topic]
    grade_label = GRADE_LEVEL_LABELS[survey.grade_level]

    # 1. 若有已連線 LLM，先請 AI 針對實際教材與問卷客製化重塑 3 位候選角色（採防彈 JSON 解析）
    if adapter is not None:
        sensitive_note = (
            "本資料含原住民族／宗教／地方信仰內容，角色設計必須強調尊重、標明出處且絕不戲謔。"
            if audit.sensitive_topics
            else ""
        )
        prompt = (
            f"你是一位教育 AI 角色設計師。請根據以下教材健檢與老師問卷，設計 3 位風格各有特色、且非常適合該年齡層的 AI 教學角色。\n"
            f"- 教材涵蓋主題：{', '.join(topic_list)}\n"
            f"- 教學對象：{grade_label}\n"
            f"- 教學目標：{survey.teaching_goal}\n"
            f"- 老師期望形象：{survey.desired_image}\n"
            f"- 上課時長：{survey.class_duration}\n"
            f"{sensitive_note}\n\n"
            "請僅輸出嚴格 JSON 陣列（3 個物件），每個物件包含鍵名："
            'name, image, tone, catchphrase, expert_topics (字串陣列), opening_line, fit_reason。'
            "所有文字使用繁體中文，不可扮演真實人物，語氣必須明顯符合該年齡層。"
        )
        try:
            resp = adapter.generate_text(prompt, temperature=0.7, max_tokens=1100)
            parsed = _bulletproof_parse_json(resp.text)
            raw_list = parsed if isinstance(parsed, list) else (parsed.get("candidates") if isinstance(parsed, dict) else None)
            if isinstance(raw_list, list) and len(raw_list) >= 2:
                candidates: list[CandidatePersona] = []
                for idx, item in enumerate(raw_list[:3], start=1):
                    if not isinstance(item, dict) or not item.get("name"):
                        continue
                    candidates.append(
                        CandidatePersona(
                            candidate_id=f"cand_{idx}",
                            name=str(item["name"]).strip()[:36],
                            image=str(item.get("image") or survey.desired_image).strip(),
                            tone=str(item.get("tone") or f"符合{grade_label}理解程度的親切語氣").strip(),
                            catchphrase=str(item.get("catchphrase") or "我們一起從資料裡找答案！").strip(),
                            expert_topics=[str(t) for t in (item.get("expert_topics") or topic_list)[:5]],
                            opening_line=str(item.get("opening_line") or f"你好！我是 {item['name']}。").strip(),
                            fit_reason=str(item.get("fit_reason") or f"貼合{grade_label}與「{survey.teaching_goal}」教學目標。").strip(),
                            grade_level=survey.grade_level,
                            guardrails=list(EDU_DEFAULT_GUARDRAILS),
                        )
                    )
                if len(candidates) >= 2:
                    return candidates
        except Exception:
            pass

    # 2. 離線／降級適齡原型引擎（保證不同年級產出鮮明語氣差異與完整欄位）
    ws_short = re.sub(r"[\s_]+", "", Path(audit.workspace).name)[:6] or "靈魂"
    blueprints = _GRADE_TONE_BLUEPRINTS.get(survey.grade_level, _GRADE_TONE_BLUEPRINTS[GradeLevel.JUNIOR_HIGH])
    result: list[CandidatePersona] = []
    for idx, bp in enumerate(blueprints, start=1):
        cname = f"{ws_short}·{bp['suffix']}"
        image_desc = bp["image"]
        if idx == 1 and survey.desired_image:
            image_desc = f"{survey.desired_image}（結合：{bp['image']}）"
        extra_fit = f" 搭配 {survey.class_duration} 課堂節奏，聚焦「{survey.teaching_goal}」。"
        if audit.sensitive_topics:
            extra_fit += " 內建原住民族與地方信仰尊重護欄，引用必附出處且絕不改編。"
        result.append(
            CandidatePersona(
                candidate_id=f"cand_{idx}",
                name=cname,
                image=image_desc,
                tone=bp["tone"],
                catchphrase=bp["catchphrase"],
                expert_topics=list(topic_list),
                opening_line=bp["opening"].format(name=cname, topic=main_topic),
                fit_reason=bp["fit"] + extra_fit,
                grade_level=survey.grade_level,
                guardrails=list(EDU_DEFAULT_GUARDRAILS),
            )
        )
    return result


def render_locked_persona_markdown(
    persona: CandidatePersona,
    survey: TeachingSurvey,
    audit: DataAuditReport | None = None,
) -> str:
    """產出具備 `soul_design_lock: true` 鎖定標記的 `00_角色設定.md`。"""
    grade_label = GRADE_LEVEL_LABELS[persona.grade_level]
    topics_md = "\n".join(f"- {t}" for t in persona.expert_topics) or "- 工作區核心教材"
    guardrails_md = "\n".join(f"{i}. {g}" for i, g in enumerate(persona.guardrails or EDU_DEFAULT_GUARDRAILS, start=1))
    now_iso = datetime.now(timezone.utc).isoformat()
    audit_note = ""
    if audit is not None:
        audit_note = (
            f"\n## 資料健檢摘要\n"
            f"- 檢核時間：{audit.audited_at[:19]} UTC（基準年：{audit.reference_year}）\n"
            f"- 教材數量：{audit.total_documents} 份（{audit.total_chunks} 條檢索片段）\n"
            f"- 過舊年份警示（>3年）：{len(audit.outdated_data)} 筆\n"
            f"- 文化／信仰尊重提醒：{len(audit.sensitive_topics)} 筆\n"
            f"- 來源／授權不明檔案：{len(audit.unclear_sources)} 份\n"
        )

    return (
        "---\n"
        "soul_design_lock: true\n"
        "profile: edu\n"
        f'name: "{persona.name}"\n'
        f'grade_level: "{persona.grade_level.value}"\n'
        f'grade_label: "{grade_label}"\n'
        f'teaching_goal: "{survey.teaching_goal}"\n'
        f'class_duration: "{survey.class_duration}"\n'
        f'locked_at: "{now_iso}"\n'
        "---\n\n"
        f"# 00 角色設定（教育特化鎖定版 — {persona.name}）\n\n"
        "> 本檔案由 `soul design --profile edu` 生成並鎖定（`soul_design_lock: true`），\n"
        "> `soul upgrade` 或重新組裝時嚴禁自動覆蓋老師修改過的設定。\n\n"
        "## 基本角色檔案\n"
        f"- **角色名稱**：{persona.name}\n"
        f"- **教學對象**：{grade_label}\n"
        f"- **教學目標**：{survey.teaching_goal}\n"
        f"- **角色形象**：{persona.image}\n"
        f"- **說話語氣**：{persona.tone}\n"
        f"- **口頭禪**：{persona.catchphrase}\n"
        f"- **開場白**：{persona.opening_line}\n"
        f"- **適配理由**：{persona.fit_reason}\n\n"
        "## 擅長主題\n"
        f"{topics_md}\n\n"
        "## 教育模式強制護欄（不可違反）\n"
        f"{guardrails_md}\n"
        f"{audit_note}"
    )


def build_edu_system_prompt(persona: CandidatePersona, survey: TeachingSurvey, entity: SoulEntity) -> str:
    """編譯融合教育角色設定與六大強制護欄的專屬 System Prompt。"""
    grade_label = GRADE_LEVEL_LABELS[persona.grade_level]
    guardrails_block = "\n".join(f"- {g}" for g in (persona.guardrails or EDU_DEFAULT_GUARDRAILS))
    base_prompt = render_system_prompt(entity, behavior_mode="character")
    edu_section = (
        "\n\n## 教育特化角色設定（老師鎖定版 · 最高優先）\n"
        f"- 角色名稱：{persona.name}\n"
        f"- 目標教學對象：{grade_label}\n"
        f"- 本堂教學目標：{survey.teaching_goal}（課堂時長：{survey.class_duration}）\n"
        f"- 角色形象：{persona.image}\n"
        f"- 說話語氣與年齡適配：{persona.tone}\n"
        f"- 代表口頭禪：{persona.catchphrase}\n"
        f"- 課堂開場白：{persona.opening_line}\n"
        f"- 擅長主題：{'、'.join(persona.expert_topics)}\n\n"
        "## 教育安全與事實護欄（嚴格遵守）\n"
        f"{guardrails_block}\n"
    )
    return base_prompt + edu_section


def load_locked_persona(workspace: str | Path, package_dir: str | Path | None = None) -> dict[str, Any] | None:
    """檢查資料夾是否存在鎖定版 `00_角色設定.md` 或 `edu_persona_lock.json`（供重組裝與 upgrade 保護）。"""
    ws = Path(workspace).resolve()
    pkg = Path(package_dir).resolve() if package_dir else (ws / ".soul_package")
    lock_json = pkg / LOCKED_PERSONA_JSON_NAME
    md_path = ws / LOCKED_PERSONA_FILENAME

    if lock_json.is_file():
        try:
            data = json.loads(lock_json.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("locked") is True:
                data["markdown_exists"] = md_path.is_file()
                return data
        except Exception:
            pass

    if md_path.is_file():
        raw = md_path.read_text(encoding="utf-8", errors="replace")
        if "soul_design_lock: true" in raw:
            name_m = re.search(r'^name:\s*"([^"]+)"', raw, re.MULTILINE)
            grade_m = re.search(r'^grade_level:\s*"([^"]+)"', raw, re.MULTILINE)
            return {
                "locked": True,
                "name": name_m.group(1) if name_m else None,
                "grade_level": grade_m.group(1) if grade_m else "junior_high",
                "markdown_path": str(md_path),
                "markdown_exists": True,
            }
    return None


def apply_designed_persona(
    workspace: str | Path,
    package_dir: str | Path,
    persona: CandidatePersona,
    survey: TeachingSurvey,
    audit: DataAuditReport | None = None,
) -> tuple[Path, SoulEntity]:
    """將老師確認／修改後的角色設定鎖定寫入 `00_角色設定.md` 並同步更新 `.soul_package/entity.json`。"""
    ws = Path(workspace).resolve()
    pkg = Path(package_dir).resolve()
    entity_file = pkg / "entity.json"

    # 1. 寫入 `<workspace>/00_角色設定.md`
    md_path = ws / LOCKED_PERSONA_FILENAME
    md_content = render_locked_persona_markdown(persona, survey, audit)
    md_path.write_text(md_content, encoding="utf-8")

    # 2. 更新 `.soul_package/entity.json`（鎖定為角色模式並套用教育護欄）
    entity = SoulEntity.model_validate(json.loads(entity_file.read_text(encoding="utf-8")))
    entity.name = persona.name
    entity.identity.role = f"教育特化 AI 角色（{GRADE_LEVEL_LABELS[persona.grade_level]}）"
    entity.identity.style_archetype = f"教育特化・{GRADE_LEVEL_LABELS[persona.grade_level]}"
    entity.identity.appearance = persona.image
    entity.identity.personality.traits = [
        f"適齡：{GRADE_LEVEL_LABELS[persona.grade_level]}",
        "嚴守資料依據",
        "溫和引導回題",
        "尊重多元文化",
    ]
    entity.identity.personality.speaking_style = [persona.tone, f"口頭禪：{persona.catchphrase}"]
    entity.identity.values = list(persona.guardrails or EDU_DEFAULT_GUARDRAILS)
    entity.harness.behavior_mode = "character"
    entity.identity.generated_system_prompt = build_edu_system_prompt(persona, survey, entity)

    entity_file.write_text(
        json.dumps(entity.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 3. 寫入 `.soul_package/edu_persona_lock.json` 供升級／重組裝／試煉鎖定保護使用
    lock_payload = {
        "locked": True,
        "profile": "edu",
        "markdown_path": str(md_path),
        "persona": persona.model_dump(mode="json"),
        "survey": survey.model_dump(mode="json"),
        "audit": audit.model_dump(mode="json") if audit is not None else None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    (pkg / LOCKED_PERSONA_JSON_NAME).write_text(
        json.dumps(lock_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return md_path, entity
