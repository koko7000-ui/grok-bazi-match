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
from grok_bazi.engine import PersonInput, evaluate_match
from grok_bazi.paipan import CITY_LONGITUDES, build_paipan
from grok_bazi.providers import (
    SUPPORTED_PROVIDERS,
    generate_chart_narrative,
    generate_narrative,
    generate_paipan_narrative,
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
        dst: bool,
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
            true_solar=true_solar,
            city=city,
            lon=lon,
            dst=dst,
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
                    "cities": CITY_LONGITUDES,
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

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        if self.path not in ("/api/match", "/api/paipan", "/api/chart/structure", "/api/chart/read"):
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
        dst = bool(opts.get("dst", False))
        late_zi = str(opts.get("late_zi") or "next_day")
        mode = str(opts.get("mode") or "simple")

        if self.path in ("/api/chart/structure", "/api/chart/read"):
            try:
                chart = self._structure_chart_from_request(data, opts, late_zi, mode, true_solar, city, lon, dst, lang)
                if self.path == "/api/chart/structure":
                    self._send_json(HTTPStatus.OK, {"chart": chart})
                    return
                analysis, resolved_model = generate_chart_narrative(
                    chart,
                    provider=provider,
                    model=model,
                    lang=lang,
                    focus=data.get("focus") or None,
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
                },
            )
            return

        if self.path == "/api/paipan":
            p_data = data.get("person") or {}
            try:
                paipan = build_paipan(
                    name=str(p_data.get("name") or "命主"),
                    birth_date=p_data.get("birth_date") or None,
                    birth_time=p_data.get("birth_time") or None,
                    bazi=p_data.get("bazi") or None,
                    zodiac=p_data.get("zodiac") or None,
                    true_solar=true_solar,
                    city=city,
                    lon=lon,
                    dst=dst,
                    late_zi=late_zi,
                    mode=mode,
                )
                analysis, resolved_model = generate_paipan_narrative(
                    paipan,
                    provider=provider,
                    model=model,
                    lang=lang,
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
                },
            )
            return

        # /api/match
        pa_data = data.get("person_a") or {}
        pb_data = data.get("person_b") or {}
        try:
            paipan_a = None
            paipan_b = None
            bazi_a = pa_data.get("bazi") or None
            bazi_b = pb_data.get("bazi") or None
            zodiac_a = pa_data.get("zodiac") or None
            zodiac_b = pb_data.get("zodiac") or None

            if pa_data.get("birth_date") or bazi_a:
                paipan_a = build_paipan(
                    name=str(pa_data.get("name") or "Person A"),
                    birth_date=pa_data.get("birth_date") or None,
                    birth_time=pa_data.get("birth_time") or None,
                    bazi=bazi_a,
                    zodiac=zodiac_a,
                    true_solar=true_solar,
                    city=city,
                    lon=lon,
                    dst=dst,
                    late_zi=late_zi,
                    mode=mode,
                )
                bazi_a = paipan_a["pillars_str"]
                zodiac_a = zodiac_a or paipan_a["zodiac"]

            if pb_data.get("birth_date") or bazi_b:
                paipan_b = build_paipan(
                    name=str(pb_data.get("name") or "Person B"),
                    birth_date=pb_data.get("birth_date") or None,
                    birth_time=pb_data.get("birth_time") or None,
                    bazi=bazi_b,
                    zodiac=zodiac_b,
                    true_solar=true_solar,
                    city=city,
                    lon=lon,
                    dst=dst,
                    late_zi=late_zi,
                    mode=mode,
                )
                bazi_b = paipan_b["pillars_str"]
                zodiac_b = zodiac_b or paipan_b["zodiac"]

            person_a = PersonInput(
                name=str(pa_data.get("name") or "Person A"),
                zodiac=zodiac_a,
                bazi=bazi_a,
                birth_date=pa_data.get("birth_date") or None,
            )
            person_b = PersonInput(
                name=str(pb_data.get("name") or "Person B"),
                zodiac=zodiac_b,
                bazi=bazi_b,
                birth_date=pb_data.get("birth_date") or None,
            )

            result = evaluate_match(person_a, person_b)
            if paipan_a:
                result["paipan_a"] = paipan_a
            if paipan_b:
                result["paipan_b"] = paipan_b

            analysis, resolved_model = generate_narrative(
                result,
                provider=provider,
                model=model,
                lang=lang,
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
                "result": result,
                "analysis": analysis,
                "provider": provider,
                "model": resolved_model,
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
