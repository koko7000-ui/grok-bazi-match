"""Map grok-bazi-match paipan output onto the ZHENYI chart contract."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

PILLAR_KEYS = (("年柱", "year"), ("月柱", "month"), ("日柱", "day"), ("时柱", "hour"))


def _pillar_map(paipan: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for detail in paipan.get("pillars") or []:
        label = detail.get("label")
        for zh, key in PILLAR_KEYS:
            if label == zh:
                out[key] = detail
    return out


def paipan_to_zhenyi_chart(paipan: Dict[str, Any]) -> Dict[str, Any]:
    pillars = _pillar_map(paipan)
    if not all(k in pillars for k in ("year", "month", "day", "hour")):
        raise ValueError("盲派规则引擎需要完整四柱（含时柱）。")

    bazi = {}
    shi_shen = {}
    hidden_stems: Dict[str, List[Dict[str, Any]]] = {}
    for _zh, key in PILLAR_KEYS:
        detail = pillars[key]
        bazi[f"{key}_pillar"] = {
            "heavenly_stem": detail.get("stem") or "",
            "earthly_branch": detail.get("branch") or "",
        }
        shi_shen[f"{key}_stem"] = "日元" if key == "day" else (detail.get("ten_god") or "")
        hidden = detail.get("hidden_stems") or []
        shi_shen[f"{key}_branch"] = (hidden[0].get("ten_god") if hidden else "") or ""
        hidden_stems[key] = [
            {
                "stem": h.get("stem") or "",
                "label": h.get("qi") or "",
                "element": h.get("element") or "",
                "shi_shen": h.get("ten_god") or "",
            }
            for h in hidden
        ]

    luck = paipan.get("luck") or {}
    da_yun = []
    for item in luck.get("dayun") or []:
        liu_nian = []
        for year in item.get("liunian") or []:
            pillar = year.get("pillar") or ""
            liu_nian.append({
                "ganzhi": pillar,
                "heavenly_stem": year.get("stem") or (pillar[:1] if pillar else ""),
                "earthly_branch": year.get("branch") or (pillar[1:2] if len(pillar) > 1 else ""),
                "year": year.get("year"),
                "age": year.get("age"),
            })
        pillar = item.get("pillar") or ""
        da_yun.append({
            "index": item.get("index"),
            "pillar": pillar,
            "heavenly_stem": item.get("stem") or (pillar[:1] if pillar else ""),
            "earthly_branch": item.get("branch") or (pillar[1:2] if len(pillar) > 1 else ""),
            "start_age": item.get("start_age"),
            "end_age": (item.get("start_age") or 0) + 9 if item.get("start_age") else None,
            "start_year": item.get("start_year"),
            "liu_nian": liu_nian,
        })

    time_meta = paipan.get("time_meta") or {}
    birth_year = None
    solar = time_meta.get("solar_birth_date") or time_meta.get("clock_time") or ""
    if solar:
        try:
            birth_year = int(str(solar)[:4])
        except ValueError:
            birth_year = None

    day_master = (paipan.get("day_master") or "")[:1]
    return {
        "input_mode": "datetime" if time_meta else "pillars",
        "birth_year": birth_year,
        "bazi": bazi,
        "shi_shen": shi_shen,
        "hidden_stems": hidden_stems,
        "da_yun": da_yun,
        "day_master": {
            "stem": day_master,
            "description": paipan.get("day_master") or "",
        },
        "time_basis": "true_solar" if time_meta.get("true_solar_applied") else "civil",
        "effective_time": time_meta.get("effective_time"),
        "gender": paipan.get("gender"),
    }


def book_rule_hits(judgment: Dict[str, Any], registry: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Match registry rules whose ids appear in engine evidence / path / book annotations."""
    ids = set()
    for item in judgment.get("evidence") or []:
        ids.update(item.get("rule_ids") or [])
    for path in judgment.get("gong_paths") or []:
        if path.get("ruleId"):
            ids.add(path["ruleId"])
        entry = path.get("book_entry") or {}
        if entry.get("sourceRule"):
            ids.add(entry["sourceRule"])
    for axis in ((judgment.get("chart_zheng_fan") or {}).get("axes") or []):
        if axis.get("id"):
            ids.add(axis["id"])
        if axis.get("sourceRule"):
            ids.add(axis["sourceRule"])
    hits = []
    for rule in registry.get("rules") or []:
        rid = rule.get("id")
        if rid in ids:
            hits.append({
                "id": rid,
                "area": rule.get("area") or rule.get("scope") or "",
                "grade": rule.get("grade") or rule.get("source_grade") or "",
                "status": rule.get("status") or "",
                "statement": rule.get("statement") or rule.get("summary") or "",
            })
    return hits
