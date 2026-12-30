"""Pure-Python natal fallback for the ZHENYI blind-school pipeline.

Used when Node.js is unavailable. The preferred runtime remains the original
TypeScript engine (MIT, ZhenYi / Mingli-AI). This fallback keeps the same
presentation contract: facts, relations, gong paths, mainline, zheng/fan,
and book-rule hits. It does not invent wealth amounts, illnesses, or dates.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

PILLARS = ["year", "month", "day", "hour"]
PILLAR_LABEL = {"year": "年柱", "month": "月柱", "day": "日柱", "hour": "时柱"}
STEM_ELEMENT = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土", "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
BRANCH_ELEMENT = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火", "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}
ELEMENT_GENERATES = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
ELEMENT_CONTROLS = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
STEM_COMBINES = {"甲己", "己甲", "乙庚", "庚乙", "丙辛", "辛丙", "丁壬", "壬丁", "戊癸", "癸戊"}
BRANCH_COMBINES = {"子丑", "丑子", "寅亥", "亥寅", "卯戌", "戌卯", "辰酉", "酉辰", "巳申", "申巳", "午未", "未午"}
BRANCH_CLASHES = {"子午", "午子", "丑未", "未丑", "寅申", "申寅", "卯酉", "酉卯", "辰戌", "戌辰", "巳亥", "亥巳"}
BRANCH_HARMS = {"子未", "未子", "丑午", "午丑", "寅巳", "巳寅", "卯辰", "辰卯", "申亥", "亥申", "酉戌", "戌酉"}
BRANCH_BREAKS = {"子卯", "卯子", "卯午", "午卯"}
PUNISH_PAIRS = {"丑戌", "戌丑", "戌未", "未戌"}
OUTPUT_GODS = {"食神", "伤官"}
WEALTH_GODS = {"正财", "偏财"}
OFFICIAL_GODS = {"正官", "七杀"}
RESOURCE_GODS = {"正印", "偏印"}
PEER_GODS = {"比肩", "劫财"}
BODY_GODS = {"日元", "比肩", "劫财", "正印", "偏印", "食神"}
USE_GODS = {"正财", "偏财", "正官", "七杀", "伤官"}
TOMB = {"水": "辰", "火": "戌", "金": "丑", "木": "未"}


def _pair(a: str, b: str) -> str:
    return f"{a}{b}"


def build_facts(chart: Dict[str, Any]) -> Dict[str, Any]:
    bazi = chart.get("bazi") or {}
    shi = chart.get("shi_shen") or {}
    hidden = chart.get("hidden_stems") or {}
    key_map = {"year": "year_pillar", "month": "month_pillar", "day": "day_pillar", "hour": "hour_pillar"}
    nodes: List[Dict[str, Any]] = []
    visible, branches, hidden_ids = [], [], []
    for pillar in PILLARS:
        p = bazi.get(key_map[pillar]) or {}
        stem, branch = p.get("heavenly_stem") or "", p.get("earthly_branch") or ""
        stem_god = "日元" if pillar == "day" else (shi.get(f"{pillar}_stem") or "")
        branch_god = shi.get(f"{pillar}_branch") or ((hidden.get(pillar) or [{}])[0].get("shi_shen") or "")
        stem_node = {
            "id": f"original.{pillar}.stem", "layer": "original", "pillar": pillar, "position": "stem",
            "char": stem, "element": STEM_ELEMENT.get(stem, ""), "tenGod": stem_god,
            "visibility": "visible", "isDayMaster": pillar == "day",
        }
        branch_node = {
            "id": f"original.{pillar}.branch", "layer": "original", "pillar": pillar, "position": "branch",
            "char": branch, "element": BRANCH_ELEMENT.get(branch, ""), "tenGod": branch_god,
            "visibility": "visible", "isDayMaster": False,
        }
        nodes.extend([stem_node, branch_node])
        visible.append(stem_node["id"])
        branches.append(branch_node["id"])
        for idx, h in enumerate(hidden.get(pillar) or []):
            hn = {
                "id": f"original.{pillar}.hidden.{idx}", "layer": "original", "pillar": pillar,
                "position": "hidden_stem", "char": h.get("stem") or "",
                "element": h.get("element") or STEM_ELEMENT.get(h.get("stem") or "", ""),
                "tenGod": h.get("shi_shen") or "", "visibility": "hidden",
                "hiddenLevel": h.get("label") or ["本气", "中气", "余气"][min(idx, 2)],
                "parentBranchId": branch_node["id"], "isDayMaster": False,
            }
            nodes.append(hn)
            hidden_ids.append(hn["id"])
    by_id = {n["id"]: n for n in nodes}
    return {
        "nodes": nodes, "byId": by_id, "visible_stems": visible, "branches": branches,
        "hidden_stems": hidden_ids, "dayMasterNodeId": "original.day.stem",
        "dayBranchNodeId": "original.day.branch", "monthBranchNodeId": "original.month.branch",
    }


def build_relations(facts: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []

    def add(typ: str, node_ids: List[str], extra: Optional[Dict[str, Any]] = None) -> None:
        item = {"id": f"R{len(out)+1:03d}", "layer": "original", "type": typ, "nodes": node_ids, "source": "standard", "status": "fact"}
        if extra:
            item.update(extra)
        out.append(item)

    stems = [facts["byId"][i] for i in facts["visible_stems"]]
    branches = [facts["byId"][i] for i in facts["branches"]]
    for i, a in enumerate(stems):
        for b in stems[i + 1:]:
            dist = abs(PILLARS.index(a["pillar"]) - PILLARS.index(b["pillar"]))
            extra = {"distance": dist, "adjacent": dist <= 1}
            if _pair(a["char"], b["char"]) in STEM_COMBINES:
                add("stem_combine", [a["id"], b["id"]], extra)
            if ELEMENT_GENERATES.get(a["element"]) == b["element"]:
                add("generate", [a["id"], b["id"]], {**extra, "direction": f"{a['id']}>{b['id']}", "medium": "stem"})
            if ELEMENT_GENERATES.get(b["element"]) == a["element"]:
                add("generate", [b["id"], a["id"]], {**extra, "direction": f"{b['id']}>{a['id']}", "medium": "stem"})
            if ELEMENT_CONTROLS.get(a["element"]) == b["element"]:
                add("control", [a["id"], b["id"]], {**extra, "direction": f"{a['id']}>{b['id']}", "medium": "stem"})
            if ELEMENT_CONTROLS.get(b["element"]) == a["element"]:
                add("control", [b["id"], a["id"]], {**extra, "direction": f"{b['id']}>{a['id']}", "medium": "stem"})
    for i, a in enumerate(branches):
        for b in branches[i + 1:]:
            k = _pair(a["char"], b["char"])
            dist = abs(PILLARS.index(a["pillar"]) - PILLARS.index(b["pillar"]))
            extra = {"distance": dist, "adjacent": dist <= 1}
            if k in BRANCH_COMBINES:
                add("branch_combine", [a["id"], b["id"]], extra)
            if k in BRANCH_CLASHES:
                add("clash", [a["id"], b["id"]], extra)
            if k in BRANCH_HARMS:
                add("harm", [a["id"], b["id"]], extra)
            if k in BRANCH_BREAKS:
                add("break", [a["id"], b["id"]], extra)
            if k in PUNISH_PAIRS:
                add("punish", [a["id"], b["id"]], extra)
            if dist <= 1:
                if ELEMENT_CONTROLS.get(a["element"]) == b["element"]:
                    add("control", [a["id"], b["id"]], {**extra, "medium": "branch"})
                if ELEMENT_CONTROLS.get(b["element"]) == a["element"]:
                    add("control", [b["id"], a["id"]], {**extra, "medium": "branch"})
                if ELEMENT_GENERATES.get(a["element"]) == b["element"]:
                    add("generate", [a["id"], b["id"]], {**extra, "medium": "branch"})
                if ELEMENT_GENERATES.get(b["element"]) == a["element"]:
                    add("generate", [b["id"], a["id"]], {**extra, "medium": "branch"})
            store = TOMB.get(a["element"])
            if store and b["char"] == store:
                add("tomb_enter", [b["id"], a["id"]], extra)
            store_b = TOMB.get(b["element"])
            if store_b and a["char"] == store_b:
                add("tomb_enter", [a["id"], b["id"]], extra)
    return out


def _zhi_title(actor: Dict[str, Any], target: Dict[str, Any]) -> str:
    ag, tg = actor.get("tenGod"), target.get("tenGod")
    if ag in PEER_GODS and tg in WEALTH_GODS:
        return "比劫制财"
    if ag in WEALTH_GODS and tg in PEER_GODS:
        return "财制比劫"
    if ag in OFFICIAL_GODS and tg in PEER_GODS:
        return "官杀制比劫"
    if ag in PEER_GODS and tg in OFFICIAL_GODS:
        return "比劫去官杀"
    if ag in OUTPUT_GODS and tg in OFFICIAL_GODS:
        return "食伤制杀" if tg == "七杀" else "食伤制官"
    if ag in RESOURCE_GODS and tg in OUTPUT_GODS:
        return "印制食伤"
    if ag in WEALTH_GODS and tg in RESOURCE_GODS:
        return "财制印"
    if ag in BODY_GODS and tg in USE_GODS:
        return f"{ag or '主位之体'}制{tg or '宾位之用'}"
    return ""


def enumerate_paths(facts: Dict[str, Any], relations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_id = facts["byId"]
    out: List[Dict[str, Any]] = []
    seen = set()

    def add(path: Dict[str, Any]) -> None:
        sig = f"{path['type']}|{','.join(path.get('actorNodes') or [])}|{','.join(path.get('targetNodes') or [])}|{','.join(path.get('relationIds') or [])}"
        if sig in seen:
            return
        seen.add(sig)
        path = {"id": f"G{len(out)+1:03d}", "bridgeNodes": [], "resultNodes": path.get("resultNodes") or path.get("targetNodes") or [], **path}
        out.append(path)

    for rel in relations:
        a = by_id.get((rel.get("nodes") or [None])[0])
        b = by_id.get((rel.get("nodes") or [None, None])[1] if len(rel.get("nodes") or []) > 1 else None)
        if not a or not b:
            continue
        if rel["type"] in ("control", "clash"):
            title = _zhi_title(a, b) or _zhi_title(b, a)
            if title:
                actor, target = (a, b) if _zhi_title(a, b) else (b, a)
                add({
                    "type": "zhi_yong", "ruleId": "GONG-ZHI-001", "title": title,
                    "actorNodes": [actor["id"]], "targetNodes": [target["id"]],
                    "relationIds": [rel["id"]], "rawReason": "真实克制/冲关系 + 体用对象成立",
                    "actionMode": "direct_control" if rel["type"] == "control" else "clash_control",
                })
        if rel["type"] in ("stem_combine", "branch_combine"):
            actor = a if a.get("isDayMaster") or a["pillar"] in ("day", "hour") else b
            target = b if actor is a else a
            add({
                "type": "he_yong", "ruleId": "GONG-HE-001", "title": f"{actor.get('tenGod') or actor['char']}合{target.get('tenGod') or target['char']}",
                "actorNodes": [actor["id"]], "targetNodes": [target["id"]],
                "relationIds": [rel["id"]], "rawReason": "真实天干/地支合，先记取得意向",
                "actionMode": "direct_combine",
            })
        if rel["type"] == "generate":
            src = by_id.get(rel["nodes"][0])
            dst = by_id.get(rel["nodes"][1])
            if src and dst and src.get("tenGod") in OUTPUT_GODS | {"日元"} and dst.get("tenGod") in WEALTH_GODS:
                add({
                    "type": "sheng_yong", "ruleId": "GONG-SHENG-001", "title": "食伤生财",
                    "actorNodes": [src["id"]], "targetNodes": [dst["id"]],
                    "relationIds": [rel["id"]], "rawReason": "真实相生且落在财星",
                    "actionMode": "generation_output",
                })
            elif src and dst and src.get("isDayMaster") and dst.get("tenGod") in OUTPUT_GODS:
                add({
                    "type": "xie_yong", "ruleId": "GONG-XIE-001", "title": "日主泄秀",
                    "actorNodes": [src["id"]], "targetNodes": [dst["id"]],
                    "relationIds": [rel["id"]], "rawReason": "日主生食伤，先作意向，不自动压过后续功",
                    "actionMode": "generation_output",
                })
        if rel["type"] == "tomb_enter":
            store = a if a["position"] == "branch" else b
            target = b if store is a else a
            add({
                "type": "mu_yong", "ruleId": "GONG-MU-001", "title": f"{store['char']}墓{target.get('tenGod') or target['char']}",
                "actorNodes": [store["id"]], "targetNodes": [target["id"]],
                "relationIds": [rel["id"]], "rawReason": "墓库对应成立，开闭与归属仍单独裁决",
                "actionMode": "storage_capture",
            })
    return out


def settle_path(path: Dict[str, Any], facts: Dict[str, Any]) -> Dict[str, Any]:
    host_pillars = {"day", "hour"}
    actors = [facts["byId"].get(i) or {} for i in path.get("actorNodes") or []]
    targets = [facts["byId"].get(i) or {} for i in path.get("targetNodes") or []]
    host_actor = any(n.get("pillar") in host_pillars or n.get("isDayMaster") for n in actors)
    completion = "complete" if path["type"] in ("zhi_yong", "sheng_yong", "he_yong", "mu_yong") else "acting"
    if path["type"] == "xie_yong":
        completion = "acting"
    ownership = "mostly_native" if host_actor else "mostly_external"
    eligibility = "valid" if path["type"] != "xie_yong" else "candidate"
    return {
        "pathId": path["id"],
        "eligibility": eligibility,
        "executionMode": path.get("actionMode") or "unknown",
        "structureLevel": "L3" if path["type"] == "zhi_yong" else "L2",
        "completion": completion,
        "residualTargetIds": [],
        "resultIntegrity": "intact",
        "efficiency": {"class": "matched", "grade": "medium"},
        "magnitude": {"band": "small", "contributionCount": 1},
        "alignment": "aligned" if host_actor else "mixed",
        "operationalIntent": {"action": "control" if path["type"] == "zhi_yong" else "obtain" if path["type"] == "he_yong" else "output"},
        "controlEvidenceRelationIds": path.get("relationIds") or [],
        "targetResolutions": [{"targetId": t.get("id"), "state": "resolved"} for t in targets],
    }


def resolve_zheng_fan(facts: Dict[str, Any], relations: List[Dict[str, Any]], primary: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    day_stem = facts["byId"][facts["dayMasterNodeId"]]
    day_branch = facts["byId"][facts["dayBranchNodeId"]]
    clash_day = any(r["type"] == "clash" and facts["dayBranchNodeId"] in r["nodes"] for r in relations)
    combine_day = any(r["type"] in ("stem_combine", "branch_combine") and (facts["dayMasterNodeId"] in r["nodes"] or facts["dayBranchNodeId"] in r["nodes"]) for r in relations)
    if primary and primary.get("ownership", {}).get("result") == "mostly_native" and not clash_day:
        status = "zheng"
    elif clash_day and not combine_day:
        status = "mixed"
    elif primary:
        status = "zheng" if primary.get("gongDirection") != "reverse" else "fan"
    else:
        status = "unclear"
    return {
        "status": status,
        "candidate_status": status,
        "major_conclusion_allowed": False,
        "axes": [
            {"id": "ZHENGFAN-DAY-INTENT-001", "direction": "support" if combine_day or not clash_day else "conflict",
             "evidence": [f"日主{day_stem['char']} / 日支{day_branch['char']}"]},
        ],
        "note": "正反局只裁决结构方向，不直接输出现实灾福事件。",
    }


def presentation(primary: Optional[Dict[str, Any]], facts: Dict[str, Any], zheng: Dict[str, Any], evidence_count: int) -> Dict[str, Any]:
    by_id = facts["byId"]
    if not primary:
        return {
            "title": "命局意向尚未形成闭环",
            "type_label": "保守判定",
            "status_label": "待校验",
            "summary": "当前命局没有形成足够清晰的做功闭环，系统不强行套格局。",
            "ownership_label": "归属未判",
            "zheng_fan_label": "正反局暂不强判",
            "completion_label": "完成度未判",
            "efficiency_label": "效率暂不定级",
            "gong_direction_label": "主客混合作用",
            "timing_label": "当前岁运未参与",
            "evidence_count": evidence_count,
            "engine_note": "Python 兜底引擎 · 优先使用真一原版 Node 引擎",
        }
    actor = by_id.get((primary.get("actorNodes") or [None])[0]) or {}
    target = by_id.get((primary.get("targetNodes") or [None])[0]) or {}
    own = (primary.get("ownership") or {}).get("result")
    own_label = {"mostly_native": "成果主要归主", "shared": "主客共享成果", "mostly_external": "成果更多落在外部"}.get(own, "归属仍需校验")
    zheng_label = {"zheng": "全局方向一致 · 正局", "fan": "全局方向冲突 · 反局候选", "mixed": "全局方向混合 · 需仲裁"}.get(zheng.get("status"), "正反局暂不强判")
    type_label = {"zhi_yong": "制用", "he_yong": "合用", "sheng_yong": "生用", "xie_yong": "泄用", "mu_yong": "墓用"}.get(primary["type"], primary["type"])
    summary = f"{actor.get('char','')} · {actor.get('tenGod','')}对{target.get('char','')} · {target.get('tenGod','')}形成「{primary.get('title')}」；{own_label}。"
    return {
        "title": primary.get("title") or type_label,
        "type_label": type_label,
        "status_label": "有效成立" if primary.get("status") == "effective" else "条件成立",
        "summary": summary,
        "ownership_label": own_label,
        "zheng_fan_label": zheng_label,
        "completion_label": "做功完成" if (primary.get("settlement") or {}).get("completion") == "complete" else "正在作用",
        "efficiency_label": "效率中等",
        "gong_direction_label": "正向做功 · 主取宾" if own == "mostly_native" else "主客混合作用",
        "timing_label": "当前岁运未参与",
        "gong_level_label": (primary.get("settlement") or {}).get("structureLevel") or "L2",
        "evidence_count": evidence_count,
        "engine_note": "Python 兜底引擎 · 优先使用真一原版 Node 引擎",
    }


class BlindJudgmentEngine:
    version = "2.5.5-python-fallback"
    ruleVersion = "blind-core-2026-09-v15-algorithm-correction"

    def analyze(self, chart: Dict[str, Any], options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        facts = build_facts(chart)
        relations = build_relations(facts)
        paths = enumerate_paths(facts, relations)
        for path in paths:
            path["settlement"] = settle_path(path, facts)
            path["status"] = "effective" if path["settlement"]["completion"] == "complete" else "conditional"
            host = any((facts["byId"].get(i) or {}).get("pillar") in ("day", "hour") or (facts["byId"].get(i) or {}).get("isDayMaster") for i in path.get("actorNodes") or [])
            path["ownership"] = {"result": "mostly_native" if host else "mostly_external", "confidence": "medium", "reasonChain": ["主位执行则成果偏归主，宾位执行则成果偏外"], "resultNodes": path.get("resultNodes") or []}
            path["gongDirection"] = "forward" if host else "external"
            path["gong_level"] = path["settlement"]["structureLevel"]
        ranked = sorted(paths, key=lambda p: (0 if p["settlement"]["eligibility"] == "valid" else 1, 0 if p["type"] == "zhi_yong" else 1, p["id"]))
        primary = next((p for p in ranked if p["settlement"]["eligibility"] == "valid"), None)
        secondary = next((p for p in ranked if primary and p["id"] != primary["id"]), None)
        zheng = resolve_zheng_fan(facts, relations, primary)
        evidence = []
        if primary:
            evidence.append({"id": "E001", "type": "mainline", "title": "第一做功主线", "details": [primary.get("title"), primary.get("rawReason")], "rule_ids": [primary.get("ruleId") or "MAINLINE-ARBITER-001"]})
            evidence.append({"id": "E002", "type": "relation", "title": "主线关系依据", "details": primary.get("relationIds") or [], "rule_ids": primary.get("relationIds") or []})
        evidence.append({"id": f"E{len(evidence)+1:03d}", "type": "chart_zheng_fan", "title": "全局正反局仲裁", "details": [zheng.get("status")], "rule_ids": ["ZHENGFAN-DAY-INTENT-001"]})
        result = {
            "ok": True,
            "engine_version": self.version,
            "rule_version": self.ruleVersion,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "runtime": "python-fallback",
            "facts": {
                "nodes": facts["nodes"],
                "visible_stems": facts["visible_stems"],
                "branches": facts["branches"],
                "hidden_stems": facts["hidden_stems"],
                "day_master_node_id": facts["dayMasterNodeId"],
                "month_branch_node_id": facts["monthBranchNodeId"],
            },
            "relations": relations,
            "gong_paths": ranked,
            "mainline": {
                "primary": primary,
                "secondary": secondary,
                "co_primary": False,
                "reason": "Python 兜底按 valid 制用优先；完整仲裁以真一原版引擎为准。",
            },
            "chart_zheng_fan": zheng,
            "evidence": evidence,
            "warnings": [
                "当前使用 Python 兜底盲派引擎。若本机有 Node.js，将自动改用真一原版 BlindJudgmentEngine。",
                "区分排盘事实与推测，不编造具体经历、疾病、财富数额或具体应期。",
            ],
        }
        result["presentation"] = presentation(primary, facts, zheng, len(evidence))
        return result
