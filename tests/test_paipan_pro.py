"""Professional single-person paipan: 节气, 胎元, 命宫, 空亡, 长生, 神煞, 起运, 称骨."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import json
from pathlib import Path
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from grok_bazi.chenggu import chenggu_from_lunar
from grok_bazi.lunar import format_lunar_datetime, lunar_to_solar, solar_to_lunar
from grok_bazi.engine import day_pillar_from_date, jiazi_from_index
from grok_bazi.paipan import build_liuri, build_liuyue, build_paipan, month_pillar_from_datetime
from grok_bazi.paipan_details import (
    changsheng_of,
    kongwang_for_pillar,
    liuri_for_year_month,
    liuyue_for_year,
    liuyue_month_pillar,
    mingong_from_month_hour,
    taiyuan_from_month,
)
from grok_bazi.solar_terms import jieqi_datetime, month_branch_from_datetime, surrounding_jieqi


class TestSolarTermsAndLunar(unittest.TestCase):
    def test_published_jieqi_minutes(self) -> None:
        self.assertEqual(jieqi_datetime(1990, "小暑"), datetime(1990, 7, 7, 17, 0))
        self.assertEqual(jieqi_datetime(1990, "立秋"), datetime(1990, 8, 8, 2, 46))
        self.assertEqual(jieqi_datetime(1990, "立春"), datetime(1990, 2, 4, 10, 14))
        self.assertEqual(jieqi_datetime(1992, "寒露"), datetime(1992, 10, 8, 8, 51))
        self.assertEqual(jieqi_datetime(2024, "立春"), datetime(2024, 2, 4, 16, 27))

    def test_month_boundary_uses_exact_jie(self) -> None:
        self.assertEqual(month_branch_from_datetime(datetime(1992, 10, 8, 8, 0)), "酉")
        self.assertEqual(month_branch_from_datetime(datetime(1992, 10, 8, 9, 0)), "戌")
        around = surrounding_jieqi(datetime(1990, 7, 15, 10, 30))
        self.assertEqual(around["prev_jie"]["name"], "小暑")
        self.assertEqual(around["next_jie"]["name"], "立秋")

    def test_solar_lunar_roundtrip_leap_month(self) -> None:
        lunar = solar_to_lunar(date(1990, 7, 15))
        self.assertEqual(lunar["year"], 1990)
        self.assertEqual(lunar["month"], 5)
        self.assertEqual(lunar["day"], 23)
        self.assertTrue(lunar["leap"])
        self.assertEqual(lunar_to_solar(1990, 5, 23, leap=True), date(1990, 7, 15))
        text = format_lunar_datetime(date(1990, 7, 15), 10)["text"]
        self.assertIn("闰五月廿三", text)
        self.assertIn("巳时", text)
        self.assertIn("生肖马", text)


class TestProfessionalChartDetails(unittest.TestCase):
    def test_kongwang_taiyuan_mingong_changsheng(self) -> None:
        self.assertEqual(kongwang_for_pillar("庚午"), "戌亥")
        self.assertEqual(kongwang_for_pillar("癸未"), "申酉")
        self.assertEqual(kongwang_for_pillar("辛巳"), "申酉")
        self.assertEqual(kongwang_for_pillar("癸巳"), "午未")
        self.assertEqual(taiyuan_from_month("癸未"), "甲戌")
        self.assertEqual(mingong_from_month_hour("庚", "未", "巳"), "辛巳")
        self.assertEqual(mingong_from_month_hour("庚", "未", "子"), "丙戌")
        self.assertEqual(changsheng_of("辛", "巳"), "死")
        self.assertEqual(changsheng_of("庚", "午"), "沐浴")
        self.assertEqual(changsheng_of("癸", "未"), "墓")

    def test_reference_chart_1990_male(self) -> None:
        chart = build_paipan(
            name="测试",
            birth_date="1990-07-15",
            birth_time="10:30",
            gender="男",
            true_solar=False,
            mode="pro",
        )
        self.assertEqual(chart["pillars_str"], "庚午 癸未 辛巳 癸巳")
        self.assertEqual(chart["pillars"][2]["ten_god"], "元男")
        self.assertEqual(chart["taiyuan"]["pillar"], "甲戌")
        self.assertEqual(chart["taiyuan"]["nayin"], "山头火")
        self.assertEqual(chart["mingong"]["pillar"], "辛巳")
        self.assertEqual(chart["chenggu"]["weight_text"], "三两八钱")
        self.assertIn("黄门", chart["chenggu"]["poem"])
        self.assertEqual(chart["pillars"][0]["kongwang"], "戌亥")
        self.assertEqual(chart["pillars"][3]["kongwang"], "午未")
        self.assertIn("天乙贵人", chart["pillars"][0]["shensha"])
        self.assertIn("国印贵人", chart["pillars"][2]["shensha"])
        self.assertEqual(chart["luck"]["direction"], "顺排")
        self.assertEqual([d["pillar"] for d in chart["luck"]["dayun"][:3]], ["甲申", "乙酉", "丙戌"])
        self.assertEqual(len(chart["luck"]["dayun"]), 10)
        self.assertEqual(len(chart["luck"]["dayun"][0]["liunian"]), 10)
        first_year = chart["luck"]["dayun"][0]["liunian"][0]
        self.assertNotIn("liuyue", first_year)
        active = chart["luck"]["active"]
        active_year = chart["luck"]["dayun"][active["dayun_index"]]["liunian"][active["liunian_index"]]
        self.assertEqual(len(active_year["liuyue"]), 12)
        self.assertEqual([m["branch"] for m in active_year["liuyue"]], list("寅卯辰巳午未申酉戌亥子丑"))
        self.assertTrue(active_year["liuyue"][active["liuyue_index"]]["liuri"])
        for idx, month in enumerate(active_year["liuyue"]):
            if idx == active["liuyue_index"]:
                self.assertTrue(month.get("liuri"))
            else:
                self.assertFalse(month.get("liuri"))
        self.assertTrue(chart["relations"]["branch"])
        self.assertEqual(chart["time_meta"]["lunar_text"], "1990年(生肖马)闰五月廿三巳时")

    def test_female_reverse_luck_and_yuan_nv(self) -> None:
        chart = build_paipan(
            name="女命",
            birth_date="1990-07-15",
            birth_time="10:30",
            gender="女",
            mode="professional",
        )
        self.assertEqual(chart["mode"], "pro")
        self.assertEqual(chart["pillars"][2]["ten_god"], "元女")
        self.assertEqual(chart["luck"]["direction"], "逆排")
        self.assertEqual(chart["luck"]["dayun"][0]["pillar"], "壬午")

    def test_chenggu_known_weight(self) -> None:
        result = chenggu_from_lunar("庚午", 5, 23, "巳")
        self.assertEqual(result["total_qian"], 38)
        self.assertEqual(result["weight_text"], "三两八钱")
        noon = chenggu_from_lunar("庚午", 5, 23, "午")
        self.assertEqual(noon["weight_text"], "三两二钱")

    def test_liuyue_follows_wuhu_and_jieqi(self) -> None:
        self.assertEqual(jiazi_from_index(2026 - 4), "丙午")
        self.assertEqual(liuyue_month_pillar("丙", "寅"), "庚寅")
        self.assertEqual(liuyue_month_pillar("甲", "寅"), "丙寅")
        self.assertEqual(liuyue_month_pillar("乙", "寅"), "戊寅")
        months = liuyue_for_year(2026, "辛")
        self.assertEqual(len(months), 12)
        self.assertEqual([m["pillar"] for m in months], [
            "庚寅", "辛卯", "壬辰", "癸巳", "甲午", "乙未",
            "丙申", "丁酉", "戊戌", "己亥", "庚子", "辛丑",
        ])
        lichun = jieqi_datetime(2026, "立春")
        jingzhe = jieqi_datetime(2026, "惊蛰")
        self.assertEqual(months[0]["jieqi"], "立春")
        self.assertEqual(months[0]["start"], lichun.strftime("%Y-%m-%d %H:%M"))
        self.assertEqual(months[0]["end"], jingzhe.strftime("%Y-%m-%d %H:%M"))
        self.assertEqual(months[11]["jieqi"], "小寒")
        self.assertEqual(months[11]["start"], jieqi_datetime(2027, "小寒").strftime("%Y-%m-%d %H:%M"))
        self.assertEqual(months[11]["end"], jieqi_datetime(2027, "立春").strftime("%Y-%m-%d %H:%M"))
        noon_after_lichun = lichun.replace(hour=12, minute=0)
        if noon_after_lichun < lichun:
            noon_after_lichun = noon_after_lichun + timedelta(days=1)
        self.assertEqual(
            month_pillar_from_datetime(noon_after_lichun, "丙午"),
            months[0]["pillar"],
        )

    def test_liuri_matches_day_pillar_cycle(self) -> None:
        months = liuyue_for_year(2026, "辛")
        yin = months[0]
        self.assertGreaterEqual(len(yin["liuri"]), 28)
        self.assertLessEqual(len(yin["liuri"]), 32)
        dates = [item["date"] for item in yin["liuri"]]
        self.assertEqual(dates, sorted(dates))
        for item in yin["liuri"]:
            expected = day_pillar_from_date(date.fromisoformat(item["date"]))
            self.assertEqual(item["pillar"], expected)
            self.assertEqual(item["stem"], expected[0])
            self.assertEqual(item["branch"], expected[1])
        first = date.fromisoformat(yin["liuri"][0]["date"])
        second = date.fromisoformat(yin["liuri"][1]["date"])
        self.assertEqual((second - first).days, 1)
        self.assertEqual(day_pillar_from_date(first + timedelta(days=1)), yin["liuri"][1]["pillar"])
        # 2026-12-28 falls in 子月 (大雪 to 小寒).
        zi_month = months[10]
        hit = next(item for item in zi_month["liuri"] if item["date"] == "2026-12-28")
        self.assertEqual(hit["pillar"], day_pillar_from_date(date(2026, 12, 28)))
        chart = build_paipan(
            name="测试",
            birth_date="1990-07-15",
            birth_time="10:30",
            gender="男",
            true_solar=False,
            mode="pro",
        )
        dayun_with_2026 = next(
            d for d in chart["luck"]["dayun"]
            if d["start_year"] <= 2026 <= d["end_year"]
        )
        liunian_2026 = next(ln for ln in dayun_with_2026["liunian"] if ln["year"] == 2026)
        self.assertEqual(liunian_2026["pillar"], "丙午")
        on_demand = build_liuyue(2026, "辛", include_liuri=False)
        self.assertEqual(on_demand[0]["pillar"], "庚寅")
        days = build_liuri(2026, 11, "辛")
        nested = next(item for item in days if item["date"] == "2026-12-28")
        self.assertEqual(nested["pillar"], hit["pillar"])
        self.assertEqual(nested["ten_god"], hit["ten_god"])
        self.assertEqual(liuri_for_year_month(2026, 11, "辛")[0]["pillar"], days[0]["pillar"])

    def test_1992_after_hanlu(self) -> None:
        chart = build_paipan(
            name="测试",
            birth_date="1992-10-08",
            birth_time="09:30",
            gender="男",
            mode="standard",
        )
        self.assertEqual(chart["pillars_str"], "壬申 庚戌 丁巳 乙巳")
        self.assertEqual(chart["taiyuan"]["pillar"], "辛丑")
        self.assertEqual(chart["mingong"]["pillar"], "壬寅")
        self.assertEqual(chart["chenggu"]["weight_text"], "四两九钱")
        self.assertEqual(chart["time_meta"]["jieqi"]["prev_jie"]["name"], "寒露")

    def test_build_paipan_payload_is_small_and_fast(self) -> None:
        kwargs = dict(
            name="测试",
            birth_date="1990-07-15",
            birth_time="10:30",
            gender="男",
            true_solar=False,
            mode="pro",
        )
        build_paipan(**kwargs)  # warm solar-term cache
        started = time.perf_counter()
        chart = build_paipan(**kwargs)
        elapsed_ms = (time.perf_counter() - started) * 1000
        payload = json.dumps(chart, ensure_ascii=False).encode("utf-8")
        self.assertLess(elapsed_ms, 100.0, f"build_paipan took {elapsed_ms:.1f} ms")
        self.assertLess(len(payload), 150 * 1024, f"payload is {len(payload)} bytes")
        nested_days = 0
        years_with_months = 0
        for dayun in chart["luck"]["dayun"]:
            for liunian in dayun["liunian"]:
                months = liunian.get("liuyue") or []
                if months:
                    years_with_months += 1
                    self.assertEqual(len(months), 12)
                for month in months:
                    nested_days += len(month.get("liuri") or [])
        self.assertEqual(years_with_months, 1)
        self.assertGreaterEqual(nested_days, 28)
        self.assertLessEqual(nested_days, 32)

    def test_on_demand_liuyue_liuri_match_full_year(self) -> None:
        months = liuyue_for_year(2024, "辛")
        slim = build_liuyue(2024, "辛", include_liuri=False)
        self.assertEqual([m["pillar"] for m in slim], [m["pillar"] for m in months])
        self.assertTrue(all("liuri" not in m for m in slim))
        for idx, month in enumerate(months, start=1):
            days = build_liuri(2024, idx, "辛")
            self.assertEqual([d["date"] for d in days], [d["date"] for d in month["liuri"]])
            self.assertEqual([d["pillar"] for d in days], [d["pillar"] for d in month["liuri"]])
            self.assertTrue(days[0]["hidden_stems"])
            self.assertTrue(days[0]["kongwang"])


if __name__ == "__main__":
    unittest.main()
