"""Detailed dual-person Bazi chart presentation and cross-chart interactions.

This module prepares structured chart facts for the UI and for the AI
compatibility verdict. Rule-level scores stay available as supporting facts;
they are never treated as the final Bazi suitability verdict.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .engine import (
    BRANCH_SIX_CLASHES,
    BRANCH_SIX_COMBINATIONS,
    FIVE_ELEMENTS,
    STEM_CLASHES,
    STEM_COMBINATIONS,
    _is_three_harmony_pair,
    branch_harm,
    branch_punishment,
    evaluate_match,
    PersonInput,
)
from .paipan import build_paipan

PILLAR_ORDER = ("年柱", "月柱", "日柱", "时柱")


def _pillar_index_labels(pillars: List[Dict[str, Any]]) -> List[Tuple[str, Dict[str, Any]]]:
    return [(p.get("label") or PILLAR_ORDER[min(i, 3)], p) for i, p in enumerate(pillars)]


def detect_cross_chart_interactions(
    chart_a: Dict[str, Any],
    chart_b: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Detect stem/branch interactions between two detailed Bazi charts."""
    interactions: List[Dict[str, Any]] = []
    seen = set()

    def add(item: Dict[str, Any]) -> None:
        key = (item["kind"], item["label"], item["a"]["pillar"], item["b"]["pillar"], item["a"]["value"], item["b"]["value"])
        if key in seen:
            return
        seen.add(key)
        interactions.append(item)

    for label_a, pa in _pillar_index_labels(chart_a.get("pillars") or []):
        for label_b, pb in _pillar_index_labels(chart_b.get("pillars") or []):
            stem_a, stem_b = pa["stem"], pb["stem"]
            branch_a, branch_b = pa["branch"], pb["branch"]
            stem_pair = frozenset({stem_a, stem_b})
            branch_pair = frozenset({branch_a, branch_b})

            if stem_pair in STEM_COMBINATIONS:
                hua = STEM_COMBINATIONS[stem_pair]
                add({
                    "kind": "stem_combo",
                    "category": "harmony",
                    "label": f"{stem_a}{stem_b}合{hua}",
                    "title": "天干五合",
                    "tone": "harmony",
                    "a": {"pillar": label_a, "value": stem_a, "name": chart_a.get("name")},
                    "b": {"pillar": label_b, "value": stem_b, "name": chart_b.get("name")},
                    "detail": f"{chart_a.get('name')}{label_a}{stem_a}与{chart_b.get('name')}{label_b}{stem_b}天干五合，合化{hua}",
                })
            if stem_pair in STEM_CLASHES:
                add({
                    "kind": "stem_clash",
                    "category": "clash",
                    "label": f"{stem_a}{stem_b}冲",
                    "title": "天干相冲",
                    "tone": "clash",
                    "a": {"pillar": label_a, "value": stem_a, "name": chart_a.get("name")},
                    "b": {"pillar": label_b, "value": stem_b, "name": chart_b.get("name")},
                    "detail": f"{chart_a.get('name')}{label_a}{stem_a}与{chart_b.get('name')}{label_b}{stem_b}天干相冲",
                })
            if branch_pair in BRANCH_SIX_COMBINATIONS:
                hua = BRANCH_SIX_COMBINATIONS[branch_pair]
                add({
                    "kind": "branch_six_combo",
                    "category": "harmony",
                    "label": f"{branch_a}{branch_b}合{hua}",
                    "title": "地支六合",
                    "tone": "harmony",
                    "a": {"pillar": label_a, "value": branch_a, "name": chart_a.get("name")},
                    "b": {"pillar": label_b, "value": branch_b, "name": chart_b.get("name")},
                    "detail": f"{chart_a.get('name')}{label_a}{branch_a}与{chart_b.get('name')}{label_b}{branch_b}地支六合，合化{hua}",
                })
            trio = _is_three_harmony_pair(branch_a, branch_b)
            if trio:
                add({
                    "kind": "branch_three_harmony",
                    "category": "harmony",
                    "label": f"{branch_a}{branch_b}拱{trio}",
                    "title": "地支三合",
                    "tone": "harmony",
                    "a": {"pillar": label_a, "value": branch_a, "name": chart_a.get("name")},
                    "b": {"pillar": label_b, "value": branch_b, "name": chart_b.get("name")},
                    "detail": f"{chart_a.get('name')}{label_a}{branch_a}与{chart_b.get('name')}{label_b}{branch_b}构成三合半合，拱{trio}",
                })
            if branch_pair in BRANCH_SIX_CLASHES:
                add({
                    "kind": "branch_clash",
                    "category": "clash",
                    "label": f"{branch_a}{branch_b}冲",
                    "title": "地支六冲",
                    "tone": "clash",
                    "a": {"pillar": label_a, "value": branch_a, "name": chart_a.get("name")},
                    "b": {"pillar": label_b, "value": branch_b, "name": chart_b.get("name")},
                    "detail": f"{chart_a.get('name')}{label_a}{branch_a}与{chart_b.get('name')}{label_b}{branch_b}地支六冲",
                })
            punish = branch_punishment(branch_a, branch_b)
            if punish:
                add({
                    "kind": "branch_punishment",
                    "category": "clash",
                    "label": punish,
                    "title": "地支相刑",
                    "tone": "clash",
                    "a": {"pillar": label_a, "value": branch_a, "name": chart_a.get("name")},
                    "b": {"pillar": label_b, "value": branch_b, "name": chart_b.get("name")},
                    "detail": f"{chart_a.get('name')}{label_a}{branch_a}与{chart_b.get('name')}{label_b}{branch_b}{punish}",
                })
            harm = branch_harm(branch_a, branch_b)
            if harm:
                add({
                    "kind": "branch_harm",
                    "category": "clash",
                    "label": harm,
                    "title": "地支相害",
                    "tone": "clash",
                    "a": {"pillar": label_a, "value": branch_a, "name": chart_a.get("name")},
                    "b": {"pillar": label_b, "value": branch_b, "name": chart_b.get("name")},
                    "detail": f"{chart_a.get('name')}{label_a}{branch_a}与{chart_b.get('name')}{label_b}{branch_b}{harm}",
                })

    order = {
        "stem_combo": 0,
        "branch_six_combo": 1,
        "branch_three_harmony": 2,
        "stem_clash": 3,
        "branch_clash": 4,
        "branch_punishment": 5,
        "branch_harm": 6,
    }
    interactions.sort(key=lambda x: (order.get(x["kind"], 9), x["label"], x["a"]["pillar"], x["b"]["pillar"]))
    return interactions


