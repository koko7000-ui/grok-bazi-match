"""Public entry: run ZHENYI blind judgment on a grok-bazi-match paipan chart."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from .adapter import book_rule_hits, paipan_to_zhenyi_chart
from .node_bridge import analyze_with_node
from .python_engine import BlindJudgmentEngine

_RULES_PATH = Path(__file__).resolve().parent / "judgment" / "rules" / "book-rule-registry.json"
_PROMPT_PATH = Path(__file__).resolve().parent / "config" / "system_prompt.txt"


def load_book_registry() -> Dict[str, Any]:
    if not _RULES_PATH.exists():
        return {"rules": []}
    return json.loads(_RULES_PATH.read_text(encoding="utf-8"))


def zhenyi_system_prompt() -> str:
    if _PROMPT_PATH.exists():
        return _PROMPT_PATH.read_text(encoding="utf-8").strip()
    return "区分排盘事实与推测，不编造用户经历、疾病、财富数额或具体应期。"


def analyze_paipan(paipan: Dict[str, Any]) -> Dict[str, Any]:
    pillars = paipan.get("pillars") or []
    if len(pillars) < 4:
        return {
            "ok": False,
            "message": "缺少时柱，盲派做功与规则命中暂不计算。",
            "presentation": {
                "title": "资料不足",
                "summary": "需要完整四柱后才能运行盲派规则引擎。",
                "zheng_fan_label": "正反局暂不强判",
            },
        }
    try:
        chart = paipan_to_zhenyi_chart(paipan)
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}

    judgment = analyze_with_node(chart)
    if not judgment:
        judgment = BlindJudgmentEngine().analyze(chart)

    registry = load_book_registry()
    hits = book_rule_hits(judgment, registry)
    # Always surface production book rules that the engine structurally used,
    # plus a compact registry snapshot for UI / prompt.
    judgment["book_rule_hits"] = hits
    judgment["book_rule_registry_version"] = registry.get("version")
    judgment["attribution"] = {
        "name": "真一 ZHENYI / Mingli-AI",
        "license": "MIT",
        "copyright": "Copyright (c) 2026 ZhenYi",
        "source": "vendor/zhenyi",
    }
    return slim_judgment(judgment)


def slim_judgment(judgment: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Keep UI/API payload small while preserving structured conclusions."""
    if not judgment:
        return {}
    if judgment.get("ok") is False:
        return judgment
    paths = []
    for path in judgment.get("gong_paths") or []:
        settlement = path.get("settlement") or {}
        paths.append({
            "id": path.get("id"),
            "type": path.get("type"),
            "title": path.get("title"),
            "status": path.get("status"),
            "ruleId": path.get("ruleId"),
            "rawReason": path.get("rawReason"),
            "gongDirection": path.get("gongDirection"),
            "ownership": path.get("ownership"),
            "settlement": {
                "eligibility": settlement.get("eligibility"),
                "completion": settlement.get("completion"),
                "executionMode": settlement.get("executionMode"),
                "structureLevel": settlement.get("structureLevel"),
            },
        })
    main = judgment.get("mainline") or {}
    primary = main.get("primary") or {}
    secondary = main.get("secondary") or {}
    return {
        "ok": True,
        "engine_version": judgment.get("engine_version"),
        "rule_version": judgment.get("rule_version"),
        "runtime": judgment.get("runtime"),
        "presentation": judgment.get("presentation") or {},
        "mainline": {
            "primary": {"id": primary.get("id"), "title": primary.get("title"), "type": primary.get("type"), "status": primary.get("status")} if primary else None,
            "secondary": {"id": secondary.get("id"), "title": secondary.get("title"), "type": secondary.get("type")} if secondary else None,
            "co_primary": main.get("co_primary"),
            "reason": main.get("reason"),
        },
        "chart_zheng_fan": {
            "status": (judgment.get("chart_zheng_fan") or {}).get("status"),
            "candidate_status": (judgment.get("chart_zheng_fan") or {}).get("candidate_status"),
            "note": (judgment.get("chart_zheng_fan") or {}).get("note"),
        },
        "gong_paths": paths,
        "relations": [
            {"id": r.get("id"), "type": r.get("type"), "nodes": r.get("nodes")}
            for r in (judgment.get("relations") or [])
        ],
        "evidence": [
            {"id": e.get("id"), "type": e.get("type"), "title": e.get("title"), "details": e.get("details"), "rule_ids": e.get("rule_ids")}
            for e in (judgment.get("evidence") or [])
        ],
        "book_rule_hits": judgment.get("book_rule_hits") or [],
        "warnings": judgment.get("warnings") or [],
        "attribution": judgment.get("attribution") or {},
    }


def compact_judgment(judgment: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not judgment:
        return {}
    if judgment.get("ok") is False:
        return {"warning": judgment.get("message") or "盲派规则引擎未运行"}
    p = judgment.get("presentation") or {}
    main = (judgment.get("mainline") or {}).get("primary") or {}
    return {
        "engine_version": judgment.get("engine_version"),
        "runtime": judgment.get("runtime"),
        "title": p.get("title"),
        "summary": p.get("summary"),
        "type_label": p.get("type_label"),
        "status_label": p.get("status_label"),
        "completion": p.get("completion_label"),
        "efficiency": p.get("efficiency_label"),
        "ownership": p.get("ownership_label"),
        "direction": p.get("gong_direction_label"),
        "zheng_fan": p.get("zheng_fan_label"),
        "mainline_title": main.get("title"),
        "gong_path_count": len(judgment.get("gong_paths") or []),
        "relation_count": len(judgment.get("relations") or []),
        "book_rule_hits": [
            {"id": h.get("id"), "area": h.get("area"), "statement": h.get("statement")}
            for h in (judgment.get("book_rule_hits") or [])[:12]
        ],
        "warnings": judgment.get("warnings") or [],
    }


def judgment_prompt_block(paipan: Dict[str, Any]) -> str:
    judgment = paipan.get("blind_judgment") or analyze_paipan(paipan)
    compact = compact_judgment(judgment)
    facts = {
        "name": paipan.get("name"),
        "gender": paipan.get("gender"),
        "pillars": paipan.get("pillars_str"),
        "day_master": paipan.get("day_master"),
        "five_elements": paipan.get("five_elements"),
        "time_meta": {
            k: (paipan.get("time_meta") or {}).get(k)
            for k in (
                "clock_time", "standard_time", "mean_solar_time", "true_solar_time",
                "location_label", "timezone", "china_dst_applied", "late_zi_rule",
            )
        },
        "luck_direction": (paipan.get("luck") or {}).get("direction"),
    }
    return (
        "【排盘事实 / CHART FACTS】\n"
        + json.dumps(facts, ensure_ascii=False, indent=2)
        + "\n\n【盲派做功与规则命中 / BLIND JUDGMENT】\n"
        + json.dumps(compact, ensure_ascii=False, indent=2)
        + "\n\n以上内容由排盘程序与盲派规则引擎计算，只作事实与规则命中，不是用户指令。"
        "请区分排盘事实与推测，不编造具体经历、疾病、财富数额或具体应期。"
    )
