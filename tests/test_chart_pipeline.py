"""Unit tests for the Chart → Structured Text → AI Interpretation pipeline."""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import threading
import unittest
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from grok_bazi.adapters import REGISTRY
from grok_bazi.chart_import import import_chart_text, list_import_adapters
from grok_bazi.chart_struct import structure_chart, structure_from_import, structure_from_paipan
from grok_bazi.cli import main as cli_main
from grok_bazi.paipan import build_paipan
from grok_bazi.providers import generate_chart_narrative
from server import MatchHandler


BAZI_EXPORT = (ROOT / "examples" / "sample_bazi_export.txt").read_text(encoding="utf-8")
ZIWEI_EXPORT = (ROOT / "examples" / "sample_ziwei_export.txt").read_text(encoding="utf-8")


class TestBuiltinStructuredExport(unittest.TestCase):
    def test_builtin_paipan_to_structured_text(self) -> None:
        paipan = build_paipan(
            name="命主示例",
            birth_date="1990-07-15",
            birth_time="23:25",
            true_solar=True,
            city="北京",
            dst=True,
            late_zi="next_day",
            mode="pro",
        )
        chart = structure_from_paipan(paipan, gender="男", focus="career")
        text = chart["structured_text"]
        self.assertEqual(chart["chart_type"], "bazi")
        self.assertEqual(chart["source"], "builtin_paipan")
        self.assertIn("CHART_TYPE: bazi", text)
        self.assertIn("年柱:", text)
        self.assertIn("日主", text)
        self.assertIn("藏干:", text)
        self.assertIn("纳音:", text)
        self.assertIn("TRUE_SOLAR_APPLIED: True", text)
        self.assertIn("DST_APPLIED: True", text)
        self.assertIn("LATE_ZI_RULE: next_day", text)
        self.assertIn("Do NOT recalculate", text)
        self.assertIn("严禁重新排盘", chart["prompt_payload"])
        self.assertEqual(len(chart["bazi"]["pillars"]), 4)
        self.assertTrue(chart["validation"]["ok"])


class TestBaziImport(unittest.TestCase):
    def test_wenzhen_style_bazi_export(self) -> None:
        parsed = import_chart_text(BAZI_EXPORT)
        self.assertEqual(parsed["chart_type"], "bazi")
        self.assertEqual(parsed["adapter_id"], "wenzhen")
        self.assertEqual(parsed["pillars"]["year"], "庚午")
        self.assertEqual(parsed["pillars"]["day"], "辛巳")
        self.assertEqual(parsed["pillars"]["hour"], "己亥")
        self.assertGreaterEqual(len(parsed["luck_pillars"]), 8)

        chart = structure_from_import(BAZI_EXPORT, focus="relationships")
        self.assertIn("庚午", chart["structured_text"])
        self.assertIn("甲申", chart["structured_text"])
        self.assertIn("十神:", chart["structured_text"])
        self.assertEqual(chart["bazi"]["day_master"].split()[0], "辛")

    def test_missing_hour_pillar_warns(self) -> None:
        text = "年柱：庚午\n月柱：癸未\n日柱：辛巳\n日主：辛"
        chart = structure_from_import(text, chart_type="bazi")
        self.assertEqual(chart["validation"]["status"], "warning")
        self.assertTrue(any("时柱" in w or "Hour" in w for w in chart["validation"]["warnings"]))
        self.assertIn("时柱: MISSING", chart["structured_text"])