def summarize_interactions(interactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    groups: Dict[str, List[str]] = {
        "天干五合": [],
        "天干相冲": [],
        "地支六合": [],
        "地支三合": [],
        "地支六冲": [],
        "地支相刑": [],
        "地支相害": [],
    }
    for item in interactions:
        title = item["title"]
        label = item["label"]
        if title in groups and label not in groups[title]:
            groups[title].append(label)
    return {
        "harmony_count": sum(1 for i in interactions if i["tone"] == "harmony"),
        "clash_count": sum(1 for i in interactions if i["tone"] == "clash"),
        "groups": groups,
        "highlights": [i["detail"] for i in interactions[:12]],
    }


def chart_for_ai(chart: Dict[str, Any]) -> Dict[str, Any]:
    """Compact but complete chart facts for the Bazi AI verdict prompt."""
    pillars = []
    for p in chart.get("pillars") or []:
        pillars.append({
            "柱位": p.get("label"),
            "干支": p.get("pillar"),
            "天干": p.get("stem"),
            "天干五行": f"{p.get('stem_polarity', '')}{p.get('stem_element', '')}",
            "天干十神": p.get("ten_god"),
            "地支": p.get("branch"),
            "地支五行": p.get("branch_element"),
            "藏干": [
                {
                    "天干": h.get("stem"),
                    "五行": h.get("element"),
                    "十神": h.get("ten_god"),
                    "气": h.get("qi"),
                }
                for h in (p.get("hidden_stems") or [])
            ],
            "纳音": p.get("nayin"),
        })
    dm = chart.get("day_master_detail") or {}
    return {
        "姓名": chart.get("name"),
        "四柱": chart.get("pillars_str"),
        "日柱": chart.get("day_pillar"),
        "日主": chart.get("day_master"),
        "日主摘要": dm.get("summary") or chart.get("day_master"),
        "日主强弱参考": dm.get("strength"),
        "配偶宫": dm.get("spouse_palace"),
        "五行统计_干支": chart.get("five_elements"),
        "五行统计_含藏干": chart.get("five_elements_hidden"),
        "偏缺五行": chart.get("missing_elements"),
        "最旺五行": chart.get("strongest_elements"),
        "柱明细": pillars,
        "太阳星座": chart.get("zodiac"),
    }


def build_detailed_paipan(
    *,
    name: str,
    birth_date: Optional[str] = None,
    birth_time: Optional[str] = None,
    bazi: Optional[str] = None,
    zodiac: Optional[str] = None,
    true_solar: bool = False,
    city: Optional[str] = None,
    lon: Optional[float] = None,
    tz_offset: Optional[Any] = None,
    dst: bool = False,
    china_dst: Optional[Any] = None,
    late_zi: str = "next_day",
) -> Dict[str, Any]:
    """Always build a professional-detail paipan for compatibility display."""
    return build_paipan(
        name=name,
        birth_date=birth_date,
        birth_time=birth_time,
        bazi=bazi,
        zodiac=zodiac,
        true_solar=true_solar,
        city=city,
        lon=lon,
        tz_offset=tz_offset,
        dst=dst,
        china_dst=china_dst,
        late_zi=late_zi,
        mode="pro",
    )


def build_match_bundle(
    person_a: Dict[str, Any],
    person_b: Dict[str, Any],
    *,
    true_solar: bool = False,
    city: Optional[str] = None,
    lon: Optional[float] = None,
    tz_offset: Optional[Any] = None,
    dst: bool = False,
    china_dst: Optional[Any] = None,
    late_zi: str = "next_day",
) -> Dict[str, Any]:
    """Build charts, zodiac facts, Bazi rule facts, and cross-chart interactions."""
    paipan_a = None
    paipan_b = None
    bazi_a = person_a.get("bazi") or None
    bazi_b = person_b.get("bazi") or None
    zodiac_a = person_a.get("zodiac") or None
    zodiac_b = person_b.get("zodiac") or None

    if person_a.get("birth_date") or bazi_a:
        paipan_a = build_detailed_paipan(
            name=str(person_a.get("name") or "Person A"),
            birth_date=person_a.get("birth_date") or None,
            birth_time=person_a.get("birth_time") or None,
            bazi=bazi_a,
            zodiac=zodiac_a,
            true_solar=true_solar,
            city=city,
            lon=lon,
            tz_offset=tz_offset,
            dst=dst,
            china_dst=china_dst,
            late_zi=late_zi,
        )
        bazi_a = paipan_a["pillars_str"]
        zodiac_a = zodiac_a or paipan_a.get("zodiac")

    if person_b.get("birth_date") or bazi_b:
        paipan_b = build_detailed_paipan(
            name=str(person_b.get("name") or "Person B"),
            birth_date=person_b.get("birth_date") or None,
            birth_time=person_b.get("birth_time") or None,
            bazi=bazi_b,
            zodiac=zodiac_b,
            true_solar=true_solar,
            city=city,
            lon=lon,
            tz_offset=tz_offset,
            dst=dst,
            china_dst=china_dst,
            late_zi=late_zi,
        )
        bazi_b = paipan_b["pillars_str"]
        zodiac_b = zodiac_b or paipan_b.get("zodiac")

    result = evaluate_match(
        PersonInput(
            name=str(person_a.get("name") or "Person A"),
            zodiac=zodiac_a,
            bazi=bazi_a,
            birth_date=person_a.get("birth_date") or None,
        ),
        PersonInput(
            name=str(person_b.get("name") or "Person B"),
            zodiac=zodiac_b,
            bazi=bazi_b,
            birth_date=person_b.get("birth_date") or None,
        ),
    )
    if paipan_a:
        result["paipan_a"] = paipan_a
        result["chart_a"] = paipan_a
    if paipan_b:
        result["paipan_b"] = paipan_b
        result["chart_b"] = paipan_b

    interactions: List[Dict[str, Any]] = []
    if paipan_a and paipan_b:
        interactions = detect_cross_chart_interactions(paipan_a, paipan_b)
    result["interactions"] = interactions
    result["interaction_summary"] = summarize_interactions(interactions)
    result["five_elements_pair"] = {
        "a": (paipan_a or {}).get("five_elements") or (result.get("bazi") or {}).get("elements_a"),
        "b": (paipan_b or {}).get("five_elements") or (result.get("bazi") or {}).get("elements_b"),
        "combined": (result.get("bazi") or {}).get("elements_combined"),
        "order": FIVE_ELEMENTS,
    }
    return result


def bazi_ai_payload(result: Dict[str, Any]) -> Dict[str, Any]:
    """Assemble the complete structured payload sent to the Bazi AI verdict model."""
    chart_a = result.get("chart_a") or result.get("paipan_a") or {}
    chart_b = result.get("chart_b") or result.get("paipan_b") or {}
    bazi = result.get("bazi") or {}
    return {
        "配对": {
            "甲方": (result.get("person_a") or {}).get("name"),
            "乙方": (result.get("person_b") or {}).get("name"),
        },
        "甲方命盘": chart_for_ai(chart_a) if chart_a else {
            "四柱": " ".join(bazi.get("pillars_a") or []),
            "日主": bazi.get("day_master_a"),
            "五行统计_干支": bazi.get("elements_a"),
        },
        "乙方命盘": chart_for_ai(chart_b) if chart_b else {
            "四柱": " ".join(bazi.get("pillars_b") or []),
            "日主": bazi.get("day_master_b"),
            "五行统计_干支": bazi.get("elements_b"),
        },
        "跨盘互动": [
            {
                "类型": item["title"],
                "标记": item["label"],
                "说明": item["detail"],
                "甲方柱": item["a"]["pillar"],
                "乙方柱": item["b"]["pillar"],
            }
            for item in (result.get("interactions") or [])
        ],
        "互动摘要": result.get("interaction_summary") or {},
        "规则层事实": {
            "日主": [bazi.get("day_master_a"), bazi.get("day_master_b")],
            "日柱": [bazi.get("day_pillar_a"), bazi.get("day_pillar_b")],
            "天干五合": bazi.get("stem_combinations"),
            "天干相冲": bazi.get("stem_clashes"),
            "地支六合": bazi.get("branch_six_combinations"),
            "地支三合": bazi.get("branch_three_harmonies"),
            "地支六冲": bazi.get("branch_six_clashes"),
            "地支相刑": bazi.get("branch_punishments"),
            "地支相害": bazi.get("branch_harms"),
            "五行互补": bazi.get("complemented_elements"),
            "合盘五行": bazi.get("elements_combined"),
            "说明": "以上仅为排盘与合冲事实，不是最终是否合适的结论。",
        },
        "任务": "请根据双方完整八字命盘与跨盘互动，判断二人是否合适，并给出结构化结论。",
    }
