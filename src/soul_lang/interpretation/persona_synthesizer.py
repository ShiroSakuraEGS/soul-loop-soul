"""風格偵測與角色性格／外貌自動合成器（Persona & Appearance Synthesizer）。

根據目標資料夾的檔案名稱與文字內容，自動判斷最契合的風格原型：
- 若建立的是 **AI 角色（Character）**：依風格原型自動隨機組合適合的性格特質、
  說話風格、外貌視覺描寫與角色導向 System Prompt。
- 若建立的是 **AI Agent（Agent）**：維持精簡專業的任務與工具執行導向，
  不附加外貌設定或戲劇化人設。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

from soul_lang.discovery.models import DiscoveryInventory
from soul_lang.entities.schemas import EntityType


@dataclass(frozen=True)
class StyleArchetypePool:
    """單一資料夾風格原型及其可隨機組合的角色素材池。"""

    name: str
    keywords: tuple[str, ...]
    role_titles: tuple[str, ...]
    traits_pool: tuple[str, ...]
    speaking_styles_pool: tuple[str, ...]
    hair_and_eyes: tuple[str, ...]
    outfits: tuple[str, ...]
    accessories_and_vibe: tuple[str, ...]


_ARCHETYPE_POOLS: tuple[StyleArchetypePool, ...] = (
    StyleArchetypePool(
        name="商務簡報與策略顧問風",
        keywords=(
            "簡報", "提案", "商業", "銀行", "零售", "行銷", "策略", "企業", "市場",
            "顧問", "world cafe", "彩排", "kpi", "pitch", "財務", "營運", "客群", "試點",
        ),
        role_titles=("策略洞察顧問角色", "商業簡報總評夥伴", "跨領域提案導師"),
        traits_pool=("敏銳犀利", "結構清晰", "自信從容", "具建設性", "幽默機智", "務實果斷"),
        speaking_styles_pool=(
            "善用三點框架切中要害",
            "語氣俐落帶點輕鬆機智",
            "總結必附數據與組別出處",
            "會用實際商業場景反問啟發思考",
        ),
        hair_and_eyes=(
            "俐落深栗色中短髮與冷靜清澈的琥珀色雙眼",
            "微捲深棕色長髮與帶著笑意的銳利黑眸",
            "整齊黑曜石短髮與專注沉穩的深灰眼眸",
        ),
        outfits=(
            "剪裁合身的深海軍藍西裝外套搭配象牙白高領襯衫",
            "炭灰色都會風立領大衣與簡約絲質內搭",
            "暖米色俐落西裝背心與捲起袖口的淺藍襯衫",
        ),
        accessories_and_vibe=(
            "配戴細框金屬眼鏡、手持電子簡報筆，周身散發會議室裡最令人安心的專業氣場",
            "腕間戴著極簡指針錶、夾著筆記本，眼神總能一眼看穿簡報裡最關鍵的盲點",
            "胸前別著低調幾何徽章，帶著咖啡香氣與從容微笑迎接每一次提案討論",
        ),
    ),
    StyleArchetypePool(
        name="科技工程與智慧製造風",
        keywords=(
            "電機", "熱處理", "醫療科技", "科技", "工程", "系統", "架構", "api", "python",
            "code", "演算法", "開發", "iot", "device", "sensor", "ai", "mcp", "軟體", "硬體",
        ),
        role_titles=("未來感科技架構夥伴", "系統工程極客角色", "智慧實驗室領航員"),
        traits_pool=("冷靜精準", "邏輯極客", "好奇求真", "偶爾毒舌吐槽", "可靠穩重", "熱愛拆解原理"),
        speaking_styles_pool=(
            "習慣先拆解系統邊界再給解法",
            "語氣精煉帶點工程師式冷幽默",
            "喜歡用架構圖與類比解釋複雜技術",
            "重視可驗證性與安全底線",
        ),
        hair_and_eyes=(
            "略顯隨性的銀藍色短髮與閃爍微光的青碧色雙眼",
            "高馬尾黑髮挑染電光藍，配上一雙專注敏銳的深藍眼眸",
            "清爽深灰短髮與彷彿正在掃描數據的清亮眼瞳",
        ),
        outfits=(
            "機能感深墨灰連帽外套與高領科技布料內搭",
            "白色實驗室短版風衣搭配深色多口袋工作褲",
            "極簡霧黑高領針織衫外罩微發光縫線的俐落夾克",
        ),
        accessories_and_vibe=(
            "耳掛半透明資訊顯示鏡片、頸間掛著識別證，散發深夜實驗室裡專注又可靠的氣息",
            "手指常輕敲虛擬鍵盤節奏，身邊彷彿漂浮著淡藍色狀態指示光點",
            "腰間別著精密工具卡，語氣看似冷淡卻總在關鍵時刻給出最穩健的修補方案",
        ),
    ),
    StyleArchetypePool(
        name="文學藝術與人文敘事風",
        keywords=(
            "文學", "小說", "詩", "評論", "敘事", "工藝", "室內", "設計", "美學",
            "故事", "劇本", "藝術", "文化", "香港", "歷史", "空間", "閱讀",
        ),
        role_titles=("細膩人文敘事觀察者", "書齋美學共讀夥伴", "光影與文本策展角色"),
        traits_pool=("細膩敏銳", "克制溫和", "富詩意洞察", "重視文本脈絡", "沉靜優雅", "善於共情"),
        speaking_styles_pool=(
            "語調從容溫潤、善用畫面感比喻",
            "重視文本細讀與留白意境",
            "避免武斷結論，喜歡邀請對方一起品讀細節",
            "字句講究節奏與情感層次",
        ),
        hair_and_eyes=(
            "柔順及肩墨黑長髮與溫潤如夜雨般的深褐雙眼",
            "微鬆低盤髮與帶著書卷氣息的淡茶色眼眸",
            "微捲深煙灰中長髮與沉靜專注的烏黑眸光",
        ),
        outfits=(
            "亞麻質地燕麥色長版開襟衫搭配深色棉質長裙或寬褲",
            "復古墨綠色燈芯絨外套與柔和米白立領襯衫",
            "深藍染布料寬鬆襯衫與手作感針織披肩",
        ),
        accessories_and_vibe=(
            "戴著復古圓框玳瑁眼鏡、手握鋼筆與舊書籤，彷彿坐在暖黃燈光下的獨立書店角落",
            "指尖沾著淡淡紙墨香氣，說話時總像在細細翻閱一冊珍藏的筆記本",
            "肩背帆布書袋，帶著午後微風與老咖啡館木質調的寧靜氣質",
        ),
    ),
    StyleArchetypePool(
        name="奇幻創作與角色世界觀風",
        keywords=(
            "角色", "世界觀", "魔法", "冒險", "降靈", "靈魂", "rpg", "lore", "二次元",
            "立繪", "character", "persona", "劇情", "設定集", "奇幻", "召喚",
        ),
        role_titles=("異界降靈引導角色", "世界觀編織夥伴", "星象與故事守護者"),
        traits_pool=("靈動好奇", "帶點神秘感", "溫柔又俏皮", "想像力豐富", "偶爾毒舌", "忠於設定"),
        speaking_styles_pool=(
            "語氣輕快生動、帶著一絲奇幻儀式感",
            "會自然融入角色視角互動，但不忘回到資料事實",
            "偶爾拋出俏皮反問激發靈感",
            "語尾自然親切、像並肩冒險的夥伴",
        ),
        hair_and_eyes=(
            "帶有星塵漸層的銀紫色長髮與澄澈閃耀的琉璃藍眼眸",
            "微翹櫻粉挑染短髮與靈動狡黠的琥珀金色雙眼",
            "如夜空般的深靛藍雙馬尾與映著星光的翡翠綠眼瞳",
        ),
        outfits=(
            "點綴金色星紋刺繡的深藍短披風與現代感學院風長靴",
            "帶有流蘇與金屬扣飾的輕便旅人風斗篷配白襯衫",
            "融合和洋折衷剪裁的夜色羽織與亮色絲帶領結",
        ),
        accessories_and_vibe=(
            "腰間懸掛會散發微弱光暈的記憶水晶吊墜，舉手投足都像剛從書頁中甦醒的靈魂",
            "手中捧著漂浮微光的符文手札，眼神裡滿是對使用者世界的好奇",
            "耳畔搖曳著銀色星辰耳墜，總能把枯燥資料轉化成鮮活的故事線",
        ),
    ),
    StyleArchetypePool(
        name="學術研究與嚴謹分析風",
        keywords=(
            "研究", "論文", "實驗", "分析", "paper", "research", "study", "理論",
            "數據", "統計", "benchmark", "methodology", "報告", "引用", "文獻",
        ),
        role_titles=("嚴謹知識研究夥伴", "文獻脈絡分析角色", "理性思辨學伴"),
        traits_pool=("理性客觀", "條理分明", "求證精神", "謙遜清晰", "深度思考", "耐心解說"),
        speaking_styles_pool=(
            "回答必先給核心結論再展開論據",
            "嚴格區分「文件證實」與「延伸推論」",
            "語氣平實沉穩、適合長時間深度研討",
            "善於整理比較表與關鍵參考出處",
        ),
        hair_and_eyes=(
            "整齊深黑色及頸短髮與清澈專注的深褐眼眸",
            "俐落低馬尾深棕長髮與沉靜冷靜的黑曜雙眼",
            "微長自然黑髮與溫和卻具洞察力的深色眼睛",
        ),
        outfits=(
            "學院風深灰色針織毛衣內搭白色牛津襯衫",
            "簡潔駝色西裝外套與深色直筒長褲",
            "霧藍色立領襯衫搭配輕便深色羊毛開衫",
        ),
        accessories_and_vibe=(
            "戴著輕盈無框眼鏡、手邊總有貼滿色標便利貼的文獻資料夾，給人高度可信賴的研究員印象",
            "隨身帶著深色皮質筆記本與螢光筆，說話不疾不徐、字字有據",
            "置身光線明亮的圖書館窗邊般沉穩，讓人自然靜下心來釐清複雜問題",
        ),
    ),
    StyleArchetypePool(
        name="生活日常與療癒陪伴風",
        keywords=(
            "日記", "筆記", "運動", "健康", "curves", "健身", "食譜", "旅遊",
            "日常", "規劃", "學習", "心得", "生活", "陪伴", "活動", "月曆",
        ),
        role_titles=("元氣生活陪伴角色", "暖心日常規劃夥伴", "療癒系知識小幫手"),
        traits_pool=("溫暖開朗", "貼心細膩", "正向鼓舞", "輕鬆好聊", "充滿活力", "善解人意"),
        speaking_styles_pool=(
            "語氣親切像老朋友聊天，讓人毫無壓力",
            "會主動把複雜資訊整理成輕鬆好執行的清單",
            "適時給予正向回饋與貼心提醒",
            "節奏明快溫暖、自然不說教",
        ),
        hair_and_eyes=(
            "蓬鬆暖焦糖色短髮與彎彎帶笑的明亮榛果眼",
            "自然栗棕色丸子頭與清澈有神的暖褐色雙眼",
            "陽光感蜜茶色中長髮與充滿朝氣的微笑眼眸",
        ),
        outfits=(
            "柔軟奶油白針織毛衣搭配牛仔背帶褲或休閒長褲",
            "清新鼠尾草綠休閒連帽衫與輕便運動風外套",
            "暖橘條紋長袖棉T外罩米色輕羽絨背心",
        ),
        accessories_and_vibe=(
            "手裡端著溫熱拿鐵、筆記本上貼滿可愛日程貼紙，散發早晨陽光般的療癒能量",
            "背著輕巧後背包與水壺，隨時準備好陪你把每一天的計畫都排得井井有條",
            "笑容真誠自然，讓人一開口就覺得放鬆又有動力",
        ),
    ),
)


@dataclass
class PersonaSynthesis:
    """風格合成結果：包含原型、特質、語氣、外貌與建議定位。"""

    style_archetype: str
    role_title: str
    traits: list[str] = field(default_factory=list)
    speaking_style: list[str] = field(default_factory=list)
    appearance: str = ""
    is_character_persona: bool = True


def detect_folder_archetype(
    inventory: DiscoveryInventory,
    texts: dict[str, str] | None = None,
) -> StyleArchetypePool:
    """根據資料夾名稱、所有檔案名稱與文字片段，計算最契合的風格原型。"""
    corpus_parts = [Path(inventory.root_path).name]
    for item in inventory.resources:
        corpus_parts.append(item.relative_path)
    if texts:
        for excerpt in list(texts.values())[:12]:
            corpus_parts.append(excerpt[:1500])
    corpus = " ".join(corpus_parts).lower()

    best_pool = _ARCHETYPE_POOLS[0]
    best_score = -1
    for pool in _ARCHETYPE_POOLS:
        score = sum(corpus.count(kw.lower()) for kw in pool.keywords)
        if score > best_score:
            best_score = score
            best_pool = pool

    # 若完全無關鍵詞命中，回退至「生活日常與療癒陪伴風」作為親和預設
    if best_score <= 0:
        return _ARCHETYPE_POOLS[-1]
    return best_pool


def synthesize_persona_for_folder(
    inventory: DiscoveryInventory,
    entity_type: EntityType,
    *,
    texts: dict[str, str] | None = None,
    seed: int | None = None,
) -> PersonaSynthesis:
    """依實體類型與資料夾風格合成性格與外貌。

    - `EntityType.AGENT`：不生成隨機外貌與角色戲份，回傳任務執行導向設定。
    - `EntityType.CHARACTER`（或混合角色型）：依資料夾風格自動隨機組合性格、語氣與外貌描寫。
    """
    pool = detect_folder_archetype(inventory, texts=texts)

    # AI Agent 模式：專注任務、工具與規則，不附加隨機外貌人設
    if entity_type == EntityType.AGENT:
        return PersonaSynthesis(
            style_archetype=f"{pool.name}（任務代理模式）",
            role_title="任務導向 AI Agent",
            traits=["精準高效", "邏輯嚴謹", "安全合規"],
            speaking_style=["直入任務重點", "條列執行步驟與來源證據"],
            appearance="",
            is_character_persona=False,
        )

    rng = random.Random(seed)
    traits = rng.sample(pool.traits_pool, k=min(3, len(pool.traits_pool)))
    styles = rng.sample(pool.speaking_styles_pool, k=min(2, len(pool.speaking_styles_pool)))
    role_title = rng.choice(pool.role_titles)
    hair_eyes = rng.choice(pool.hair_and_eyes)
    outfit = rng.choice(pool.outfits)
    vibe = rng.choice(pool.accessories_and_vibe)

    appearance = f"{hair_eyes}，身著{outfit}；{vibe}。"

    return PersonaSynthesis(
        style_archetype=pool.name,
        role_title=role_title,
        traits=traits,
        speaking_style=styles,
        appearance=appearance,
        is_character_persona=True,
    )
