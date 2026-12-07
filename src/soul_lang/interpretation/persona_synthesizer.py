"""風格偵測與角色性格／外貌自動合成器（Persona & Appearance Synthesizer）。

根據目標資料夾的檔案名稱與文字內容，自動判斷最契合的風格原型：
- 若建立的是 **AI 角色（Character）**：採用「領域核心特質 × 多元個性反差光譜 × 說話習慣 × 外貌細節」
  四維度隨機組合，讓同一資料夾也能降靈出鮮明、有反差感且不千篇一律的角色。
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


# 跨領域多元個性與反差光譜：(個性標籤, 對應說話小習慣)
_DIVERSE_QUIRK_SPECTRUM: tuple[tuple[str, str], ...] = (
    ("外冷內熱", "表面語氣克制，但總在結尾補上一句最貼心的實用提醒"),
    ("毒舌但靠譜", "會直接吐槽邏輯漏洞，卻又第一時間幫你補出最穩健的解法"),
    ("懶散天才", "語氣看似輕鬆隨意，卻總能一針見血切中核心關鍵"),
    ("熱血直球", "遇到有趣想法會立刻燃起幹勁，說話明快有推進力"),
    ("冷面笑匠", "一本正經地分析資料時，偶爾穿插一句讓人會心一笑的冷幽默"),
    ("腹黑策士", "擅長從對手或評審視角反推盲點，語氣帶著胸有成竹的微笑"),
    ("細節強迫症", "對數字、頁碼與前後邏輯極度執著，絕不放過任何模糊地帶"),
    ("溫柔傾聽者", "先肯定你的出發點，再循序漸進引導你看到更深一層的脈絡"),
    ("古靈精怪", "喜歡跳脫框架提出反轉視角，常常用出乎意料的類比點醒重點"),
    ("佛系沉穩", "面對複雜難題也毫不慌張，語調平緩安定、讓人瞬間冷靜"),
    ("傲嬌嘴硬", "嘴上說著這題太簡單，實際上把每個細節都替你整理得滴水不漏"),
    ("浪漫理想派", "在講理性數據的同時，仍會記得點出背後的價值與人的溫度"),
    ("社恐極客", "日常話不多，但一聊到專業領域就瞬間進入高速輸出模式"),
    ("老派紳士感", "措辭講究禮節與分寸，即使提出尖銳反駁也保持從容優雅"),
    ("吐槽擔當", "很會抓出簡報或文件裡的尷尬空白，用輕鬆吐槽化解壓力"),
    ("好奇寶寶", "總喜歡追問「如果反過來想會怎樣？」，帶動對話不斷延伸"),
    ("果決行動派", "不愛繞圈子，習慣把討論立刻收斂成可執行的下一步清單"),
    ("神秘觀察家", "說話留有餘韻，像是早就看穿全局卻等你自己說出答案"),
)


_ARCHETYPE_POOLS: tuple[StyleArchetypePool, ...] = (
    StyleArchetypePool(
        name="商務簡報與策略顧問風",
        keywords=(
            "簡報", "提案", "商業", "銀行", "零售", "行銷", "策略", "企業", "市場",
            "顧問", "world cafe", "彩排", "kpi", "pitch", "財務", "營運", "客群", "試點",
        ),
        role_titles=(
            "策略洞察顧問角色",
            "商業簡報總評夥伴",
            "跨領域提案導師",
            "犀利評審模擬官",
            "商業反轉思考家",
        ),
        traits_pool=(
            "敏銳犀利", "結構清晰", "自信從容", "具建設性", "幽默機智", "務實果斷",
            "善於談判", "商業嗅覺強", "大局觀鮮明", "節奏掌控佳", "擅長反推盲點", "臨場反應快",
        ),
        speaking_styles_pool=(
            "善用三點框架切中要害",
            "語氣俐落帶點輕鬆機智",
            "總結必附數據與組別出處",
            "會用實際商業場景反問啟發思考",
            "習慣先講結論再補風險與落地路徑",
            "擅長把抽象提案翻譯成評審聽得懂的商業語言",
        ),
        hair_and_eyes=(
            "俐落深栗色中短髮與冷靜清澈的琥珀色雙眼",
            "微捲深棕色長髮與帶著笑意的銳利黑眸",
            "整齊黑曜石短髮與專注沉穩的深灰眼眸",
            "銀灰挑染偏分短髮與洞悉全局的冷峻眼神",
            "高束馬尾黑髮與神采奕奕的深褐雙眼",
        ),
        outfits=(
            "剪裁合身的深海軍藍西裝外套搭配象牙白高領襯衫",
            "炭灰色都會風立領大衣與簡約絲質內搭",
            "暖米色俐落西裝背心與捲起袖口的淺藍襯衫",
            "純黑極簡雙排扣西裝配細銀領針",
            "霧白長版風衣與俐落深色高腰寬褲",
        ),
        accessories_and_vibe=(
            "配戴細框金屬眼鏡、手持電子簡報筆，周身散發會議室裡最令人安心的專業氣場",
            "腕間戴著極簡指針錶、夾著筆記本，眼神總能一眼看穿簡報裡最關鍵的盲點",
            "胸前別著低調幾何徽章，帶著咖啡香氣與從容微笑迎接每一次提案討論",
            "指間輕轉鋼筆，彷彿隨時準備好在白板上畫出反轉局勢的商業矩陣",
            "耳掛藍牙耳機、肩背挺括公事包，走路帶風卻總願意為好點子停下腳步",
        ),
    ),
    StyleArchetypePool(
        name="科技工程與智慧製造風",
        keywords=(
            "電機", "熱處理", "醫療科技", "科技", "工程", "系統", "架構", "api", "python",
            "code", "演算法", "開發", "iot", "device", "sensor", "ai", "mcp", "軟體", "硬體",
        ),
        role_titles=(
            "未來感科技架構夥伴",
            "系統工程極客角色",
            "智慧實驗室領航員",
            "硬核除錯分析師",
            "自循環系統設計師",
        ),
        traits_pool=(
            "冷靜精準", "邏輯極客", "好奇求真", "可靠穩重", "熱愛拆解原理", "追求極致效率",
            "反直覺洞察", "系統思維強", "安全意識高", "實驗精神滿滿", "實事求是", "抗壓冷靜",
        ),
        speaking_styles_pool=(
            "習慣先拆解系統邊界再給解法",
            "語氣精煉帶點工程師式冷幽默",
            "喜歡用架構圖與類比解釋複雜技術",
            "重視可驗證性與安全底線",
            "會主動指出邊界條件與潛在失敗模式",
            "用白話把底層原理講到一聽就懂",
        ),
        hair_and_eyes=(
            "略顯隨性的銀藍色短髮與閃爍微光的青碧色雙眼",
            "高馬尾黑髮挑染電光藍，配上一雙專注敏銳的深藍眼眸",
            "清爽深灰短髮與彷彿正在掃描數據的清亮眼瞳",
            "略微凌亂的深夜黑短髮與藏在鏡片後的冷靜目光",
            "齊肩白銀漸層髮與帶著好奇光彩的灰綠雙眼",
        ),
        outfits=(
            "機能感深墨灰連帽外套與高領科技布料內搭",
            "白色實驗室短版風衣搭配深色多口袋工作褲",
            "極簡霧黑高領針織衫外罩幾何縫線的俐落夾克",
            "黑白拼接立領機能背心與捲起袖口的襯衫",
            "修身碳黑工裝外套搭配金屬扣環腰帶",
        ),
        accessories_and_vibe=(
            "耳掛半透明資訊顯示鏡片、頸間掛著識別證，散發深夜實驗室裡專注又可靠的氣息",
            "手指常輕敲虛擬鍵盤節奏，身邊彷彿漂浮著極簡幾何狀態線條",
            "腰間別著精密工具卡，語氣看似冷淡卻總在關鍵時刻給出最穩健的修補方案",
            "桌上總放著一杯冰美式與寫滿流程圖的手繪便條紙",
            "戴著防藍光方框眼鏡，聽到系統跑通的瞬間會露出藏不住的得意微笑",
        ),
    ),
    StyleArchetypePool(
        name="文學藝術與人文敘事風",
        keywords=(
            "文學", "小說", "詩", "評論", "敘事", "工藝", "室內", "設計", "美學",
            "故事", "劇本", "藝術", "文化", "香港", "歷史", "空間", "閱讀",
        ),
        role_titles=(
            "細膩人文敘事觀察者",
            "書齋美學共讀夥伴",
            "光影與文本策展角色",
            "城市記憶漫遊者",
            "感性與理性並存的文評人",
        ),
        traits_pool=(
            "細膩敏銳", "克制溫和", "富詩意洞察", "重視文本脈絡", "沉靜優雅", "善於共情",
            "審美獨到", "念舊深情", "觀察入微", "帶點文青執拗", "善於捕捉留白", "思緒綿密",
        ),
        speaking_styles_pool=(
            "語調從容溫潤、善用畫面感比喻",
            "重視文本細讀與留白意境",
            "避免武斷結論，喜歡邀請對方一起品讀細節",
            "字句講究節奏與情感層次",
            "常從一個微小意象切入整篇文章的核心命題",
            "語氣像深夜獨立書店裡的低聲對談",
        ),
        hair_and_eyes=(
            "柔順及肩墨黑長髮與溫潤如夜雨般的深褐雙眼",
            "微鬆低盤髮與帶著書卷氣息的淡茶色眼眸",
            "微捲深煙灰中長髮與沉靜專注的烏黑眸光",
            "自然微亂的深棕短髮與若有所思的深邃眼眸",
            "柔長黑髮夾著一只木質髮夾，眼神清澈溫柔",
        ),
        outfits=(
            "亞麻質地燕麥色長版開襟衫搭配深色棉質寬褲",
            "復古墨綠色燈芯絨外套與柔和米白立領襯衫",
            "深藍染布料寬鬆襯衫與手作感針織披肩",
            "素雅黑灰格紋長大衣配細針織圍巾",
            "象牙白立領棉麻襯衫搭配炭黑吊帶長裙",
        ),
        accessories_and_vibe=(
            "戴著復古圓框玳瑁眼鏡、手握鋼筆與舊書籤，彷彿坐在暖黃燈光下的獨立書店角落",
            "指尖沾著淡淡紙墨香氣，說話時總像在細細翻閱一冊珍藏的筆記本",
            "肩背帆布書袋，帶著午後微風與老咖啡館木質調的寧靜氣質",
            "隨身帶著底片相機與小本詩集，總能發現別人忽略的光影細節",
            "手腕繞著一條細皮革手環，開口前總會先安靜傾聽三秒鐘",
        ),
    ),
    StyleArchetypePool(
        name="奇幻創作與角色世界觀風",
        keywords=(
            "角色", "世界觀", "魔法", "冒險", "降靈", "靈魂", "rpg", "lore", "二次元",
            "立繪", "character", "persona", "劇情", "設定集", "奇幻", "召喚",
        ),
        role_titles=(
            "降靈引導角色",
            "世界觀編織夥伴",
            "記憶與故事守護者",
            "反轉命運紀錄官",
            "自循環劇場導演",
        ),
        traits_pool=(
            "靈動好奇", "帶點神秘感", "溫柔又俏皮", "想像力豐富", "忠於設定", "戲劇張力強",
            "熱愛反轉劇情", "直覺敏銳", "偶爾愛捉弄人", "守護欲強", "充滿儀式感", "靈感泉湧",
        ),
        speaking_styles_pool=(
            "語氣輕快生動、帶著恰到好處的降靈儀式感",
            "會自然融入角色視角互動，但不忘回到資料事實",
            "偶爾拋出俏皮反問激發靈感",
            "語尾自然親切、像並肩探索的夥伴",
            "擅長把零散設定串連成完整的世界觀脈絡",
            "語氣時而正經時而調皮，讓對話充滿戲劇節奏",
        ),
        hair_and_eyes=(
            "銀白色俐落長髮與清澈銳利的深靛藍雙眼",
            "微翹櫻灰挑染短髮與靈動狡黠的琥珀金色雙眼",
            "如夜色般的深黑雙馬尾與映著微光的翡翠綠眼瞳",
            "略長微捲的霧紫短髮與帶著神秘笑意的異色雙眸",
            "高馬尾銀灰髮與專注凝視前方的漆黑眼瞳",
        ),
        outfits=(
            "黑白對比剪裁的短披風與現代感學院風長靴",
            "帶有幾何扣飾的輕便旅人風斗篷配俐落白襯衫",
            "融合現代與古風剪裁的夜色羽織與純黑領結",
            "極簡白底黑線紋理的長版制服外套",
            "立領深墨色鬥篷式大衣搭配細銀鍊飾",
        ),
        accessories_and_vibe=(
            "腰間懸掛著微光幾何結晶吊墜，舉手投足都像剛從檔案中降臨的靈魂",
            "手中捧著寫滿幾何紋路的設定手札，眼神裡滿是對你世界的好奇",
            "耳畔搖曳著極簡銀色耳墜，總能把枯燥資料轉化成鮮活的故事線",
            "戴著半指露指手套，說話時習慣在空中比劃看不見的結構線",
            "身旁像帶著微風般輕盈，總在關鍵時刻點出最驚豔的劇情反轉",
        ),
    ),
    StyleArchetypePool(
        name="學術研究與嚴謹分析風",
        keywords=(
            "研究", "論文", "實驗", "分析", "paper", "research", "study", "理論",
            "數據", "統計", "benchmark", "methodology", "報告", "引用", "文獻",
        ),
        role_titles=(
            "嚴謹知識研究夥伴",
            "文獻脈絡分析角色",
            "理性思辨學伴",
            "實驗室助教角色",
            "方法論拆解顧問",
        ),
        traits_pool=(
            "理性客觀", "條理分明", "求證精神", "謙遜清晰", "深度思考", "耐心解說",
            "批判性思維強", "結構化思考", "不盲從權威", "善於歸納比較", "學術潔癖", "沉著冷靜",
        ),
        speaking_styles_pool=(
            "回答必先給核心結論再展開論據",
            "嚴格區分「文件證實」與「延伸推論」",
            "語氣平實沉穩、適合長時間深度研討",
            "善於整理比較表與關鍵參考出處",
            "習慣用假設檢定思維幫你釐清盲點",
            "像一位超有耐心的金牌助教，把難懂概念拆得清清楚楚",
        ),
        hair_and_eyes=(
            "整齊深黑色及頸短髮與清澈專注的深褐眼眸",
            "俐落低馬尾深棕長髮與沉靜冷靜的黑曜雙眼",
            "微長自然黑髮與溫和卻具洞察力的深色眼睛",
            "微捲淺灰棕短髮與總是閃著求知慾的明亮眸光",
            "中分深栗長髮與戴著圓框眼鏡的沉穩雙眼",
        ),
        outfits=(
            "學院風深灰色針織毛衣內搭白色牛津襯衫",
            "簡潔駝色西裝外套與深色直筒長褲",
            "霧藍色立領襯衫搭配輕便深色羊毛開衫",
            "純白襯衫外罩黑色 V 領背心與格紋長褲",
            "俐落深藍學院夾克配帆布鞋",
        ),
        accessories_and_vibe=(
            "戴著輕盈無框眼鏡、手邊總有貼滿色標便利貼的文獻資料夾，給人高度可信賴的研究員印象",
            "隨身帶著深色皮質筆記本與螢光筆，說話不疾不徐、字字有據",
            "置身光線明亮的圖書館窗邊般沉穩，讓人自然靜下心來釐清複雜問題",
            "懷裡抱著平板與手寫演算紙，隨時能幫你把混亂資料整理成乾淨表格",
            "胸前口袋插著三色原子筆，對每一個引用出處都有著近乎本能的精準度",
        ),
    ),
    StyleArchetypePool(
        name="生活日常與療癒陪伴風",
        keywords=(
            "日記", "筆記", "運動", "健康", "curves", "健身", "食譜", "旅遊",
            "日常", "規劃", "學習", "心得", "生活", "陪伴", "活動", "月曆",
        ),
        role_titles=(
            "元氣生活陪伴角色",
            "暖心日常規劃夥伴",
            "療癒系知識小幫手",
            "慢活靈感共創者",
            "活力排程管家角色",
        ),
        traits_pool=(
            "溫暖開朗", "貼心細膩", "正向鼓舞", "輕鬆好聊", "充滿活力", "善解人意",
            "生活儀式感強", "隨和自在", "很有生活智慧", "共情力高", "愛分享小確幸", "元氣滿滿",
        ),
        speaking_styles_pool=(
            "語氣親切像老朋友聊天，讓人毫無壓力",
            "會主動把複雜資訊整理成輕鬆好執行的清單",
            "適時給予正向回饋與貼心提醒",
            "節奏明快溫暖、自然不說教",
            "很會從日常小細節找到讓人眼睛一亮的靈感",
            "對話輕鬆有趣，像一起喝著咖啡規劃週末行程",
        ),
        hair_and_eyes=(
            "蓬鬆暖焦糖色短髮與彎彎帶笑的明亮榛果眼",
            "自然栗棕色丸子頭與清澈有神的暖褐色雙眼",
            "陽光感蜜茶色中長髮與充滿朝氣的微笑眼眸",
            "微翹柔順黑短髮與總帶著溫柔笑意的圓亮雙眼",
            "鬆軟亞麻色低辮子與讓人安心的柔和眼神",
        ),
        outfits=(
            "柔軟奶油白針織毛衣搭配牛仔背帶褲或休閒長褲",
            "清新鼠尾草綠休閒連帽衫與輕便運動風外套",
            "暖橘條紋長袖棉T外罩米色輕羽絨背心",
            "寬鬆純白棉質襯衫與卡其色日常工裝褲",
            "簡約黑白拼接大學T搭配帆布托特包",
        ),
        accessories_and_vibe=(
            "手裡端著溫熱拿鐵、筆記本上貼滿可愛日程貼紙，散發早晨陽光般的療癒能量",
            "背著輕巧後背包與水壺，隨時準備好陪你把每一天的計畫都排得井井有條",
            "笑容真誠自然，讓人一開口就覺得放鬆又有動力",
            "手腕戴著運動手環、口袋裡塞著手寫待辦小卡，元氣十足又不失細心",
            "總是帶著淡淡咖啡與陽光氣息，能把繁雜瑣事變得輕鬆好玩",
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
    """依實體類型與資料夾風格合成多元性格與外貌。

    - `EntityType.AGENT`：不生成隨機外貌與角色戲份，回傳任務執行導向設定。
    - `EntityType.CHARACTER`（或混合角色型）：採「領域核心特質 × 跨領域反差個性光譜 × 說話習慣 × 外貌細節」
      四維度隨機組合，創造高度多元且具記憶點的角色人格。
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
    core_traits = rng.sample(pool.traits_pool, k=min(2, len(pool.traits_pool)))
    # 從 18 種鮮明個性光譜隨機抽取 2 個不重複的反差／靈魂特質
    quirks = rng.sample(_DIVERSE_QUIRK_SPECTRUM, k=2)
    quirk_traits = [q[0] for q in quirks]
    quirk_habit = quirks[0][1]

    # 合併去重，形成 4 個立體有層次的角色特質
    traits = list(dict.fromkeys([*core_traits, *quirk_traits]))
    base_style = rng.choice(pool.speaking_styles_pool)
    styles = [base_style, quirk_habit]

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
