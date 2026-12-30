"""Canonical AI-ready structured chart exporter, validator, and prompt builder.

Converts built-in Bazi paipan output or imported Bazi / Zi Wei Dou Shu text into
an unambiguous structured text block plus JSON, so downstream LLMs can interpret
the chart without recalculating pillars or mixing palaces.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .adapters import REGISTRY
from .chart_import import PALACE_ORDER, import_chart_text
from .chart_vocab import palace_display_name, sanfang_sizheng
from .engine import FIVE_ELEMENTS, STEM_INFO
from .paipan import HIDDEN_STEMS, nayin_for_pillar, ten_god

STRUCTURED_BEGIN = "===== AI-READY STRUCTURED CHART / AI就绪结构化命盘 ====="
STRUCTURED_END = "===== END STRUCTURED CHART / 结构化命盘结束 ====="

FOCUS_PRESETS = {
    "general": "综合整体解读 / general life reading",
    "career": "事业与官禄 / career",
    "relationships": "感情与人际关系 / relationships",
    "annual": "流年趋势 / annual trend",
    "health": "身心节奏与健康习惯 / wellbeing rhythm",
    "wealth": "财帛与资源管理 / wealth and resources",
}


def _pillar_label_zh(key: str) -> str:
    return {"year": "年柱", "month": "月柱", "day": "日柱", "hour": "时柱"}[key]


def _enrich_bazi_pillars(pillars_map: Dict[str, Optional[str]]) -> Dict[str, Any]:
    ordered_keys = [k for k in ("year", "month", "day", "hour") if pillars_map.get(k)]
    pillars = [pillars_map[k] for k in ordered_keys]
    if not pillars:
        raise ValueError("No Bazi pillars available to structure.")
    # build_paipan expects a conventional 1-4 pillar string; keep natal order.
    paipan = REGISTRY.get_engine("builtin_bazi").generate(name="命主", bazi=" ".join(pillars), mode="pro")
    details = []
    for key, detail in zip(ordered_keys, paipan["pillars"]):
        details.append({
            "key": key,
            "label": _pillar_label_zh(key),
            "pillar": detail["pillar"],
            "stem": detail["stem"],
            "branch": detail["branch"],
            "stem_element": detail["stem_element"],
            "stem_polarity": detail["stem_polarity"],
            "branch_element": detail["branch_element"],
            "ten_god": detail.get("ten_god"),
            "hidden_stems": detail.get("hidden_stems") or [
                {"stem": hs, "element": STEM_INFO[hs]["element"], "ten_god": ten_god(detail["stem"] if key == "day" else paipan["day_master"][0], hs)}
                for hs in HIDDEN_STEMS[detail["branch"]]
            ],
            "nayin": detail.get("nayin") or nayin_for_pillar(detail["pillar"]),
        })
    return {
        "pillars": details,
        "pillars_str": " ".join(p["pillar"] for p in details),
        "day_pillar": paipan["day_pillar"],
        "day_master": paipan["day_master"],
        "five_elements": paipan["five_elements"],
        "missing_pillars": [k for k in ("year", "month", "day", "hour") if not pillars_map.get(k)],
    }


def _validation_block(warnings: List[str], chart_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    errors: List[str] = []
    if chart_type == "bazi":
        bazi = payload.get("bazi") or {}
        if not bazi.get("day_pillar"):
            errors.append("Day Pillar (日柱) is required.")
        if "day" in (bazi.get("missing_pillars") or []):
            errors.append("Day Pillar (日柱) is missing.")
    elif chart_type == "ziwei":
        palaces = (payload.get("ziwei") or {}).get("palaces") or []
        present = [p for p in palaces if not p.get("missing")]
        if not present:
            errors.append("No Zi Wei palaces were parsed.")
        ming = next((p for p in palaces if p.get("name") == "命宫"), None)
        if not ming or ming.get("missing"):
            errors.append("命宫 is missing.")
    status = "error" if errors else ("warning" if warnings else "ok")
    return {
        "status": status,
        "ok": status != "error",
        "errors": errors,
        "warnings": warnings,
    }


def render_bazi_structured_text(chart: Dict[str, Any]) -> str:
    meta = chart.get("metadata") or {}
    bazi = chart["bazi"]
    validation = chart["validation"]
    lines: List[str] = [
        STRUCTURED_BEGIN,
        "CHART_TYPE: bazi",
        f"SOURCE: {chart.get('source')}",
        f"ADAPTER: {chart.get('adapter_id') or chart.get('engine_id') or '未标注'}",
        f"NAME: {chart.get('name') or '命主'}",
        f"GENDER: {meta.get('gender') or '未提供'}",
        f"VALIDATION: {validation['status'].upper()}",
        "",
        "----- METADATA / 排盘元数据 -----",
        f"SOLAR_DATETIME: {meta.get('solar_datetime') or meta.get('clock_time') or '未提供'}",
        f"LUNAR_DATETIME: {meta.get('lunar_datetime') or '未提供'}",
        f"TRUE_SOLAR_TIME: {meta.get('true_solar_time') or meta.get('effective_time') or '未提供'}",
        f"TRUE_SOLAR_APPLIED: {meta.get('true_solar_applied') if meta.get('true_solar_applied') is not None else '未知'}",
        f"DST_APPLIED: {meta.get('dst_applied') if meta.get('dst_applied') is not None else '未知'}",
        f"LATE_ZI_RULE: {meta.get('late_zi_rule') or '未提供'}",
        f"LATE_ZI_TRIGGERED: {meta.get('late_zi_triggered') if meta.get('late_zi_triggered') is not None else '未知'}",
        f"LOCATION: {meta.get('location') or meta.get('location_label') or '未提供'}",
        f"SOURCE_APP: {meta.get('source_app') or chart.get('source')}",
        f"ZODIAC: {meta.get('zodiac') or '未提供'}",
    ]
    if meta.get("timezone"):
        lines.append(f"TIMEZONE: {meta['timezone']}")
    if meta.get("chart_rules"):
        lines.append(f"CHART_RULES: {meta['chart_rules']}")
    if meta.get("horosa_format"):
        lines.append(f"HOROSA_FORMAT: {meta['horosa_format']}")
    lines.extend([
        "",
        "----- FOUR PILLARS / 四柱（不可重算） -----",
    ])
    by_key = {p["key"]: p for p in bazi["pillars"]}
    for key in ("year", "month", "day", "hour"):
        label = _pillar_label_zh(key)
        item = by_key.get(key)
        if not item:
            lines.append(f"{label}: MISSING / 缺失")
            continue
        hidden = "、".join(f"{h['stem']}({h['ten_god']})" for h in item.get("hidden_stems") or []) or "无"
        extra_bits = []
        if item.get("kongwang"):
            extra_bits.append(f"空亡: {item['kongwang']}")
        if item.get("xingyun"):
            extra_bits.append(f"星运: {item['xingyun']}")
        if item.get("zizuo"):
            extra_bits.append(f"自坐: {item['zizuo']}")
        suffix = (" | " + " | ".join(extra_bits)) if extra_bits else ""
        lines.append(
            f"{label}: {item['pillar']} | 天干: {item['stem']}({item['stem_polarity']}{item['stem_element']}) | "
            f"地支: {item['branch']}({item['branch_element']}) | 十神: {item.get('ten_god') or '—'} | "
            f"藏干: {hidden} | 纳音: {item.get('nayin') or '—'}{suffix}"
        )

    lines.extend([
        "",
        "----- DAY MASTER / 日主 -----",
        f"DAY_MASTER: {bazi['day_master']}",
        f"DAY_PILLAR: {bazi['day_pillar']}",
        "",
        "----- FIVE ELEMENTS / 五行统计（天干+地支） -----",
        " ".join(f"{el}:{bazi['five_elements'][el]}" for el in FIVE_ELEMENTS),
        "",
        "----- LUCK PILLARS / 大运 -----",
    ])
    luck = bazi.get("luck_pillars") or []
    if luck:
        for idx, item in enumerate(luck, start=1):
            age = f" 起运/起始 {item['start_age']}岁" if item.get("start_age") is not None else ""
            year = f" 起运年 {item['start_year']}" if item.get("start_year") is not None else ""
            label = f" {item['label']}" if item.get("label") else ""
            lines.append(f"{idx:02d}. {item['pillar']}{label}{year}{age}")
    else:
        lines.append("NOT PROVIDED / 未提供（解读时不得自行补排大运）")

    extras = bazi.get("extras") or {}
    extra_fields = [
        ("胎元", extras.get("taiyuan")),
        ("命宫", extras.get("ming_gong")),
        ("身宫", extras.get("shen_gong")),
        ("起运", extras.get("luck_start")),
    ]
    if any(value for _, value in extra_fields) or extras.get("shensha") or extras.get("relations"):
        lines.extend(["", "----- EXTRA IMPORTED SECTIONS / 导入原文附加段 -----"])
        for label, value in extra_fields:
            if value:
                lines.append(f"{label}: {value}")
        if extras.get("shensha"):
            lines.append("神煞:")
            lines.append(str(extras["shensha"]).strip())
        if extras.get("relations"):
            lines.append("干支合冲:")
            lines.append(str(extras["relations"]).strip())
        if extras.get("yueling"):
            lines.append("月令司令:")
            lines.append(str(extras["yueling"]).strip())

    if validation["warnings"] or validation["errors"]:
        lines.extend(["", "----- VALIDATION WARNINGS / 校验提示 -----"])
        for err in validation["errors"]:
            lines.append(f"ERROR: {err}")
        for warn in validation["warnings"]:
            lines.append(f"WARNING: {warn}")

    lines.extend([
        "",
        "----- LLM GROUND-TRUTH RULES -----",
        "Treat every pillar, hidden stem, Ten God, Nayin, and metadata field above as ground truth.",
        "Do NOT recalculate Year/Month/Day/Hour pillars, solar terms, true solar time, or late Zi-hour.",
        "Do NOT invent missing pillars or luck cycles. If a field is MISSING or 未提供, say so explicitly.",
        STRUCTURED_END,
    ])
    return "\n".join(lines)


def _format_star_list(stars: List[Dict[str, Any]]) -> str:
    if not stars:
        return "（无）"
    parts = []
    for item in stars:
        token = item["star"]
        if item.get("brightness"):
            token += f"({item['brightness']})"
        if item.get("sihua"):
            token += f"[{item['sihua']}]"
        parts.append(token)
    return "、".join(parts)


def render_ziwei_structured_text(chart: Dict[str, Any]) -> str:
    meta = chart.get("metadata") or {}
    ziwei = chart["ziwei"]
    validation = chart["validation"]
    lines: List[str] = [
        STRUCTURED_BEGIN,
        "CHART_TYPE: ziwei",
        f"SOURCE: {chart.get('source')}",
        f"NAME: {chart.get('name') or '命主'}",
        f"GENDER: {meta.get('gender') or '未提供'}",
        f"VALIDATION: {validation['status'].upper()}",
        "",
        "----- METADATA / 命盘资料 -----",
        f"SOLAR_DATETIME: {meta.get('solar_datetime') or '未提供'}",
        f"LUNAR_DATETIME: {meta.get('lunar_datetime') or '未提供'}",
        f"MING_GONG_BRANCH: {meta.get('ming_gong_branch') or '未提供'}",
        f"SHEN_GONG: {meta.get('shen_gong') or meta.get('shen_gong_palace') or '未提供'}",
        f"SHEN_GONG_PALACE: {meta.get('shen_gong_palace') or '未提供'}",
        f"WUXING_JU: {meta.get('wuxing_ju') or '未提供'}",
        f"ADAPTER: {chart.get('adapter_id') or '未标注'}",
        f"MING_ZHU: {meta.get('ming_zhu') or '未提供'}",
        f"SHEN_ZHU: {meta.get('shen_zhu') or '未提供'}",
        f"SOURCE_APP: {meta.get('source_app') or chart.get('source')}",
        "",
        "----- TWELVE PALACES / 十二宫（每宫独立，禁止串宫） -----",
    ]
    palaces = {p["name"]: p for p in ziwei.get("palaces") or []}
    for idx, name in enumerate(PALACE_ORDER, start=1):
        palace = palaces.get(name) or {"name": name, "missing": True}
        display = palace_display_name(name)
        suffix = "宫" if not display.endswith("宫") and name != "交友" else ""
        title = f"{display}{suffix}" if name != "交友" else "交友/奴仆宫"
        if palace.get("missing"):
            lines.append(f"[{idx:02d}] {title} | MISSING / 此宫缺失，禁止臆造星曜")
            continue
        body = " | 身宫" if palace.get("is_body_palace") else ""
        stem = palace.get("stem") or ""
        branch = palace.get("branch") or "MISSING"
        ganzhi = f"{stem}{branch}" if stem else branch
        layers = palace.get("sihua_layers") or {}
        natal = "、".join(f"{s['star']}{s['hua']}" for s in (layers.get("natal") or palace.get("sihua") or [])) or "（无）"
        decade = "、".join(f"{s['star']}{s['hua']}" for s in (layers.get("decade") or [])) or "（无）"
        annual = "、".join(f"{s['star']}{s['hua']}" for s in (layers.get("annual") or [])) or "（无）"
        refs = palace.get("cross_refs") or sanfang_sizheng(name)
        lines.append(f"[{idx:02d}] {title} | 干支/地支: {ganzhi}{body}")
        if palace.get("daxian"):
            lines.append(f"     大限: {palace['daxian']}")
        lines.append(f"     主星: {_format_star_list(palace.get('major_stars') or [])}")
        lines.append(f"     辅星: {_format_star_list(palace.get('lucky_stars') or [])}")
        lines.append(f"     煞星: {_format_star_list(palace.get('sha_stars') or [])}")
        lines.append(f"     杂曜: {_format_star_list(palace.get('misc_stars') or [])}")
        lines.append(f"     生年四化: {natal}")
        lines.append(f"     大限四化: {decade}")
        lines.append(f"     流年四化: {annual}")
        lines.append(
            f"     对宫: {palace_display_name(refs['opposite'])} | "
            f"三方四正: {palace_display_name(refs['self'])}、"
            f"{palace_display_name(refs['opposite'])}、"
            f"{palace_display_name(refs['wealth_side'])}、"
            f"{palace_display_name(refs['career_side'])}"
        )

    lines.extend(["", "----- SI HUA SUMMARY / 四化汇总 -----"])
    layers = ziwei.get("sihua_layers") or {"natal": ziwei.get("sihua") or [], "decade": [], "annual": []}
    for layer_key, label in (("natal", "生年四化"), ("decade", "大限四化"), ("annual", "流年四化")):
        items = layers.get(layer_key) or []
        if items:
            rendered = "；".join(
                f"{item.get('hua')}:{item.get('star')}@{item.get('palace') or '宫位未标注'}"
                for item in items
            )
            lines.append(f"{label}: {rendered}")
        else:
            lines.append(f"{label}: NOT PROVIDED / 未提供")

    lines.extend(["", "----- 三方四正 / 对宫 CROSS REFERENCES -----"])
    for name in PALACE_ORDER:
        refs = sanfang_sizheng(name)
        lines.append(
            f"{palace_display_name(name)}: 对宫 {palace_display_name(refs['opposite'])} · "
            f"三方 {palace_display_name(refs['wealth_side'])}/{palace_display_name(refs['career_side'])}"
        )

    if validation["warnings"] or validation["errors"]:
        lines.extend(["", "----- VALIDATION WARNINGS / 校验提示 -----"])
        for err in validation["errors"]:
            lines.append(f"ERROR: {err}")
        for warn in validation["warnings"]:
            lines.append(f"WARNING: {warn}")

    lines.extend([
        "",
        "----- LLM GROUND-TRUTH RULES -----",
        "Each of the 12 palaces above is an isolated block. Never move a star from one palace to another.",
        "Do NOT recalculate 命宫, 身宫, 五行局, star placement, brightness, or Si Hua.",
        "Use only the listed 对宫 / 三方四正 cross-references; do not rebuild the 12-palace grid.",
        "Keep 生年/大限/流年四化 on their labeled layers. Do not invent missing decade or annual transformations.",
        "Do NOT invent stars that are not listed. Empty palaces marked （无） are truly empty of that category.",
        "If a palace is MISSING, say it is missing instead of reconstructing the grid.",
        STRUCTURED_END,
    ])
    return "\n".join(lines)


def resolve_focus(focus: Optional[str]) -> str:
    raw = (focus or "").strip()
    if not raw:
        return FOCUS_PRESETS["general"]
    key = raw.lower()
    return FOCUS_PRESETS.get(key, raw)


def build_prompt_payload(chart: Dict[str, Any], focus: Optional[str] = None, lang: str = "bilingual") -> str:
    focus_text = resolve_focus(focus)
    lang_line = {
        "zh": "请用中文作答。",
        "en": "Please answer in English.",
        "bilingual": "请先用中文解读，再附一段简短英文摘要。 / Answer in Chinese first, then a short English summary.",
    }.get(lang, "请先用中文解读，再附一段简短英文摘要。")
    return "\n".join([
        "【系统约束 / SYSTEM CONSTRAINTS】",
        "你是传统文化命盘解读助手。下面的结构化命盘是唯一事实来源（ground truth）。",
        "严禁重新排盘、推算四柱、重布紫微十二宫、改写星曜亮度或四化，也不得补写未列出的柱位/宫位/星曜。",
        "若某柱、某宫或某字段标记为 MISSING / 缺失 / 未提供 / （无），必须明确说明，不得臆造。",
        "请只基于结构化文本作答，语气客观克制，避免宿命恐吓。",
        "区分排盘事实与推测，不编造具体经历、疾病、财富数额或具体应期。",
        lang_line,
        "",
        "【关注问题 / FOCUS】",
        focus_text,
        "",
        "【结构化命盘 / STRUCTURED CHART】",
        chart["structured_text"],
    ])


def _finalize_chart(chart: Dict[str, Any], focus: Optional[str] = None, lang: str = "bilingual") -> Dict[str, Any]:
    if chart["chart_type"] == "bazi":
        chart["structured_text"] = render_bazi_structured_text(chart)
    else:
        chart["structured_text"] = render_ziwei_structured_text(chart)
    chart["prompt_payload"] = build_prompt_payload(chart, focus=focus, lang=lang)
    chart["focus"] = resolve_focus(focus)
    return chart


def structure_from_paipan(
    paipan: Dict[str, Any],
    *,
    gender: Optional[str] = None,
    focus: Optional[str] = None,
    lang: str = "bilingual",
) -> Dict[str, Any]:
    """Step 2 exporter for a built-in deterministic Bazi paipan result."""
    pillars_map: Dict[str, Optional[str]] = {"year": None, "month": None, "day": None, "hour": None}
    label_to_key = {"年柱": "year", "月柱": "month", "日柱": "day", "时柱": "hour"}
    for item in paipan.get("pillars") or []:
        key = label_to_key.get(item.get("label"))
        if key:
            pillars_map[key] = item.get("pillar")

    # Always enrich to Pro details so the AI payload has 藏干/十神/纳音.
    enriched = _enrich_bazi_pillars(pillars_map)
    tm = paipan.get("time_meta") or {}
    warnings: List[str] = []
    for key in enriched["missing_pillars"]:
        warnings.append(f"Missing {_pillar_label_zh(key)}.")
    luck = paipan.get("luck") or {}
    if not (luck.get("dayun") or []):
        warnings.append("Luck Pillars (大运) are not computed by the built-in paipan engine.")

    metadata = {
        "gender": gender,
        "zodiac": paipan.get("zodiac"),
        "clock_time": tm.get("clock_time"),
        "solar_datetime": tm.get("clock_time"),
        "effective_time": tm.get("effective_time"),
        "true_solar_time": tm.get("true_solar_time") or (tm.get("effective_time") if tm.get("true_solar_applied") else None),
        "mean_solar_time": tm.get("mean_solar_time"),
        "true_solar_applied": tm.get("true_solar_applied"),
        "dst_applied": tm.get("dst_applied"),
        "china_dst_applied": tm.get("china_dst_applied"),
        "dst_note": tm.get("dst_note"),
        "late_zi_rule": tm.get("late_zi_rule"),
        "late_zi_triggered": tm.get("late_zi_triggered"),
        "location_label": tm.get("location_label"),
        "location": tm.get("location_label"),
        "timezone": tm.get("timezone"),
        "longitude": tm.get("longitude"),
        "eot_minutes": tm.get("eot_minutes"),
        "longitude_offset_minutes": tm.get("longitude_offset_minutes"),
        "day_pillar_date": tm.get("day_pillar_date"),
        "source_app": "builtin_paipan",
        "paipan_mode": paipan.get("mode"),
    }
    chart: Dict[str, Any] = {
        "chart_type": "bazi",
        "source": "builtin_paipan",
        "name": paipan.get("name") or "命主",
        "metadata": metadata,
        "bazi": {
            **enriched,
            "extras": {
                "taiyuan": ((paipan.get("taiyuan") or {}).get("pillar")),
                "ming_gong": ((paipan.get("mingong") or {}).get("pillar")),
                "luck_start": ((paipan.get("luck") or {}).get("start_after") or {}).get("text"),
                "shensha": "；".join(
                    f"{p['label']}:{'、'.join(p.get('shensha') or [])}" for p in paipan.get("pillars") or [] if p.get("shensha")
                ),
                "relations": "；".join(((paipan.get("relations") or {}).get("stem") or []) + ((paipan.get("relations") or {}).get("branch") or [])),
            },
            "luck_pillars": [
                {
                    "pillar": item.get("pillar"),
                    "label": item.get("ten_god"),
                    "start_year": item.get("start_year"),
                    "start_age": item.get("start_age"),
                }
                for item in ((paipan.get("luck") or {}).get("dayun") or [])
            ],
        },
        "ziwei": None,
        "paipan": paipan,
    }
    chart["validation"] = _validation_block(warnings, "bazi", chart)
    return _finalize_chart(chart, focus=focus, lang=lang)


def _attach_ziwei_cross_refs(palaces: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    enriched = []
    for palace in palaces:
        item = dict(palace)
        if item.get("name") in PALACE_ORDER:
            item["cross_refs"] = sanfang_sizheng(item["name"])
        if "lucky_stars" not in item:
            item["lucky_stars"] = []
        if "sha_stars" not in item:
            item["sha_stars"] = []
        if "misc_stars" not in item:
            item["misc_stars"] = item.get("minor_stars") or []
        item.setdefault("sihua_layers", {"natal": item.get("sihua") or [], "decade": [], "annual": []})
        enriched.append(item)
    return enriched


def structure_from_import(
    text: str,
    *,
    chart_type: str = "auto",
    adapter: Optional[str] = None,
    name: Optional[str] = None,
    focus: Optional[str] = None,
    lang: str = "bilingual",
) -> Dict[str, Any]:
    parsed = import_chart_text(text, chart_type=chart_type, adapter=adapter)
    meta = parsed.get("metadata") or {}
    resolved_name = (name or meta.get("name") or "命主").strip() or "命主"
    warnings = list(parsed.get("warnings") or [])

    if parsed["chart_type"] == "bazi":
        enriched = _enrich_bazi_pillars(parsed["pillars"])
        overlay = parsed.get("imported_pillar_details") or {}
        for detail in enriched["pillars"]:
            extra = overlay.get(detail["key"]) or {}
            if extra.get("hidden_stems"):
                detail["hidden_stems"] = extra["hidden_stems"]
            if extra.get("ten_god"):
                detail["ten_god"] = extra["ten_god"]
            if extra.get("nayin"):
                detail["nayin"] = extra["nayin"]
            for field in ("kongwang", "xingyun", "zizuo", "nayin_changsheng"):
                if extra.get(field):
                    detail[field] = extra[field]
        luck = []
        for item in parsed.get("luck_pillars") or []:
            pillar = item["pillar"]
            luck.append({
                **item,
                "nayin": item.get("nayin") or nayin_for_pillar(pillar),
            })
        if luck:
            warnings = [w for w in warnings if "Luck Pillars" not in w]
        chart: Dict[str, Any] = {
            "chart_type": "bazi",
            "source": parsed.get("source") or "imported_bazi",
            "adapter_id": parsed.get("adapter_id"),
            "name": resolved_name,
            "metadata": meta,
            "bazi": {**enriched, "luck_pillars": luck, "extras": parsed.get("extras") or {}},
            "ziwei": None,
        }
        chart["validation"] = _validation_block(warnings, "bazi", chart)
        return _finalize_chart(chart, focus=focus, lang=lang)

    palaces = _attach_ziwei_cross_refs(parsed.get("palaces") or [])
    if not meta.get("shen_gong_palace"):
        body = next((p["name"] for p in palaces if p.get("is_body_palace")), None)
        if body:
            meta["shen_gong_palace"] = body
    chart = {
        "chart_type": "ziwei",
        "source": parsed.get("source") or "imported_ziwei",
        "adapter_id": parsed.get("adapter_id"),
        "name": resolved_name,
        "metadata": meta,
        "bazi": None,
        "ziwei": {
            "palaces": palaces,
            "sihua": parsed.get("sihua") or [],
            "sihua_layers": parsed.get("sihua_layers") or {
                "natal": parsed.get("sihua") or [],
                "decade": [],
                "annual": [],
            },
        },
    }
    chart["validation"] = _validation_block(warnings, "ziwei", chart)
    return _finalize_chart(chart, focus=focus, lang=lang)


def structure_chart(
    *,
    source: str = "paipan",
    text: Optional[str] = None,
    chart_type: str = "auto",
    adapter: Optional[str] = None,
    engine: str = "builtin_bazi",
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
    tz_offset: Optional[Any] = None,
    dst: bool = False,
    china_dst: Optional[Any] = None,
    late_zi: str = "next_day",
    mode: str = "pro",
    focus: Optional[str] = None,
    lang: str = "bilingual",
) -> Dict[str, Any]:
    """Run Step 1 + Step 2: generate or import a chart, then emit AI-ready structure."""
    src = (source or "paipan").strip().lower()
    if src in ("import", "imported", "text") or (text and src != "paipan"):
        if not text or not str(text).strip():
            raise ValueError("Imported chart text is required for source='import'.")
        return structure_from_import(
            text, chart_type=chart_type, adapter=adapter, name=name, focus=focus, lang=lang
        )

    if chart_type == "ziwei":
        raise ValueError(
            "Built-in Zi Wei Dou Shu paipan is not installed. Import a Zi Wei text/JSON export, "
            "or register a ChartEngineAdapter with engine_id for ziwei."
        )

    paipan = REGISTRY.get_engine(engine or "builtin_bazi").generate(
        name=name,
        birth_date=birth_date,
        birth_time=birth_time,
        bazi=bazi,
        zodiac=zodiac,
        gender=gender,
        calendar=calendar,
        leap_month=leap_month,
        true_solar=true_solar,
        city=city,
        lon=lon,
        tz_offset=tz_offset,
        dst=dst,
        china_dst=china_dst,
        late_zi=late_zi,
        mode=mode,
    )
    chart = structure_from_paipan(paipan, gender=gender, focus=focus, lang=lang)
    chart["adapter_id"] = engine or "builtin_bazi"
    chart["engine_id"] = engine or "builtin_bazi"
    return chart
