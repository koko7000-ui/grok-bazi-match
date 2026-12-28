"""Professional single-person paipan details: 空亡, 长生, 胎元, 命宫, 神煞, 大运, 流年, 流月, 流日."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .engine import (
    BRANCH_PUNISHMENT_PAIRS,
    BRANCH_SELF_PUNISHMENTS,
    BRANCH_SIX_CLASHES,
    BRANCH_SIX_COMBINATIONS,
    BRANCH_SIX_HARMS,
    BRANCH_THREE_HARMONIES,
    EARTHLY_BRANCHES,
    HEAVENLY_STEMS,
    STEM_CLASHES,
    STEM_COMBINATIONS,
    STEM_INFO,
    day_pillar_from_date,
    jiazi_from_index,
)
from .solar_terms import jieqi_datetime, surrounding_jieqi

CHANGSHENG_NAMES = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]
CHANGSHENG_START = {
    "甲": "亥", "乙": "午", "丙": "寅", "丁": "酉", "戊": "寅",
    "己": "酉", "庚": "巳", "辛": "子", "壬": "申", "癸": "卯",
}

TIANYI = {
    "甲": "丑未", "戊": "丑未", "庚": "丑未",
    "乙": "子申", "己": "子申",
    "丙": "亥酉", "丁": "亥酉",
    "壬": "卯巳", "癸": "卯巳",
    "辛": "寅午",
}
WENCHANG = {"甲": "巳", "乙": "午", "丙": "申", "丁": "酉", "戊": "申", "己": "酉", "庚": "亥", "辛": "子", "壬": "寅", "癸": "卯"}
LU_SHEN = {"甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳", "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}
YANGREN = {"甲": "卯", "丙": "午", "戊": "午", "庚": "酉", "壬": "子"}
JINYU = {"甲": "辰", "乙": "巳", "丙": "未", "丁": "申", "戊": "未", "己": "申", "庚": "戌", "辛": "亥", "壬": "丑", "癸": "寅"}
GUOYIN = {"甲": "戌", "乙": "亥", "丙": "丑", "丁": "寅", "戊": "丑", "己": "寅", "庚": "辰", "辛": "巳", "壬": "未", "癸": "申"}
TIANCHU = {"甲": "巳", "乙": "午", "丙": "巳", "丁": "午", "戊": "申", "己": "酉", "庚": "亥", "辛": "子", "壬": "寅", "癸": "卯"}
XUETANG_BY_ELEMENT = {"金": "巳", "木": "亥", "水": "申", "土": "申", "火": "寅"}

SANHE_GROUPS = {
    "申子辰": {"桃花": "酉", "驿马": "寅", "华盖": "辰", "将星": "子", "劫煞": "巳", "亡神": "亥", "灾煞": "午"},
    "寅午戌": {"桃花": "卯", "驿马": "申", "华盖": "戌", "将星": "午", "劫煞": "亥", "亡神": "巳", "灾煞": "子"},
    "巳酉丑": {"桃花": "午", "驿马": "亥", "华盖": "丑", "将星": "酉", "劫煞": "寅", "亡神": "申", "灾煞": "卯"},
    "亥卯未": {"桃花": "子", "驿马": "巳", "华盖": "未", "将星": "卯", "劫煞": "申", "亡神": "寅", "灾煞": "酉"},
}

YUEDE = {"寅午戌": "丙", "申子辰": "壬", "亥卯未": "甲", "巳酉丑": "庚"}
TIANDE = {
    "寅": "丁", "卯": "申", "辰": "壬", "巳": "辛", "午": "亥", "未": "甲",
    "申": "癸", "酉": "寅", "戌": "丙", "亥": "乙", "子": "巳", "丑": "庚",
}
TIANYI_MONTH = {  # 天医: 月支前一位
    "寅": "丑", "卯": "寅", "辰": "卯", "巳": "辰", "午": "巳", "未": "午",
    "申": "未", "酉": "申", "戌": "酉", "亥": "戌", "子": "亥", "丑": "子",
}

GUCHEN = {"亥子丑": "寅", "寅卯辰": "巳", "巳午未": "申", "申酉戌": "亥"}
GUASU = {"亥子丑": "戌", "寅卯辰": "丑", "巳午未": "辰", "申酉戌": "未"}

KUIGANG = {"庚辰", "庚戌", "壬辰", "戊戌"}
SHIE_DABAI = {"甲辰", "乙巳", "丙申", "丁亥", "戊戌", "己丑", "庚辰", "辛巳", "壬申", "癸亥"}

MINGONG_INDEX = {"寅": 1, "卯": 2, "辰": 3, "巳": 4, "午": 5, "未": 6, "申": 7, "酉": 8, "戌": 9, "亥": 10, "子": 11, "丑": 12}
MINGONG_BRANCH = {1: "寅", 2: "卯", 3: "辰", 4: "巳", 5: "午", 6: "未", 7: "申", 8: "酉", 9: "戌", 10: "亥", 11: "子", 12: "丑"}

ZHONGQI_AFTER_JIE = {
    "立春": "雨水", "惊蛰": "春分", "清明": "谷雨", "立夏": "小满",
    "芒种": "夏至", "小暑": "大暑", "立秋": "处暑", "白露": "秋分",
    "寒露": "霜降", "立冬": "小雪", "大雪": "冬至", "小寒": "大寒",
}


def jiazi_index(pillar: str) -> int:
    stem_i = HEAVENLY_STEMS.index(pillar[0])
    branch_i = EARTHLY_BRANCHES.index(pillar[1])
    for i in range(60):
        if i % 10 == stem_i and i % 12 == branch_i:
            return i
    raise ValueError(f"Invalid jiazi pillar: {pillar}")


def kongwang_for_pillar(pillar: str) -> str:
    idx = jiazi_index(pillar)
    xun_start = idx - (idx % 10)
    empty_a = EARTHLY_BRANCHES[(xun_start + 10) % 12]
    empty_b = EARTHLY_BRANCHES[(xun_start + 11) % 12]
    return empty_a + empty_b


def changsheng_of(stem: str, branch: str) -> str:
    start = EARTHLY_BRANCHES.index(CHANGSHENG_START[stem])
    target = EARTHLY_BRANCHES.index(branch)
    polarity = STEM_INFO[stem]["polarity"]
    if polarity == "阳":
        offset = (target - start) % 12
    else:
        offset = (start - target) % 12
    return CHANGSHENG_NAMES[offset]


def next_jiazi(pillar: str, step: int) -> str:
    return jiazi_from_index(jiazi_index(pillar) + step)


def taiyuan_from_month(month_pillar: str) -> str:
    stem = HEAVENLY_STEMS[(HEAVENLY_STEMS.index(month_pillar[0]) + 1) % 10]
    branch = EARTHLY_BRANCHES[(EARTHLY_BRANCHES.index(month_pillar[1]) + 3) % 12]
    return stem + branch


def mingong_month_branch(month_branch: str, birth_dt: Optional[datetime]) -> str:
    """命宫 uses 中气: after the month's 中气, count as the next month."""
    if birth_dt is None:
        return month_branch
    info = surrounding_jieqi(birth_dt)
    prev_jie = info.get("prev_jie") or {}
    next_qi = info.get("next_qi") or {}
    expected_qi = ZHONGQI_AFTER_JIE.get(prev_jie.get("name") or "")
    if expected_qi and next_qi.get("name") != expected_qi:
        # already passed this month's 中气
        return EARTHLY_BRANCHES[(EARTHLY_BRANCHES.index(month_branch) + 1) % 12]
    if expected_qi and info.get("prev_qi", {}) and info["prev_qi"]["name"] == expected_qi:
        return EARTHLY_BRANCHES[(EARTHLY_BRANCHES.index(month_branch) + 1) % 12]
    return month_branch


