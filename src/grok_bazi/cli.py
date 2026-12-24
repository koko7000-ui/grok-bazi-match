"""Command-line interface for grok-bazi-match (dual match + single paipan)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import List, Optional

from .engine import PersonInput, evaluate_match, format_markdown_report
from .paipan import build_paipan, format_paipan_markdown
from .providers import SUPPORTED_PROVIDERS, generate_narrative, generate_paipan_narrative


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
    parser.add_argument("--city", default=None, help="Chinese city for True Solar Time longitude (e.g. 北京, 上海, 乌鲁木齐)")
    parser.add_argument("--lon", type=float, default=None, help="Custom East longitude in degrees (e.g. 116.41)")
    parser.add_argument("--dst", action="store_true", help="Enable Daylight Saving Time (夏令时, subtracts 1h before solar calc)")
    parser.add_argument(
        "--late-zi",
        choices=("next_day", "same_day"),
        default="next_day",
        help="Late Zi-hour (23:00-23:59 晚子时) rule: next_day (default) or same_day",
    )
    parser.add_argument(
        "--mode",
        choices=("simple", "pro"),
        default="simple",
        help="Paipan display mode: simple or pro (adds 藏干/十神/纳音)",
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


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.single:
            paipan = build_paipan(
                name=args.name_a,
                birth_date=args.birth_a,
                birth_time=args.time_a,
                bazi=args.bazi_a,
                zodiac=args.zodiac_a,
                true_solar=args.true_solar,
                city=args.city,
                lon=args.lon,
                dst=args.dst,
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
            bazi_a = args.bazi_a
            bazi_b = args.bazi_b
            zodiac_a = args.zodiac_a
            zodiac_b = args.zodiac_b
            paipan_a = None
            paipan_b = None

            if args.birth_a or args.bazi_a:
                paipan_a = build_paipan(
                    name=args.name_a,
                    birth_date=args.birth_a,
                    birth_time=args.time_a,
                    bazi=args.bazi_a,
                    zodiac=args.zodiac_a,
                    true_solar=args.true_solar,
                    city=args.city,
                    lon=args.lon,
                    dst=args.dst,
                    late_zi=args.late_zi,
                    mode=args.mode,
                )
                bazi_a = paipan_a["pillars_str"]
                zodiac_a = zodiac_a or paipan_a["zodiac"]

            if args.birth_b or args.bazi_b:
                paipan_b = build_paipan(
                    name=args.name_b,
                    birth_date=args.birth_b,
                    birth_time=args.time_b,
                    bazi=args.bazi_b,
                    zodiac=args.zodiac_b,
                    true_solar=args.true_solar,
                    city=args.city,
                    lon=args.lon,
                    dst=args.dst,
                    late_zi=args.late_zi,
                    mode=args.mode,
                )
                bazi_b = paipan_b["pillars_str"]
                zodiac_b = zodiac_b or paipan_b["zodiac"]

            person_a = PersonInput(name=args.name_a, zodiac=zodiac_a, bazi=bazi_a, birth_date=args.birth_a)
            person_b = PersonInput(name=args.name_b, zodiac=zodiac_b, bazi=bazi_b, birth_date=args.birth_b)

            result = evaluate_match(person_a, person_b)
            if paipan_a:
                result["paipan_a"] = paipan_a
            if paipan_b:
                result["paipan_b"] = paipan_b

            analysis, resolved_model = generate_narrative(
                result,
                provider=args.provider,
                model=args.model,
                lang=args.lang,
            )

            if args.format == "json":
                output = json.dumps(
                    {
                        "result": result,
                        "analysis": analysis,
                        "provider": args.provider,
                        "model": resolved_model,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            else:
                output = format_markdown_report(result, analysis, args.provider, resolved_model)
                if args.mode == "pro" and (paipan_a or paipan_b):
                    extras = ["", "## 4. Pro Paipan Appendix / 专业排盘明细（藏干·十神·纳音）", ""]
                    if paipan_a:
                        extras.append(format_paipan_markdown(paipan_a))
                    if paipan_b:
                        extras.append(format_paipan_markdown(paipan_b))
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