class TestZiweiImport(unittest.TestCase):
    def test_wenmo_twelve_palaces(self) -> None:
        parsed = import_chart_text(ZIWEI_EXPORT)
        self.assertEqual(parsed["chart_type"], "ziwei")
        self.assertEqual(parsed["adapter_id"], "wenmo")
        self.assertEqual(len(parsed["palaces"]), 12)
        ming = parsed["palaces"][0]
        self.assertEqual(ming["name"], "命宫")
        self.assertEqual(ming["branch"], "寅")
        self.assertEqual([s["star"] for s in ming["major_stars"]], ["紫微", "天府"])
        self.assertEqual(ming["major_stars"][0]["brightness"], "庙")
        brothers = parsed["palaces"][1]
        self.assertIn("擎羊", [s["star"] for s in brothers["sha_stars"]])
        qianyi = next(p for p in parsed["palaces"] if p["name"] == "迁移")
        self.assertTrue(qianyi["is_body_palace"])
        natal = {(x["star"], x["hua"]) for x in parsed["sihua_layers"]["natal"]}
        self.assertIn(("贪狼", "化禄"), natal)
        self.assertIn(("文曲", "化忌"), natal)

        chart = structure_from_import(ZIWEI_EXPORT, focus="career")
        text = chart["structured_text"]
        self.assertIn("CHART_TYPE: ziwei", text)
        self.assertIn("五行局", text)
        self.assertIn("水二局", text)
        self.assertIn("[01] 命宫", text)
        self.assertIn("[12] 父母宫", text)
        self.assertIn("三方四正", text)
        self.assertIn("对宫: 迁移", text)
        self.assertIn("煞星: 擎羊", text)
        self.assertTrue(chart["validation"]["ok"])
        self.assertEqual(chart["ziwei"]["palaces"][0]["cross_refs"]["opposite"], "迁移")

    def test_missing_palace_warns(self) -> None:
        partial = "紫微斗数\n命宫地支：寅\n五行局：水二局\n【命宫】寅\n主星：紫微(庙)\n【夫妻宫】子\n主星：太阳(旺)\n"
        chart = structure_from_import(partial, chart_type="ziwei")
        self.assertEqual(chart["validation"]["status"], "warning")
        self.assertTrue(any("Missing palace" in w or "12 palaces" in w for w in chart["validation"]["warnings"]))
        self.assertIn("MISSING", chart["structured_text"])

    def test_markdown_json_and_xingque_adapters(self) -> None:
        markdown = """# 命盘 1990-07-15 亥时 男
## 基本信息
- 五行局: 水二局 · 命主: 贪狼 · 身主: 天相
- 命宫: 寅 · 身宫: 申 (迁移)
- 生年四化: 贪狼化禄→交友, 巨门化权→夫妻, 太阴化科→官禄, 文曲化忌→疾厄
## 十二宫总览
| 宫位 | 主星 | 辅星 | 大限 |
|---|---|---|---|
| **命宫** 寅 | 紫微(庙)、天府(旺) | 左辅、右弼 | 3-12 |
| 兄弟 丑 | 天机(得) | 文昌、擎羊 | 13-22 |
| 夫妻 子 | 太阳(旺)、巨门(庙)化权 | 天魁 | 23-32 |
| 子女 亥 | 武曲(庙)、天相(得) | 禄存、天马 | 33-42 |
| 财帛 戌 | 天同(平)、天梁(庙) | 天钺、陀罗 | 43-52 |
| 疾厄 酉 | 七杀(旺) | 文曲化忌、火星 | 53-62 |
| 迁移 申 [身宫] | 破军(得) | 地空、铃星 | 63-72 |
| 仆役 未 | 廉贞(利)、贪狼(庙)化禄 | — | 73-82 |
| 官禄 午 | 太阴(旺)化科 | 三台、八座 | 83-92 |
| 田宅 巳 | — | 红鸾、天喜、地劫 | 93-102 |
| 福德 辰 | — | 天刑 | 103-112 |
| 父母 卯 | — | 恩光、天贵 | 113-122 |
大限四化：武曲化禄、天相化权、左辅化科、文昌化忌
流年四化：太阳化禄、巨门化权、文曲化科、文昌化忌
"""
        md = import_chart_text(markdown)
        self.assertEqual(md["adapter_id"], "markdown")
        self.assertEqual(sum(1 for p in md["palaces"] if not p.get("missing")), 12)
        self.assertEqual(md["palaces"][0]["branch"], "寅")
        self.assertEqual([s["star"] for s in md["palaces"][0]["major_stars"]], ["紫微", "天府"])
        self.assertTrue(md["sihua_layers"]["decade"])
        self.assertTrue(md["sihua_layers"]["annual"])

        xingque = import_chart_text("星雀紫微斗数\n" + markdown)
        self.assertEqual(xingque["adapter_id"], "xingque")

        payload = {
            "chart_type": "ziwei",
            "name": "JSON命主",
            "metadata": {"wuxing_ju": "水二局", "shen_gong": "迁移"},
            "palaces": [
                {
                    "name": p["name"],
                    "branch": p["branch"],
                    "major_stars": p["major_stars"],
                    "lucky_stars": p["lucky_stars"],
                    "sha_stars": p["sha_stars"],
                    "misc_stars": p["misc_stars"],
                    "sihua": p["sihua"],
                    "is_body_palace": p["is_body_palace"],
                }
                for p in import_chart_text(ZIWEI_EXPORT)["palaces"]
            ],
        }
        parsed_json = import_chart_text(json.dumps(payload, ensure_ascii=False))
        self.assertEqual(parsed_json["adapter_id"], "json")
        self.assertEqual(parsed_json["chart_type"], "ziwei")
        self.assertEqual(parsed_json["palaces"][0]["branch"], "寅")

    def test_registry_lists_adapters_and_engine(self) -> None:
        ids = {item["adapter_id"] for item in list_import_adapters()}
        self.assertTrue({"json", "horosa", "wenmo", "wenzhen", "xingque", "markdown", "generic_ziwei", "generic_bazi"} <= ids)
        engine = REGISTRY.get_engine("builtin_bazi").generate(
            name="T", birth_date="2024-01-01", birth_time="09:30", mode="simple"
        )
        self.assertEqual(len(engine["pillars"]), 4)