def mingong_from_month_hour(year_stem: str, month_branch: str, hour_branch: str) -> str:
    total = MINGONG_INDEX[month_branch] + MINGONG_INDEX[hour_branch]
    num = 14 - total if total < 14 else 26 - total
    branch = MINGONG_BRANCH[num]
    yin_stem_idx = ((HEAVENLY_STEMS.index(year_stem) % 5) * 2 + 2) % 10
    offset = (EARTHLY_BRANCHES.index(branch) - 2) % 12
    stem = HEAVENLY_STEMS[(yin_stem_idx + offset) % 10]
    return stem + branch


def _group_for_branch(branch: str) -> Optional[str]:
    for key in SANHE_GROUPS:
        if branch in key:
            return key
    return None


def shensha_for_pillar(
    *,
    label: str,
    pillar: str,
    day_stem: str,
    day_branch: str,
    year_branch: str,
    month_branch: str,
    year_stem: str,
) -> List[str]:
    stem, branch = pillar[0], pillar[1]
    found: List[str] = []

    def add(name: str) -> None:
        if name not in found:
            found.append(name)

    if branch in TIANYI.get(day_stem, ""):
        add("天乙贵人")
    if branch == WENCHANG.get(day_stem):
        add("文昌贵人")
    if branch == GUOYIN.get(day_stem):
        add("国印贵人")
    if branch == TIANCHU.get(day_stem) or branch == TIANCHU.get(year_stem):
        add("天厨贵人")
    if branch == LU_SHEN.get(day_stem):
        add("禄神")
    if day_stem in YANGREN and branch == YANGREN[day_stem]:
        add("羊刃")
    if branch == JINYU.get(day_stem):
        add("金舆")
    if branch == XUETANG_BY_ELEMENT[STEM_INFO[day_stem]["element"]]:
        add("学堂")

    for anchor in (year_branch, day_branch):
        group = _group_for_branch(anchor)
        if not group:
            continue
        mapping = SANHE_GROUPS[group]
        for name, target in mapping.items():
            if branch == target:
                add(name)

    if stem == YUEDE.get(_group_for_branch(month_branch) or "", ""):
        add("月德贵人")
    tiande = TIANDE.get(month_branch)
    if tiande and (stem == tiande or branch == tiande):
        add("天德贵人")
    if branch == TIANYI_MONTH.get(month_branch):
        add("天医")

    for key, target in GUCHEN.items():
        if year_branch in key and branch == target:
            add("孤辰")
    for key, target in GUASU.items():
        if year_branch in key and branch == target:
            add("寡宿")
    sangmen = EARTHLY_BRANCHES[(EARTHLY_BRANCHES.index(year_branch) + 2) % 12]
    diaoke = EARTHLY_BRANCHES[(EARTHLY_BRANCHES.index(year_branch) - 2) % 12]
    if branch == sangmen:
        add("丧门")
    if branch == diaoke:
        add("吊客")

    if label == "日柱" and pillar in KUIGANG:
        add("魁罡")
    if pillar in SHIE_DABAI:
        add("十恶大败")
    return found


