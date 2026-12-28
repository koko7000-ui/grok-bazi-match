"""Command-line interface for grok-bazi-match (dual match + single paipan + AI chart pipeline)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional

from .chart_import import list_chart_engines, list_import_adapters
from .chart_struct import structure_chart
from .compat import bazi_ai_payload, build_match_bundle
from .engine import format_markdown_report
from .paipan import build_paipan, format_paipan_markdown
from .providers import (
    SUPPORTED_PROVIDERS,
    format_bazi_verdict_text,
    generate_bazi_compat_verdict,
    generate_chart_narrative,
    generate_paipan_narrative,
    unavailable_bazi_verdict,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="match.py",
        description="Zodiac & Bazi Compatibility Matching + Single Paipan Engine (星座与八字兼容度匹配及专业排盘引擎)",
    )
    parser.add_argument(
        "--single",
        action="store_true",
        help="Run single-person Bazi Paipan (单人八字排盘) using Person A inputs",
    )
    parser.add_argument(
        "--structured",
        action="store_true",
        help="Run the 3-step pipeline: chart generation/import → AI-ready structured text → optional AI reading",
    )
    parser.add_argument(
        "--import-chart",
        default=None,
        help="Import a Bazi or Zi Wei Dou Shu text chart from a file path, or '-' for stdin",
    )
    parser.add_argument(
        "--chart-text",
        default=None,
        help="Inline imported Bazi or Zi Wei Dou Shu chart text",
    )
    parser.add_argument(
        "--chart-type",
        choices=("auto", "bazi", "ziwei"),
        default="auto",
        help="Imported chart type (default: auto-detect)",
    )
    parser.add_argument(
        "--adapter",
        default="auto",
        help="Import adapter id (auto, horosa, json, wenmo, wenzhen, xingque, markdown, generic_ziwei, generic_bazi)",
    )
    parser.add_argument(
        "--list-adapters",
        action="store_true",
        help="List registered chart import adapters and built-in engines, then exit",
    )
    parser.add_argument(
        "--prompt-only",
        action="store_true",
        help="Export only the AI-ready structured prompt text (skip LLM interpretation)",
    )
    parser.add_argument(
        "--focus",
        default=None,
        help="Reading focus or question (e.g. career, relationships, annual, or free text)",
    )
    parser.add_argument("--gender", default=None, help="Optional gender metadata for structured chart export")

    parser.add_argument("--name-a", default="Person A", help="Name for Person A (default: Person A)")
    parser.add_argument("--zodiac-a", default=None, help="Zodiac sign for Person A (e.g. Libra or 天秤座)")
    parser.add_argument("--bazi-a", default=None, help="Bazi pillars for Person A (e.g. '甲子 丙寅 戊辰 庚申' or '戊辰')")
    parser.add_argument("--birth-a", default=None, help="Solar birth date for Person A (YYYY-MM-DD)")
    parser.add_argument("--time-a", default=None, help="Birth clock time for Person A (HH:MM, 24h)")

    parser.add_argument("--name-b", default="Person B", help="Name for Person B (default: Person B)")
    parser.add_argument("--zodiac-b", default=None, help="Zodiac sign for Person B (e.g. Aquarius or 水瓶座)")
    parser.add_argument("--bazi-b", default=None, help="Bazi pillars for Person B (e.g. '乙丑 丁卯 癸酉 辛亥' or '癸酉')")
    parser.add_argument("--birth-b", default=None, help="Solar birth date for Person B (YYYY-MM-DD)")
    parser.add_argument("--time-b", default=None, help="Birth clock time for Person B (HH:MM, 24h)")

    # Professional Paipan options
    parser.add_argument("--true-solar", action="store_true", help="Enable True Solar Time (真太阳时) correction")
    parser.add_argument("--city", default=None, help="Birth city for True Solar Time (e.g. 北京, 东京, 纽约)")
    parser.add_argument("--lon", type=float, default=None, help="Custom longitude in degrees, east positive (e.g. 116.41 or -74.01)")
    parser.add_argument("--tz", dest="tz_offset", default=None, help="Standard UTC offset hours (e.g. 8, +8, -5, +05:30). Default: city timezone or +8")
    parser.add_argument("--dst", action="store_true", help="Enable Daylight Saving Time (夏令时, subtracts 1h before solar calc)")
    parser.add_argument("--china-dst", dest="china_dst", action="store_true", default=None, help="Force China 1986-1991 DST auto-adjust")
    parser.add_argument("--no-china-dst", dest="china_dst", action="store_false", help="Disable China 1986-1991 DST auto-adjust")
    parser.add_argument(
        "--late-zi",
        choices=("next_day", "same_day"),
        default="next_day",
        help="Late Zi-hour (23:00-23:59 晚子时) rule: next_day (default) or same_day",
    )
    parser.add_argument(
        "--mode",
        choices=("simple", "standard", "pro"),
        default="simple",
        help="Paipan display mode: simple, standard, or pro (专业完整盘)",
    )

    parser.add_argument(
        "--provider",
        choices=SUPPORTED_PROVIDERS,
        default="demo",
        help="LLM provider for compatibility narrative (default: demo)",
    )
    parser.add_argument("--model", default=None, help="Optional model override for the chosen provider")
    parser.add_argument(
        "--lang",
        choices=("bilingual", "zh", "en"),
        default="bilingual",
        help="Analysis language (default: bilingual)",
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format (default: markdown)",
    )
    parser.add_argument("--out", default=None, help="Optional output file path")
    return parser


def _read_import_text(args: argparse.Namespace) -> Optional[str]:
    if args.chart_text and str(args.chart_text).strip():
        return str(args.chart_text)
    if not args.import_chart:
        return None
    if args.import_chart == "-":
        return sys.stdin.read()
    path = Path(args.import_chart)
    if not path.exists():
        raise ValueError(f"Imported chart file not found: {path}")
    return path.read_text(encoding="utf-8")


def _run_structured_pipeline(args: argparse.Namespace) -> str:
    imported = _read_import_text(args)
    source = "import" if imported is not None else "paipan"
    chart = structure_chart(
        source=source,
        text=imported,
        chart_type=args.chart_type,
        adapter=None if args.adapter in (None, "", "auto") else args.adapter,
        name=args.name_a,
        birth_date=args.birth_a,
        birth_time=args.time_a,
        bazi=args.bazi_a,
        zodiac=args.zodiac_a,
        gender=args.gender,
        true_solar=args.true_solar,
        city=args.city,
        lon=args.lon,
        tz_offset=args.tz_offset,
        dst=args.dst,
        china_dst=args.china_dst,
        late_zi=args.late_zi,
        mode=args.mode,
        focus=args.focus,
        lang=args.lang,
    )

    analysis = None
    resolved_model = None
    if not args.prompt_only:
        analysis, resolved_model = generate_chart_narrative(
            chart,
            provider=args.provider,
            model=args.model,
            lang=args.lang,
            focus=args.focus,
        )

    if args.format == "json":
        payload: Dict[str, Any] = {
            "chart": chart,
            "structured_text": chart["structured_text"],
            "prompt_payload": chart["prompt_payload"],
            "validation": chart["validation"],
            "provider": None if args.prompt_only else args.provider,
            "model": resolved_model,
            "analysis": analysis,
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    if args.prompt_only:
        return chart["prompt_payload"]

    lines = [
        chart["prompt_payload"],
        "",
        f"## AI Interpretation / AI解读 (`{args.provider}` · `{resolved_model}`)",
        "",
        (analysis or "").strip(),
        "",
        "---",
        "*Disclaimer: For cultural exploration and entertainment only. / 仅供传统文化研究与娱乐参考。*",
        "",
    ]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_adapters:
        payload = {"adapters": list_import_adapters(), "engines": list_chart_engines()}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    try:
        if args.structured or args.import_chart or args.chart_text or args.prompt_only:
            output = _run_structured_pipeline(args)
        elif args.single:
            paipan = build_paipan(
                name=args.name_a,
                birth_date=args.birth_a,
                birth_time=args.time_a,
                bazi=args.bazi_a,
                zodiac=args.zodiac_a,
                true_solar=args.true_solar,
                city=args.city,
                lon=args.lon,
                tz_offset=args.tz_offset,
                dst=args.dst,
                china_dst=args.china_dst,
                late_zi=args.late_zi,
                mode=args.mode,
            )
            analysis, resolved_model = generate_paipan_narrative(
                paipan,
                provider=args.provider,
                model=args.model,
                lang=args.lang,
            )
            if args.format == "json":
                output = json.dumps(
                    {
                        "paipan": paipan,
                        "analysis": analysis,
                        "provider": args.provider,
                        "model": resolved_model,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            else:
                output = format_paipan_markdown(paipan, analysis, args.provider, resolved_model)
        else:
            result = build_match_bundle(
                {
                    "name": args.name_a,
                    "zodiac": args.zodiac_a,
                    "bazi": args.bazi_a,
                    "birth_date": args.birth_a,
                    "birth_time": args.time_a,
                },
                {
                    "name": args.name_b,
                    "zodiac": args.zodiac_b,
                    "bazi": args.bazi_b,
                    "birth_date": args.birth_b,
                    "birth_time": args.time_b,
                },
                true_solar=args.true_solar,
                city=args.city,
                lon=args.lon,
                tz_offset=args.tz_offset,
                dst=args.dst,
                china_dst=args.china_dst,
                late_zi=args.late_zi,
            )
            paipan_a = result.get("paipan_a")
            paipan_b = result.get("paipan_b")
            if result.get("bazi"):
                verdict = generate_bazi_compat_verdict(
                    bazi_ai_payload(result),
                    provider=args.provider,
                    model=args.model,
                    lang=args.lang,
                )
            else:
                verdict = unavailable_bazi_verdict(
                    args.provider,
                    reason="未提供双方八字，无法运行八字 AI 合盘判定。",
                )
            result["bazi_ai_verdict"] = verdict
            analysis = format_bazi_verdict_text(verdict)
            resolved_model = verdict.get("model") or "unavailable"

            if args.format == "json":
                output = json.dumps(
                    {
                        "result": result,
                        "analysis": analysis,
                        "bazi_ai_verdict": verdict,
                        "provider": args.provider,
                        "model": resolved_model,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            else:
                output = format_markdown_report(result, analysis, args.provider, resolved_model or "unavailable")
                extras = ["", "## 4. Detailed Paipan / 双方详细排盘（藏干·十神·纳音）", ""]
                if paipan_a:
                    extras.append(format_paipan_markdown(paipan_a))
                if paipan_b:
                    extras.append(format_paipan_markdown(paipan_b))
                if result.get("interactions"):
                    extras.extend(["## 5. Cross-Chart Interactions / 跨盘互动", ""])
                    for item in result["interactions"]:
                        extras.append(f"- **{item['title']}** {item['label']}：{item['detail']}")
                    extras.append("")
                extras.extend([
                    "## 6. AI Bazi Verdict / 八字 AI 是否合适",
                    "",
                    analysis,
                    "",
                ])
                output = output.rstrip() + "\n" + "\n".join(extras)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"Saved report to {out_path}")
    else:
        print(output)
    return 0
