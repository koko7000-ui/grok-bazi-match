"""Tests for detailed Bazi charts, Zodiac compatibility, and AI Bazi verdict handling."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
import urllib.request
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from grok_bazi.compat import bazi_ai_payload, build_match_bundle, detect_cross_chart_interactions
from grok_bazi.engine import day_pillar_from_date, score_bazi, score_zodiac
from grok_bazi.lunar import lunar_to_solar
from grok_bazi.paipan import build_paipan
from grok_bazi.providers import (
    build_bazi_compat_prompt,
    generate_bazi_compat_verdict,
    parse_bazi_verdict,
    unavailable_bazi_verdict,
)
from server import MatchHandler


class TestDetailedBaziChartData(unittest.TestCase):
    def test_pro_chart_contains_hidden_stems_ten_gods_nayin(self) -> None:
        chart = build_paipan(
            name="林晓",
            bazi="甲子 丙寅 戊辰 庚申",
            mode="simple",
        )
        self.assertEqual(len(chart["pillars"]), 4)
        day = next(p for p in chart["pillars"] if p["label"] == "日柱")
        self.assertEqual(day["ten_god"], "日主")
        self.assertTrue(day["hidden_stems"])
        self.assertEqual(day["nayin"], "大林木")
        self.assertIn("summary", chart["day_master_detail"])
        self.assertEqual(chart["day_master_detail"]["stem"], "戊")
        self.assertIn("木", chart["five_elements"])
        self.assertGreaterEqual(chart["five_elements_hidden"]["水"], chart["five_elements"]["水"])

    def test_cross_chart_interactions_include_combo_clash_punish_harm(self) -> None:
        a = build_paipan(name="A", bazi="甲子 丙寅 戊辰 庚申", mode="pro")
        b = build_paipan(name="B", bazi="乙丑 丁卯 癸酉 辛亥", mode="pro")
        interactions = detect_cross_chart_interactions(a, b)
        kinds = {item["kind"] for item in interactions}
        labels = {item["label"] for item in interactions}
        self.assertIn("stem_combo", kinds)
        self.assertIn("branch_six_combo", kinds)
        self.assertTrue(any("合" in label for label in labels))
        self.assertTrue(all("detail" in item and item["a"]["pillar"] and item["b"]["pillar"] for item in interactions))

        clash_a = build_paipan(name="A", bazi="甲子 丙寅 甲子 庚申", mode="pro")
        clash_b = build_paipan(name="B", bazi="庚午 壬申 庚午 丙寅", mode="pro")
        clash_items = detect_cross_chart_interactions(clash_a, clash_b)
        clash_kinds = {item["kind"] for item in clash_items}
        self.assertIn("branch_clash", clash_kinds)
        self.assertIn("stem_clash", clash_kinds)

        punish = score_bazi("甲子 丙寅 戊辰 庚申", "乙卯 丁丑 癸未 辛亥")
        self.assertTrue(punish["branch_punishments"] or punish["branch_harms"] or punish["branch_six_clashes"])

    def test_match_bundle_exposes_side_by_side_chart_facts(self) -> None:
        result = build_match_bundle(
            {"name": "林晓", "birth_date": "1992-10-08", "birth_time": "09:30", "bazi": "甲子 丙寅 戊辰 庚申"},
            {"name": "陈远", "birth_date": "1994-02-05", "birth_time": "23:20", "bazi": "乙丑 丁卯 癸酉 辛亥"},
        )
        self.assertEqual(len(result["chart_a"]["pillars"]), 4)
        self.assertEqual(result["chart_a"]["pillars"][0]["nayin"], "海中金")
        self.assertTrue(result["chart_b"]["day_master_detail"]["summary"])
        self.assertTrue(result["interactions"])
        payload = bazi_ai_payload(result)
        blob = json.dumps(payload, ensure_ascii=False)
        for token in ("四柱", "日主", "藏干", "纳音", "十神", "五行统计", "跨盘互动"):
            self.assertIn(token, blob)


class TestZodiacCompatibilityModule(unittest.TestCase):
    def test_zodiac_card_fields_are_self_contained(self) -> None:
        z = score_zodiac("天秤座", "水瓶座")
        self.assertEqual(z["aspect"], "Trine")
        self.assertFalse(z["ai_required"])
        self.assertEqual(z["profile_a"]["element_zh"], "风")
        self.assertEqual(z["profile_b"]["modality_zh"], "固定")
        self.assertTrue(z["element_synergy"])
        self.assertTrue(z["modality_synergy"])
        self.assertTrue(z["advice"])
        self.assertTrue(z["strengths"])
        self.assertTrue(z["frictions"])
        self.assertIn("zh", z["level"])

    def test_birth_dates_drive_sun_signs_in_bundle(self) -> None:
        result = build_match_bundle(
            {"name": "A", "birth_date": "1992-10-08"},
            {"name": "B", "birth_date": "1994-02-05"},
        )
        self.assertEqual(result["zodiac"]["profile_a"]["sign_en"], "Libra")
        self.assertEqual(result["zodiac"]["profile_b"]["sign_en"], "Aquarius")
        self.assertIsNotNone(result["bazi"])


class TestBaziAiPromptAndPipeline(unittest.TestCase):
    def test_prompt_contains_complete_chart_facts_and_asks_suitability(self) -> None:
        result = build_match_bundle(
            {"name": "林晓", "bazi": "甲子 丙寅 戊辰 庚申"},
            {"name": "陈远", "bazi": "乙丑 丁卯 癸酉 辛亥"},
        )
        payload = bazi_ai_payload(result)
        system_prompt, user_prompt = build_bazi_compat_prompt(payload, lang="zh")
        self.assertIn("是否合适", user_prompt)
        self.assertIn("甲子 丙寅 戊辰 庚申", user_prompt)
        self.assertIn("乙丑 丁卯 癸酉 辛亥", user_prompt)
        self.assertIn("藏干", user_prompt)
        self.assertIn("纳音", user_prompt)
        self.assertIn("跨盘互动", user_prompt)
        self.assertIn("NEVER recalculate", system_prompt)
        self.assertIn("verdict_zh", system_prompt)

    def test_demo_provider_does_not_masquerade_as_ai_verdict(self) -> None:
        verdict = generate_bazi_compat_verdict({"任务": "test"}, provider="demo")
        self.assertFalse(verdict["available"])
        self.assertFalse(verdict["ai_called"])
        self.assertTrue(verdict["rule_score_is_not_verdict"])
        self.assertIn("XAI_API_KEY", verdict["summary"])
        self.assertIsNone(verdict["suitable"])

    def test_missing_key_returns_guidance(self) -> None:
        with patch.dict("os.environ", {"XAI_API_KEY": ""}, clear=False):
            verdict = generate_bazi_compat_verdict({"任务": "test"}, provider="grok")
        self.assertFalse(verdict["available"])
        self.assertIn("XAI_API_KEY", verdict["summary"])

    def test_parse_structured_ai_verdict_and_mocked_call(self) -> None:
        raw = """```json
        {"suitable": true, "verdict_zh": "基本合适", "verdict_en": "Mostly suitable",
         "tier": "基本合适", "summary": "日主相合，可以相处。",
         "fit_reasons": ["戊癸合"], "risks": ["需沟通"], "advice": ["先对齐节奏"]}
        ```"""
        parsed = parse_bazi_verdict(raw)
        self.assertTrue(parsed["suitable"])
        self.assertEqual(parsed["verdict_zh"], "基本合适")
        self.assertEqual(parsed["fit_reasons"], ["戊癸合"])

        fake = json.dumps({
            "suitable": False,
            "verdict_zh": "需谨慎",
            "summary": "冲克较多，需要谨慎经营。",
            "fit_reasons": ["仍有互补"],
            "risks": ["日支相冲"],
            "advice": ["放慢决策"],
        }, ensure_ascii=False)
        with patch("grok_bazi.providers.provider_is_configured", return_value=True), patch(
            "grok_bazi.providers._dispatch_llm", return_value=(fake, "mock-model")
        ):
            verdict = generate_bazi_compat_verdict({"任务": "合盘"}, provider="grok")
        self.assertTrue(verdict["available"])
        self.assertTrue(verdict["ai_called"])
        self.assertEqual(verdict["verdict_zh"], "需谨慎")
        self.assertEqual(verdict["model"], "mock-model")
        self.assertFalse(verdict["suitable"])

    def test_unavailable_helper_never_sets_suitable(self) -> None:
        verdict = unavailable_bazi_verdict("demo")
        self.assertIsNone(verdict["verdict_zh"])
        self.assertFalse(verdict["available"])


class TestMatchAPIWithoutAiKey(unittest.TestCase):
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

    def test_single_person_ui_and_paipan_api(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
        self.assertIn("单人八字排盘", html)
        self.assertIn("开始排盘", html)
        self.assertIn("s-gender", html)
        self.assertIn("s-calendar", html)
        self.assertIn('id="s-year"', html)
        self.assertIn('id="s-month"', html)
        self.assertIn('id="s-day"', html)
        self.assertIn('id="s-hour"', html)
        self.assertIn('id="s-minute"', html)
        self.assertIn("initBirthDropdowns", html)
        self.assertIn("birthDateValue", html)
        self.assertIn("birthTimeValue", html)
        self.assertIn('id="p-year"', html)
        self.assertIn('id="p-month"', html)
        self.assertIn('id="p-day"', html)
        self.assertIn('id="p-hour"', html)
        self.assertIn('id="p-minute"', html)
        self.assertNotIn('id="s-birth"', html)
        self.assertNotIn('id="s-time"', html)
        self.assertNotIn('id="p-birth"', html)
        self.assertNotIn('id="p-time"', html)
        self.assertNotIn('type="date"', html)
        self.assertNotIn('type="time"', html)
        self.assertNotIn("双人合盘", html)
        self.assertNotIn("Person B", html)
        self.assertNotIn("星座合盘", html)
        self.assertNotIn("双方八字排盘对照", html)
        self.assertNotIn("/api/match", html)
        self.assertIn("生成 AI 解读", html)
        self.assertIn("suiyun-compare", html)
        self.assertIn("济南", html)
        self.assertIn("哈尔滨", html)
        self.assertIn("东京", html)
        self.assertIn("纽约", html)
        self.assertIn('id="opt-tz"', html)
        self.assertIn('id="opt-china-dst"', html)
        self.assertIn("平太阳时", html)
        self.assertIn("真太阳时", html)
        self.assertIn("/api/paipan/liuyue", html)
        self.assertIn("/api/paipan/liuri", html)
        self.assertIn("/api/paipan/ai", html)

        paipan_req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/paipan",
            data=json.dumps({
                "person": {
                    "name": "命主示例",
                    "gender": "男",
                    "calendar": "solar",
                    "birth_date": "1990-07-15",
                    "birth_time": "23:25",
                },
                "provider": "demo",
                "options": {"mode": "pro", "true_solar": True, "city": "北京"},
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(paipan_req, timeout=10) as resp:
            raw = resp.read()
            paipan_payload = json.loads(raw.decode("utf-8"))
        chart = paipan_payload["paipan"]
        self.assertEqual(len(chart["pillars"]), 4)
        self.assertEqual(chart["gender"], "男")
        self.assertTrue(chart["pillars"][0]["hidden_stems"])
        self.assertTrue(chart["pillars"][0]["nayin"])
        self.assertIn("summary", chart["day_master_detail"])
        self.assertIsNone(paipan_payload["analysis"])
        self.assertFalse(paipan_payload["include_ai"])
        self.assertLess(len(raw), 150 * 1024)

        ai_req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/paipan",
            data=json.dumps({
                "person": {
                    "name": "命主示例",
                    "gender": "男",
                    "birth_date": "1990-07-15",
                    "birth_time": "23:25",
                },
                "include_ai": True,
                "provider": "demo",
                "options": {"mode": "pro"},
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(ai_req, timeout=10) as resp:
            ai_payload = json.loads(resp.read().decode("utf-8"))
        self.assertTrue(ai_payload["include_ai"])
        self.assertTrue(ai_payload["analysis"])

        day_stem = chart["day_pillar"][0]
        liuyue_req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/paipan/liuyue",
            data=json.dumps({"year": 2026, "day_stem": day_stem}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(liuyue_req, timeout=10) as resp:
            liuyue_payload = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(len(liuyue_payload["liuyue"]), 12)
        self.assertEqual(liuyue_payload["liuyue"][0]["pillar"], "庚寅")
        self.assertNotIn("liuri", liuyue_payload["liuyue"][0])

        liuri_req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/paipan/liuri",
            data=json.dumps({"year": 2026, "month_index": 11, "day_stem": day_stem}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(liuri_req, timeout=10) as resp:
            liuri_payload = json.loads(resp.read().decode("utf-8"))
        hit = next(item for item in liuri_payload["liuri"] if item["date"] == "2026-12-28")
        self.assertEqual(hit["pillar"], day_pillar_from_date(date(2026, 12, 28)))

    def test_lunar_birthday_converts_before_paipan(self) -> None:
        self.assertEqual(lunar_to_solar(1990, 1, 1).isoformat(), "1990-01-27")
        solar = build_paipan(name="公历", birth_date="1990-07-15", birth_time="12:00", mode="pro")
        lunar = build_paipan(
            name="农历",
            birth_date="1990-06-23",
            birth_time="12:00",
            calendar="lunar",
            mode="pro",
        )
        self.assertEqual(lunar["time_meta"]["solar_birth_date"], "1990-08-13")
        self.assertNotEqual(lunar["pillars_str"], solar["pillars_str"])


if __name__ == "__main__":
    unittest.main()
