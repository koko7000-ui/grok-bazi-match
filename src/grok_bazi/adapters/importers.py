"""Concrete chart-import adapters for common paipan software exports."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from ..chart_vocab import (
    PALACE_ORDER,
    canonical_palace,
    classify_star,
    normalize_chart_text,
    valid_pillar,
)
from .common import (
    detect_chart_type,
    empty_star_buckets,
    parse_bazi_payload,
    parse_ziwei_payload,
)


def _json_star_entry(raw: Any) -> Optional[Dict[str, Any]]:
    if isinstance(raw, str):
        return {"star": raw, "brightness": None, "sihua": None}
    if isinstance(raw, dict):
        star = raw.get("star") or raw.get("name") or raw.get("星")
        if not star:
            return None
        return {
            "star": str(star),
            "brightness": raw.get("brightness") or raw.get("亮度"),
            "sihua": raw.get("sihua") or raw.get("hua") or raw.get("四化"),
        }
    return None


def _bucket_stars(stars: List[Any]) -> Dict[str, List[Dict[str, Any]]]:
    buckets = empty_star_buckets()
    for raw in stars:
        entry = _json_star_entry(raw)
        if not entry:
            continue
        kind = classify_star(entry["star"])
        key = {"major": "major_stars", "lucky": "lucky_stars", "sha": "sha_stars", "misc": "misc_stars"}[kind]
        buckets[key].append(entry)
    return buckets


class JsonChartAdapter:
    adapter_id = "json"
    display_name = "JSON chart export"
    chart_types = ("bazi", "ziwei", "both")

    def detect_score(self, text: str) -> int:
        stripped = text.strip()
        if stripped.startswith("{") or stripped.startswith("["):
            try:
                json.loads(stripped)
                return 100
            except json.JSONDecodeError:
                return 0
        return 0

    def parse(self, text: str, chart_type: str = "auto") -> Dict[str, Any]:
        data = json.loads(text.strip())
        if isinstance(data, list):
            data = {"palaces": data}
        if not isinstance(data, dict):
            raise ValueError("JSON chart export must be an object or palace array.")

        resolved = chart_type if chart_type not in ("auto", "", None) else (
            data.get("chart_type") or data.get("type") or detect_chart_type(text)
        )
        if resolved in ("ziwei", "ziwei_doushu", "紫微", "紫微斗数") or data.get("palaces") or data.get("gongs") or data.get("十二宫"):
            return self._parse_ziwei(data)
        return self._parse_bazi(data)

    def _parse_bazi(self, data: Dict[str, Any]) -> Dict[str, Any]:
        pillars = data.get("pillars") or data.get("四柱") or data.get("bazi")
        pillars_map = {"year": None, "month": None, "day": None, "hour": None}
        if isinstance(pillars, str):
            parts = [p for p in pillars.split() if valid_pillar(p)]
            for key, value in zip(("year", "month", "day", "hour"), parts):
                pillars_map[key] = value
        elif isinstance(pillars, list):
            values = []
            for item in pillars:
                if isinstance(item, str) and valid_pillar(item):
                    values.append(item)
                elif isinstance(item, dict):
                    token = item.get("pillar") or item.get("ganzhi") or (
                        str(item.get("stem") or item.get("gan") or "") + str(item.get("branch") or item.get("zhi") or "")
                    )
                    if valid_pillar(token):
                        values.append(token)
            for key, value in zip(("year", "month", "day", "hour"), values):
                pillars_map[key] = value
        elif isinstance(pillars, dict):
            mapping = {
                "year": ("year", "年柱", "year_pillar"),
                "month": ("month", "月柱", "month_pillar"),
                "day": ("day", "日柱", "day_pillar"),
                "hour": ("hour", "时柱", "hour_pillar"),
            }
            for key, aliases in mapping.items():
                for alias in aliases:
                    val = pillars.get(alias)
                    if isinstance(val, dict):
                        val = val.get("pillar") or (
                            str(val.get("stem") or val.get("gan") or "") + str(val.get("branch") or val.get("zhi") or "")
                        )
                    if isinstance(val, str) and valid_pillar(val):
                        pillars_map[key] = val
                        break
        if not pillars_map["day"]:
            # Fall back to textual parse of the dumped JSON.
            return parse_bazi_payload(json.dumps(data, ensure_ascii=False), source="imported_json_bazi")
        luck = data.get("luck_pillars") or data.get("dayun") or data.get("大运") or []
        luck_norm = []
        if isinstance(luck, list):
            for item in luck:
                if isinstance(item, str) and valid_pillar(item):
                    luck_norm.append({"pillar": item})
                elif isinstance(item, dict) and valid_pillar(str(item.get("pillar") or "")):
                    luck_norm.append(item)
        warnings = []
        for key, label in (("year", "年柱"), ("month", "月柱"), ("hour", "时柱")):
            if not pillars_map[key]:
                warnings.append(f"Missing {label}.")
        if not luck_norm:
            warnings.append("Luck Pillars (大运) were not found in the imported text.")
        meta = data.get("metadata") or {}
        if data.get("name") and not meta.get("name"):
            meta = {**meta, "name": data.get("name")}
        return {
            "chart_type": "bazi",
            "source": "imported_json_bazi",
            "metadata": meta,
            "pillars": pillars_map,
            "luck_pillars": luck_norm,
            "warnings": warnings,
            "raw_excerpt": json.dumps(data, ensure_ascii=False)[:4000],
        }

    def _parse_ziwei(self, data: Dict[str, Any]) -> Dict[str, Any]:
        raw_palaces = data.get("palaces") or data.get("gongs") or data.get("十二宫") or []
        by_name: Dict[str, Dict[str, Any]] = {}
        if isinstance(raw_palaces, dict):
            items = []
            for key, value in raw_palaces.items():
                if isinstance(value, dict):
                    items.append({"name": key, **value})
            raw_palaces = items
        for item in raw_palaces:
            if not isinstance(item, dict):
                continue
            name = canonical_palace(item.get("name") or item.get("gong") or item.get("宫") or item.get("palace"))
            if not name:
                continue
            stars = []
            for key in ("major_stars", "mainStars", "主星", "stars", "lucky_stars", "sha_stars", "misc_stars", "auxStars", "辅星", "煞星"):
                val = item.get(key)
                if isinstance(val, list):
                    stars.extend(val)
                elif isinstance(val, str):
                    stars.extend([s for s in re.split(r"[、,，\s]+", val) if s])
            buckets = _bucket_stars(stars)
            sihua = item.get("sihua") or item.get("四化") or []
            sihua_norm = []
            if isinstance(sihua, list):
                for entry in sihua:
                    if isinstance(entry, dict) and entry.get("star") and (entry.get("hua") or entry.get("sihua")):
                        sihua_norm.append({"star": entry["star"], "hua": entry.get("hua") or entry.get("sihua")})
                    elif isinstance(entry, str):
                        m = re.search(r"(.+?)(化[禄权科忌])", entry)
                        if m:
                            sihua_norm.append({"star": m.group(1), "hua": m.group(2)})
            branch = item.get("branch") or item.get("dizhi") or item.get("地支")
            stem = item.get("stem") or item.get("tiangan") or item.get("天干")
            by_name[name] = {
                "name": name,
                "branch": branch,
                "stem": stem,
                **buckets,
                "minor_stars": buckets["lucky_stars"] + buckets["sha_stars"] + buckets["misc_stars"],
                "sihua": sihua_norm,
                "sihua_layers": item.get("sihua_layers") or {"natal": sihua_norm, "decade": [], "annual": []},
                "is_body_palace": bool(item.get("is_body_palace") or item.get("身宫")),
                "daxian": item.get("daxian") or item.get("大限"),
                "missing": False,
            }
        if not by_name:
            return parse_ziwei_payload(json.dumps(data, ensure_ascii=False), source="imported_json_ziwei")

        palaces = []
        warnings = []
        for name in PALACE_ORDER:
            if name in by_name:
                palaces.append(by_name[name])
            else:
                warnings.append(f"Missing palace: {name}.")
                palaces.append({
                    "name": name, "branch": None, "stem": None, **empty_star_buckets(),
                    "minor_stars": [], "sihua": [],
                    "sihua_layers": {"natal": [], "decade": [], "annual": []},
                    "is_body_palace": False, "daxian": None, "missing": True,
                })
        meta = data.get("metadata") or {}
        for key in ("name", "gender", "wuxing_ju", "ming_zhu", "shen_zhu", "shen_gong", "ming_gong_branch"):
            if data.get(key) and not meta.get(key):
                meta[key] = data.get(key)
        sihua = data.get("sihua") or data.get("sihua_layers") or []
        if isinstance(sihua, dict):
            layers = {
                "natal": sihua.get("natal") or sihua.get("生年") or [],
                "decade": sihua.get("decade") or sihua.get("大限") or [],
                "annual": sihua.get("annual") or sihua.get("流年") or [],
            }
        else:
            layers = {"natal": sihua if isinstance(sihua, list) else [], "decade": [], "annual": []}
        present = sum(1 for p in palaces if not p.get("missing"))
        if present < 12:
            warnings.append(f"Only {present}/12 palaces were parsed.")
        return {
            "chart_type": "ziwei",
            "source": "imported_json_ziwei",
            "metadata": meta,
            "palaces": palaces,
            "sihua": layers["natal"],
            "sihua_layers": layers,
            "warnings": warnings,
            "raw_excerpt": json.dumps(data, ensure_ascii=False)[:4000],
        }


class MarkdownTableAdapter:
    adapter_id = "markdown"
    display_name = "Markdown table / heading export"
    chart_types = ("bazi", "ziwei", "both")

    def detect_score(self, text: str) -> int:
        score = 0
        if re.search(r"^\s*\|.+\|.+\|", text, re.MULTILINE):
            score += 40
        if re.search(r"^#{1,3}\s*(命宫|年柱|十二宫|基本信息)", text, re.MULTILINE):
            score += 30
        if "三方四正" in text:
            score += 10
        return score

    def parse(self, text: str, chart_type: str = "auto") -> Dict[str, Any]:
        resolved = chart_type if chart_type not in ("auto", "", None) else detect_chart_type(text)
        if resolved == "ziwei":
            payload = parse_ziwei_payload(text, source="imported_markdown_ziwei")
        else:
            payload = parse_bazi_payload(text, source="imported_markdown_bazi")
        payload["adapter_id"] = self.adapter_id
        return payload


class WenmoTianjiAdapter:
    adapter_id = "wenmo"
    display_name = "文墨天机"
    chart_types = ("ziwei", "bazi", "both")

    def detect_score(self, text: str) -> int:
        score = 0
        if "文墨天机" in text:
            score += 80
        if "├" in text or "└" in text:
            score += 25
        if "【命宫】" in text or "【命盤】" in text:
            score += 20
        if "生年四化" in text and "命宫" in text:
            score += 10
        return score

    def parse(self, text: str, chart_type: str = "auto") -> Dict[str, Any]:
        resolved = chart_type if chart_type not in ("auto", "", None) else detect_chart_type(text)
        if resolved == "ziwei":
            payload = parse_ziwei_payload(text, source="imported_wenmo_ziwei")
        else:
            payload = parse_bazi_payload(text, source="imported_wenmo_bazi")
        payload["adapter_id"] = self.adapter_id
        payload.setdefault("metadata", {})["source_app"] = "文墨天机"
        return payload


class WenzhenBaziAdapter:
    adapter_id = "wenzhen"
    display_name = "问真八字"
    chart_types = ("bazi",)

    def detect_score(self, text: str) -> int:
        score = 0
        if "问真八字" in text or "问真" in text:
            score += 80
        if "乾造" in text or "坤造" in text:
            score += 20
        if all(token in text for token in ("年柱", "月柱", "日柱")):
            score += 25
        if "大运" in text:
            score += 5
        return score

    def parse(self, text: str, chart_type: str = "auto") -> Dict[str, Any]:
        payload = parse_bazi_payload(text, source="imported_wenzhen_bazi")
        payload["adapter_id"] = self.adapter_id
        payload.setdefault("metadata", {})["source_app"] = payload.get("metadata", {}).get("source_app") or "问真八字"
        return payload


class XingqueAdapter:
    adapter_id = "xingque"
    display_name = "星雀 / 星鹊"
    chart_types = ("ziwei", "bazi", "both")

    def detect_score(self, text: str) -> int:
        score = 0
        if "星雀" in text or "星鹊" in text or "xingque" in text.lower():
            score += 80
        if re.search(r"^###\s*命宫", text, re.MULTILINE):
            score += 25
        if "三方四正" in text and "五行局" in text:
            score += 20
        if "十二宫总览" in text:
            score += 15
        return score

    def parse(self, text: str, chart_type: str = "auto") -> Dict[str, Any]:
        resolved = chart_type if chart_type not in ("auto", "", None) else detect_chart_type(text)
        if resolved == "ziwei":
            payload = parse_ziwei_payload(text, source="imported_xingque_ziwei")
        else:
            payload = parse_bazi_payload(text, source="imported_xingque_bazi")
        payload["adapter_id"] = self.adapter_id
        return payload


class GenericZiweiAdapter:
    adapter_id = "generic_ziwei"
    display_name = "Generic Zi Wei palace-block text"
    chart_types = ("ziwei",)

    def detect_score(self, text: str) -> int:
        if detect_chart_type(text) != "ziwei":
            return 0
        score = 15
        if "命宫" in text:
            score += 10
        if sum(1 for name in ("兄弟", "夫妻", "财帛", "官禄", "父母") if name in text) >= 3:
            score += 10
        return score

    def parse(self, text: str, chart_type: str = "auto") -> Dict[str, Any]:
        payload = parse_ziwei_payload(text, source="imported_ziwei")
        payload["adapter_id"] = self.adapter_id
        return payload


class GenericBaziAdapter:
    adapter_id = "generic_bazi"
    display_name = "Generic Bazi text"
    chart_types = ("bazi",)

    def detect_score(self, text: str) -> int:
        if detect_chart_type(text) == "ziwei":
            return 0
        score = 10
        if re.search(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", text):
            score += 10
        return score

    def parse(self, text: str, chart_type: str = "auto") -> Dict[str, Any]:
        payload = parse_bazi_payload(text, source="imported_bazi")
        payload["adapter_id"] = self.adapter_id
        return payload