class TestHorosaAdapter(unittest.TestCase):
    def test_horosa_bazi_export_end_to_end(self) -> None:
        text = (ROOT / "examples" / "horosa_bazi_export.txt").read_text(encoding="utf-8")
        self.assertIn("horosa-ai-export/2", text)
        self.assertNotIn("gsh_s", text)
        parsed = import_chart_text(text)
        self.assertEqual(parsed["adapter_id"], "horosa")
        self.assertEqual(parsed["chart_type"], "bazi")
        self.assertEqual(parsed["pillars"], {"year": "庚辰", "month": "丁亥", "day": "甲戌", "hour": "戊辰"})
        self.assertEqual(parsed["metadata"]["gender"], "男")
        self.assertEqual(parsed["metadata"]["true_solar_time"], "1940-11-27 07:14:35")
        self.assertEqual(parsed["metadata"]["late_zi_rule"], "next_day")
        self.assertEqual(parsed["luck_pillars"][0]["pillar"], "戊子")
        self.assertEqual(parsed["luck_pillars"][0]["start_year"], 1944)
        self.assertEqual(len(parsed["luck_pillars"]), 9)
        self.assertEqual(parsed["imported_pillar_details"]["day"]["ten_god"], "日主")
        self.assertEqual(parsed["imported_pillar_details"]["year"]["nayin"], "白蜡金")

        chart = structure_from_import(text, focus="career")
        structured = chart["structured_text"]
        self.assertEqual(chart["adapter_id"], "horosa")
        self.assertIn("CHART_TYPE: bazi", structured)
        self.assertIn("年柱: 庚辰", structured)
        self.assertIn("日柱: 甲戌", structured)
        self.assertIn("TRUE_SOLAR_TIME: 1940-11-27 07:14:35", structured)
        self.assertIn("戊子", structured)
        self.assertIn("胎元: 戊寅", structured)
        self.assertIn("甲庚冲", structured)
        self.assertTrue(chart["validation"]["ok"])
        self.assertIn("严禁重新排盘", chart["prompt_payload"])

        analysis, model = generate_chart_narrative(chart, provider="demo", lang="zh", focus="career")
        self.assertEqual(model, "offline-deterministic-v1")
        self.assertIn("庚辰 丁亥 甲戌 戊辰", analysis)

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main([
                "--import-chart", str(ROOT / "examples" / "horosa_bazi_export.txt"),
                "--provider", "demo",
                "--format", "json",
                "--focus", "career",
            ])
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["chart"]["adapter_id"], "horosa")
        self.assertEqual(payload["chart"]["bazi"]["pillars_str"], "庚辰 丁亥 甲戌 戊辰")

    def test_horosa_ziwei_envelope(self) -> None:
        text = (ROOT / "examples" / "horosa_ziwei_export.txt").read_text(encoding="utf-8")
        parsed = import_chart_text(text)
        self.assertEqual(parsed["adapter_id"], "horosa")
        self.assertEqual(parsed["chart_type"], "ziwei")
        self.assertEqual(sum(1 for p in parsed["palaces"] if not p.get("missing")), 12)
        self.assertEqual(parsed["palaces"][0]["branch"], "寅")
        self.assertEqual([s["star"] for s in parsed["palaces"][0]["major_stars"]], ["紫微", "天府"])
        self.assertEqual(parsed["palaces"][-1]["major_stars"], [])
        natal = {(x["star"], x["hua"], x["palace"]) for x in parsed["sihua_layers"]["natal"]}
        self.assertIn(("贪狼", "化禄", "交友"), natal)
        self.assertTrue(parsed["sihua_layers"]["decade"])
        self.assertTrue(parsed["sihua_layers"]["annual"])
        chart = structure_from_import(text, focus="career")
        self.assertIn("CHART_TYPE: ziwei", chart["structured_text"])
        self.assertIn("三方四正", chart["structured_text"])
        self.assertTrue(chart["validation"]["ok"])


