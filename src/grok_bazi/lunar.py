"""Compact Chinese lunar-to-solar conversion for 1900-2100.

Uses the widely published lunar-year bit table. Zero third-party dependencies.
"""

from __future__ import annotations

from datetime import date, timedelta
import re
from typing import Dict, Tuple

_FOUR_DIGIT_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")

# Each entry encodes leap month, month lengths, and new-year offset for one lunar year.
_LUNAR_INFO = [
    0x04BD8, 0x04AE0, 0x0A570, 0x054D5, 0x0D260, 0x0D950, 0x16554, 0x056A0, 0x09AD0, 0x055D2,
    0x04AE0, 0x0A5B6, 0x0A4D0, 0x0D250, 0x1D255, 0x0B540, 0x0D6A0, 0x0ADA2, 0x095B0, 0x14977,
    0x04970, 0x0A4B0, 0x0B4B5, 0x06A50, 0x06D40, 0x1AB54, 0x02B60, 0x09570, 0x052F2, 0x04970,
    0x06566, 0x0D4A0, 0x0EA50, 0x06E95, 0x05AD0, 0x02B60, 0x186E3, 0x092E0, 0x1C8D7, 0x0C950,
    0x0D4A0, 0x1D8A6, 0x0B550, 0x056A0, 0x1A5B4, 0x025D0, 0x092D0, 0x0D2B2, 0x0A950, 0x0B557,
    0x06CA0, 0x0B550, 0x15355, 0x04DA0, 0x0A5D0, 0x14573, 0x052D0, 0x0A9A8, 0x0E950, 0x06AA0,
    0x0AEA6, 0x0AB50, 0x04B60, 0x0AAE4, 0x0A570, 0x05260, 0x0F263, 0x0D950, 0x05B57, 0x056A0,
    0x096D0, 0x04DD5, 0x04AD0, 0x0A4D0, 0x0D4D4, 0x0D250, 0x0D558, 0x0B540, 0x0B5A0, 0x195A6,
    0x095B0, 0x049B0, 0x0A974, 0x0A4B0, 0x0B27A, 0x06A50, 0x06D40, 0x0AF46, 0x0AB60, 0x09570,
    0x04AF5, 0x04970, 0x064B0, 0x074A3, 0x0EA50, 0x06B58, 0x055C0, 0x0AB60, 0x096D5, 0x092E0,
    0x0C960, 0x0D954, 0x0D4A0, 0x0DA50, 0x07552, 0x056A0, 0x0ABB7, 0x025D0, 0x092D0, 0x0CAB5,
    0x0A950, 0x0B4A0, 0x0BAA4, 0x0AD50, 0x055D9, 0x04BA0, 0x0A5B0, 0x15176, 0x052B0, 0x0A930,
    0x07954, 0x06AA0, 0x0AD50, 0x05B52, 0x04B60, 0x0A6E6, 0x0A4E0, 0x0D260, 0x0EA65, 0x0D530,
    0x05AA0, 0x076A3, 0x096D0, 0x04AFB, 0x04AD0, 0x0A4D0, 0x1D0B6, 0x0D250, 0x0D520, 0x0DD45,
    0x0B5A0, 0x056D0, 0x055B2, 0x049B0, 0x0A577, 0x0A4B0, 0x0AA50, 0x1B255, 0x06D20, 0x0ADA0,
    0x14B63, 0x09370, 0x049F8, 0x04970, 0x064B0, 0x168A6, 0x0EA50, 0x06B20, 0x1A6C4, 0x0AAE0,
    0x0A2E0, 0x0D2E3, 0x0C960, 0x0D557, 0x0D4A0, 0x0DA50, 0x05D55, 0x056A0, 0x0A6D0, 0x055D4,
    0x052D0, 0x0A9B8, 0x0A950, 0x0B4A0, 0x0B6A6, 0x0AD50, 0x055A0, 0x0ABA4, 0x0A5B0, 0x052B0,
    0x0B273, 0x06930, 0x07337, 0x06AA0, 0x0AD50, 0x14B55, 0x04B60, 0x0A570, 0x054E4, 0x0D160,
    0x0E968, 0x0D520, 0x0DAA0, 0x16AA6, 0x056D0, 0x04AE0, 0x0A9D4, 0x0A2D0, 0x0D150, 0x0F252,
    0x0D520,
]


def _year_info(year: int) -> int:
    if year < 1900 or year > 2100:
        raise ValueError("Lunar conversion supports years 1900-2100.")
    return _LUNAR_INFO[year - 1900]


def leap_month(year: int) -> int:
    return _year_info(year) & 0xF


def leap_days(year: int) -> int:
    if leap_month(year):
        return 30 if (_year_info(year) & 0x10000) else 29
    return 0


def month_days(year: int, month: int) -> int:
    return 30 if (_year_info(year) & (0x10000 >> month)) else 29


def year_days(year: int) -> int:
    total = 348
    info = _year_info(year)
    bit = 0x8000
    while bit > 0x8:
        if info & bit:
            total += 1
        bit >>= 1
    return total + leap_days(year)


