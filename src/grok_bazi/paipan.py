"""Single-person Bazi Paipan (单人八字排盘) engine with professional options.

Supports:
- True Solar Time (真太阳时): longitude offset from 120°E + Equation of Time (均时差)
- Built-in major Chinese cities longitude dictionary + custom longitude
- Daylight Saving Time (夏令时): subtracts 1 hour prior to solar calculation
- Late Zi-hour rule (晚子时): next_day (default) or same_day
- Simple vs Pro display mode: Hidden Stems (地支藏干), Ten Gods (十神), and 60-Jiazi Nayin (纳音)
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import math
from typing import Any, Dict, List, Optional, Tuple

from .engine import (
    BRANCH_ELEMENT,
    CONTROLLING_CYCLE,
    EARTHLY_BRANCHES,
    FIVE_ELEMENTS,
    GENERATING_CYCLE,
    HEAVENLY_STEMS,
    STEM_INFO,
    day_pillar_from_date,
    jiazi_from_index,
    parse_bazi_pillars,
    year_pillar_from_date,
    zodiac_from_date,
)
from .lunar import resolve_birth_date

# Major Chinese cities (East longitude in degrees)
CITY_LONGITUDES: Dict[str, float] = {
    "北京": 116.41,
    "上海": 121.47,
    "天津": 117.20,
    "重庆": 106.55,
    "济南": 117.00,
    "青岛": 120.38,
    "广州": 113.26,
    "深圳": 114.06,
    "杭州": 120.15,
    "南京": 118.80,
    "武汉": 114.30,
    "成都": 104.07,
    "西安": 108.94,
    "郑州": 113.62,
    "沈阳": 123.43,
    "哈尔滨": 126.53,
    "昆明": 102.83,
    "拉萨": 91.11,
    "乌鲁木齐": 87.62,
    "台北": 121.56,
    "香港": 114.17,
}

CITY_ALIASES: Dict[str, str] = {
    "beijing": "北京",
    "shanghai": "上海",
    "tianjin": "天津",
    "chongqing": "重庆",
    "jinan": "济南",
    "qingdao": "青岛",
    "guangzhou": "广州",
    "shenzhen": "深圳",
    "hangzhou": "杭州",
    "nanjing": "南京",
    "wuhan": "武汉",
    "chengdu": "成都",
    "xian": "西安",
    "xi'an": "西安",
    "zhengzhou": "郑州",
    "shenyang": "沈阳",
    "harbin": "哈尔滨",
    "kunming": "昆明",
    "lhasa": "拉萨",
    "urumqi": "乌鲁木齐",
    "taipei": "台北",
    "hongkong": "香港",
    "hong kong": "香港",
}

# 地支藏干 (Main Qi, Middle Qi, Residual Qi)
HIDDEN_STEMS: Dict[str, List[str]] = {
    "子": ["癸"],
    "丑": ["己", "癸", "辛"],
    "寅": ["甲", "丙", "戊"],
    "卯": ["乙"],
    "辰": ["戊", "乙", "癸"],
    "巳": ["丙", "庚", "戊"],
    "午": ["丁", "己"],
    "未": ["己", "丁", "乙"],
    "申": ["庚", "壬", "戊"],
    "酉": ["辛"],
    "戌": ["戊", "辛", "丁"],
    "亥": ["壬", "甲"],
}

# 六十甲子纳音 (30 pairs covering indices 0..59 in 60-Jiazi order)
_NAYIN_PAIRS: List[str] = [
    "海中金", "炉中火", "大林木", "路旁土", "剑锋金",
    "山头火", "涧下水", "城头土", "白蜡金", "杨柳木",
    "泉中水", "屋上土", "霹雳火", "松柏木", "长流水",
    "砂中金", "山下火", "平地木", "壁上土", "金箔金",
    "覆灯火", "天河水", "大驿土", "钗钏金", "桑柘木",
    "大溪水", "沙中土", "天上火", "石榴木", "大海水",
]

NAYIN_MAP: Dict[str, str] = {
    jiazi_from_index(i): _NAYIN_PAIRS[i // 2] for i in range(60)
}

# Approximate solar-term start dates (month, day, branch_index_in_EARTHLY_BRANCHES)
# Ordered chronologically within a Gregorian year
_SOLAR_TERM_MONTHS: List[Tuple[int, int, int]] = [
    (1, 6, 1),    # 小寒 -> 丑月 (1)
    (2, 4, 2),    # 立春 -> 寅月 (2)
    (3, 6, 3),    # 惊蛰 -> 卯月 (3)
    (4, 5, 4),    # 清明 -> 辰月 (4)
    (5, 6, 5),    # 立夏 -> 巳月 (5)
    (6, 6, 6),    # 芒种 -> 午月 (6)
    (7, 7, 7),    # 小暑 -> 未月 (7)
    (8, 8, 8),    # 立秋 -> 申月 (8)
    (9, 8, 9),    # 白露 -> 酉月 (9)
    (10, 8, 10),  # 寒露 -> 戌月 (10)
    (11, 7, 11),  # 立冬 -> 亥月 (11)
    (12, 7, 0),   # 大雪 -> 子月 (0)
]


def resolve_longitude(city: Optional[str] = None, lon: Optional[float] = None) -> Tuple[float, str]:
    """Return (longitude_deg, label)."""
    if lon is not None:
        return float(lon), f"自定义经度 {float(lon):.2f}°E"
    if city and city.strip():
        raw = city.strip()
        if raw in CITY_LONGITUDES:
            return CITY_LONGITUDES[raw], f"{raw} ({CITY_LONGITUDES[raw]:.2f}°E)"
        alias = CITY_ALIASES.get(raw.lower())
        if alias:
            return CITY_LONGITUDES[alias], f"{alias} ({CITY_LONGITUDES[alias]:.2f}°E)"
        raise ValueError(
            f"Unknown city '{city}'. Pass --lon <degrees> or use one of: {', '.join(CITY_LONGITUDES.keys())}"
        )
    return 120.0, "东经120°标准时 (120.00°E)"


def equation_of_time_minutes(d: date) -> float:
    """Equation of Time (均时差) in minutes for a given solar date."""
    day_of_year = d.timetuple().tm_yday
    b = 2.0 * math.pi * (day_of_year - 81) / 365.0
    return 9.87 * math.sin(2.0 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def adjust_solar_datetime(
    dt: datetime,
    *,
    true_solar: bool = False,
    city: Optional[str] = None,
    lon: Optional[float] = None,
    dst: bool = False,
) -> Dict[str, Any]:
    """Apply optional DST (-1h) and True Solar Time (longitude + EoT) corrections."""
    working = dt
    dst_offset_min = 0.0
    if dst:
        working = working - timedelta(hours=1)
        dst_offset_min = -60.0

    lon_deg, lon_label = resolve_longitude(city=city, lon=lon)
    lon_offset_min = 0.0
    eot_min = 0.0
    if true_solar:
        lon_offset_min = (lon_deg - 120.0) * 4.0
        eot_min = equation_of_time_minutes(working.date())
        working = working + timedelta(minutes=lon_offset_min + eot_min)

    return {
        "clock_time": dt.strftime("%Y-%m-%d %H:%M"),
        "effective_time": working.strftime("%Y-%m-%d %H:%M"),
        "effective_dt": working,
        "dst_applied": dst,
        "dst_offset_minutes": dst_offset_min,
        "true_solar_applied": true_solar,
        "longitude": lon_deg,
        "location_label": lon_label,
        "longitude_offset_minutes": round(lon_offset_min, 2),
        "eot_minutes": round(eot_min, 2),
        "total_offset_minutes": round(dst_offset_min + lon_offset_min + eot_min, 2),
    }


def month_pillar_from_date(d: date, year_pillar: str) -> str:
    """Compute Month Pillar (月柱) using approximate solar terms and Five-Tigers Escape (五虎遁)."""
    md = (d.month, d.day)
    branch_idx = 0  # Jan 1-5 is still previous year's 子月
    for m, day_start, b_idx in _SOLAR_TERM_MONTHS:
        if md >= (m, day_start):
            branch_idx = b_idx

    year_stem_idx = HEAVENLY_STEMS.index(year_pillar[0])
    # 五虎遁: 甲己之年丙作首 -> 寅月(branch_idx=2) stem index
    yin_stem_idx = ((year_stem_idx % 5) * 2 + 2) % 10
    offset_from_yin = (branch_idx - 2) % 12
    month_stem_idx = (yin_stem_idx + offset_from_yin) % 10
    return HEAVENLY_STEMS[month_stem_idx] + EARTHLY_BRANCHES[branch_idx]


def hour_pillar_from_datetime(dt: datetime, day_pillar: str) -> str:
    """Compute Hour Pillar (时柱) using Five-Rats Escape (五鼠遁)."""
    hour_branch_idx = ((dt.hour + 1) // 2) % 12
    day_stem_idx = HEAVENLY_STEMS.index(day_pillar[0])
    # 五鼠遁: 甲己还加甲 -> 子时(branch_idx=0) stem index
    zi_stem_idx = (day_stem_idx % 5) * 2
    hour_stem_idx = (zi_stem_idx + hour_branch_idx) % 10
    return HEAVENLY_STEMS[hour_stem_idx] + EARTHLY_BRANCHES[hour_branch_idx]


def ten_god(day_master: str, target_stem: str) -> str:
    """Compute Ten God (十神) of target_stem relative to day_master."""
    dm_el = STEM_INFO[day_master]["element"]
    dm_pol = STEM_INFO[day_master]["polarity"]
    tg_el = STEM_INFO[target_stem]["element"]
    tg_pol = STEM_INFO[target_stem]["polarity"]
    same_pol = dm_pol == tg_pol

    if dm_el == tg_el:
        return "比肩" if same_pol else "劫财"
    if (dm_el, tg_el) in GENERATING_CYCLE:
        return "食神" if same_pol else "伤官"
    if (dm_el, tg_el) in CONTROLLING_CYCLE:
        return "偏财" if same_pol else "正财"
    if (tg_el, dm_el) in CONTROLLING_CYCLE:
        return "七杀" if same_pol else "正官"
    if (tg_el, dm_el) in GENERATING_CYCLE:
        return "偏印" if same_pol else "正印"
    return "未知"


def nayin_for_pillar(pillar: str) -> str:
    return NAYIN_MAP.get(pillar, "未知")


def _parse_birth_time(time_str: Optional[str]) -> Optional[Tuple[int, int]]:
    if not time_str or not time_str.strip():
        return None
    parts = time_str.strip().split(":")
    if len(parts) < 2:
        raise ValueError(f"Invalid birth_time '{time_str}'. Expected HH:MM (24-hour format).")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Invalid birth_time '{time_str}'. Hour must be 00-23 and minute 00-59.")
    return hour, minute


def build_paipan(
    *,
    name: str = "命主",
    birth_date: Optional[str] = None,
    birth_time: Optional[str] = None,
    bazi: Optional[str] = None,
    zodiac: Optional[str] = None,
    gender: Optional[str] = None,
    calendar: str = "solar",
    leap_month: bool = False,
    true_solar: bool = False,
    city: Optional[str] = None,
    lon: Optional[float] = None,
    dst: bool = False,
    late_zi: str = "next_day",
    mode: str = "simple",
) -> Dict[str, Any]:
    """Generate a single-person Bazi Paipan (单人八字排盘)."""
    if late_zi not in ("next_day", "same_day"):
        raise ValueError("late_zi must be 'next_day' or 'same_day'.")
    if mode not in ("simple", "pro"):
        raise ValueError("mode must be 'simple' or 'pro'.")

    time_meta: Optional[Dict[str, Any]] = None
    late_zi_triggered = False
    pillar_labels: List[str] = []
    pillars: List[str] = []
    resolved_zodiac = zodiac.strip() if zodiac and zodiac.strip() else None

    if bazi and bazi.strip():
        pillars = parse_bazi_pillars(bazi)
        if len(pillars) == 4:
            pillar_labels = ["年柱", "月柱", "日柱", "时柱"]
        elif len(pillars) == 3:
            pillar_labels = ["年柱", "月柱", "日柱"]
        elif len(pillars) == 2:
            pillar_labels = ["年柱", "日柱"]
        else:
            pillar_labels = ["日柱"]
        if birth_date and birth_date.strip() and not resolved_zodiac:
            solar_d, _ = resolve_birth_date(birth_date, calendar=calendar, leap=leap_month)
            resolved_zodiac = zodiac_from_date(solar_d)
    elif birth_date and birth_date.strip():
        d, calendar_label = resolve_birth_date(birth_date, calendar=calendar, leap=leap_month)
        hm = _parse_birth_time(birth_time)
        has_time = hm is not None
        dt = datetime(d.year, d.month, d.day, hm[0], hm[1]) if hm else datetime(d.year, d.month, d.day, 12, 0)

        adj = adjust_solar_datetime(dt, true_solar=true_solar, city=city, lon=lon, dst=dst)
        eff_dt: datetime = adj["effective_dt"]
        eff_date = eff_dt.date()

        if not resolved_zodiac:
            resolved_zodiac = zodiac_from_date(eff_date)

        year_p = year_pillar_from_date(eff_date)
        month_p = month_pillar_from_date(eff_date, year_p)

        day_calc_date = eff_date
        if has_time and eff_dt.hour == 23:
            late_zi_triggered = True
            if late_zi == "next_day":
                day_calc_date = eff_date + timedelta(days=1)

        day_p = day_pillar_from_date(day_calc_date)
        if has_time:
            hour_p = hour_pillar_from_datetime(eff_dt, day_p)
            pillars = [year_p, month_p, day_p, hour_p]
            pillar_labels = ["年柱", "月柱", "日柱", "时柱"]
        else:
            pillars = [year_p, month_p, day_p]
            pillar_labels = ["年柱", "月柱", "日柱"]

        time_meta = {k: v for k, v in adj.items() if k != "effective_dt"}
        time_meta["has_birth_time"] = has_time
        time_meta["late_zi_rule"] = late_zi
        time_meta["late_zi_triggered"] = late_zi_triggered
        time_meta["day_pillar_date"] = day_calc_date.isoformat()
        time_meta["calendar"] = calendar_label
        time_meta["input_birth_date"] = birth_date.strip()
        time_meta["solar_birth_date"] = d.isoformat()
        time_meta["leap_month"] = bool(leap_month)
    else:
        raise ValueError("Provide either birth_date (YYYY-MM-DD) or bazi pillars for paipan.")

    day_idx = pillar_labels.index("日柱")
    day_pillar = pillars[day_idx]
    day_master = day_pillar[0]
    dm_info = STEM_INFO[day_master]

    five_elements = {el: 0 for el in FIVE_ELEMENTS}
    pillar_details: List[Dict[str, Any]] = []
    for label, p in zip(pillar_labels, pillars):
        stem, branch = p[0], p[1]
        five_elements[STEM_INFO[stem]["element"]] += 1
        five_elements[BRANCH_ELEMENT[branch]] += 1

        hidden = HIDDEN_STEMS[branch]
        detail: Dict[str, Any] = {
            "label": label,
            "pillar": p,
            "stem": stem,
            "stem_element": STEM_INFO[stem]["element"],
            "stem_polarity": STEM_INFO[stem]["polarity"],
            "branch": branch,
            "branch_element": BRANCH_ELEMENT[branch],
            "ten_god": "日主" if label == "日柱" else ten_god(day_master, stem),
            "hidden_stems": [
                {
                    "stem": hs,
                    "element": STEM_INFO[hs]["element"],
                    "polarity": STEM_INFO[hs]["polarity"],
                    "ten_god": ten_god(day_master, hs),
                    "qi": ("本气", "中气", "余气")[min(i, 2)],
                }
                for i, hs in enumerate(hidden)
            ],
            "nayin": nayin_for_pillar(p),
        }
        pillar_details.append(detail)

    five_elements_hidden = dict(five_elements)
    for detail in pillar_details:
        for hs in detail["hidden_stems"]:
            five_elements_hidden[hs["element"]] += 1

    month_detail = next((p for p in pillar_details if p["label"] == "月柱"), None)
    day_master_detail = _day_master_summary(
        day_master=day_master,
        five_elements=five_elements,
        month_branch=month_detail["branch"] if month_detail else None,
        day_branch=day_pillar[1],
    )

    gender_label = (gender or "").strip() or None
    return {
        "name": name.strip() or "命主",
        "gender": gender_label,
        "calendar": (calendar or "solar").strip() or "solar",
        "mode": mode,
        "zodiac": resolved_zodiac,
        "pillars_str": " ".join(pillars),
        "pillars": pillar_details,
        "day_pillar": day_pillar,
        "day_master": f"{day_master} ({dm_info['polarity']}{dm_info['element']})",
        "day_master_detail": day_master_detail,
        "five_elements": five_elements,
        "five_elements_hidden": five_elements_hidden,
        "missing_elements": [el for el in FIVE_ELEMENTS if five_elements[el] == 0],
        "strongest_elements": [
            el for el, count in five_elements.items() if count == max(five_elements.values())
        ],
        "time_meta": time_meta,
    }


def _day_master_summary(
    *,
    day_master: str,
    five_elements: Dict[str, int],
    month_branch: Optional[str],
    day_branch: str,
) -> Dict[str, Any]:
    info = STEM_INFO[day_master]
    element = info["element"]
    polarity = info["polarity"]
    total = sum(five_elements.values()) or 1
    same = five_elements.get(element, 0)
    # Resource element generates the Day Master.
    resource = next(src for src, dst in GENERATING_CYCLE if dst == element)
    support = same + five_elements.get(resource, 0)
    drain_els = [dst for src, dst in GENERATING_CYCLE if src == element]
    drain_els += [dst for src, dst in CONTROLLING_CYCLE if src == element]
    drain_els += [src for src, dst in CONTROLLING_CYCLE if dst == element]
    drain = sum(five_elements.get(el, 0) for el in set(drain_els))
    month_el = BRANCH_ELEMENT.get(month_branch or "", "")
    seasonal = "得令" if month_el == element or month_el == resource else "不得令"
    if support >= drain + 1:
        strength = "偏旺"
    elif drain >= support + 1:
        strength = "偏弱"
    else:
        strength = "中和"
    missing = [el for el in FIVE_ELEMENTS if five_elements.get(el, 0) == 0]
    strongest = [el for el, count in five_elements.items() if count == max(five_elements.values())]
    summary = (
        f"日主{day_master}{polarity}{element}，月令{month_branch or '未提供'}（{seasonal}），"
        f"盘面呈{strength}。最旺{'、'.join(strongest)}"
        + (f"，偏缺{'、'.join(missing)}" if missing else "，五行俱全")
        + f"。日支{day_branch}为配偶宫。"
    )
    return {
        "stem": day_master,
        "element": element,
        "polarity": polarity,
        "label": f"{day_master} ({polarity}{element})",
        "month_branch": month_branch,
        "seasonal": seasonal,
        "strength": strength,
        "support_count": support,
        "drain_count": drain,
        "share": round(same / total, 3),
        "spouse_palace": day_branch,
        "missing_elements": missing,
        "strongest_elements": strongest,
        "summary": summary,
    }


def format_paipan_markdown(paipan: Dict[str, Any], analysis: Optional[str] = None, provider: str = "demo", model: str = "") -> str:
    lines: List[str] = [
        f"# Single-Person Bazi Paipan / 单人八字排盘 ({paipan['mode'].upper()})",
        "",
        f"- **Name / 命主**: {paipan['name']}",
        f"- **Four Pillars / 命盘柱位**: `{paipan['pillars_str']}`",
        f"- **Day Master / 日主**: {paipan['day_master']}",
    ]
    if paipan.get("zodiac"):
        lines.append(f"- **Zodiac / 太阳星座**: {paipan['zodiac']}")

    tm = paipan.get("time_meta")
    if tm:
        lines.extend([
            f"- **Clock Time / 钟表时间**: {tm['clock_time']} (夏令时: {'是 -60分' if tm['dst_applied'] else '否'})",
            f"- **Effective Solar Time / 排盘时间**: {tm['effective_time']} (真太阳时: {'开启' if tm['true_solar_applied'] else '关闭'} · {tm['location_label']} · 总修正 {tm['total_offset_minutes']:+.2f} 分)",
            f"- **Late Zi Rule / 晚子时规则**: `{tm['late_zi_rule']}` (触发: {'是' if tm['late_zi_triggered'] else '否'} · 日柱基准日: {tm['day_pillar_date']})",
        ])

    el_summary = " / ".join(f"{el}:{paipan['five_elements'][el]}" for el in FIVE_ELEMENTS)
    lines.append(f"- **Five Elements / 五行统计**: {el_summary}")
    lines.append("")

    if paipan["mode"] == "pro":
        lines.extend([
            "| 柱位 | 干支 | 天干十神 | 地支藏干（十神） | 纳音 |",
            "|---|---|---|---|---|",
        ])
        for p in paipan["pillars"]:
            hidden_str = "、".join(f"{h['stem']}({h['ten_god']})" for h in p["hidden_stems"])
            lines.append(f"| {p['label']} | **{p['pillar']}** | {p['ten_god']} | {hidden_str} | {p['nayin']} |")
    else:
        lines.extend([
            "| 柱位 | 干支 | 天干五行 | 地支五行 |",
            "|---|---|---|---|",
        ])
        for p in paipan["pillars"]:
            lines.append(f"| {p['label']} | **{p['pillar']}** | {p['stem_polarity']}{p['stem_element']} | {p['branch_element']} |")

    if analysis:
        lines.extend([
            "",
            f"## Narrative Reading / 命盘简要解读 (`{provider}` · `{model}`)",
            "",
            analysis.strip(),
        ])

    lines.extend([
        "",
        "---",
        "*Disclaimer: For cultural exploration and entertainment only. / 仅供传统文化研究与娱乐参考。*",
        "",
    ])
    return "\n".join(lines)
