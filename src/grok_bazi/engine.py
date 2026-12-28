"""Deterministic Zodiac & Bazi (八字) Compatibility Matching Engine.

Pure Python 3 standard library implementation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Zodiac Data
# ---------------------------------------------------------------------------

ZODIAC_SIGNS: List[Dict[str, str]] = [
    {"en": "Aries", "zh": "白羊座", "element": "Fire", "element_zh": "火", "modality": "Cardinal", "modality_zh": "基本"},
    {"en": "Taurus", "zh": "金牛座", "element": "Earth", "element_zh": "土", "modality": "Fixed", "modality_zh": "固定"},
    {"en": "Gemini", "zh": "双子座", "element": "Air", "element_zh": "风", "modality": "Mutable", "modality_zh": "变动"},
    {"en": "Cancer", "zh": "巨蟹座", "element": "Water", "element_zh": "水", "modality": "Cardinal", "modality_zh": "基本"},
    {"en": "Leo", "zh": "狮子座", "element": "Fire", "element_zh": "火", "modality": "Fixed", "modality_zh": "固定"},
    {"en": "Virgo", "zh": "处女座", "element": "Earth", "element_zh": "土", "modality": "Mutable", "modality_zh": "变动"},
    {"en": "Libra", "zh": "天秤座", "element": "Air", "element_zh": "风", "modality": "Cardinal", "modality_zh": "基本"},
    {"en": "Scorpio", "zh": "天蝎座", "element": "Water", "element_zh": "水", "modality": "Fixed", "modality_zh": "固定"},
    {"en": "Sagittarius", "zh": "射手座", "element": "Fire", "element_zh": "火", "modality": "Mutable", "modality_zh": "变动"},
    {"en": "Capricorn", "zh": "摩羯座", "element": "Earth", "element_zh": "土", "modality": "Cardinal", "modality_zh": "基本"},
    {"en": "Aquarius", "zh": "水瓶座", "element": "Air", "element_zh": "风", "modality": "Fixed", "modality_zh": "固定"},
    {"en": "Pisces", "zh": "双鱼座", "element": "Water", "element_zh": "水", "modality": "Mutable", "modality_zh": "变动"},
]

ZODIAC_ALIASES: Dict[str, int] = {}
for _idx, _sign in enumerate(ZODIAC_SIGNS):
    ZODIAC_ALIASES[_sign["en"].lower()] = _idx
    ZODIAC_ALIASES[_sign["zh"]] = _idx
    ZODIAC_ALIASES[_sign["zh"].replace("座", "")] = _idx
ZODIAC_ALIASES.update({
    "牡羊": 0, "牡羊座": 0,
    "天平": 6, "天平座": 6,
    "人马": 8, "人马座": 8,
    "山羊": 9, "山羊座": 9,
    "宝瓶": 10, "宝瓶座": 10,
})

# (month, day) inclusive start dates for Western sun signs
ZODIAC_DATE_STARTS: List[Tuple[int, int, int]] = [
    (1, 20, 10),   # Aquarius
    (2, 19, 11),   # Pisces
    (3, 21, 0),    # Aries
    (4, 20, 1),    # Taurus
    (5, 21, 2),    # Gemini
    (6, 21, 3),    # Cancer
    (7, 23, 4),    # Leo
    (8, 23, 5),    # Virgo
    (9, 23, 6),    # Libra
    (10, 23, 7),   # Scorpio
    (11, 22, 8),   # Sagittarius
    (12, 22, 9),   # Capricorn
]

ASPECT_RULES: Dict[int, Dict[str, Any]] = {
    0: {"en": "Conjunction", "zh": "合相 (0°)", "degrees": 0, "base": 82,
        "strength": "高度共鸣，步调与价值观容易自然同步", "friction": "性格盲区相似，遇到分歧时容易互不相让"},
    1: {"en": "Semi-Sextile", "zh": "半六合 (30°)", "degrees": 30, "base": 68,
        "strength": "相邻星座带来新鲜视角与细节互补", "friction": "元素与模式不同，前期需要更多沟通磨合"},
    2: {"en": "Sextile", "zh": "六合 (60°)", "degrees": 60, "base": 86,
        "strength": "元素互补且沟通顺畅，合作与陪伴都很轻松", "friction": "相处过于舒适时，可能缺乏主动突破的张力"},
    3: {"en": "Square", "zh": "刑克 (90°)", "degrees": 90, "base": 62,
        "strength": "同模式碰撞出强烈成长动力与现实推动力", "friction": "表达与处事节奏差异明显，易在主导权上产生摩擦"},
    4: {"en": "Trine", "zh": "三合 (120°)", "degrees": 120, "base": 90,
        "strength": "同元素天然同频，直觉默契高、信任建立快", "friction": "思维惯性接近，重大决策时需主动引入外部视角"},
    5: {"en": "Quincunx", "zh": "梅花相 (150°)", "degrees": 150, "base": 64,
        "strength": "反差感带来独特吸引力，能彼此拓展舒适圈", "friction": "元素与模式均不同，需要明确边界与耐心倾听"},
    6: {"en": "Opposition", "zh": "对冲 (180°)", "degrees": 180, "base": 76,
        "strength": "对宫互补张力强，彼此擅长对方欠缺的领域", "friction": "立场容易呈两极分化，需避免非黑即白的争执"},
}

COMPLEMENTARY_ZODIAC_ELEMENTS = {
    frozenset({"Fire", "Air"}),
    frozenset({"Earth", "Water"}),
}
CONTRASTING_ZODIAC_ELEMENTS = {
    frozenset({"Fire", "Water"}),
    frozenset({"Earth", "Air"}),
}

# ---------------------------------------------------------------------------
# Bazi (八字) Data: Stems, Branches, Five Elements
# ---------------------------------------------------------------------------

HEAVENLY_STEMS = "甲乙丙丁戊己庚辛壬癸"
EARTHLY_BRANCHES = "子丑寅卯辰巳午未申酉戌亥"

FIVE_ELEMENTS = ["木", "火", "土", "金", "水"]
FIVE_ELEMENTS_EN = {"木": "Wood", "火": "Fire", "土": "Earth", "金": "Metal", "水": "Water"}

STEM_INFO: Dict[str, Dict[str, str]] = {
    "甲": {"element": "木", "polarity": "阳"},
    "乙": {"element": "木", "polarity": "阴"},
    "丙": {"element": "火", "polarity": "阳"},
    "丁": {"element": "火", "polarity": "阴"},
    "戊": {"element": "土", "polarity": "阳"},
    "己": {"element": "土", "polarity": "阴"},
    "庚": {"element": "金", "polarity": "阳"},
    "辛": {"element": "金", "polarity": "阴"},
    "壬": {"element": "水", "polarity": "阳"},
    "癸": {"element": "水", "polarity": "阴"},
}

BRANCH_ELEMENT: Dict[str, str] = {
    "子": "水", "丑": "土", "寅": "木", "卯": "木",
    "辰": "土", "巳": "火", "午": "火", "未": "土",
    "申": "金", "酉": "金", "戌": "土", "亥": "水",
}

STEM_COMBINATIONS: Dict[frozenset, str] = {
    frozenset({"甲", "己"}): "土",
    frozenset({"乙", "庚"}): "金",
    frozenset({"丙", "辛"}): "水",
    frozenset({"丁", "壬"}): "木",
    frozenset({"戊", "癸"}): "火",
}

STEM_CLASHES = {
    frozenset({"甲", "庚"}),
    frozenset({"乙", "辛"}),
    frozenset({"丙", "壬"}),
    frozenset({"丁", "癸"}),
}

BRANCH_SIX_COMBINATIONS: Dict[frozenset, str] = {
    frozenset({"子", "丑"}): "土",
    frozenset({"寅", "亥"}): "木",
    frozenset({"卯", "戌"}): "火",
    frozenset({"辰", "酉"}): "金",
    frozenset({"巳", "申"}): "水",
    frozenset({"午", "未"}): "土",
}

BRANCH_THREE_HARMONIES: List[Tuple[frozenset, str]] = [
    (frozenset({"申", "子", "辰"}), "水局"),
    (frozenset({"亥", "卯", "未"}), "木局"),
    (frozenset({"寅", "午", "戌"}), "火局"),
    (frozenset({"巳", "酉", "丑"}), "金局"),
]

BRANCH_SIX_CLASHES = {
    frozenset({"子", "午"}),
    frozenset({"丑", "未"}),
    frozenset({"寅", "申"}),
    frozenset({"卯", "酉"}),
    frozenset({"辰", "戌"}),
    frozenset({"巳", "亥"}),
}

# 地支相刑: 无礼之刑 子卯; 无恩之刑 寅巳申; 恃势之刑 丑戌未; 自刑 辰午酉亥
BRANCH_PUNISHMENT_PAIRS: Dict[frozenset, str] = {
    frozenset({"子", "卯"}): "无礼之刑",
    frozenset({"寅", "巳"}): "无恩之刑",
    frozenset({"巳", "申"}): "无恩之刑",
    frozenset({"寅", "申"}): "无恩之刑",
    frozenset({"丑", "戌"}): "恃势之刑",
    frozenset({"戌", "未"}): "恃势之刑",
    frozenset({"丑", "未"}): "恃势之刑",
}
BRANCH_SELF_PUNISHMENTS = {"辰", "午", "酉", "亥"}

# 地支六害
BRANCH_SIX_HARMS: Dict[frozenset, str] = {
    frozenset({"子", "未"}): "子未害",
    frozenset({"丑", "午"}): "丑午害",
    frozenset({"寅", "巳"}): "寅巳害",
    frozenset({"卯", "辰"}): "卯辰害",
    frozenset({"申", "亥"}): "申亥害",
    frozenset({"酉", "戌"}): "酉戌害",
}

GENERATING_CYCLE = {
    ("木", "火"), ("火", "土"), ("土", "金"), ("金", "水"), ("水", "木"),
}
CONTROLLING_CYCLE = {
    ("木", "土"), ("土", "水"), ("水", "火"), ("火", "金"), ("金", "木"),
}

# 2000-01-01 is 戊午日 (index 54 in 0-based 60 Jiazi cycle, where 0 = 甲子)
_EPOCH_DATE = date(2000, 1, 1)
_EPOCH_DAY_INDEX = 54


def clamp(value: float, low: int = 35, high: int = 98) -> int:
    return max(low, min(high, int(round(value))))


def jiazi_from_index(index: int) -> str:
    idx = index % 60
    return HEAVENLY_STEMS[idx % 10] + EARTHLY_BRANCHES[idx % 12]


def parse_birth_date(date_str: str) -> date:
    cleaned = date_str.strip()
    if len(cleaned) != 10 or cleaned[4] != "-" or cleaned[7] != "-" or not (
        cleaned[:4].isdigit() and cleaned[5:7].isdigit() and cleaned[8:10].isdigit()
    ):
        raise ValueError(f"Invalid birth_date '{date_str}'. Expected YYYY-MM-DD with a 4-digit year.")
    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid birth_date '{date_str}'. Expected YYYY-MM-DD with a 4-digit year.") from exc
    if parsed.year < 1000 or parsed.year > 9999:
        raise ValueError(f"Invalid birth_date '{date_str}'. Year must be a 4-digit value.")
    return parsed


def zodiac_from_date(d: date) -> str:
    md = (d.month, d.day)
    sign_idx = 9  # Capricorn default for Jan 1-19
    for start_m, start_d, idx in ZODIAC_DATE_STARTS:
        if md >= (start_m, start_d):
            sign_idx = idx
    return ZODIAC_SIGNS[sign_idx]["en"]


def year_pillar_from_date(d: date) -> str:
    """Approximate Solar Year Pillar using Feb 4 (立春) cutoff."""
    effective_year = d.year - 1 if (d.month, d.day) < (2, 4) else d.year
    return jiazi_from_index(effective_year - 4)


def day_pillar_from_date(d: date) -> str:
    """Exact Gregorian date to 60-Jiazi Day Pillar (日柱)."""
    delta = (d - _EPOCH_DATE).days
    return jiazi_from_index(_EPOCH_DAY_INDEX + delta)


def normalize_zodiac(raw: str) -> Dict[str, Any]:
    key = raw.strip().lower()
    if key in ZODIAC_ALIASES:
        idx = ZODIAC_ALIASES[key]
        return {"index": idx, **ZODIAC_SIGNS[idx]}
    key_raw = raw.strip()
    if key_raw in ZODIAC_ALIASES:
        idx = ZODIAC_ALIASES[key_raw]
        return {"index": idx, **ZODIAC_SIGNS[idx]}
    raise ValueError(f"Unknown zodiac sign: '{raw}'. Use English (e.g. Libra) or Chinese (e.g. 天秤座).")


def parse_bazi_pillars(raw: str) -> List[str]:
    """Parse 1 to 4 Bazi pillars (stem+branch pairs) from string."""
    chars = re.findall(f"[{HEAVENLY_STEMS}{EARTHLY_BRANCHES}]", raw.strip())
    if not chars or len(chars) % 2 != 0:
        raise ValueError(
            f"Invalid Bazi input '{raw}'. Provide 1 to 4 stem+branch pillars, e.g. '甲子 丙寅 戊辰 庚申' or '戊辰'."
        )
    pillars: List[str] = []
    for i in range(0, len(chars), 2):
        stem, branch = chars[i], chars[i + 1]
        if stem not in STEM_INFO or branch not in BRANCH_ELEMENT:
            raise ValueError(f"Invalid pillar '{stem}{branch}': must be a Heavenly Stem followed by an Earthly Branch.")
        pillars.append(stem + branch)
    if len(pillars) > 4:
        raise ValueError(f"Expected at most 4 Bazi pillars, got {len(pillars)}.")
    return pillars


def extract_day_pillar(pillars: List[str]) -> str:
    """In 4-pillar (Y M D H) or 3-pillar (Y M D), Day is index 2; in 2-pillar (Y D), index 1; in 1-pillar, index 0."""
    if len(pillars) >= 3:
        return pillars[2]
    if len(pillars) == 2:
        return pillars[1]
    return pillars[0]


def score_zodiac(zodiac_a: str, zodiac_b: str) -> Dict[str, Any]:
    a = normalize_zodiac(zodiac_a)
    b = normalize_zodiac(zodiac_b)

    diff = (b["index"] - a["index"]) % 12
    dist = min(diff, 12 - diff)
    aspect = ASPECT_RULES[dist]

    score = float(aspect["base"])
    strengths: List[str] = [aspect["strength"]]
    frictions: List[str] = [aspect["friction"]]

    el_pair = frozenset({a["element"], b["element"]})
    if a["element"] == b["element"]:
        score += 4
        strengths.append(f"同属{a['element_zh']}象星座，情绪频率与内在驱动力高度一致")
    elif el_pair in COMPLEMENTARY_ZODIAC_ELEMENTS:
        score += 3
        strengths.append(f"{a['element_zh']}象与{b['element_zh']}象互补，一动一静形成良性循环")
    elif el_pair in CONTRASTING_ZODIAC_ELEMENTS:
        score -= 2
        frictions.append(f"{a['element_zh']}象与{b['element_zh']}象节奏反差较大，需要尊重彼此处理问题的方式")

    if a["modality"] != b["modality"]:
        score += 2
        strengths.append(f"{a['modality_zh']}模式与{b['modality_zh']}模式分工清晰，不易互相抢位")
    else:
        if a["modality"] == "Cardinal":
            score -= 2
            frictions.append("同为基本星座，双方主见强，重大事项建议提前约定决策分工")
        elif a["modality"] == "Fixed":
            score -= 3
            frictions.append("同为固定星座，忠诚度高但固执时容易冷战僵持")
        else:
            score += 1
            strengths.append("同为变动星座，灵活包容、适应变化能力强")

    final_score = clamp(score)
    if a["element"] == b["element"]:
        element_synergy = f"同属{a['element_zh']}象，情绪频率接近，容易互相理解"
        element_tone = "harmony"
    elif el_pair in COMPLEMENTARY_ZODIAC_ELEMENTS:
        element_synergy = f"{a['element_zh']}象与{b['element_zh']}象互补，一方点燃行动、一方稳住节奏"
        element_tone = "harmony"
    elif el_pair in CONTRASTING_ZODIAC_ELEMENTS:
        element_synergy = f"{a['element_zh']}象与{b['element_zh']}象反差明显，需要翻译彼此的表达方式"
        element_tone = "friction"
    else:
        element_synergy = f"{a['element_zh']}象与{b['element_zh']}象相邻，可互相补充视角"
        element_tone = "neutral"

    if a["modality"] != b["modality"]:
        modality_synergy = f"{a['modality_zh']}与{b['modality_zh']}分工清晰，不易互相抢位"
        modality_tone = "harmony"
    elif a["modality"] == "Cardinal":
        modality_synergy = "同为基本星座，双方都想带头，重大事项宜提前约定分工"
        modality_tone = "friction"
    elif a["modality"] == "Fixed":
        modality_synergy = "同为固定星座，忠诚稳定，但僵持时需要有人先松口"
        modality_tone = "friction"
    else:
        modality_synergy = "同为变动星座，灵活包容，适应变化的能力强"
        modality_tone = "harmony"

    if final_score >= 88:
        advice = "默契基础扎实，把共同目标说清楚，关系会越处越顺。"
    elif final_score >= 76:
        advice = "整体合拍，遇到节奏差异时先对齐期待，再谈具体做法。"
    elif final_score >= 65:
        advice = "有互补也有摩擦，适合用固定沟通节奏把差异变成成长。"
    else:
        advice = "差异较大，先尊重彼此处理问题的方式，再逐步建立信任。"

    return {
        "score": final_score,
        "level": _tier_for_score(final_score),
        "sign_a": f"{a['zh']} ({a['en']})",
        "sign_b": f"{b['zh']} ({b['en']})",
        "element_a": f"{a['element_zh']} ({a['element']})",
        "element_b": f"{b['element_zh']} ({b['element']})",
        "modality_a": f"{a['modality_zh']} ({a['modality']})",
        "modality_b": f"{b['modality_zh']} ({b['modality']})",
        "profile_a": {
            "sign_zh": a["zh"], "sign_en": a["en"],
            "element": a["element"], "element_zh": a["element_zh"],
            "modality": a["modality"], "modality_zh": a["modality_zh"],
        },
        "profile_b": {
            "sign_zh": b["zh"], "sign_en": b["en"],
            "element": b["element"], "element_zh": b["element_zh"],
            "modality": b["modality"], "modality_zh": b["modality_zh"],
        },
        "aspect": aspect["en"],
        "aspect_zh": aspect["zh"],
        "degrees": aspect["degrees"],
        "element_synergy": element_synergy,
        "element_tone": element_tone,
        "modality_synergy": modality_synergy,
        "modality_tone": modality_tone,
        "advice": advice,
        "strengths": strengths,
        "frictions": frictions,
        "ai_required": False,
    }


def _count_five_elements(pillars: List[str]) -> Dict[str, int]:
    counts = {el: 0 for el in FIVE_ELEMENTS}
    for p in pillars:
        counts[STEM_INFO[p[0]]["element"]] += 1
        counts[BRANCH_ELEMENT[p[1]]] += 1
    return counts


def _is_three_harmony_pair(b1: str, b2: str) -> Optional[str]:
    if b1 == b2:
        return None
    for trio, label in BRANCH_THREE_HARMONIES:
        if b1 in trio and b2 in trio:
            return label
    return None


def branch_punishment(b1: str, b2: str) -> Optional[str]:
    if b1 == b2 and b1 in BRANCH_SELF_PUNISHMENTS:
        return f"{b1}{b2}自刑"
    label = BRANCH_PUNISHMENT_PAIRS.get(frozenset({b1, b2}))
    if label and b1 != b2:
        return f"{b1}{b2}刑（{label}）"
    return None


def branch_harm(b1: str, b2: str) -> Optional[str]:
    return BRANCH_SIX_HARMS.get(frozenset({b1, b2}))


def score_bazi(bazi_a: str, bazi_b: str) -> Dict[str, Any]:
    pillars_a = parse_bazi_pillars(bazi_a)
    pillars_b = parse_bazi_pillars(bazi_b)

    day_a = extract_day_pillar(pillars_a)
    day_b = extract_day_pillar(pillars_b)
    dm_a, db_a = day_a[0], day_a[1]
    dm_b, db_b = day_b[0], day_b[1]

    strengths: List[str] = []
    frictions: List[str] = []

    # 1. Day Pillar / Day Master Synergy (40%)
    day_score = 70.0
    stem_pair = frozenset({dm_a, dm_b})
    el_a, pol_a = STEM_INFO[dm_a]["element"], STEM_INFO[dm_a]["polarity"]
    el_b, pol_b = STEM_INFO[dm_b]["element"], STEM_INFO[dm_b]["polarity"]

    if stem_pair in STEM_COMBINATIONS:
        hua = STEM_COMBINATIONS[stem_pair]
        day_score += 18
        strengths.append(f"日主天干五合（{dm_a}{dm_b}合化{hua}），核心默契与情感凝聚力强")
    elif stem_pair in STEM_CLASHES:
        day_score -= 12
        frictions.append(f"日主天干相冲（{dm_a}{dm_b}冲），核心观点易正面碰撞")
    elif (el_a, el_b) in GENERATING_CYCLE or (el_b, el_a) in GENERATING_CYCLE:
        day_score += 9
        if pol_a != pol_b:
            day_score += 3
        strengths.append(f"日主五行相生（{dm_a}{el_a}与{dm_b}{el_b}），彼此滋养支持感明显")
    elif el_a == el_b:
        day_score += 7 if pol_a != pol_b else 4
        strengths.append(f"日主同属{el_a}行，处事底色接近、容易理解对方")
    elif (el_a, el_b) in CONTROLLING_CYCLE or (el_b, el_a) in CONTROLLING_CYCLE:
        day_score -= 5
        frictions.append(f"日主五行相克（{dm_a}{el_a}与{dm_b}{el_b}），关系中易出现一方主导过强")

    db_pair = frozenset({db_a, db_b})
    if db_pair in BRANCH_SIX_COMBINATIONS:
        hua = BRANCH_SIX_COMBINATIONS[db_pair]
        day_score += 16
        strengths.append(f"日支六合（{db_a}{db_b}合{hua}），日常相处与生活习惯契合度高")
    elif _is_three_harmony_pair(db_a, db_b):
        ju = _is_three_harmony_pair(db_a, db_b)
        day_score += 11
        strengths.append(f"日支半三合（{db_a}{db_b}拱{ju}），生活节奏自然合拍")
    elif db_pair in BRANCH_SIX_CLASHES:
        day_score -= 16
        frictions.append(f"日支六冲（{db_a}{db_b}冲），生活细节或情绪爆发点需要留出缓冲空间")
    elif db_a == db_b:
        day_score += 4

    day_score_clamped = clamp(day_score)

    # 2. Cross-Pillar Stem & Branch Interactions (30%)
    stem_combos: List[str] = []
    stem_clashes: List[str] = []
    six_combos: List[str] = []
    three_harmonies: List[str] = []
    six_clashes: List[str] = []
    punishments: List[str] = []
    harms: List[str] = []

    for pa in pillars_a:
        for pb in pillars_b:
            sp = frozenset({pa[0], pb[0]})
            if sp in STEM_COMBINATIONS:
                tag = f"{pa[0]}{pb[0]}合{STEM_COMBINATIONS[sp]}"
                if tag not in stem_combos:
                    stem_combos.append(tag)
            if sp in STEM_CLASHES:
                tag = f"{pa[0]}{pb[0]}冲"
                if tag not in stem_clashes:
                    stem_clashes.append(tag)
            bp = frozenset({pa[1], pb[1]})
            if bp in BRANCH_SIX_COMBINATIONS:
                tag = f"{pa[1]}{pb[1]}合{BRANCH_SIX_COMBINATIONS[bp]}"
                if tag not in six_combos:
                    six_combos.append(tag)
            th = _is_three_harmony_pair(pa[1], pb[1])
            if th:
                tag = f"{pa[1]}{pb[1]}({th})"
                if tag not in three_harmonies:
                    three_harmonies.append(tag)
            if bp in BRANCH_SIX_CLASHES:
                tag = f"{pa[1]}{pb[1]}冲"
                if tag not in six_clashes:
                    six_clashes.append(tag)
            punish = branch_punishment(pa[1], pb[1])
            if punish and punish not in punishments:
                punishments.append(punish)
            harm = branch_harm(pa[1], pb[1])
            if harm and harm not in harms:
                harms.append(harm)

    branch_score = (
        70.0
        + len(stem_combos) * 5
        + len(six_combos) * 7
        + len(three_harmonies) * 4
        - len(six_clashes) * 8
        - len(punishments) * 4
        - len(harms) * 3
        - len(stem_clashes) * 4
    )
    branch_score_clamped = clamp(branch_score)

    if six_combos and len(six_combos) > 1:
        strengths.append(f"多组地支六合（{'、'.join(six_combos[:3])}），整体气场融合度佳")
    if six_clashes and not any("日支六冲" in f for f in frictions):
        frictions.append(f"柱间存在地支六冲（{'、'.join(six_clashes[:3])}），在外部事务或阶段节点上易有意见分歧")

    # 3. Five-Element Complementarity & Balance (30%)
    el_counts_a = _count_five_elements(pillars_a)
    el_counts_b = _count_five_elements(pillars_b)
    el_combined = {el: el_counts_a[el] + el_counts_b[el] for el in FIVE_ELEMENTS}

    total_a = sum(el_counts_a.values()) or 1
    total_b = sum(el_counts_b.values()) or 1
    total_c = sum(el_combined.values()) or 1

    complemented: List[str] = []
    for el in FIVE_ELEMENTS:
        share_a = el_counts_a[el] / total_a
        share_b = el_counts_b[el] / total_b
        if (el_counts_a[el] == 0 and share_b >= 0.2) or (el_counts_b[el] == 0 and share_a >= 0.2):
            complemented.append(el)

    ideal = 0.20
    deviation = sum(abs((el_combined[el] / total_c) - ideal) for el in FIVE_ELEMENTS)
    balance_score = 88.0 - deviation * 26.0 + len(complemented) * 5.0
    balance_score_clamped = clamp(balance_score)

    if complemented:
        strengths.append(f"五行形成明显互补（补足{'、'.join(complemented)}），合盘能量更趋均衡")
    else:
        missing_both = [el for el in FIVE_ELEMENTS if el_combined[el] == 0]
        if missing_both:
            frictions.append(f"双方合盘均偏缺{'、'.join(missing_both)}行，在相关性格维度上需有意识共同补足")

    final_score = clamp(0.40 * day_score_clamped + 0.30 * branch_score_clamped + 0.30 * balance_score_clamped)

    return {
        "score": final_score,
        "pillars_a": pillars_a,
        "pillars_b": pillars_b,
        "day_pillar_a": day_a,
        "day_pillar_b": day_b,
        "day_master_a": f"{dm_a} ({pol_a}{el_a})",
        "day_master_b": f"{dm_b} ({pol_b}{el_b})",
        "subscores": {
            "day_pillar": day_score_clamped,
            "branch_harmony": branch_score_clamped,
            "five_elements": balance_score_clamped,
        },
        "elements_a": el_counts_a,
        "elements_b": el_counts_b,
        "elements_combined": el_combined,
        "stem_combinations": stem_combos,
        "stem_clashes": stem_clashes,
        "branch_six_combinations": six_combos,
        "branch_three_harmonies": three_harmonies,
        "branch_six_clashes": six_clashes,
        "branch_punishments": punishments,
        "branch_harms": harms,
        "complemented_elements": complemented,
        "strengths": strengths or ["八字整体平和，没有明显冲克羁绊"],
        "frictions": frictions or ["整体格局较为平稳，日常保持坦诚沟通即可"],
        "rule_score_note": "规则层合冲统计仅供排盘事实参考，八字是否合适须由 AI 深度合盘判定。",
    }


@dataclass
class PersonInput:
    name: str = "Person"
    zodiac: Optional[str] = None
    bazi: Optional[str] = None
    birth_date: Optional[str] = None


def _resolve_person(person: PersonInput) -> Dict[str, Any]:
    zodiac = person.zodiac.strip() if person.zodiac and person.zodiac.strip() else None
    bazi = person.bazi.strip() if person.bazi and person.bazi.strip() else None
    derived_notes: List[str] = []

    if person.birth_date and person.birth_date.strip():
        d = parse_birth_date(person.birth_date)
        if not zodiac:
            zodiac = zodiac_from_date(d)
            derived_notes.append(f"由公历生日 {d.isoformat()} 推算太阳星座")
        if not bazi:
            yp = year_pillar_from_date(d)
            dp = day_pillar_from_date(d)
            bazi = f"{yp} {dp}"
            derived_notes.append(f"由公历生日 {d.isoformat()} 推算年柱 {yp} 与日柱 {dp}")

    return {
        "name": person.name.strip() or "Person",
        "zodiac": zodiac,
        "bazi": bazi,
        "birth_date": person.birth_date.strip() if person.birth_date else None,
        "derived_notes": derived_notes,
    }


def _tier_for_score(score: int) -> Dict[str, str]:
    if score >= 88:
        return {"zh": "高度契合", "en": "Exceptional Match"}
    if score >= 76:
        return {"zh": "和谐互补", "en": "Strong Harmony"}
    if score >= 65:
        return {"zh": "稳中有进", "en": "Balanced Potential"}
    if score >= 52:
        return {"zh": "磨合共进", "en": "Growth Through Contrast"}
    return {"zh": "挑战较多", "en": "High Friction"}


def evaluate_match(person_a: PersonInput, person_b: PersonInput) -> Dict[str, Any]:
    ra = _resolve_person(person_a)
    rb = _resolve_person(person_b)

    zodiac_res: Optional[Dict[str, Any]] = None
    bazi_res: Optional[Dict[str, Any]] = None

    if ra["zodiac"] and rb["zodiac"]:
        zodiac_res = score_zodiac(ra["zodiac"], rb["zodiac"])
    if ra["bazi"] and rb["bazi"]:
        bazi_res = score_bazi(ra["bazi"], rb["bazi"])

    if not zodiac_res and not bazi_res:
        raise ValueError(
            "Provide at least zodiac signs, Bazi pillars, or birth dates (YYYY-MM-DD) for both people."
        )

    if zodiac_res and bazi_res:
        overall = clamp(0.40 * zodiac_res["score"] + 0.60 * bazi_res["score"])
        weights = {"zodiac": 0.40, "bazi": 0.60}
    elif bazi_res:
        overall = bazi_res["score"]
        weights = {"zodiac": 0.0, "bazi": 1.0}
    else:
        assert zodiac_res is not None
        overall = zodiac_res["score"]
        weights = {"zodiac": 1.0, "bazi": 0.0}

    tier = _tier_for_score(overall)

    return {
        "person_a": ra,
        "person_b": rb,
        "overall_score": overall,
        "tier": tier,
        "weights": weights,
        "zodiac": zodiac_res,
        "bazi": bazi_res,
    }


def format_markdown_report(result: Dict[str, Any], analysis: str, provider: str, model: str) -> str:
    pa = result["person_a"]
    pb = result["person_b"]
    tier = result["tier"]
    lines: List[str] = [
        "# Zodiac & Bazi Compatibility Report / 星座与八字兼容度报告",
        "",
        f"- **Match Pair / 配对双方**: {pa['name']} × {pb['name']}",
        f"- **Overall Compatibility / 综合兼容度**: **{result['overall_score']} / 100** ({tier['zh']} · {tier['en']})",
        f"- **Narrative Provider / 分析引擎**: `{provider}` (`{model}`)",
        "",
    ]

    if result["zodiac"]:
        z = result["zodiac"]
        lines.extend([
            "## 1. Zodiac Compatibility / 星座兼容度",
            "",
            f"- **Score / 得分**: **{z['score']} / 100** ({(z.get('level') or {}).get('zh', '')})",
            f"- **Signs / 星座**: {z['sign_a']} × {z['sign_b']}",
            f"- **Elements / 元素**: {z['element_a']} × {z['element_b']}",
            f"- **Modalities / 模式**: {z['modality_a']} × {z['modality_b']}",
            f"- **Aspect / 相位**: {z['aspect_zh']} ({z['aspect']})",
            f"- **Element Synergy / 元素协同**: {z.get('element_synergy') or ''}",
            f"- **Modality Synergy / 模式协同**: {z.get('modality_synergy') or ''}",
            "- **Strengths / 优势**: " + "；".join(z["strengths"]),
            "- **Watchouts / 磨合点**: " + "；".join(z["frictions"]),
            f"- **Advice / 建议**: {z.get('advice') or ''}",
            "",
        ])

    if result["bazi"]:
        b = result["bazi"]
        el_summary = " / ".join(f"{el}:{b['elements_combined'][el]}" for el in FIVE_ELEMENTS)
        lines.extend([
            "## 2. Bazi Compatibility / 八字合盘兼容度",
            "",
            f"- **Score / 得分**: **{b['score']} / 100**",
            f"- **Pillars / 柱位**: `{' '.join(b['pillars_a'])}` × `{' '.join(b['pillars_b'])}`",
            f"- **Day Master / 日主**: {b['day_master_a']} × {b['day_master_b']} (日柱 `{b['day_pillar_a']}` × `{b['day_pillar_b']}`)",
            f"- **Subscores / 分项**: 日柱契合 {b['subscores']['day_pillar']} · 地支合冲 {b['subscores']['branch_harmony']} · 五行互补 {b['subscores']['five_elements']}",
            f"- **Combined Five Elements / 合盘五行分布**: {el_summary}",
            f"- **Stem Combinations / 天干五合**: {', '.join(b['stem_combinations']) or '无'}",
            f"- **Stem Clashes / 天干相冲**: {', '.join(b.get('stem_clashes') or []) or '无'}",
            f"- **Branch Six Combinations / 地支六合**: {', '.join(b['branch_six_combinations']) or '无'}",
            f"- **Branch Three Harmonies / 地支三合**: {', '.join(b['branch_three_harmonies']) or '无'}",
            f"- **Branch Six Clashes / 地支六冲**: {', '.join(b['branch_six_clashes']) or '无'}",
            f"- **Branch Punishments / 地支相刑**: {', '.join(b.get('branch_punishments') or []) or '无'}",
            f"- **Branch Harms / 地支相害**: {', '.join(b.get('branch_harms') or []) or '无'}",
            f"- **Note / 说明**: {b.get('rule_score_note') or '规则层统计仅供参考，八字是否合适须由 AI 深度合盘判定。'}",
            f"- **Complemented Elements / 互补五行**: {', '.join(b['complemented_elements']) or '均衡'}",
            "- **Strengths / 优势**: " + "；".join(b["strengths"]),
            "- **Watchouts / 磨合点**: " + "；".join(b["frictions"]),
            "",
        ])

    lines.extend([
        "## 3. Compatibility Analysis / 综合分析解读",
        "",
        analysis.strip(),
        "",
        "---",
        "*Disclaimer: For cultural exploration, self-reflection, and entertainment only. / 仅供文化交流与娱乐参考。*",
        "",
    ])
    return "\n".join(lines)
