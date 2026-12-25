"""Multi-provider LLM narrative generator (pure Python stdlib).

API keys are strictly read from environment variables and never hardcoded or logged.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional, Tuple
import urllib.error
import urllib.request

SUPPORTED_PROVIDERS = ("demo", "grok", "gemini", "groq", "zhipu", "ollama")


def _build_prompt(result: Dict[str, Any], lang: str = "bilingual") -> Tuple[str, str]:
    lang_instruction = {
        "zh": "请用简洁、温和、有洞察力的中文撰写分析（约 180-260 字），分三段：整体气场、相处优势、沟通建议。",
        "en": "Write a concise, thoughtful analysis in English (150-220 words) with 3 short sections: Overall Chemistry, Key Strengths, and Practical Advice.",
        "bilingual": (
            "Write a concise bilingual analysis: first a Chinese section (约 150 字，含整体评价、优势、相处建议), "
            "then a brief English summary (80-120 words)."
        ),
    }.get(lang, "Write a concise bilingual Chinese + English analysis.")

    system_prompt = (
        "You are a thoughtful cultural astrology and Chinese Bazi (八字) analyst. "
        "Base your explanation strictly on the structured deterministic scores provided. "
        "Keep the tone warm, grounded, and constructive—avoid fatalism or superstition. "
        + lang_instruction
    )
    user_prompt = (
        "Here is the deterministic Zodiac & Bazi compatibility calculation result (JSON):\n"
        + json.dumps(result, ensure_ascii=False, indent=2)
    )
    return system_prompt, user_prompt


def _build_paipan_prompt(paipan: Dict[str, Any], lang: str = "bilingual") -> Tuple[str, str]:
    lang_instruction = {
        "zh": "请用温和、客观、易懂的中文对这张八字排盘做简要解读（约 180-240 字），涵盖日主特质、五行分布特点与日常平衡建议。",
        "en": "Write a concise, grounded English reading (140-200 words) covering Day Master traits, Five-Element balance, and practical lifestyle suggestions.",
        "bilingual": (
            "Write a concise bilingual reading: first a Chinese section (约 150 字，含日主特质、五行均衡与建议), "
            "then a brief English summary (80-110 words)."
        ),
    }.get(lang, "Write a concise bilingual Chinese + English reading.")

    system_prompt = (
        "You are a thoughtful Chinese Bazi (八字) cultural analyst. "
        "Explain the chart based strictly on the structured pillars, Day Master, Five Elements, and optional Ten Gods/Nayin provided. "
        "Stay grounded and constructive—avoid fatalism or superstition. "
        + lang_instruction
    )
    user_prompt = (
        "Here is the deterministic single-person Bazi Paipan chart (JSON):\n"
        + json.dumps(paipan, ensure_ascii=False, indent=2)
    )
    return system_prompt, user_prompt


def _post_json(url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None, timeout: int = 45) -> Dict[str, Any]:
    req_headers = {"Content-Type": "application/json", "User-Agent": "grok-bazi-match/0.1.0"}
    if headers:
        req_headers.update(headers)
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"HTTP {exc.code} from provider endpoint: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error contacting provider: {exc.reason}") from exc


def _call_openai_compat(base_url: str, api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.7,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    resp = _post_json(url, payload, headers={"Authorization": f"Bearer {api_key}"})
    return resp["choices"][0]["message"]["content"].strip()


def _call_gemini(base_url: str, api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    url = f"{base_url.rstrip('/')}/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 700},
    }
    resp = _post_json(url, payload)
    candidates = resp.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini returned no candidates.")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise RuntimeError("Gemini returned an empty response.")
    return text


def _call_ollama(base_url: str, model: str, system_prompt: str, user_prompt: str) -> str:
    url = base_url.rstrip("/") + "/api/chat"
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    resp = _post_json(url, payload, timeout=90)
    return resp["message"]["content"].strip()


def _dispatch_llm(provider: str, model: Optional[str], system_prompt: str, user_prompt: str) -> Tuple[str, str]:
    p = provider.strip().lower()
    if p == "grok":
        key = os.environ.get("XAI_API_KEY", "").strip()
        if not key:
            raise RuntimeError("Missing XAI_API_KEY environment variable for provider 'grok'.")
        base = os.environ.get("XAI_BASE_URL", "https://api.x.ai/v1")
        resolved_model = model or os.environ.get("XAI_MODEL", "grok-3-mini")
        return _call_openai_compat(base, key, resolved_model, system_prompt, user_prompt), resolved_model

    if p == "gemini":
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            raise RuntimeError("Missing GEMINI_API_KEY environment variable for provider 'gemini'.")
        base = os.environ.get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com")
        resolved_model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
        return _call_gemini(base, key, resolved_model, system_prompt, user_prompt), resolved_model

    if p == "groq":
        key = os.environ.get("GROQ_API_KEY", "").strip()
        if not key:
            raise RuntimeError("Missing GROQ_API_KEY environment variable for provider 'groq'.")
        base = os.environ.get("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
        resolved_model = model or os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")
        return _call_openai_compat(base, key, resolved_model, system_prompt, user_prompt), resolved_model

    if p == "zhipu":
        key = os.environ.get("ZHIPU_API_KEY", "").strip()
        if not key:
            raise RuntimeError("Missing ZHIPU_API_KEY environment variable for provider 'zhipu'.")
        base = os.environ.get("ZHIPU_BASE_URL", "https://open.bigmodel.cn/api/paas/v4")
        resolved_model = model or os.environ.get("ZHIPU_MODEL", "glm-4-flash-250414")
        return _call_openai_compat(base, key, resolved_model, system_prompt, user_prompt), resolved_model

    if p == "ollama":
        base = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
        resolved_model = model or os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")
        return _call_ollama(base, resolved_model, system_prompt, user_prompt), resolved_model

    raise ValueError(f"Unsupported provider '{provider}'. Choose from: {', '.join(SUPPORTED_PROVIDERS)}")


def _demo_narrative(result: Dict[str, Any], lang: str = "bilingual") -> str:
    pa = result["person_a"]["name"]
    pb = result["person_b"]["name"]
    score = result["overall_score"]
    tier_zh = result["tier"]["zh"]
    tier_en = result["tier"]["en"]

    z = result.get("zodiac")
    b = result.get("bazi")

    zh_parts = [
        "### 中文解读",
        f"{pa}与{pb}的综合兼容度为 **{score} 分（{tier_zh}）**。",
    ]
    if z:
        zh_parts.append(
            f"在星座维度上，{z['sign_a']}与{z['sign_b']}构成 **{z['aspect_zh']}**（{z['score']} 分），"
            f"优势在于：{z['strengths'][0]}；日常可留意：{z['frictions'][0]}。"
        )
    if b:
        zh_parts.append(
            f"在八字维度上，日柱 `{b['day_pillar_a']}` 与 `{b['day_pillar_b']}` 综合得分 **{b['score']} 分**，"
            f"{b['strengths'][0]}。"
            + (f"双方五行补足了{'、'.join(b['complemented_elements'])}行，能量结构更稳健。" if b["complemented_elements"] else "")
            + f"磨合建议：{b['frictions'][0]}。"
        )
    zh_parts.append("整体而言，把各自擅长的节奏分工明确、在分歧时先对齐目标再谈细节，能让这段关系的默契持续放大。")

    en_parts = [
        "### English Summary",
        f"{pa} and {pb} achieve an overall compatibility score of **{score}/100 ({tier_en})**.",
    ]
    if z:
        en_parts.append(
            f"On the Zodiac side, {z['sign_a']} and {z['sign_b']} form a **{z['aspect']}** ({z['degrees']}°, {z['score']}/100), "
            f"pairing {z['element_a']} with {z['element_b']}."
        )
    if b:
        en_parts.append(
            f"On the Bazi side, Day Pillars `{b['day_pillar_a']}` and `{b['day_pillar_b']}` score **{b['score']}/100** "
            f"(Day Pillar {b['subscores']['day_pillar']}, Branch Harmony {b['subscores']['branch_harmony']}, "
            f"Five Elements {b['subscores']['five_elements']})."
        )
    en_parts.append(
        "Focusing on clear communication and leveraging complementary strengths will help sustain long-term balance."
    )

    if lang == "zh":
        return "\n\n".join(zh_parts)
    if lang == "en":
        return "\n\n".join(en_parts)
    return "\n\n".join(zh_parts + [""] + en_parts)


def _demo_paipan_narrative(paipan: Dict[str, Any], lang: str = "bilingual") -> str:
    name = paipan["name"]
    dm = paipan["day_master"]
    els = paipan["five_elements"]
    strongest = max(els.items(), key=lambda kv: kv[1])[0]
    missing = [k for k, v in els.items() if v == 0]

    zh = (
        f"### 中文解读\n\n"
        f"{name}的排盘柱位为 `{paipan['pillars_str']}`，日主为 **{dm}**。"
        f"盘面五行以 **{strongest}** 最旺"
        + (f"，暂缺 **{'、'.join(missing)}** 行" if missing else "，五行俱全且结构较均衡")
        + "。日常发展可发挥日主核心优势，同时在决策节奏与环境选择上适当平衡偏弱五行。"
    )
    en = (
        f"### English Summary\n\n"
        f"{name}'s Bazi chart is `{paipan['pillars_str']}` with Day Master **{dm}**. "
        f"The strongest Five-Element presence is **{strongest}**"
        + (f", while {', '.join(missing)} is absent" if missing else ", with all Five Elements represented")
        + ". Leaning into Day Master strengths while consciously cultivating balance creates steady momentum."
    )
    if lang == "zh":
        return zh
    if lang == "en":
        return en
    return f"{zh}\n\n{en}"


def generate_narrative(
    result: Dict[str, Any],
    provider: str = "demo",
    model: Optional[str] = None,
    lang: str = "bilingual",
) -> Tuple[str, str]:
    """Generate dual-person match narrative. Returns (analysis_text, resolved_model_name)."""
    p = provider.strip().lower()
    if p not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unsupported provider '{provider}'. Choose from: {', '.join(SUPPORTED_PROVIDERS)}")
    if p == "demo":
        return _demo_narrative(result, lang=lang), "offline-deterministic-v1"
    system_prompt, user_prompt = _build_prompt(result, lang=lang)
    return _dispatch_llm(p, model, system_prompt, user_prompt)


def generate_paipan_narrative(
    paipan: Dict[str, Any],
    provider: str = "demo",
    model: Optional[str] = None,
    lang: str = "bilingual",
) -> Tuple[str, str]:
    """Generate single-person Paipan narrative. Returns (analysis_text, resolved_model_name)."""
    p = provider.strip().lower()
    if p not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unsupported provider '{provider}'. Choose from: {', '.join(SUPPORTED_PROVIDERS)}")
    if p == "demo":
        return _demo_paipan_narrative(paipan, lang=lang), "offline-deterministic-v1"
    system_prompt, user_prompt = _build_paipan_prompt(paipan, lang=lang)
    return _dispatch_llm(p, model, system_prompt, user_prompt)


def _build_chart_prompt(chart: Dict[str, Any], focus: Optional[str] = None, lang: str = "bilingual") -> Tuple[str, str]:
    lang_instruction = {
        "zh": "请用温和、客观、易懂的中文解读，并紧扣用户关注的问题。",
        "en": "Write a grounded English reading that stays tightly focused on the user's question.",
        "bilingual": (
            "Write a bilingual reading: first a Chinese section, then a brief English summary. "
            "Stay tightly focused on the user's question."
        ),
    }.get(lang, "Write a concise bilingual Chinese + English reading.")

    chart_type = chart.get("chart_type")
    anchor = (
        "The Four Pillars, Day Master, Hidden Stems, Ten Gods, Nayin, Five Elements, and any Luck Pillars in the structured text are ground truth."
        if chart_type == "bazi"
        else "Each of the 12 palaces, earthly branches, major/minor stars, brightness grades, and Si Hua marks in the structured text are ground truth."
    )
    system_prompt = (
        "You are a careful cultural interpreter of Chinese metaphysics charts. "
        "The user message contains an AI-ready structured chart that MUST be treated as the only source of truth. "
        + anchor
        + " NEVER recalculate pillars, solar terms, true solar time, late Zi-hour, palace layout, star placement, or Si Hua. "
        "NEVER invent missing pillars, palaces, or stars. If a field is marked MISSING, 缺失, 未提供, or （无）, say so explicitly. "
        "Do not mix stars across palaces. Stay grounded and constructive—avoid fatalism or superstition. "
        + lang_instruction
    )
    user_prompt = chart.get("prompt_payload") or chart.get("structured_text") or json.dumps(chart, ensure_ascii=False, indent=2)
    if focus and "【关注问题 / FOCUS】" not in user_prompt:
        user_prompt = f"Focus / 关注问题: {focus}\n\n" + user_prompt
    return system_prompt, user_prompt


def _demo_chart_narrative(chart: Dict[str, Any], focus: Optional[str] = None, lang: str = "bilingual") -> str:
    name = chart.get("name") or "命主"
    focus_text = chart.get("focus") or focus or "综合整体解读"
    validation = (chart.get("validation") or {}).get("status", "ok")

    if chart.get("chart_type") == "ziwei":
        palaces = ((chart.get("ziwei") or {}).get("palaces") or [])
        ming = next((p for p in palaces if p.get("name") == "命宫"), {}) or {}
        major = "、".join(s["star"] for s in (ming.get("major_stars") or [])) or "无主星"
        branch = ming.get("branch") or "未知"
        layers = (chart.get("ziwei") or {}).get("sihua_layers") or {}
        sihua = layers.get("natal") or (chart.get("ziwei") or {}).get("sihua") or []
        seen = []
        for item in sihua:
            token = f"{item['star']}{item['hua']}"
            if token not in seen:
                seen.append(token)
        sihua_txt = "、".join(seen) or "未标注"
        shen = ((chart.get("metadata") or {}).get("shen_gong_palace")
                or (chart.get("metadata") or {}).get("shen_gong")
                or "未标注")
        ju = (chart.get("metadata") or {}).get("wuxing_ju") or "未标注"
        zh = (
            f"### 中文解读\n\n"
            f"{name}的紫微斗数结构化命盘已锁定为事实来源（校验状态: {validation}）。"
            f"命宫在 **{branch}**，主星为 **{major}**；身宫在 **{shen}**，五行局为 **{ju}**；生年四化为 {sihua_txt}。"
            f"本次关注「{focus_text}」。解读只引用十二宫各自列出的星曜与四化，不重排宫位、不补星。"
            f"可先看命宫与关注问题对应宫位（如事业看官禄、感情看夫妻）的主星组合，再参考对宫与三方是否在原文中出现会照星。"
        )
        en = (
            f"### English Summary\n\n"
            f"{name}'s Zi Wei chart is treated as ground truth (validation: {validation}). "
            f"The Life Palace sits on **{branch}** with major stars **{major}**; Body Palace: {shen}; bureau: {ju}; natal Si Hua: {sihua_txt}. "
            f"Focus: {focus_text}. The reading uses only stars listed inside each palace block and does not reconstruct the grid."
        )
    else:
        bazi = chart.get("bazi") or {}
        pillars = bazi.get("pillars_str") or ""
        dm = bazi.get("day_master") or ""
        els = bazi.get("five_elements") or {}
        strongest = max(els.items(), key=lambda kv: kv[1])[0] if els else "未知"
        missing = [k for k, v in els.items() if v == 0]
        zh = (
            f"### 中文解读\n\n"
            f"{name}的八字结构化命盘柱位为 `{pillars}`，日主为 **{dm}**（校验状态: {validation}）。"
            f"盘面五行以 **{strongest}** 最旺"
            + (f"，暂缺 **{'、'.join(missing)}** 行" if missing else "，五行俱全")
            + f"。本次关注「{focus_text}」。解读严格依据已给出的四柱、藏干、十神与纳音，不重新排盘。"
            "可先观察日主与月令、再看关注问题对应的十神是否在原局出现，最后结合已列出的大运（若有）讨论节奏。"
        )
        en = (
            f"### English Summary\n\n"
            f"{name}'s Bazi chart is `{pillars}` with Day Master **{dm}** (validation: {validation}). "
            f"The strongest Five-Element presence is **{strongest}**"
            + (f", while {', '.join(missing)} is absent" if missing else ", with all Five Elements represented")
            + f". Focus: {focus_text}. Pillars are taken as ground truth and are not recalculated."
        )

    if lang == "zh":
        return zh
    if lang == "en":
        return en
    return f"{zh}\n\n{en}"


def generate_chart_narrative(
    chart: Dict[str, Any],
    provider: str = "demo",
    model: Optional[str] = None,
    lang: str = "bilingual",
    focus: Optional[str] = None,
) -> Tuple[str, str]:
    """Generate a chart-anchored narrative from AI-ready structured chart data."""
    p = provider.strip().lower()
    if p not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unsupported provider '{provider}'. Choose from: {', '.join(SUPPORTED_PROVIDERS)}")
    if p == "demo":
        return _demo_chart_narrative(chart, focus=focus, lang=lang), "offline-deterministic-v1"
    system_prompt, user_prompt = _build_chart_prompt(chart, focus=focus, lang=lang)
    return _dispatch_llm(p, model, system_prompt, user_prompt)