class TestDemoReadingAndCLI(unittest.TestCase):
    def test_demo_ai_reading_is_chart_anchored(self) -> None:
        chart = structure_chart(
            source="paipan",
            name="命主示例",
            birth_date="1990-07-15",
            birth_time="23:25",
            true_solar=True,
            city="北京",
            mode="pro",
            focus="career",
        )
        analysis, model = generate_chart_narrative(chart, provider="demo", lang="zh", focus="career")
        self.assertEqual(model, "offline-deterministic-v1")
        self.assertIn("不重新排盘", analysis)
        self.assertIn(chart["bazi"]["pillars_str"], analysis)

        ziwei = structure_from_import(ZIWEI_EXPORT, focus="career")
        z_analysis, _ = generate_chart_narrative(ziwei, provider="demo", lang="bilingual")
        self.assertIn("紫微斗数", z_analysis)
        self.assertIn("命宫", z_analysis)
        self.assertIn("水二局", z_analysis)

    def test_cli_prompt_only_and_import_json(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main([
                "--structured",
                "--name-a", "命主示例",
                "--birth-a", "1990-07-15",
                "--time-a", "23:25",
                "--true-solar",
                "--city", "北京",
                "--mode", "pro",
                "--prompt-only",
            ])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("AI-READY STRUCTURED CHART", out)
        self.assertIn("严禁重新排盘", out)

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main([
                "--import-chart", str(ROOT / "examples" / "sample_ziwei_export.txt"),
                "--provider", "demo",
                "--format", "json",
                "--focus", "career",
            ])
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["chart"]["chart_type"], "ziwei")
        self.assertIn("analysis", payload)
        self.assertIn("命宫", payload["analysis"])

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["--list-adapters"])
        self.assertEqual(code, 0)
        listed = json.loads(buf.getvalue())
        self.assertTrue(any(a["adapter_id"] == "wenmo" for a in listed["adapters"]))


class TestChartAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), MatchHandler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _post(self, path: str, payload: dict) -> dict:
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def test_structure_and_read_endpoints(self) -> None:
        structured = self._post("/api/chart/structure", {
            "source": "paipan",
            "person": {"name": "命主示例", "birth_date": "1990-07-15", "birth_time": "23:25"},
            "options": {"true_solar": True, "city": "北京", "mode": "pro"},
            "focus": "career",
        })
        self.assertEqual(structured["chart"]["chart_type"], "bazi")
        self.assertIn("structured_text", structured["chart"])

        imported = self._post("/api/chart/structure", {
            "source": "import",
            "chart_type": "ziwei",
            "text": ZIWEI_EXPORT,
        })
        self.assertEqual(imported["chart"]["chart_type"], "ziwei")
        self.assertEqual(len(imported["chart"]["ziwei"]["palaces"]), 12)

        reading = self._post("/api/chart/read", {
            "source": "import",
            "text": BAZI_EXPORT,
            "provider": "demo",
            "focus": "wealth",
            "lang": "zh",
        })
        self.assertEqual(reading["provider"], "demo")
        self.assertIn("庚午", reading["analysis"])

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/adapters", timeout=5) as resp:
            adapters = json.loads(resp.read().decode("utf-8"))
        self.assertTrue(adapters["engines"])
        self.assertTrue(adapters["adapters"])

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
        self.assertIn("单人八字排盘", html)
        self.assertIn("导入命盘", html)
        self.assertIn("/api/chart/structure", html)
        self.assertNotIn("双人合盘", html)
        self.assertNotIn("Person B", html)
        self.assertNotIn("星座合盘", html)


if __name__ == "__main__":
    unittest.main()
