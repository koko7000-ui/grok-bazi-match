"""Shared Bazi / Zi Wei vocabulary, aliases, and text normalization."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from .engine import BRANCH_ELEMENT, EARTHLY_BRANCHES, HEAVENLY_STEMS, STEM_INFO

MAX_IMPORT_CHARS = 200_000

_TRAD_MAP = str.maketrans({
    "盤": "盘", "數": "数", "陽": "阳", "陰": "阴", "曆": "历", "時": "时",
    "宮": "宫", "財": "财", "遷": "迁", "僕": "仆", "祿": "禄", "權": "权",
    "貪": "贪", "機": "机", "貞": "贞", "門": "门", "殺": "杀", "軍": "军",
    "輔": "辅", "鉞": "钺", "羅": "罗", "鈴": "铃", "馬": "马", "貴": "贵",
    "臺": "台", "華": "华", "歲": "岁", "運": "运", "無": "无", "廟": "庙",
    "納": "纳", "氣": "气", "節": "节", "農": "农", "業": "业", "後": "后",
    "與": "与", "為": "为", "剋": "克", "沖": "冲", "處": "处", "雜": "杂",
    "曜": "曜", "對": "对", "極": "极",
})

ZIWEI_MAJOR_STARS = (
    "紫微", "天机", "太阳", "武曲", "天同", "廉贞", "天府",
    "太阴", "贪狼", "巨门", "天相", "天梁", "七杀", "破军",
)

ZIWEI_LUCKY_STARS = (
    "左辅", "右弼", "文昌", "文曲", "天魁", "天钺", "禄存", "天马",
)

ZIWEI_SHA_STARS = (
    "擎羊", "陀罗", "火星", "铃星", "地空", "地劫",
)

ZIWEI_MISC_STARS = (
    "红鸾", "天喜", "天刑", "天姚", "解神", "天巫", "天月", "阴煞",
    "三台", "八座", "恩光", "天贵", "台辅", "封诰", "天才", "天寿",
    "华盖", "咸池", "孤辰", "寡宿", "破碎", "蜚廉", "龙池", "凤阁",
    "天哭", "天虚", "旬空", "截空", "天空", "月德", "天德", "年解",
    "空亡", "截路", "大耗", "小耗", "龙德", "劫煞", "灾煞", "天煞",
    "将星", "驿马", "桃花", "亡神", "天福",
)

ZIWEI_MINOR_STARS = ZIWEI_LUCKY_STARS + ZIWEI_SHA_STARS + ZIWEI_MISC_STARS
ZIWEI_ALL_STARS = tuple(sorted(set(ZIWEI_MAJOR_STARS + ZIWEI_MINOR_STARS), key=len, reverse=True))

BRIGHTNESS_TOKENS = ("庙", "旺", "得", "利", "平", "不", "陷", "地", "闲")
SIHUA_TOKENS = ("化禄", "化权", "化科", "化忌")

PALACE_ORDER = (
    "命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄",
    "迁移", "交友", "官禄", "田宅", "福德", "父母",
)

PALACE_ALIASES: Dict[str, str] = {
    "命宫": "命宫",
    "兄弟宫": "兄弟", "兄弟": "兄弟",
    "夫妻宫": "夫妻", "夫妻": "夫妻",
    "子女宫": "子女", "子女": "子女",
    "财帛宫": "财帛", "财帛": "财帛", "财宫": "财帛",
    "疾厄宫": "疾厄", "疾厄": "疾厄",
    "迁移宫": "迁移", "迁移": "迁移",
    "交友宫": "交友", "交友": "交友",
    "奴仆宫": "交友", "奴仆": "交友",
    "仆役宫": "交友", "仆役": "交友",
    "官禄宫": "官禄", "官禄": "官禄",
    "事业宫": "官禄", "事业": "官禄",
    "田宅宫": "田宅", "田宅": "田宅",
    "福德宫": "福德", "福德": "福德",
    "父母宫": "父母", "父母": "父母",
}

STEM_CHARS = HEAVENLY_STEMS
BRANCH_CHARS = EARTHLY_BRANCHES


def normalize_chart_text(text: str) -> str:
    if text is None:
        return ""
    cleaned = str(text).replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    if len(cleaned) > MAX_IMPORT_CHARS:
        raise ValueError(f"Imported chart text exceeds {MAX_IMPORT_CHARS} characters.")
    return cleaned.translate(_TRAD_MAP)


def canonical_palace(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    raw = normalize_chart_text(str(name)).strip().replace("宫", "")
    if name.strip() in PALACE_ALIASES:
        return PALACE_ALIASES[name.strip()]
    key = normalize_chart_text(str(name)).strip()
    if key in PALACE_ALIASES:
        return PALACE_ALIASES[key]
    if raw in PALACE_ALIASES:
        return PALACE_ALIASES[raw]
    if raw + "宫" in PALACE_ALIASES:
        return PALACE_ALIASES[raw + "宫"]
    return None


def palace_display_name(name: str) -> str:
    return "交友/奴仆" if name == "交友" else name


def classify_star(star: str) -> str:
    if star in ZIWEI_MAJOR_STARS:
        return "major"
    if star in ZIWEI_SHA_STARS:
        return "sha"
    if star in ZIWEI_LUCKY_STARS:
        return "lucky"
    return "misc"


def branch_from_token(token: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if not token:
        return None, None
    token = token.strip()
    if len(token) == 2 and token[0] in STEM_INFO and token[1] in BRANCH_ELEMENT:
        return token[1], token[0]
    if len(token) == 1 and token in BRANCH_ELEMENT:
        return token, None
    return None, None


def valid_pillar(pillar: str) -> bool:
    return len(pillar) == 2 and pillar[0] in STEM_INFO and pillar[1] in BRANCH_ELEMENT


def opposite_palace(name: str) -> str:
    idx = PALACE_ORDER.index(name)
    return PALACE_ORDER[(idx + 6) % 12]


def sanfang_sizheng(name: str) -> Dict[str, str]:
    idx = PALACE_ORDER.index(name)
    return {
        "self": name,
        "opposite": PALACE_ORDER[(idx + 6) % 12],
        "wealth_side": PALACE_ORDER[(idx + 4) % 12],
        "career_side": PALACE_ORDER[(idx + 8) % 12],
    }