def natal_relations(pillars: Sequence[Dict[str, Any]]) -> Dict[str, List[str]]:
    stems = [(p["label"], p["stem"]) for p in pillars]
    branches = [(p["label"], p["branch"]) for p in pillars]
    stem_notes: List[str] = []
    branch_notes: List[str] = []

    for i in range(len(stems)):
        for j in range(i + 1, len(stems)):
            a_label, a = stems[i]
            b_label, b = stems[j]
            pair = frozenset({a, b})
            if pair in STEM_COMBINATIONS:
                stem_notes.append(f"{a_label}{a}与{b_label}{b}合化{STEM_COMBINATIONS[pair]}")
            if pair in STEM_CLASHES:
                stem_notes.append(f"{a_label}{a}与{b_label}{b}相冲")

    branch_list = [b for _, b in branches]
    for i in range(len(branches)):
        for j in range(i + 1, len(branches)):
            a_label, a = branches[i]
            b_label, b = branches[j]
            pair = frozenset({a, b})
            if pair in BRANCH_SIX_COMBINATIONS:
                branch_notes.append(f"{a_label}{a}与{b_label}{b}六合化{BRANCH_SIX_COMBINATIONS[pair]}")
            if pair in BRANCH_SIX_CLASHES:
                branch_notes.append(f"{a_label}{a}与{b_label}{b}相冲")
            if pair in BRANCH_PUNISHMENT_PAIRS:
                branch_notes.append(f"{a_label}{a}与{b_label}{b}{BRANCH_PUNISHMENT_PAIRS[pair]}")
            if pair in BRANCH_SIX_HARMS:
                branch_notes.append(f"{a_label}{a}与{b_label}{b}相害")
            if a == b and a in BRANCH_SELF_PUNISHMENTS:
                branch_notes.append(f"{a_label}{a}与{b_label}{b}自刑")

    present = set(branch_list)
    for trio, name in BRANCH_THREE_HARMONIES:
        if trio.issubset(present):
            branch_notes.append(f"{''.join(sorted(trio, key=EARTHLY_BRANCHES.index))}三合{name}")
        elif len(trio & present) == 2:
            missing = next(iter(trio - present))
            have = "".join(sorted(trio & present, key=EARTHLY_BRANCHES.index))
            branch_notes.append(f"{have}半合{name}（待{missing}）")

    return {"stem": stem_notes, "branch": branch_notes}


