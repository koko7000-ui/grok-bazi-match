"""Dedicated adapter for 星阙 / Horosa `horosa-ai-export/2` plain-text dumps."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from ..chart_vocab import canonical_palace, normalize_chart_text, valid_pillar
from ..paipan import nayin_for_pillar, ten_god
from .common import detect_chart_type, parse_layered_sihua, parse_ziwei_payload

_SECTION_RE = re.compile(r"^\[([^\]]+)\]\s*$", re.MULTILINE)
_KV_RE = re.compile(r"^([^：:]{1,20})[：:]\s*(.+)$")
_PILLAR_KEYS = {"年柱": "year", "月柱": "month", "日柱": "day", "时柱": "hour"}
_TEN_GOD_ABBR = {
    "才": "偏财", "财": "正财", "殺": "七杀", "杀": "七杀", "官": "正官",
    "枭": "偏印", "印": "正印", "食": "食神", "伤": "伤官", "比": "比肩",
    "劫": "劫财", "日元": "日主", "日主": "日主",
}


def _split_sections(text: str) -> Dict[str, str]:
    matches = list(_SECTION_RE.finditer(text))
    sections: Dict[str, str] = {}
    if not matches:
        return sections
    preamble = text[: matches[0].start()]
    if preamble.strip():
        sections["_preamble"] = preamble
    for idx, match in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        sections[match.group(1).strip()] = text[match.end(): end].strip()
    return sections


def _parse_kv_block(block: str) -> Dict[str, str]:
    data: Dict[str, str] = {}
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("|") or line.startswith("="):
            continue
        match = _KV_RE.match(line)
        if match:
            data[match.group(1).strip()] = match.group(2).strip()
    return data


def _parse_md_tables(block: str) -> List[List[Dict[str, str]]]:
    tables: List[List[Dict[str, str]]] = []
    headers: Optional[List[str]] = None
    rows: List[Dict[str, str]] = []
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if "|" not in line:
            if headers and rows:
                tables.append(rows)
            headers, rows = None, []
            continue
        if re.match(r"^\s*\|?[\s:\-|]+$", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if headers is None:
            headers = cells
            continue
        rows.append({headers[i]: cells[i] if i < len(cells) else "" for i in range(len(headers))})
    if headers and rows:
        tables.append(rows)
    return tables


def _expand_ten_god(token: str) -> str:
    token = (token or "").strip()
    return _TEN_GOD_ABBR.get(token, token)


def _parse_hidden_stems(raw: str, day_master: str) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    for part in re.split(r"[、,，\s]+", raw or ""):
        part = part.strip()
        if not part:
            continue
        stem = part[0]
        abbr = part[1:] if len(part) > 1 else ""
        god = _expand_ten_god(abbr) if abbr else (ten_god(day_master, stem) if day_master else "")
        items.append({"stem": stem, "ten_god": god, "raw": part})
    return items


def _header_fields(text: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    for key in ("格式", "技术", "导出时间", "导出范围", "说明", "排盘规则"):
        match = re.search(rf"^{key}\s*[:：]\s*(.+)$", text, re.MULTILINE)
        if match:
            fields[key] = match.group(1).strip()
    return fields


def _detect_horosa_chart_type(text: str, requested: str) -> str:
    tech = _header_fields(text).get("技术", "")
    if "紫微" in tech:
        return "ziwei"
    if "八字" in tech:
        return "bazi"
    if requested in ("bazi", "ziwei"):
        return requested
    return detect_chart_type(text)


class HorosaAdapter:
    adapter_id = "horosa"
    display_name = "星阙 Horosa (horosa-ai-export/2)"
    chart_types = ("bazi", "ziwei", "both")

    def detect_score(self, text: str) -> int:
        score = 0
        if re.search(r"格式\s*[:：]\s*horosa-ai-export/", text, re.IGNORECASE):
            score += 120
        if "horosa-ai-export" in text.lower() or "horosa" in text.lower():
            score += 40
        if "星阙" in text:
            score += 40
        if "[起盘信息]" in text and "[四柱与三元]" in text:
            score += 30
        if re.search(r"技术\s*[:：]\s*(八字|紫微)", text):
            score += 10
        return score

    def parse(self, text: str, chart_type: str = "auto") -> Dict[str, Any]:
        raw = normalize_chart_text(text)
        resolved = _detect_horosa_chart_type(raw, chart_type if chart_type in ("bazi", "ziwei") else "auto")
        if resolved == "ziwei":
            return self._parse_ziwei(raw)
        return self._parse_bazi(raw)

    def _base_metadata(self, text: str, sections: Dict[str, str]) -> Dict[str, Any]:
        header = _header_fields(text)
        info = _parse_kv_block(sections.get("起盘信息", ""))
        clock = info.get("日期") or info.get("钟表时间")
        true_solar = None
        clock_line = info.get("钟表时间") or ""
        combined = sections.get("起盘信息", "")
        solar_match = re.search(r"钟表时间\s*[:：]\s*([0-9:\-\s]+)", combined)
        true_match = re.search(r"真太阳时\s*[:：]\s*([0-9:\-\s]+)", combined)
        if solar_match:
            clock = solar_match.group(1).strip()
        if true_match:
            true_solar = true_match.group(1).strip()
        gender = info.get("性别")
        if info.get("命造") == "乾造":
            gender = gender or "男"
        elif info.get("命造") == "坤造":
            gender = gender or "女"
        late_zi_rule = None
        rules = header.get("排盘规则", "") + " " + info.get("时间基准", "")
        if "次日" in rules or "归次日" in rules:
            late_zi_rule = "next_day"
        elif "当日" in rules:
            late_zi_rule = "same_day"
        return {
            "name": info.get("姓名") or info.get("名称"),
            "gender": gender,
            "solar_datetime": clock or info.get("日期"),
            "clock_time": clock,
            "lunar_datetime": info.get("农历"),
            "true_solar_time": true_solar,
            "true_solar_applied": "真太阳时" in (info.get("时间算法") or "") or bool(true_solar),
            "timezone": info.get("时区"),
            "location": info.get("经纬度") or info.get("地点"),
            "location_label": info.get("经纬度"),
            "late_zi_rule": late_zi_rule,
            "late_zi_triggered": None,
            "zodiac": info.get("生肖"),
            "source_app": "星阙 Horosa",
            "horosa_format": header.get("格式"),
            "horosa_technique": header.get("技术"),
            "chart_rules": header.get("排盘规则"),
            "time_algorithm": info.get("时间算法"),
            "time_basis": info.get("时间基准"),
            "mingzao": info.get("命造"),
        }

    def _parse_bazi(self, text: str) -> Dict[str, Any]:
        sections = _split_sections(text)
        meta = self._base_metadata(text, sections)
        warnings: List[str] = []
        pillars_map = {"year": None, "month": None, "day": None, "hour": None}
        imported_details: Dict[str, Dict[str, Any]] = {}

        tables = _parse_md_tables(sections.get("四柱与三元", ""))
        pillar_rows = tables[0] if tables else []
        day_master = ""
        for row in pillar_rows:
            label = row.get("柱") or row.get("柱位") or ""
            key = _PILLAR_KEYS.get(label)
            ganzhi = (row.get("干支") or "").strip()
            if key and valid_pillar(ganzhi):
                pillars_map[key] = ganzhi
                imported_details[key] = row
                if key == "day":
                    day_master = ganzhi[0]

        if not pillars_map["day"]:
            raise ValueError("Horosa export is missing a Day Pillar (日柱) in [四柱与三元].")
        for key, label in (("year", "年柱"), ("month", "月柱"), ("hour", "时柱")):
            if not pillars_map[key]:
                warnings.append(f"Missing {label}.")

        extras_kv = _parse_kv_block(sections.get("四柱与三元", ""))
        extras = {
            "taiyuan": extras_kv.get("胎元"),
            "ming_gong": extras_kv.get("命宫"),
            "shen_gong": extras_kv.get("身宫"),
            "chuan_gong": extras_kv.get("十二串宫"),
            "shensha": sections.get("神煞（四柱与三元）") or sections.get("神煞"),
            "mangpai": sections.get("盲派结构"),
            "yueling": sections.get("月令司令（分野）") or sections.get("月令司令"),
            "relations": sections.get("干支合冲"),
            "gua": sections.get("卦释"),
            "luck_overview": sections.get("流年行运概略"),
            "legend": sections.get("图例"),
        }

        luck: List[Dict[str, Any]] = []
        luck_section = sections.get("大运", "")
        start_luck = None
        start_match = re.search(r"起运\s*[:：]\s*([^\n]+)", luck_section)
        if start_match:
            start_luck = start_match.group(1).strip()
            extras["luck_start"] = start_luck
        for table in _parse_md_tables(luck_section):
            if not table:
                continue
            if "干支" in table[0] and ("步序" in table[0] or "起运年" in table[0]):
                for row in table:
                    pillar = (row.get("干支") or "").strip()
                    if not valid_pillar(pillar):
                        continue
                    item: Dict[str, Any] = {
                        "pillar": pillar,
                        "label": row.get("步序"),
                        "nayin": nayin_for_pillar(pillar),
                    }
                    year = (row.get("起运年") or "").strip()
                    if year.isdigit():
                        item["start_year"] = int(year)
                    luck.append(item)
                break
        if not luck:
            warnings.append("Luck Pillars (大运) were not found in the imported text.")

        overlay = {}
        for key, row in imported_details.items():
            stem_god_raw = (row.get("十神") or "").split("·")[0]
            overlay[key] = {
                "pillar": pillars_map[key],
                "hidden_stems": _parse_hidden_stems(row.get("藏干") or "", day_master),
                "ten_god": "日主" if key == "day" else _expand_ten_god(stem_god_raw),
                "nayin": row.get("纳音") or nayin_for_pillar(pillars_map[key] or ""),
                "kongwang": row.get("空亡"),
                "xingyun": row.get("星运"),
                "zizuo": row.get("自坐"),
                "nayin_changsheng": row.get("纳音长生"),
            }

        return {
            "chart_type": "bazi",
            "source": "imported_horosa_bazi",
            "adapter_id": self.adapter_id,
            "metadata": meta,
            "pillars": pillars_map,
            "imported_pillar_details": overlay,
            "luck_pillars": luck,
            "extras": extras,
            "sections": {k: v for k, v in sections.items() if k != "_preamble"},
            "warnings": warnings,
            "raw_excerpt": text[:4000],
        }

    def _parse_ziwei(self, text: str) -> Dict[str, Any]:
        sections = _split_sections(text)
        palace_section = (
            sections.get("十二宫")
            or sections.get("命盘十二宫")
            or sections.get("十二宫总览")
            or ""
        )
        parse_src = palace_section if palace_section.strip() else text
        # Keep metadata lines, but isolate palaces from later 四化 sections so the last
        # palace block cannot absorb chart-level transformations.
        meta_block = sections.get("起盘信息", "")
        payload = parse_ziwei_payload(meta_block + "\n" + parse_src, source="imported_horosa_ziwei")
        meta = payload.setdefault("metadata", {})
        meta.update({k: v for k, v in self._base_metadata(text, sections).items() if v not in (None, "")})
        meta["source_app"] = "星阙 Horosa"

        natal_line = sections.get("生年四化") or sections.get("四化") or ""
        decade_line = sections.get("大限") or ""
        annual_line = sections.get("流年") or ""
        sihua_text = ""
        if natal_line:
            sihua_text += "\n生年四化：" + natal_line.replace("\n", " ")
        if decade_line:
            sihua_text += "\n" + (decade_line if "大限四化" in decade_line else "大限四化：" + decade_line)
        if annual_line:
            sihua_text += "\n" + (annual_line if "流年四化" in annual_line else "流年四化：" + annual_line)
        if sihua_text.strip():
            extracted = parse_layered_sihua(sihua_text)
            star_palace = {}
            for palace in payload.get("palaces") or []:
                palace.setdefault("sihua_layers", {"natal": list(palace.get("sihua") or []), "decade": [], "annual": []})
                for key in ("major_stars", "lucky_stars", "sha_stars", "misc_stars"):
                    for star in palace.get(key) or []:
                        star_palace[star["star"]] = palace
            layers = {"natal": [], "decade": [], "annual": []}
            for layer_name in ("natal", "decade", "annual"):
                source_items = extracted.get(layer_name) or []
                if layer_name == "natal":
                    source_items = source_items or [
                        {"star": item["star"], "hua": item["hua"], "palace": item.get("palace")}
                        for item in (payload.get("sihua") or [])
                    ]
                for item in source_items:
                    palace = star_palace.get(item["star"])
                    tagged = {
                        "star": item["star"],
                        "hua": item["hua"],
                        "palace": item.get("palace") or (palace["name"] if palace else None),
                        "layer": layer_name,
                    }
                    layers[layer_name].append(tagged)
                    if palace:
                        palace["sihua_layers"].setdefault(layer_name, []).append(
                            {"star": item["star"], "hua": item["hua"]}
                        )
                        if layer_name == "natal":
                            if not any(x["star"] == item["star"] and x["hua"] == item["hua"] for x in palace.get("sihua") or []):
                                palace.setdefault("sihua", []).append({"star": item["star"], "hua": item["hua"]})
            payload["sihua_layers"] = layers
            payload["sihua"] = layers["natal"]
            for palace in payload.get("palaces") or []:
                seen = []
                for item in palace.get("sihua") or []:
                    key = (item.get("star"), item.get("hua"))
                    if key not in seen:
                        seen.append(key)
                palace["sihua"] = [{"star": star, "hua": hua} for star, hua in seen]
                for layer_name, items in (palace.get("sihua_layers") or {}).items():
                    uniq = []
                    for item in items:
                        key = (item.get("star"), item.get("hua"))
                        if key not in uniq:
                            uniq.append(key)
                    palace["sihua_layers"][layer_name] = [{"star": star, "hua": hua} for star, hua in uniq]

        payload["adapter_id"] = self.adapter_id
        payload["sections"] = {k: v for k, v in sections.items() if k != "_preamble"}
        payload["extras"] = {
            "sihua": natal_line,
            "daxian": decade_line,
            "annual": annual_line,
        }
        for palace in payload.get("palaces") or []:
            canon = canonical_palace(palace.get("name"))
            if canon:
                palace["name"] = canon
        # Drop natal-sihua warnings that were computed before section overlay.
        layers = payload.get("sihua_layers") or {}
        found = {item.get("hua") for item in (layers.get("natal") or [])}
        payload["warnings"] = [
            w for w in (payload.get("warnings") or [])
            if not (w.startswith("Natal Si Hua") and any(hua in w for hua in found))
        ]
        return payload