def lunar_to_solar(year: int, month: int, day: int, leap: bool = False) -> date:
    """Convert a Chinese lunar date to a Gregorian date."""
    if not (1 <= month <= 12 and 1 <= day <= 30):
        raise ValueError("Lunar month must be 1-12 and day must be 1-30.")
    leap_m = leap_month(year)
    if leap and leap_m != month:
        raise ValueError(f"Lunar year {year} has no leap month {month}.")
    max_day = leap_days(year) if leap else month_days(year, month)
    if day > max_day:
        raise ValueError(f"Lunar day {day} is out of range for {year}-{month:02d}.")

    offset = 0
    for y in range(1900, year):
        offset += year_days(y)
    for m in range(1, month):
        offset += month_days(year, m)
        if m == leap_m:
            offset += leap_days(year)
    if leap:
        offset += month_days(year, month)
    offset += day - 1
    return date(1900, 1, 31) + timedelta(days=offset)


LUNAR_MONTH_NAMES = ["正", "二", "三", "四", "五", "六", "七", "八", "九", "十", "冬", "腊"]
LUNAR_DAY_NAMES = [
    "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
    "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
    "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
]
SHENGXIAO = ["鼠", "牛", "虎", "兔", "龙", "蛇", "马", "羊", "猴", "鸡", "狗", "猪"]
HOUR_BRANCHES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]


def solar_to_lunar(d: date) -> Dict[str, object]:
    """Convert a Gregorian date to Chinese lunar year/month/day."""
    if d < date(1900, 1, 31) or d > date(2100, 12, 31):
        raise ValueError("Lunar conversion supports 1900-01-31 through 2100-12-31.")
    offset = (d - date(1900, 1, 31)).days
    lunar_year = 1900
    while lunar_year <= 2100:
        year_len = year_days(lunar_year)
        if offset < year_len:
            break
        offset -= year_len
        lunar_year += 1
    leap_m = leap_month(lunar_year)
    for month in range(1, 13):
        days = month_days(lunar_year, month)
        if offset < days:
            return {"year": lunar_year, "month": month, "day": offset + 1, "leap": False}
        offset -= days
        if leap_m == month:
            days = leap_days(lunar_year)
            if offset < days:
                return {"year": lunar_year, "month": month, "day": offset + 1, "leap": True}
            offset -= days
    raise ValueError(f"Unable to convert solar date {d.isoformat()} to lunar.")


def hour_branch_index(hour: int) -> int:
    return ((hour + 1) // 2) % 12


def format_lunar_datetime(d: date, hour: int | None = None) -> Dict[str, object]:
    lunar = solar_to_lunar(d)
    month_name = LUNAR_MONTH_NAMES[int(lunar["month"]) - 1]
    leap_prefix = "闰" if lunar["leap"] else ""
    day_name = LUNAR_DAY_NAMES[int(lunar["day"]) - 1]
    shichen = None
    if hour is not None:
        shichen = HOUR_BRANCHES[hour_branch_index(hour)] + "时"
    ganzhi_year_index = (int(lunar["year"]) - 4) % 60
    shengxiao = SHENGXIAO[(int(lunar["year"]) - 4) % 12]
    text = f"{lunar['year']}年(生肖{shengxiao}){leap_prefix}{month_name}月{day_name}"
    if shichen:
        text += shichen
    return {
        **lunar,
        "shengxiao": shengxiao,
        "month_name": f"{leap_prefix}{month_name}月",
        "day_name": day_name,
        "shichen": shichen,
        "text": text,
        "ganzhi_year_index": ganzhi_year_index,
    }


def resolve_birth_date(date_str: str, calendar: str = "solar", leap: bool = False) -> Tuple[date, str]:
    """Return (solar_date, calendar_label)."""
    raw = (date_str or "").strip()
    if not raw:
        raise ValueError("Birth date is required.")
    matched = _FOUR_DIGIT_DATE.fullmatch(raw)
    if not matched:
        raise ValueError(f"Invalid birth_date '{date_str}'. Expected YYYY-MM-DD with a 4-digit year.")
    cal = (calendar or "solar").strip().lower()
    if cal in ("solar", "gregorian", "公历", "阳历"):
        try:
            parsed = date.fromisoformat(raw)
        except ValueError as exc:
            raise ValueError(f"Invalid solar birth_date '{date_str}'. Expected YYYY-MM-DD with a 4-digit year.") from exc
        if parsed.year < 1000 or parsed.year > 9999:
            raise ValueError(f"Invalid solar birth_date '{date_str}'. Year must be a 4-digit value.")
        return parsed, "公历"
    if cal in ("lunar", "农历", "阴历"):
        y, m, d = (int(matched.group(1)), int(matched.group(2)), int(matched.group(3)))
        solar = lunar_to_solar(y, m, d, leap=leap)
        return solar, "农历"
    raise ValueError("calendar must be 'solar'/'公历' or 'lunar'/'农历'.")
