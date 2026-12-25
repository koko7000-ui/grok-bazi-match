"""Shared parsing helpers used by multiple chart import adapters."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from ..chart_vocab import (
    BRANCH_CHARS,
    PALACE_ALIASES,
    PALACE_ORDER,
    SIHUA_TOKENS,
    STEM_CHARS,
    ZIWEI_ALL_STARS,
    ZIWEI_MAJOR_STARS,
    branch_from_token,
    canonical_palace,
    classify_star,
    normalize_chart_text,
    valid_pillar,
)
from ..engine import BRANCH_ELEMENT, STEM_INFO

_STEM = f"[{STEM_CHARS}]"
_BRANCH = f"[{BRANCH_CHARS}]"
_PILLAR = f"{_STEM}{_BRANCH}"
_PALACE_NAME_ALT = "|".join(sorted(PALACE_ALIASES.keys(), key=len, reverse=True))

PALACE_HEADER_RE = re.compile(
    rf"(?:^|\n)[ \t#>*\-]*[│├└┌┐┘─\|]*[ \t]*"
    rf"(?:【)?(?P<name>{_PALACE_NAME_ALT})(?:宫)?(?:】)?"
    rf"(?![主身星])"
    rf"(?:"
    rf"[ \t]*[\[\(（]\s*(?P<br1>{_STEM}?{_BRANCH})\s*[\]\)）]"
    rf"|[ \t]*(?P<br2>{_STEM}?{_BRANCH})"
    rf"|[ \t]*[:：=＝]\s*(?P<br3>{_BRANCH})"
    rf")?"
    rf"(?P<marks>(?:\s*\[[^\]]+\])*)",
    re.MULTILINE,
)

STAR_RE = re.compile(
    rf"(?P<star>{'|'.join(ZIWEI_ALL_STARS)})"
    rf"(?:\s*[\(（\[]\s*(?P<br>庙|旺|得|利|平|不|陷|地|闲)\s*[\)）\]])?"
    rf"(?:\s*[-－]?\s*(?P<hua>化[禄权科忌]))?"
)

SIHUA_PAIR_RE = re.compile(
    rf"(?P<star>{'|'.join(ZIWEI_ALL_STARS)})\s*[-－]?\s*(?P<hua>化[禄权科忌])"
    rf"|(?P<hua2>化[禄权科忌])\s*[:：]?\s*(?P<star2>{'|'.join(ZIWEI_ALL_STARS)})"
)

LABELED_PILLAR_RE = re.compile(rf"(年柱|月柱|日柱|时柱)\s*[:：]?\s*(?P<pillar>{_PILLAR})")
COMPACT_FOUR_RE = re.compile(
    rf"(?:乾造|坤造|八字|四柱|节气四柱|命盘柱位)?\s*[:：]?\s*"
    rf"(?P<a>{_PILLAR})\s+(?P<b>{_PILLAR})\s+(?P<c>{_PILLAR})\s+(?P<d>{_PILLAR})"
)
LUCK_RE = re.compile(
    rf"(?:(?P<age>\d{{1,3}})\s*岁\s*)?(?P<pillar>{_PILLAR})(?:\s*[\(（]?\s*(?P<age2>\d{{1,3}})\s*岁)?"
)
PILLAR_RE = re.compile(_PILLAR)


def first_group(pattern: str, text: str) -> Optional[str]:
    match = re.search(pattern, text)
    if not match:
        return None
    value = match.group(1).strip()
    return value or None


def parse_common_metadata(text: str) -> Dict[str, Any]:
    name = first_group(r"(?:姓名|名字|名称|命主称呼)\s*[:：]\s*([^\n]+)", text)
    gender = first_group(r"(?:性别)\s*[:：]\s*([男女乾坤])", text)
    if gender == "乾":
        gender = "男"
    elif gender == "坤":
        gender = "女"
    if "乾造" in text and not gender:
        gender = "男"
    if "坤造" in text and not gender:
        gender = "女"

    solar = first_group(r"(?:公历|阳历|出生时间|出生日期|钟表时间)\s*[:：]\s*([^\n]+)", text)
    if not solar:
        solar = first_group(r"#\s*命盘\s+([0-9]{4}[-/.][0-9]{1,2}[-/.][0-9]{1,2}[^\n]*)", text)
    lunar = first_group(r"(?:农历|阴历)\s*[:：]\s*([^\n]+)", text)
    true_solar = first_group(r"真太阳时\s*[:：]\s*([^\n]+)", text)
    location = first_group(r"(?:出生地|地点|城市)\s*[:：]\s*([^\n]+)", text)
    source_app = None
    for token, label in (
        ("文墨天机", "文墨天机"),
        ("问真八字", "问真八字"),
        ("问真", "问真八字"),
        ("星雀", "星雀"),
        ("星鹊", "星鹊"),
        ("iztro", "iztro"),
    ):
        if token in text:
            source_app = label
            break

    ming_branch = first_group(r"命宫地支\s*[:：=]?\s*([子丑寅卯辰巳午未申酉戌亥])", text)
    if not ming_branch:
        ming_branch = first_group(r"命宫\s*[:：=]\s*([子丑寅卯辰巳午未申酉戌亥])", text)
    shen = first_group(r"身宫(?:所在)?\s*[:：=]?\s*([^\n]+)", text)
    wuxing_ju = first_group(r"五行局\s*[:：]\s*([^\n]+)", text)
    ming_zhu = first_group(r"(?:命主星|命主)\s*[:：]\s*([^\n]+)", text)
    shen_zhu = first_group(r"身主\s*[:：]\s*([^\n]+)", text)

    return {
        "name": name,
        "gender": gender,
        "solar_datetime": solar,
        "lunar_datetime": lunar,
        "true_solar_time": true_solar,
        "location": location,
        "source_app": source_app,
        "ming_gong_branch": ming_branch,
        "shen_gong": shen,
        "wuxing_ju": wuxing_ju,
        "ming_zhu": ming_zhu,
        "shen_zhu": shen_zhu,
    }


def empty_star_buckets() -> Dict[str, List[Dict[str, Any]]]:
    return {"major_stars": [], "lucky_stars": [], "sha_stars": [], "misc_stars": []}


def add_star(buckets: Dict[str, List[Dict[str, Any]]], entry: Dict[str, Any]) -> None:
    kind = classify_star(entry["star"])
    key = {
        "major": "major_stars",
        "lucky": "lucky_stars",
        "sha": "sha_stars",
        "misc": "misc_stars",
    }[kind]
    if any(item["star"] == entry["star"] for item in buckets[key]):
        for item in buckets[key]:
            if item["star"] == entry["star"]:
                if entry.get("brightness") and not item.get("brightness"):
                    item["brightness"] = entry["brightness"]
                if entry.get("sihua") and not item.get("sihua"):
                    item["sihua"] = entry["sihua"]
        return
    buckets[key].append(entry)


def parse_stars_in_block(block: str) -> Tuple[Dict[str, List[Dict[str, Any]]], List[Dict[str, str]]]:
    buckets = empty_star_buckets()
    sihua: List[Dict[str, str]] = []
    for match in STAR_RE.finditer(block):
        entry = {
            "star": match.group("star"),
            "brightness": match.group("br"),
            "sihua": match.group("hua"),
        }
        add_star(buckets, entry)
        if entry["sihua"]:
            sihua.append({"star": entry["star"], "hua": entry["sihua"]})
    for match in SIHUA_PAIR_RE.finditer(block):
        star = match.group("star") or match.group("star2")
        hua = match.group("hua") or match.group("hua2")
        if star and hua and {"star": star, "hua": hua} not in sihua:
            sihua.append({"star": star, "hua": hua})
            add_star(buckets, {"star": star, "brightness": None, "sihua": hua})
    return buckets, sihua


def palace_block_score(block: str) -> int:
    stars = sum(1 for star in ZIWEI_ALL_STARS if star in block)
    labels = sum(1 for token in ("主星", "辅星", "煞星", "杂耀", "四化", "无主星", "三方四正") if token in block)
    return stars * 3 + labels


def _extract_layer_sihua(text: str, labels: Tuple[str, ...]) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
    for label in labels:
        for match in re.finditer(rf"{label}\s*[:：]?\s*([^\n]+)", text):
            line = match.group(1)
            palace_hint = None
            palace_match = re.search(r"(?:→|->|落)\s*([^\s,，、]+)", line)
            for pair in SIHUA_PAIR_RE.finditer(line):
                star = pair.group("star") or pair.group("star2")
                hua = pair.group("hua") or pair.group("hua2")
                if not star or not hua:
                    continue
                after = line[pair.end(): pair.end() + 12]
                arrow = re.search(r"(?:→|->)\s*([^\s,，、]+)", after)
                palace = canonical_palace(arrow.group(1)) if arrow else None
                item = {"star": star, "hua": hua, "palace": palace or palace_hint}
                if item not in found:
                    found.append(item)
            if palace_match and not found:
                continue
    return found


def parse_layered_sihua(text: str) -> Dict[str, List[Dict[str, Any]]]:
    return {
        "natal": _extract_layer_sihua(text, ("生年四化", "本命四化")),
        "decade": _extract_layer_sihua(text, ("大限四化", "大限.*四化")),
        "annual": _extract_layer_sihua(text, ("流年四化", "流年.*四化")),
    }


def parse_bazi_payload(text: str, source: str = "imported_bazi") -> Dict[str, Any]:
    raw = normalize_chart_text(text)
    if not raw.strip():
        raise ValueError("Imported Bazi text is empty.")

    meta = parse_common_metadata(raw)
    labeled: Dict[str, str] = {}
    for match in LABELED_PILLAR_RE.finditer(raw):
        labeled[match.group(1)] = match.group("pillar")

    pillars_map = {
        "year": labeled.get("年柱"),
        "month": labeled.get("月柱"),
        "day": labeled.get("日柱"),
        "hour": labeled.get("时柱"),
    }

    if not all(pillars_map[k] for k in ("year", "month", "day")):
        compact = COMPACT_FOUR_RE.search(raw)
        if compact:
            pillars_map = {
                "year": compact.group("a"),
                "month": compact.group("b"),
                "day": compact.group("c"),
                "hour": compact.group("d"),
            }
        else:
            natal = raw.split("大运")[0]
            found = [p for p in PILLAR_RE.findall(natal) if valid_pillar(p)]
            labels = ("year", "month", "day", "hour")
            for idx, pillar in enumerate(found[:4]):
                if not pillars_map[labels[idx]]:
                    pillars_map[labels[idx]] = pillar

    warnings: List[str] = []
    if not pillars_map.get("day"):
        raise ValueError("Could not parse a Day Pillar (日柱) from the imported Bazi text.")
    if not pillars_map.get("year"):
        warnings.append("Missing Year Pillar (年柱).")
    if not pillars_map.get("month"):
        warnings.append("Missing Month Pillar (月柱).")
    if not pillars_map.get("hour"):
        warnings.append("Missing Hour Pillar (时柱).")

    day_master_raw = first_group(r"日主\s*[:：]?\s*([甲乙丙丁戊己庚辛壬癸])", raw)
    if day_master_raw and day_master_raw != pillars_map["day"][0]:
        warnings.append(
            f"Imported Day Master '{day_master_raw}' does not match Day Pillar stem '{pillars_map['day'][0]}'."
        )

    luck = extract_luck_pillars(raw)
    if not luck:
        warnings.append("Luck Pillars (大运) were not found in the imported text.")

    return {
        "chart_type": "bazi",
        "source": source,
        "metadata": meta,
        "pillars": pillars_map,
        "luck_pillars": luck,
        "warnings": warnings,
        "raw_excerpt": raw[:4000],
    }


def extract_luck_pillars(text: str) -> List[Dict[str, Any]]:
    marker = text.find("大运")
    if marker < 0:
        return []
    section = text[marker:]
    cut = re.search(r"\n\s*(?:【)?命宫", section)
    if cut:
        section = section[: cut.start()]
    luck: List[Dict[str, Any]] = []
    seen = set()
    for match in LUCK_RE.finditer(section):
        pillar = match.group("pillar")
        if not valid_pillar(pillar):
            continue
        age = match.group("age") or match.group("age2")
        key = (pillar, age)
        if key in seen:
            continue
        seen.add(key)
        item: Dict[str, Any] = {"pillar": pillar}
        if age:
            item["start_age"] = int(age)
        luck.append(item)
        if len(luck) >= 12:
            break
    return luck


def _parse_markdown_table_palaces(text: str) -> Dict[str, Dict[str, Any]]:
    palaces: Dict[str, Dict[str, Any]] = {}
    for line in text.splitlines():
        if "|" not in line or re.match(r"^\s*\|?\s*:?-{3,}", line):
            continue
        cells = [c.strip().replace("**", "") for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        head = cells[0]
        palace_name = None
        branch = None
        stem = None
        for alias in sorted(PALACE_ALIASES, key=len, reverse=True):
            if alias in head:
                palace_name = PALACE_ALIASES[alias]
                break
        if not palace_name:
            continue
        token = re.search(rf"({_STEM}?{_BRANCH})", head)
        if token:
            branch, stem = branch_from_token(token.group(1))
        body = " ".join(cells[1:])
        buckets, sihua = parse_stars_in_block(body)
        daxian = None
        age_match = re.search(r"(\d{1,3})\s*[-–~]\s*(\d{1,3})", body)
        if age_match:
            daxian = f"{age_match.group(1)}-{age_match.group(2)}"
        palaces[palace_name] = {
            "name": palace_name,
            "branch": branch,
            "stem": stem,
            **buckets,
            "minor_stars": buckets["lucky_stars"] + buckets["sha_stars"] + buckets["misc_stars"],
            "sihua": sihua,
            "sihua_layers": {"natal": sihua, "decade": [], "annual": []},
            "is_body_palace": "身宫" in head or "身宫" in body,
            "daxian": daxian,
            "missing": False,
        }
    return palaces


def parse_ziwei_payload(text: str, source: str = "imported_ziwei") -> Dict[str, Any]:
    raw = normalize_chart_text(text)
    if not raw.strip():
        raise ValueError("Imported Zi Wei Dou Shu text is empty.")

    meta = parse_common_metadata(raw)
    table_palaces = _parse_markdown_table_palaces(raw)
    headers = list(PALACE_HEADER_RE.finditer(raw))
    candidates: Dict[str, List[Dict[str, Any]]] = {name: [] for name in PALACE_ORDER}

    for idx, match in enumerate(headers):
        canonical = canonical_palace(match.group("name"))
        if not canonical:
            continue
        header_text = match.group(0)
        trailing = raw[match.end(): match.end() + 6]
        if "地支" in header_text or "所在" in header_text or trailing.startswith("地支") or trailing.startswith("所在"):
            continue
        start = match.end()
        end = headers[idx + 1].start() if idx + 1 < len(headers) else len(raw)
        block = raw[start:end]
        cut = re.search(r"\n\s*(?:大限四化|流年四化|-----)", block)
        if cut:
            block = block[: cut.start()]
        line_end = raw.find("\n", match.start() + 1)
        header_line = raw[match.start(): line_end if line_end >= 0 else len(raw)]
        if "身宫" in header_line and "命宫" in header_line:
            continue
        branch_token = match.group("br1") or match.group("br2") or match.group("br3")
        branch, stem = branch_from_token(branch_token)
        buckets, sihua = parse_stars_in_block(block)
        daxian = first_group(r"大限\s*[:：]?\s*([0-9]{1,3}\s*[-–~]\s*[0-9]{1,3})", block)
        decade_sihua = _extract_layer_sihua(block, ("大限四化",))
        annual_sihua = _extract_layer_sihua(block, ("流年四化",))
        sanfang_line = first_group(r"三方四正\s*[:：]\s*([^\n]+)", block)
        opposite_line = first_group(r"对宫\s*[:：]?\s*([^\n]+)", block)
        candidates[canonical].append({
            "name": canonical,
            "branch": branch,
            "stem": stem,
            **buckets,
            "minor_stars": buckets["lucky_stars"] + buckets["sha_stars"] + buckets["misc_stars"],
            "sihua": sihua,
            "sihua_layers": {
                "natal": sihua,
                "decade": decade_sihua,
                "annual": annual_sihua,
            },
            "is_body_palace": ("身宫" in block) or ("[身]" in (match.group("marks") or "")) or ("[身宫]" in header_text) or ("身宫" in header_text),
            "daxian": daxian,
            "sanfang_text": sanfang_line,
            "opposite_text": opposite_line,
            "score": palace_block_score(block) + (2 if branch else 0),
            "missing": False,
        })

    palaces: List[Dict[str, Any]] = []
    warnings: List[str] = []
    for name in PALACE_ORDER:
        options = candidates[name]
        chosen = None
        if options:
            if len(options) > 1:
                warnings.append(f"Duplicate palace sections found for {name}; kept the most complete block.")
            chosen = max(options, key=lambda item: item["score"])
        elif name in table_palaces:
            chosen = table_palaces[name]
            chosen["score"] = 1
        if not chosen:
            warnings.append(f"Missing palace: {name}.")
            palaces.append({
                "name": name,
                "branch": None,
                "stem": None,
                **empty_star_buckets(),
                "minor_stars": [],
                "sihua": [],
                "sihua_layers": {"natal": [], "decade": [], "annual": []},
                "is_body_palace": False,
                "daxian": None,
                "missing": True,
            })
            continue
        if not chosen.get("branch"):
            warnings.append(f"Palace {name} is missing an earthly branch.")
        palaces.append({k: v for k, v in chosen.items() if k != "score"})

    if palaces[0].get("branch") and meta.get("ming_gong_branch") and palaces[0]["branch"] != meta["ming_gong_branch"]:
        warnings.append(
            f"命宫 branch '{palaces[0]['branch']}' differs from metadata 命宫地支 '{meta['ming_gong_branch']}'."
        )
    if not palaces[0].get("branch") and meta.get("ming_gong_branch"):
        palaces[0]["branch"] = meta["ming_gong_branch"]

    # Mark 身宫 from metadata if a palace name or branch is given.
    shen = meta.get("shen_gong") or ""
    shen_palace = canonical_palace(shen.split()[0] if shen else None)
    if not shen_palace:
        branch_hit = re.search(r"[子丑寅卯辰巳午未申酉戌亥]", shen)
        if branch_hit:
            for palace in palaces:
                if palace.get("branch") == branch_hit.group(0):
                    palace["is_body_palace"] = True
                    shen_palace = palace["name"]
                    break
    if shen_palace:
        for palace in palaces:
            if palace["name"] == shen_palace:
                palace["is_body_palace"] = True
        meta["shen_gong_palace"] = shen_palace

    layers = parse_layered_sihua(raw)
    chart_sihua: List[Dict[str, Any]] = []
    for palace in palaces:
        for item in palace.get("sihua") or []:
            tagged = {"palace": palace["name"], "star": item["star"], "hua": item["hua"], "layer": "natal"}
            if tagged not in chart_sihua:
                chart_sihua.append(tagged)
        for layer_name in ("decade", "annual"):
            for item in (palace.get("sihua_layers") or {}).get(layer_name) or []:
                tagged = {"palace": palace["name"], "star": item["star"], "hua": item["hua"], "layer": layer_name}
                if tagged not in chart_sihua:
                    chart_sihua.append(tagged)

    for item in layers["natal"]:
        if not any(x["star"] == item["star"] and x["hua"] == item["hua"] and x.get("layer") == "natal" for x in chart_sihua):
            chart_sihua.append({**item, "layer": "natal"})
    for layer_name in ("decade", "annual"):
        for item in layers[layer_name]:
            tagged = {**item, "layer": layer_name}
            if not any(
                x.get("star") == tagged.get("star")
                and x.get("hua") == tagged.get("hua")
                and x.get("layer") == layer_name
                for x in chart_sihua
            ):
                chart_sihua.append(tagged)

    star_palace = {}
    for palace in palaces:
        for key in ("major_stars", "lucky_stars", "sha_stars", "misc_stars"):
            for star in palace.get(key) or []:
                star_palace[star["star"]] = palace
    for item in chart_sihua:
        palace = star_palace.get(item["star"])
        if not palace:
            continue
        if not item.get("palace"):
            item["palace"] = palace["name"]
        layer = item.get("layer") or "natal"
        if layer == "natal":
            natal_list = palace.setdefault("sihua", [])
            if not any(x["star"] == item["star"] and x["hua"] == item["hua"] for x in natal_list):
                natal_list.append({"star": item["star"], "hua": item["hua"]})
        palace_layers = palace.setdefault("sihua_layers", {"natal": [], "decade": [], "annual": []})
        if not any(x["star"] == item["star"] and x["hua"] == item["hua"] for x in palace_layers.get(layer) or []):
            palace_layers.setdefault(layer, []).append({"star": item["star"], "hua": item["hua"]})
        if layer == "natal":
            for key in ("major_stars", "lucky_stars", "sha_stars", "misc_stars"):
                for star in palace.get(key) or []:
                    if star["star"] == item["star"] and not star.get("sihua"):
                        star["sihua"] = item["hua"]

    natal_hua = {item["hua"] for item in chart_sihua if item.get("layer") == "natal"}
    for hua in SIHUA_TOKENS:
        if hua not in natal_hua:
            warnings.append(f"Natal Si Hua {hua} was not found in the imported chart.")

    present_count = sum(1 for p in palaces if not p.get("missing"))
    if present_count == 0:
        raise ValueError("Could not parse any of the 12 Zi Wei palaces from the imported text.")
    if present_count < 12:
        warnings.append(f"Only {present_count}/12 palaces were parsed.")
    if not meta.get("wuxing_ju"):
        warnings.append("五行局 was not found in the imported text.")
    if not any(p.get("is_body_palace") for p in palaces) and not meta.get("shen_gong"):
        warnings.append("身宫 was not identified in the imported text.")

    return {
        "chart_type": "ziwei",
        "source": source,
        "metadata": meta,
        "palaces": palaces,
        "sihua": chart_sihua,
        "sihua_layers": {
            "natal": [x for x in chart_sihua if x.get("layer") == "natal"],
            "decade": [x for x in chart_sihua if x.get("layer") == "decade"],
            "annual": [x for x in chart_sihua if x.get("layer") == "annual"],
        },
        "warnings": warnings,
        "raw_excerpt": raw[:4000],
    }


def detect_chart_type(text: str) -> str:
    raw = normalize_chart_text(text)
    ziwei_hits = 0
    for token in ("紫微斗数", "命宫", "十二宫", "财帛", "疾厄", "迁移", "官禄", "田宅", "福德", "五行局", "身宫"):
        if token in raw:
            ziwei_hits += 1
    if any(star in raw for star in ("紫微", "天府", "贪狼", "七杀", "破军")):
        ziwei_hits += 1
    bazi_hits = 0
    for token in ("年柱", "月柱", "日柱", "时柱", "乾造", "坤造", "日主", "八字", "大运", "纳音", "藏干"):
        if token in raw:
            bazi_hits += 1
    if ziwei_hits >= 3 and ziwei_hits >= bazi_hits:
        return "ziwei"
    if "紫微斗数" in raw or ("命宫" in raw and ziwei_hits >= 2):
        return "ziwei"
    return "bazi"
