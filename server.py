#!/usr/bin/env python3
"""Zero-dependency local Web UI & JSON API server for grok-bazi-match."""

from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
WEB_INDEX = ROOT / "web" / "index.html"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from grok_bazi import __version__
from grok_bazi.chart_import import MAX_IMPORT_CHARS, list_chart_engines, list_import_adapters
from grok_bazi.chart_struct import structure_chart
from grok_bazi.compat import bazi_ai_payload, build_match_bundle
from grok_bazi.cities import city_catalog_payload, search_cities
from grok_bazi.paipan import CITY_LOCATIONS, CITY_LONGITUDES, build_liuri, build_liuyue, build_paipan, resolve_day_stem
from grok_bazi.providers import (
    SUPPORTED_PROVIDERS,
    format_bazi_verdict_text,
    generate_bazi_compat_verdict,
    generate_chart_narrative,
    generate_paipan_narrative,
    list_provider_status,
    unavailable_bazi_verdict,
)


def _parse_optional_float(val: Any) -> float | None:
    if val is None or str(val).strip() == "":
        return None
    return float(val)


class MatchHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html_bytes: bytes) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html_bytes)))
        self.end_headers()
        self.wfile.write(html_bytes)

    def _structure_chart_from_request(
        self,
        data: Dict[str, Any],
        opts: Dict[str, Any],
        late_zi: str,
        mode: str,
        true_solar: bool,
        city: Any,
        lon: Any,
        tz_offset: Any,
        dst: bool,
        china_dst: Any,
        lang: str,
    ) -> Dict[str, Any]:
        text = data.get("text") or data.get("chart_text")
        source = str(data.get("source") or ("import" if text else "paipan"))
        if text is not None and len(str(text)) > MAX_IMPORT_CHARS:
            raise ValueError(f"Imported chart text exceeds {MAX_IMPORT_CHARS} characters.")
        person = data.get("person") or {}
        adapter = data.get("adapter") or None
        if adapter in ("", "auto"):
            adapter = None
        return structure_chart(
            source=source,
            text=text,
            chart_type=str(data.get("chart_type") or "auto"),
            adapter=adapter,
            engine=str(data.get("engine") or "builtin_bazi"),
            name=str(person.get("name") or data.get("name") or "命主"),
            birth_date=person.get("birth_date") or data.get("birth_date") or None,
            birth_time=person.get("birth_time") or data.get("birth_time") or None,
            bazi=person.get("bazi") or data.get("bazi") or None,
            zodiac=person.get("zodiac") or data.get("zodiac") or None,
            gender=person.get("gender") or data.get("gender") or None,
            calendar=person.get("calendar") or data.get("calendar") or "solar",
            leap_month=bool(person.get("leap_month") or data.get("leap_month") or False),
            true_solar=true_solar,
            city=city,
            lon=lon,
            tz_offset=tz_offset,
            dst=dst,
            china_dst=china_dst,
            late_zi=late_zi,
            mode=mode,
            focus=data.get("focus") or None,
            lang=lang,
        )

    def _read_json(self) -> Dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(content_length).decode("utf-8")
        return json.loads(raw) if raw else {}

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            if not WEB_INDEX.exists():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "web/index.html not found"})
                return
            self._send_html(WEB_INDEX.read_bytes())
            return

        if self.path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "version": __version__,
                    "providers": list(SUPPORTED_PROVIDERS),
                    "provider_status": list_provider_status(),
                    "cities": CITY_LONGITUDES,
                    "city_locations": CITY_LOCATIONS,
                    "pipeline": ["chart", "structure", "interpret"],
                    "chart_types": ["bazi", "ziwei"],
                },
            )
            return

        if self.path == "/api/adapters":
            self._send_json(
                HTTPStatus.OK,
                {"adapters": list_import_adapters(), "engines": list_chart_engines()},
            )
            return

        if self.path == "/api/cities" or self.path.startswith("/api/cities?"):
            query = ""
            if "?" in self.path:
                from urllib.parse import parse_qs, urlparse
                query = (parse_qs(urlparse(self.path).query).get("q") or [""])[0]
            payload = city_catalog_payload()
            if query:
                payload["query"] = query
                payload["matches"] = search_cities(query, limit=20)
            self._send_json(HTTPStatus.OK, payload)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        if self.path not in (
            "/api/match",
            "/api/paipan",
            "/api/paipan/ai",
            "/api/paipan/liuyue",
            "/api/paipan/liuri",
            "/api/chart/structure",
            "/api/chart/read",
        ):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return

        try:
            data = self._read_json()
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON payload: {exc}"})
            return

        provider = str(data.get("provider") or "demo")
        model = data.get("model") or None
        lang = str(data.get("lang") or "bilingual")
        opts = data.get("options") or {}
        true_solar = bool(opts.get("true_solar", False))
        city = opts.get("city") or None
        lon = _parse_optional_float(opts.get("lon"))
        tz_offset = opts.get("tz_offset", opts.get("timezone"))
        dst = bool(opts.get("dst", False))
        china_dst = opts.get("china_dst", None)
        late_zi = str(opts.get("late_zi") or "next_day")
        mode = str(opts.get("mode") or ("pro" if str(self.path).startswith("/api/paipan") else "simple"))

        if self.path in ("/api/chart/structure", "/api/chart/read"):
            try:
                chart = self._structure_chart_from_request(data, opts, late_zi, mode, true_solar, city, lon, tz_offset, dst, china_dst, lang)
                if self.path == "/api/chart/structure":
                    self._send_json(HTTPStatus.OK, {"chart": chart})
                    return
                analysis = None
                resolved_model = None
                narrative_error = None
                try:
                    analysis, resolved_model = generate_chart_narrative(
                        chart,
                        provider=provider,
                        model=model,
                        lang=lang,
                        focus=data.get("focus") or None,
                    )
                except Exception as exc:
                    narrative_error = str(exc)
                    analysis = (
                        "结构化命盘已生成。AI 解读未能运行："
                        + narrative_error.rstrip("。.")
                        + "。请配置对应 API Key 后重试，或改用 demo。"
                    )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
                return
            self._send_json(
                HTTPStatus.OK,
                {
                    "chart": chart,
                    "analysis": analysis,
                    "provider": provider,
                    "model": resolved_model,
                    "narrative_error": narrative_error,
                },
            )
            return

        if self.path in ("/api/paipan/liuyue", "/api/paipan/liuri"):
            try:
                day_stem = resolve_day_stem(data.get("day_stem") or data.get("day_master"))
                year = int(data.get("year"))
                if self.path == "/api/paipan/liuyue":
                    include_liuri = bool(data.get("include_liuri", False))
                    months = build_liuyue(year, day_stem, include_liuri=include_liuri)
                    self._send_json(HTTPStatus.OK, {"year": year, "day_stem": day_stem, "liuyue": months})
                    return
                month_index = int(data.get("month_index") or data.get("index") or 0)
                days = build_liuri(year, month_index, day_stem)
                self._send_json(
                    HTTPStatus.OK,
                    {"year": year, "month_index": month_index, "day_stem": day_stem, "liuri": days},
                )
            except (TypeError, ValueError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        if self.path in ("/api/paipan", "/api/paipan/ai"):
            p_data = data.get("person") or {}
            include_ai = self.path == "/api/paipan/ai" or bool(data.get("include_ai"))
            try:
                paipan = data.get("paipan") if self.path == "/api/paipan/ai" else None
                if not isinstance(paipan, dict) or not paipan.get("pillars"):
                    paipan = build_paipan(
                        name=str(p_data.get("name") or "命主"),
                        birth_date=p_data.get("birth_date") or None,
                        birth_time=p_data.get("birth_time") or None,
                        bazi=p_data.get("bazi") or None,
                        zodiac=p_data.get("zodiac") or None,
                        gender=p_data.get("gender") or None,
                        calendar=p_data.get("calendar") or "solar",
                        leap_month=bool(p_data.get("leap_month") or False),
                        true_solar=true_solar,
                        city=city,
                        lon=lon,
                        tz_offset=tz_offset,
                        dst=dst,
                        china_dst=china_dst,
                        late_zi=late_zi,
                        mode=mode,
                    )
                elif not paipan.get("blind_judgment"):
                    from grok_bazi.zhenyi.analyze import analyze_paipan
                    paipan["blind_judgment"] = analyze_paipan(paipan)
                analysis = None
                resolved_model = None
                narrative_error = None
                if include_ai:
                    try:
                        analysis, resolved_model = generate_paipan_narrative(
                            paipan,
                            provider=provider,
                            model=model,
                            lang=lang,
                        )
                    except Exception as exc:
                        narrative_error = str(exc)
                        analysis = (
                            "排盘已完成。AI 解读未能运行："
                            + narrative_error.rstrip("。.")
                            + "。请配置对应 API Key 后重试，或改用 demo。"
                        )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
                return

            self._send_json(
                HTTPStatus.OK,
                {
                    "paipan": paipan,
                    "analysis": analysis,
                    "provider": provider,
                    "model": resolved_model,
                    "narrative_error": narrative_error,
                    "include_ai": include_ai,
                },
            )
            return

        # /api/match
        pa_data = data.get("person_a") or {}
        pb_data = data.get("person_b") or {}
        try:
            result = build_match_bundle(
                pa_data,
                pb_data,
                true_solar=true_solar,
                city=city,
                lon=lon,
                dst=dst,
                late_zi=late_zi,
            )
            ai_payload = bazi_ai_payload(result) if result.get("bazi") else None
            if result.get("bazi"):
                verdict = generate_bazi_compat_verdict(
                    ai_payload or {},
                    provider=provider,
                    model=model,
                    lang=lang,
                )
            else:
                verdict = unavailable_bazi_verdict(
                    provider,
                    reason="未提供双方八字，无法运行八字 AI 合盘判定。星座兼容度仍可查看。",
                )
            result["bazi_ai_verdict"] = verdict
            result["bazi_ai_payload"] = ai_payload
            analysis = format_bazi_verdict_text(verdict)
            resolved_model = verdict.get("model")
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self._send_json(
            HTTPStatus.OK,
            {
                "result": result,
                "analysis": analysis,
                "bazi_ai_verdict": verdict,
                "provider": provider,
                "model": resolved_model,
                "provider_status": list_provider_status(),
            },
        )


def run_server(host: str = "127.0.0.1", port: int = 8787) -> None:
    httpd = ThreadingHTTPServer((host, port), MatchHandler)
    print(f"grok-bazi-match Web UI running at http://{host}:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        httpd.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run grok-bazi-match local Web UI server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8787, help="Bind port (default: 8787)")
    args = parser.parse_args()
    run_server(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
