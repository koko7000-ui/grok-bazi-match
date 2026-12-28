"""Minute-level solar terms (节气) using the 寿星天文历 solar longitude model."""

from __future__ import annotations

from datetime import datetime, timedelta
import math
from typing import Dict, List, Optional, Tuple

from .shouxing_data import DT_AT, NUT_B, XL0

PI_2 = 2 * math.pi
ONE_THIRD = 1.0 / 3.0
SECOND_PER_DAY = 86400
SECOND_PER_RAD = 648000 / math.pi
J2000 = 2451545.0

# Index 0 of the yearly table is previous year's 大雪.
JIEQI_NAMES: List[str] = [
    "大雪", "冬至", "小寒", "大寒", "立春", "雨水", "惊蛰", "春分",
    "清明", "谷雨", "立夏", "小满", "芒种", "夏至", "小暑", "大暑",
    "立秋", "处暑", "白露", "秋分", "寒露", "霜降", "立冬", "小雪",
    "大雪", "冬至", "小寒",
]

# 十二节 (month boundaries), not 中气.
JIE_NAMES = {"小寒", "立春", "惊蛰", "清明", "立夏", "芒种", "小暑", "立秋", "白露", "寒露", "立冬", "大雪"}
QI_NAMES = {"大寒", "雨水", "春分", "谷雨", "小满", "夏至", "大暑", "处暑", "秋分", "霜降", "小雪", "冬至"}

# Month branch that begins at each 节.
JIE_TO_BRANCH = {
    "立春": "寅", "惊蛰": "卯", "清明": "辰", "立夏": "巳",
    "芒种": "午", "小暑": "未", "立秋": "申", "白露": "酉",
    "寒露": "戌", "立冬": "亥", "大雪": "子", "小寒": "丑",
}

_YEAR_CACHE: Dict[int, List[Tuple[str, datetime]]] = {}


def _nutation_lon(t: float) -> float:
    a = -1.742 * t
    t2 = t * t
    dl = 0.0
    for i in range(0, len(NUT_B), 5):
        dl += (NUT_B[i + 3] + a) * math.sin(NUT_B[i] + NUT_B[i + 1] * t + NUT_B[i + 2] * t2)
        a = 0.0
    return dl / 100.0 / SECOND_PER_RAD


def _earth_lon(t: float, n: int) -> float:
    t /= 10.0
    v = 0.0
    tn = 1.0
    pn = 1
    m0 = XL0[pn + 1] - XL0[pn]
    for i in range(6):
        n1 = math.floor(XL0[pn + i])
        n2 = math.floor(XL0[pn + 1 + i])
        n0 = n2 - n1
        if n0 == 0:
            tn *= t
            continue
        if n < 0:
            m = n2
        else:
            m = math.floor((3 * n * n0 / m0 + 0.5) + n1)
            if i != 0:
                m += 3
            if m > n2:
                m = n2
        c = 0.0
        j = int(n1)
        m_i = int(m)
        while j < m_i:
            c += XL0[j] * math.cos(XL0[j + 1] + t * XL0[j + 2])
            j += 3
        v += c * tn
        tn *= t
    v /= XL0[0]
    t2 = t * t
    v += (-0.0728 - 2.7702 * t - 1.1019 * t2 - 0.0996 * t2 * t) / SECOND_PER_RAD
    return v


def _gxc_sun_lon(t: float) -> float:
    t2 = t * t
    v = -0.043126 + 628.301955 * t - 0.000002732 * t2
    e = 0.016708634 - 0.000042037 * t - 0.0000001267 * t2
    return -20.49552 * (1 + e * math.cos(v)) / SECOND_PER_RAD


def _sa_lon(t: float, n: int) -> float:
    return _earth_lon(t, n) + _nutation_lon(t) + _gxc_sun_lon(t) + math.pi


def _ev(t: float) -> float:
    f = 628.307585 * t
    return (
        628.332
        + 21 * math.sin(1.527 + f)
        + 0.44 * math.sin(1.48 + f * 2)
        + 0.129 * math.sin(5.82 + f) * t
        + 0.00055 * math.sin(4.21 + f) * t * t
    )


def _sa_lon_t(w: float) -> float:
    v = 628.3319653318
    t = (w - 1.75347 - math.pi) / v
    v = _ev(t)
    t += (w - _sa_lon(t, 10)) / v
    v = _ev(t)
    t += (w - _sa_lon(t, -1)) / v
    return t


def _dt_ext(y: float, jsd: float) -> float:
    dy = (y - 1820) / 100.0
    return -20 + jsd * dy * dy


