"""Offline birth-city catalog with Chinese / pinyin / province search.

Zero network lookups. Coordinates are city-center approximations used only for
True Solar Time. Mainland China entries keep region='china' so 1986–1991 DST
continues to apply automatically.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

_DATA_PATH = Path(__file__).resolve().parent / "data" / "cities.json"
_RAW = json.loads(_DATA_PATH.read_text(encoding="utf-8"))

PROVINCE_PINYIN: Dict[str, str] = dict(_RAW.get("province_pinyin") or {})
CITY_RECORDS: List[Dict[str, Any]] = list(_RAW.get("cities") or [])

CITY_LOCATIONS: Dict[str, Dict[str, Any]] = {
    rec["name"]: {
        "lon": float(rec["lon"]),
        "tz": float(rec["tz"]),
        "region": rec["region"],
        "province": rec.get("province") or "",
        "pinyin": rec.get("pinyin") or "",
        "aliases": list(rec.get("aliases") or []),
    }
    for rec in CITY_RECORDS
}

CITY_LONGITUDES: Dict[str, float] = {name: float(info["lon"]) for name, info in CITY_LOCATIONS.items()}

CITY_ALIASES: Dict[str, str] = {}
for rec in CITY_RECORDS:
    name = rec["name"]
    pinyin = str(rec.get("pinyin") or "").strip().lower()
    if pinyin:
        CITY_ALIASES.setdefault(pinyin, name)
        CITY_ALIASES.setdefault(pinyin.replace(" ", ""), name)
    for alias in rec.get("aliases") or []:
        key = str(alias).strip().lower()
        if key:
            CITY_ALIASES.setdefault(key, name)
            CITY_ALIASES.setdefault(key.replace(" ", ""), name)

# Common dropdown: provincial capitals / municipalities / HK-Macau-TW / major world cities.
COMMON_CITY_NAMES: List[str] = [
    "北京", "上海", "天津", "重庆",
    "石家庄", "太原", "呼和浩特", "沈阳", "长春", "哈尔滨",
    "南京", "杭州", "合肥", "福州", "南昌", "济南", "郑州",
    "武汉", "长沙", "广州", "南宁", "海口", "成都", "贵阳",
    "昆明", "拉萨", "西安", "兰州", "西宁", "银川", "乌鲁木齐",
    "青岛", "深圳",
    "台北", "香港", "澳门",
    "东京", "首尔", "新加坡", "曼谷", "迪拜", "莫斯科",
    "悉尼", "奥克兰", "伦敦", "巴黎", "柏林",
    "纽约", "芝加哥", "洛杉矶", "旧金山", "温哥华", "多伦多",
]


def _norm(text: str) -> str:
    return "".join(str(text or "").strip().lower().split())


def _tokens(rec: Dict[str, Any]) -> List[str]:
    province = str(rec.get("province") or "")
    tokens = [
        rec["name"],
        rec.get("pinyin") or "",
        province,
        PROVINCE_PINYIN.get(province, ""),
        *(rec.get("aliases") or []),
    ]
    return [str(t) for t in tokens if t]


def search_cities(query: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Return ranked offline matches for Chinese, province, or pinyin queries."""
    q_raw = str(query or "").strip()
    if not q_raw:
        return []
    q = _norm(q_raw)
    scored: List[tuple] = []
    for rec in CITY_RECORDS:
        tokens = _tokens(rec)
        norms = [_norm(t) for t in tokens]
        score = 0
        if q == _norm(rec["name"]) or q == _norm(rec.get("pinyin") or ""):
            score = 100
        elif any(q == n for n in norms):
            score = 95
        elif _norm(rec["name"]).startswith(q) or _norm(rec.get("pinyin") or "").startswith(q):
            score = 80
        elif any(n.startswith(q) for n in norms):
            score = 70
        elif q in _norm(rec["name"]) or q in _norm(rec.get("pinyin") or ""):
            score = 60
        elif any(q in n for n in norms):
            score = 50
        if score:
            # Prefer exact city hits over province-wide matches when the query is a city.
            if q == _norm(rec.get("province") or "") or q == _norm(PROVINCE_PINYIN.get(rec.get("province") or "", "")):
                score = min(score, 55)
            scored.append((score, rec["name"], rec))
    scored.sort(key=lambda item: (-item[0], item[1]))
    out = []
    for score, _name, rec in scored[: max(1, int(limit))]:
        info = CITY_LOCATIONS[rec["name"]]
        out.append({
            "name": rec["name"],
            "province": rec.get("province") or "",
            "pinyin": rec.get("pinyin") or "",
            "lon": info["lon"],
            "tz": info["tz"],
            "region": info["region"],
            "china_dst": info["region"] == "china",
            "score": score,
            "label": f"{rec['name']} · {rec.get('province') or ''} ({info['lon']}°, UTC{info['tz']:+g})",
        })
    return out


def lookup_city(query: Optional[str]) -> Optional[Dict[str, Any]]:
    if not query or not str(query).strip():
        return None
    raw = str(query).strip()
    if raw in CITY_LOCATIONS:
        rec = next(r for r in CITY_RECORDS if r["name"] == raw)
        return {**rec, **CITY_LOCATIONS[raw], "china_dst": CITY_LOCATIONS[raw]["region"] == "china"}
    alias = CITY_ALIASES.get(raw.lower()) or CITY_ALIASES.get(_norm(raw))
    if alias:
        rec = next(r for r in CITY_RECORDS if r["name"] == alias)
        return {**rec, **CITY_LOCATIONS[alias], "china_dst": CITY_LOCATIONS[alias]["region"] == "china"}
    hits = search_cities(raw, limit=1)
    if hits and hits[0]["score"] >= 80:
        name = hits[0]["name"]
        rec = next(r for r in CITY_RECORDS if r["name"] == name)
        return {**rec, **CITY_LOCATIONS[name], "china_dst": CITY_LOCATIONS[name]["region"] == "china"}
    return None


def city_catalog_payload() -> Dict[str, Any]:
    return {
        "count": len(CITY_RECORDS),
        "china_count": sum(1 for r in CITY_RECORDS if r["region"] != "world"),
        "world_count": sum(1 for r in CITY_RECORDS if r["region"] == "world"),
        "common": COMMON_CITY_NAMES,
        "cities": [
            {
                "name": rec["name"],
                "province": rec.get("province") or "",
                "pinyin": rec.get("pinyin") or "",
                "lon": float(rec["lon"]),
                "tz": float(rec["tz"]),
                "region": rec["region"],
                "aliases": list(rec.get("aliases") or []),
                "china_dst": rec["region"] == "china",
            }
            for rec in CITY_RECORDS
        ],
        "province_pinyin": PROVINCE_PINYIN,
    }