# 流月 follows the twelve 节, starting at 立春 / 寅月.
LIUYUE_JIE: List[Tuple[str, str, int]] = [
    ("寅", "立春", 0),
    ("卯", "惊蛰", 0),
    ("辰", "清明", 0),
    ("巳", "立夏", 0),
    ("午", "芒种", 0),
    ("未", "小暑", 0),
    ("申", "立秋", 0),
    ("酉", "白露", 0),
    ("戌", "寒露", 0),
    ("亥", "立冬", 0),
    ("子", "大雪", 0),
    ("丑", "小寒", 1),
]


def liuyue_month_pillar(year_stem: str, month_branch: str) -> str:
    """Month pillar from 流年 year stem via 五虎遁."""
    year_stem_idx = HEAVENLY_STEMS.index(year_stem)
    yin_stem_idx = ((year_stem_idx % 5) * 2 + 2) % 10
    branch_idx = EARTHLY_BRANCHES.index(month_branch)
    offset_from_yin = (branch_idx - 2) % 12
    month_stem_idx = (yin_stem_idx + offset_from_yin) % 10
    return HEAVENLY_STEMS[month_stem_idx] + month_branch


def _civil_dates_in_span(start_dt: datetime, end_dt: datetime) -> List[date]:
    """Civil dates whose noon falls inside [start_dt, end_dt)."""
    days: List[date] = []
    cursor = start_dt.date()
    last = end_dt.date()
    while cursor <= last:
        noon = datetime(cursor.year, cursor.month, cursor.day, 12, 0)
        if start_dt <= noon < end_dt:
            days.append(cursor)
        cursor += timedelta(days=1)
    return days


