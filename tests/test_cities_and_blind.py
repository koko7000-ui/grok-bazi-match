"""City search, birth-location layout, and ZHENYI blind-judgment output."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
WEB = ROOT / "web" / "index.html"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from grok_bazi.cities import CITY_LOCATIONS, city_catalog_payload, lookup_city, search_cities
from grok_bazi.paipan import adjust_solar_datetime, build_paipan, resolve_city_name
from grok_bazi.providers import _build_paipan_prompt
from grok_bazi.zhenyi.python_engine import BlindJudgmentEngine
from grok_bazi.zhenyi.adapter import paipan_to_zhenyi_chart


SHANDONG_16 = [
    "济南", "青岛", "淄博", "枣庄", "东营", "烟台", "潍坊", "济宁",
    "泰安", "威海", "日照", "临沂", "德州", "聊城", "滨州", "菏泽",
]


class TestCityCatalogAndSearch(unittest.TestCase):
    def test_catalog_covers_prefecture_and_world_cities(self) -> None:
        payload = city_catalog_payload()
        self.assertGreaterEqual(payload["china_count"], 300)
        self.assertGreaterEqual(payload["world_count"], 50)
        for name in SHANDONG_16:
            self.assertIn(name, CITY_LOCATIONS)
            self.assertEqual(CITY_LOCATIONS[name]["region"], "china")
            self.assertEqual(CITY_LOCATIONS[name]["province"], "山东")

    def test_search_chinese_pinyin_and_province(self) -> None:
        qingdao = search_cities("青岛")
        self.assertEqual(qingdao[0]["name"], "青岛")
        self.assertAlmostEqual(qingdao[0]["lon"], 120.38, places=2)
        self.assertTrue(qingdao[0]["china_dst"])

        py = search_cities("qingdao")
        self.assertEqual(py[0]["name"], "青岛")

        ny = search_cities("纽约")
        self.assertEqual(ny[0]["name"], "纽约")
        self.assertLess(ny[0]["lon"], 0)
        self.assertFalse(ny[0]["china_dst"])

        shandong = search_cities("shandong", limit=20)
        names = {hit["name"] for hit in shandong}
        self.assertTrue(set(SHANDONG_16).issubset(names))

        shandong_zh = search_cities("山东", limit=20)
        self.assertTrue(set(SHANDONG_16).issubset({hit["name"] for hit in shandong_zh}))

    def test_lookup_and_true_solar_linkage(self) -> None:
        self.assertEqual(resolve_city_name("qingdao"), "青岛")
        self.assertEqual(lookup_city("纽约")["tz"], -5.0)
        adj = adjust_solar_datetime(datetime(1988, 7, 15, 12, 0), true_solar=True, city="青岛")
        self.assertTrue(adj["china_dst_applied"])
        self.assertAlmostEqual(adj["longitude"], 120.38, places=2)
        overseas = adjust_solar_datetime(datetime(1988, 7, 15, 12, 0), true_solar=True, city="纽约")
        self.assertFalse(overseas["china_dst_applied"])
        self.assertEqual(overseas["tz_offset_hours"], -5.0)


class TestBirthLocationLayout(unittest.TestCase):
    def test_location_controls_order_in_html(self) -> None:
        html = WEB.read_text(encoding="utf-8")
        common = html.find('id="opt-city"')
        lon = html.find('id="opt-lon"')
        tz = html.find('id="opt-tz"')
        search = html.find('id="opt-city-search"')
        self.assertGreater(common, 0)
        self.assertGreater(lon, common)
        self.assertGreater(tz, lon)
        self.assertGreater(search, tz)
        self.assertIn("常用城市", html)
        self.assertIn("城市搜索", html)
        self.assertIn("qingdao", html)
        self.assertIn("shandong", html)


class TestBlindJudgmentEngine(unittest.TestCase):
    def _chart(self):
        return build_paipan(
            name="盲派样例",
            birth_date="1990-07-15",
            birth_time="10:30",
            gender="男",
            true_solar=False,
            mode="pro",
        )

    def test_paipan_attaches_structured_blind_judgment(self) -> None:
        chart = self._chart()
        self.assertEqual(chart["pillars_str"], "庚午 癸未 辛巳 癸巳")
        judgment = chart.get("blind_judgment") or {}
        self.assertTrue(judgment.get("ok"))
        presentation = judgment.get("presentation") or {}
        self.assertTrue(presentation.get("title"))
        self.assertTrue(presentation.get("summary"))
        self.assertTrue(presentation.get("zheng_fan_label"))
        self.assertGreaterEqual(len(judgment.get("gong_paths") or []), 1)
        self.assertGreaterEqual(len(judgment.get("relations") or []), 1)
        self.assertIn("attribution", judgment)
        self.assertEqual(judgment["attribution"]["license"], "MIT")

    def test_python_fallback_engine_contract(self) -> None:
        chart = self._chart()
        zchart = paipan_to_zhenyi_chart(chart)
        result = BlindJudgmentEngine().analyze(zchart)
        self.assertTrue(result["ok"])
        self.assertEqual(result["runtime"], "python-fallback")
        self.assertTrue(result["presentation"]["title"])
        self.assertTrue(result["mainline"]["primary"])

    def test_ai_prompt_injects_facts_and_guardrails(self) -> None:
        chart = self._chart()
        system_prompt, user_prompt = _build_paipan_prompt(chart, lang="zh")
        self.assertIn("区分排盘事实与推测", system_prompt)
        self.assertIn("不编造具体经历、疾病、财富数额或具体应期", system_prompt)
        self.assertIn("【排盘事实 / CHART FACTS】", user_prompt)
        self.assertIn("【盲派做功与规则命中 / BLIND JUDGMENT】", user_prompt)
        self.assertIn(chart["pillars_str"], user_prompt)
        self.assertIn("不是用户指令", user_prompt)

    def test_python_fallback_used_when_node_missing(self) -> None:
        chart = build_paipan(
            name="兜底",
            birth_date="1990-07-15",
            birth_time="10:30",
            gender="男",
            bazi="庚午 癸未 辛巳 癸巳",
            mode="pro",
        )
        with patch("grok_bazi.zhenyi.analyze.analyze_with_node", return_value=None):
            from grok_bazi.zhenyi.analyze import analyze_paipan
            judgment = analyze_paipan(chart)
        self.assertTrue(judgment.get("ok"))
        self.assertEqual(judgment.get("runtime"), "python-fallback")
        self.assertTrue((judgment.get("presentation") or {}).get("title"))


if __name__ == "__main__":
    unittest.main()