def _dt_calc(y: float) -> float:
    size = len(DT_AT)
    y0 = DT_AT[size - 2]
    t0 = DT_AT[size - 1]
    if y >= y0:
        jsd = 31.0
        if y > y0 + 100:
            return _dt_ext(y, jsd)
        return _dt_ext(y, jsd) - (_dt_ext(y0, jsd) - t0) * (y0 + 100 - y) / 100.0
    i = 0
    while i < size:
        if y < DT_AT[i + 5]:
            break
        i += 5
    t1 = (y - DT_AT[i]) / (DT_AT[i + 5] - DT_AT[i]) * 10
    t2 = t1 * t1
    t3 = t2 * t1
    return DT_AT[i + 1] + DT_AT[i + 2] * t1 + DT_AT[i + 3] * t2 + DT_AT[i + 4] * t3


def _dt_t(t: float) -> float:
    return _dt_calc(t / 365.2425 + 2000) / SECOND_PER_DAY


def julian_to_datetime(jd: float) -> datetime:
    d = math.floor(jd + 0.5)
    f = jd + 0.5 - d
    if d >= 2299161:
        c = math.floor((d - 1867216.25) / 36524.25)
        d += 1 + c - math.floor(c / 4)
    d += 1524
    year = math.floor((d - 122.1) / 365.25)
    d -= math.floor(365.25 * year)
    month = math.floor(d / 30.601)
    d -= math.floor(30.601 * month)
    day = d
    if month > 13:
        month -= 13
        year -= 4715
    else:
        month -= 1
        year -= 4716
    f *= 24
    hour = math.floor(f)
    f = (f - hour) * 60
    minute = math.floor(f)
    second = int(round((f - minute) * 60))
    base = datetime(int(year), int(month), int(day), int(hour), int(minute), 0)
    return base + timedelta(seconds=second)


def jieqi_table(year: int) -> List[Tuple[str, datetime]]:
    """Return 27 solar terms spanning previous 大雪 through next 小寒."""
    cached = _YEAR_CACHE.get(year)
    if cached is not None:
        return cached
    y = year - 2000
    rows: List[Tuple[str, datetime]] = []
    for i, name in enumerate(JIEQI_NAMES):
        t = 36525 * _sa_lon_t((y + (17 + i) * 15.0 / 360.0) * PI_2)
        t += ONE_THIRD - _dt_t(t)
        raw = julian_to_datetime(t + J2000)
        if raw.second >= 30:
            raw = raw + timedelta(minutes=1)
        dt = raw.replace(second=0, microsecond=0)
        rows.append((name, dt))
    _YEAR_CACHE[year] = rows
    return rows


def jieqi_datetime(year: int, name: str) -> datetime:
    for term_name, dt in jieqi_table(year):
        if term_name == name and dt.year == year:
            return dt
    # 小寒/大寒/大雪/冬至 may fall in adjacent civil years.
    for y in (year - 1, year, year + 1):
        for term_name, dt in jieqi_table(y):
            if term_name == name and dt.year == year:
                return dt
    raise ValueError(f"Solar term {name} not found for {year}.")


def _nearby_terms(dt: datetime) -> List[Tuple[str, datetime]]:
    rows: List[Tuple[str, datetime]] = []
    for year in (dt.year - 1, dt.year, dt.year + 1):
        rows.extend(jieqi_table(year))
    # Unique by (name, datetime)
    uniq = {(name, when): (name, when) for name, when in rows}
    return sorted(uniq.values(), key=lambda item: item[1])


def surrounding_jieqi(dt: datetime) -> Dict[str, Dict[str, str]]:
    """Previous and next 节 around a datetime, plus previous/next of all 24 terms."""
    terms = _nearby_terms(dt)
    prev_any = next_any = None
    prev_jie = next_jie = None
    prev_qi = next_qi = None
    for name, when in terms:
        if when <= dt:
            prev_any = (name, when)
            if name in JIE_NAMES:
                prev_jie = (name, when)
            if name in QI_NAMES:
                prev_qi = (name, when)
        elif when > dt:
            if next_any is None:
                next_any = (name, when)
            if name in JIE_NAMES and next_jie is None:
                next_jie = (name, when)
            if name in QI_NAMES and next_qi is None:
                next_qi = (name, when)
        if next_jie and next_qi and next_any:
            break

    def pack(item: Optional[Tuple[str, datetime]]) -> Optional[Dict[str, str]]:
        if not item:
            return None
        name, when = item
        return {
            "name": name,
            "datetime": when.strftime("%Y-%m-%d %H:%M"),
            "kind": "节" if name in JIE_NAMES else "气",
        }

    return {
        "prev_jie": pack(prev_jie),
        "next_jie": pack(next_jie),
        "prev_qi": pack(prev_qi),
        "next_qi": pack(next_qi),
        "prev": pack(prev_any),
        "next": pack(next_any),
    }


def lichun_datetime(year: int) -> datetime:
    return jieqi_datetime(year, "立春")


def month_branch_from_datetime(dt: datetime) -> str:
    info = surrounding_jieqi(dt)
    prev_jie = info["prev_jie"]
    if not prev_jie:
        return "子"
    return JIE_TO_BRANCH[prev_jie["name"]]


def year_for_pillar(dt: datetime) -> int:
    lichun = lichun_datetime(dt.year)
    return dt.year if dt >= lichun else dt.year - 1