def liuri_for_span(start_dt: datetime, end_dt: datetime, day_stem: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for day in _civil_dates_in_span(start_dt, end_dt):
        pillar = day_pillar_from_date(day)
        items.append({
            "date": day.isoformat(),
            "pillar": pillar,
            "stem": pillar[0],
            "branch": pillar[1],
            "ten_god": _ten_god_safe(day_stem, pillar[0]),
        })
    return items


def liuyue_for_year(year: int, day_stem: str, include_liuri: bool = True) -> List[Dict[str, Any]]:
    """Twelve 流月 for a 流年. Nested 流日 is optional so callers can stay lightweight."""
    year_pillar = jiazi_from_index(year - 4)
    year_stem = year_pillar[0]
    months: List[Dict[str, Any]] = []
    starts: List[datetime] = []
    for branch, jie_name, year_offset in LIUYUE_JIE:
        starts.append(jieqi_datetime(year + year_offset, jie_name))
    end_of_chou = jieqi_datetime(year + 1, "立春")
    for idx, (branch, jie_name, year_offset) in enumerate(LIUYUE_JIE):
        start_dt = starts[idx]
        end_dt = starts[idx + 1] if idx + 1 < len(starts) else end_of_chou
        pillar = liuyue_month_pillar(year_stem, branch)
        item: Dict[str, Any] = {
            "index": idx + 1,
            "branch": branch,
            "label": f"{branch}月",
            "jieqi": jie_name,
            "start": start_dt.strftime("%Y-%m-%d %H:%M"),
            "end": end_dt.strftime("%Y-%m-%d %H:%M"),
            "start_date": start_dt.strftime("%Y-%m-%d"),
            "pillar": pillar,
            "stem": pillar[0],
            "ten_god": _ten_god_safe(day_stem, pillar[0]),
        }
        if include_liuri:
            item["liuri"] = liuri_for_span(start_dt, end_dt, day_stem)
        months.append(item)
    return months


def liuri_for_year_month(year: int, month_index: int, day_stem: str) -> List[Dict[str, Any]]:
    """流日 for one 流月. month_index is 1-based (寅月=1 … 丑月=12)."""
    if month_index < 1 or month_index > 12:
        raise ValueError("month_index must be between 1 and 12.")
    months = liuyue_for_year(year, day_stem, include_liuri=False)
    month = months[month_index - 1]
    start_dt = datetime.strptime(month["start"], "%Y-%m-%d %H:%M")
    end_dt = datetime.strptime(month["end"], "%Y-%m-%d %H:%M")
    return liuri_for_span(start_dt, end_dt, day_stem)


def current_liuyue_index(months: Sequence[Dict[str, Any]], now: datetime) -> int:
    stamp = now.strftime("%Y-%m-%d %H:%M")
    for idx, month in enumerate(months):
        if month.get("start") and month.get("end") and month["start"] <= stamp < month["end"]:
            return idx
    return 0


def default_active_luck(luck: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, int]:
    """Pick the default 大运 / 流年 / 流月 indices for 'now'."""
    now = now or datetime.now()
    dayun = luck.get("dayun") or []
    dayun_index = 0
    for idx, item in enumerate(dayun):
        if item.get("start_year") is not None and item["start_year"] <= now.year <= item.get("end_year", item["start_year"]):
            dayun_index = idx
            break
    years = (dayun[dayun_index].get("liunian") or []) if dayun else []
    liunian_index = 0
    for idx, item in enumerate(years):
        if item.get("year") == now.year:
            liunian_index = idx
            break
    return {
        "dayun_index": dayun_index,
        "liunian_index": liunian_index,
        "year": int(years[liunian_index]["year"]) if years else now.year,
    }


def attach_default_transits(
    luck: Dict[str, Any],
    day_stem: str,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Attach only the default active year's 流月 and that month's 流日."""
    now = now or datetime.now()
    active = default_active_luck(luck, now)
    dayun = luck.get("dayun") or []
    if not dayun:
        luck["active"] = active
        return luck
    year_item = dayun[active["dayun_index"]]["liunian"][active["liunian_index"]]
    months = liuyue_for_year(int(year_item["year"]), day_stem, include_liuri=False)
    liuyue_index = current_liuyue_index(months, now) if int(year_item["year"]) == now.year else 0
    if 0 <= liuyue_index < len(months):
        months[liuyue_index]["liuri"] = liuri_for_year_month(int(year_item["year"]), liuyue_index + 1, day_stem)
    year_item["liuyue"] = months
    active["liuyue_index"] = liuyue_index
    luck["active"] = active
    return luck


def luck_direction(year_stem: str, gender: Optional[str]) -> Optional[str]:
    if gender not in ("男", "女"):
        return None
    yang_year = STEM_INFO[year_stem]["polarity"] == "阳"
    male = gender == "男"
    forward = (yang_year and male) or ((not yang_year) and (not male))
    return "forward" if forward else "backward"


def _parse_term_dt(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M")


def compute_luck(
    *,
    birth_dt: datetime,
    month_pillar: str,
    day_stem: str,
    year_stem: str,
    gender: Optional[str],
    birth_year: int,
) -> Optional[Dict[str, Any]]:
    direction = luck_direction(year_stem, gender)
    if direction is None:
        return None
    info = surrounding_jieqi(birth_dt)
    target = info["next_jie"] if direction == "forward" else info["prev_jie"]
    if not target:
        return None
    target_dt = _parse_term_dt(target["datetime"])
    delta = abs(target_dt - birth_dt)
    total_minutes = int(delta.total_seconds() // 60)
    # 3 days = 1 year = 4320 minutes; 1 month = 360 minutes; 1 luck-day = 12 minutes.
    years = total_minutes // 4320
    rem = total_minutes % 4320
    months = rem // 360
    rem %= 360
    days = rem // 12
    hours = (rem % 12) * 2

    start_dt = _add_ymd_h(birth_dt, years, months, days, hours)
    start_year = start_dt.year
    start_age = max(1, start_year - birth_year)
    step = 1 if direction == "forward" else -1
    dayun: List[Dict[str, Any]] = []
    for i in range(10):
        pillar = next_jiazi(month_pillar, step * (i + 1))
        y = start_year + i * 10
        age = start_age + i * 10
        liunian = []
        for k in range(10):
            ly = y + k
            lp = jiazi_from_index(ly - 4)
            liunian.append({
                "year": ly,
                "age": age + k,
                "pillar": lp,
                "stem": lp[0],
                "branch": lp[1],
                "ten_god": _ten_god_safe(day_stem, lp[0]),
                "nayin": None,
            })
        dayun.append({
            "index": i + 1,
            "pillar": pillar,
            "stem": pillar[0],
            "branch": pillar[1],
            "ten_god": _ten_god_safe(day_stem, pillar[0]),
            "nayin": None,
            "changsheng": changsheng_of(day_stem, pillar[1]),
            "start_year": y,
            "end_year": y + 9,
            "start_age": age,
            "liunian": liunian,
        })

    return {
        "direction": "顺排" if direction == "forward" else "逆排",
        "rule": "阳男阴女顺排，阴男阳女逆排",
        "target_jie": target,
        "start_after": {
            "years": years,
            "months": months,
            "days": days,
            "hours": hours,
            "text": f"出生后 {years} 年 {months} 个月 {days} 天 {hours} 小时起运",
        },
        "jiaoyun": start_dt.strftime("%Y-%m-%d %H:%M"),
        "jiaoyun_text": start_dt.strftime("%Y年%m月%d日%H时%M分"),
        "huanyun_text": f"每逢尾数带 {start_year % 10} 的年份换运",
        "start_year": start_year,
        "start_age": start_age,
        "dayun": dayun,
    }


def _add_ymd_h(dt: datetime, years: int, months: int, days: int, hours: int) -> datetime:
    year = dt.year + years
    month = dt.month + months
    year += (month - 1) // 12
    month = (month - 1) % 12 + 1
    day = dt.day
    # clamp day for shorter months
    for candidate in range(day, 0, -1):
        try:
            base = datetime(year, month, candidate, dt.hour, dt.minute)
            break
        except ValueError:
            continue
    else:
        base = datetime(year, month, 1, dt.hour, dt.minute)
    return base + timedelta(days=days, hours=hours)


def _ten_god_safe(day_master: str, stem: str) -> str:
    from .paipan import ten_god
    return ten_god(day_master, stem)
