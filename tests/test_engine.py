"""Unit tests for grok-bazi-match (Zodiac, Bazi, Paipan, True Solar Time, DST, Late Zi, CLI)."""

from __future__ import annotations

from datetime import date, datetime
import io
import json
from pathlib import Path
import sys
import unittest
from contextlib import redirect_stdout

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from grok_bazi.cli import main as cli_main
from grok_bazi.engine import (
    PersonInput,
    day_pillar_from_date,
    evaluate_match,
    parse_birth_date,
    score_bazi,
    score_zodiac,
    year_pillar_from_date,
    zodiac_from_date,
)
from grok_bazi.lunar import resolve_birth_date
from grok_bazi.paipan import (
    adjust_solar_datetime,
    build_paipan,
    equation_of_time_minutes,
    hour_pillar_from_datetime,
    nayin_for_pillar,
    ten_god,
)


class TestZodiacAndBaziEngine(unittest.TestCase):
    def test_zodiac_trine_beats_square(self) -> None:
        trine = score_zodiac("天秤座", "水瓶座")
        square = score_zodiac("Libra", "Capricorn")
        self.assertEqual(trine["aspect"], "Trine")
        self.assertEqual(square["aspect"], "Square")
        self.assertGreater(trine["score"], square["score"])
        self.assertGreaterEqual(trine["score"], 85)

    def test_bazi_five_combo_and_six_combo_beats_clash(self) -> None:
        # 戊癸合火 + 辰酉合金
        harmonious = score_bazi("甲子 丙寅 戊辰 庚申", "乙丑 丁卯 癸酉 辛亥")
        # 甲庚冲 + 子午冲
        clashing = score_bazi("甲子 丙寅 甲子 庚申", "庚午 壬申 庚午 丙寅")
        self.assertIn("戊癸合火", harmonious["stem_combinations"])
        self.assertIn("辰酉合金", harmonious["branch_six_combinations"])
        self.assertIn("子午冲", clashing["branch_six_clashes"])
        self.assertGreater(harmonious["score"], clashing["score"])

    def test_birth_date_requires_four_digit_year(self) -> None:
        self.assertEqual(parse_birth_date("1990-07-15"), date(1990, 7, 15))
        for bad in ("123456-07-15", "19900715", "1990-7-15", "0900-01-01", "999-01-01"):
            with self.assertRaises(ValueError):
                parse_birth_date(bad)
            with self.assertRaises(ValueError):
                resolve_birth_date(bad, calendar="solar")
            with self.assertRaises(ValueError):
                resolve_birth_date(bad, calendar="lunar")

    def test_date_derivations(self) -> None:
        self.assertEqual(zodiac_from_date(date(1992, 10, 8)), "Libra")
        self.assertEqual(day_pillar_from_date(date(2000, 1, 1)), "戊午")
        self.assertEqual(day_pillar_from_date(date(2024, 1, 1)), "甲子")
        self.assertEqual(year_pillar_from_date(date(2024, 2, 5)), "甲辰")
        self.assertEqual(year_pillar_from_date(date(2024, 2, 1)), "癸卯")

    def test_evaluate_match_from_birth_dates(self) -> None:
        res = evaluate_match(
            PersonInput(name="A", birth_date="1992-10-08"),
            PersonInput(name="B", birth_date="1994-02-05"),
        )
        self.assertTrue(35 <= res["overall_score"] <= 98)
        self.assertIsNotNone(res["zodiac"])
        self.assertIsNotNone(res["bazi"])
        self.assertEqual(res["weights"], {"zodiac": 0.4, "bazi": 0.6})


class TestProfessionalPaipan(unittest.TestCase):
    def test_true_solar_time_longitude_offset(self) -> None:
        # 乌鲁木齐 (87.62°E) is ~32.38° west of 120°E -> roughly -129.5 minutes
        dt = datetime(2024, 3, 21, 12, 0)
        adj = adjust_solar_datetime(dt, true_solar=True, city="乌鲁木齐", dst=False)
        self.assertTrue(adj["true_solar_applied"])
        self.assertLess(adj["longitude_offset_minutes"], -120.0)
        self.assertEqual(adj["effective_dt"].hour, 9)

        # Custom longitude override
        adj_custom = adjust_solar_datetime(dt, true_solar=True, lon=127.5, dst=False)
        self.assertEqual(adj_custom["longitude_offset_minutes"], 30.0)
        self.assertEqual(adj_custom["mean_solar_time"], "2024-03-21 12:30")

    def test_spencer_equation_of_time(self) -> None:
        # NOAA/Spencer 均时差 is about -14 min in mid-February and +16 min in early November.
        self.assertAlmostEqual(equation_of_time_minutes(date(2024, 2, 11), 12.0), -14.2, delta=0.8)
        self.assertAlmostEqual(equation_of_time_minutes(date(2024, 11, 3), 12.0), 16.4, delta=0.8)
        self.assertLess(abs(equation_of_time_minutes(date(2024, 4, 15), 12.0)), 1.5)

    def test_global_timezone_longitude_offset(self) -> None:
        dt = datetime(2024, 6, 1, 12, 0)
        tokyo = adjust_solar_datetime(dt, true_solar=True, city="东京", dst=False)
        self.assertEqual(tokyo["tz_offset_hours"], 9.0)
        self.assertEqual(tokyo["timezone"], "UTC+9")
        self.assertAlmostEqual(tokyo["longitude_offset_minutes"], (139.69 - 135.0) * 4.0, places=2)
        self.assertEqual(tokyo["timezone_meridian"], 135.0)

        new_york = adjust_solar_datetime(dt, true_solar=True, city="纽约", dst=False)
        self.assertEqual(new_york["tz_offset_hours"], -5.0)
        self.assertEqual(new_york["timezone"], "UTC-5")
        self.assertAlmostEqual(new_york["longitude_offset_minutes"], (-74.01 - (-75.0)) * 4.0, places=2)
        self.assertLess(new_york["longitude"], 0)

        custom = adjust_solar_datetime(dt, true_solar=True, lon=-118.24, tz_offset="-8", dst=False)
        self.assertEqual(custom["timezone"], "UTC-8")
        self.assertAlmostEqual(custom["longitude_offset_minutes"], (-118.24 - (-120.0)) * 4.0, places=2)

    def test_true_solar_crosses_hour_and_day_boundary(self) -> None:
        # 乌鲁木齐 is about 129.5 minutes west of 120°E, so 01:10 clock time falls on the previous civil day.
        chart_clock = build_paipan(
            name="边界",
            birth_date="2024-03-21",
            birth_time="01:10",
            gender="男",
            true_solar=False,
            city="乌鲁木齐",
            mode="pro",
        )
        chart_tst = build_paipan(
            name="边界",
            birth_date="2024-03-21",
            birth_time="01:10",
            gender="男",
            true_solar=True,
            city="乌鲁木齐",
            mode="pro",
        )
        self.assertEqual(chart_clock["time_meta"]["effective_time"], "2024-03-21 01:10")
        self.assertTrue(chart_tst["time_meta"]["true_solar_time"].startswith("2024-03-20"))
        self.assertNotEqual(chart_clock["day_pillar"], chart_tst["day_pillar"])
        self.assertNotEqual(chart_clock["pillars"][3]["pillar"], chart_tst["pillars"][3]["pillar"])

        # 09:05 is 巳时; 乌鲁木齐真太阳时回拨约两小时后跨过时辰边界。
        late_morning = datetime(2024, 3, 21, 9, 5)
        adj = adjust_solar_datetime(late_morning, true_solar=True, city="乌鲁木齐", dst=False)
        clock_hour = hour_pillar_from_datetime(late_morning, "甲子")
        solar_hour = hour_pillar_from_datetime(adj["effective_dt"], "甲子")
        self.assertEqual(clock_hour[1], "巳")
        self.assertNotEqual(solar_hour[1], "巳")
        self.assertLess(adj["effective_dt"].hour, 9)
        self.assertEqual(solar_hour, hour_pillar_from_datetime(adj["effective_dt"], "甲子"))

    def test_china_dst_1986_1991_windows(self) -> None:
        inside = adjust_solar_datetime(datetime(1988, 7, 15, 12, 0), true_solar=True, city="北京")
        self.assertTrue(inside["china_dst_applied"])
        self.assertTrue(inside["dst_applied"])
        self.assertEqual(inside["dst_offset_minutes"], -60.0)
        self.assertEqual(inside["standard_time"], "1988-07-15 11:00")
        self.assertEqual(inside["dst_note"], "已自动扣减中国夏令时 -60 分钟")

        jinan = adjust_solar_datetime(datetime(1988, 7, 15, 12, 0), true_solar=False, city="济南")
        self.assertTrue(jinan["china_dst_applied"])
        self.assertEqual(jinan["standard_time"], "1988-07-15 11:00")

        before = adjust_solar_datetime(datetime(1988, 3, 1, 12, 0), true_solar=True, city="北京")
        self.assertFalse(before["china_dst_applied"])
        self.assertEqual(before["dst_offset_minutes"], 0.0)
        self.assertEqual(before["standard_time"], "1988-03-01 12:00")

        after = adjust_solar_datetime(datetime(1992, 7, 15, 12, 0), true_solar=True, city="北京")
        self.assertFalse(after["china_dst_applied"])
        self.assertEqual(after["standard_time"], "1992-07-15 12:00")

        overseas = adjust_solar_datetime(datetime(1988, 7, 15, 12, 0), true_solar=True, city="纽约")
        self.assertFalse(overseas["china_dst_applied"])
        self.assertEqual(overseas["standard_time"], "1988-07-15 12:00")

        forced_off = adjust_solar_datetime(
            datetime(1988, 7, 15, 12, 0), true_solar=True, city="北京", china_dst=False
        )
        self.assertFalse(forced_off["china_dst_applied"])
        self.assertEqual(forced_off["standard_time"], "1988-07-15 12:00")

        chart = build_paipan(
            name="夏令时",
            birth_date="1988-07-15",
            birth_time="12:00",
            gender="男",
            true_solar=True,
            city="北京",
            mode="pro",
        )
        self.assertTrue(chart["time_meta"]["china_dst_applied"])
        self.assertEqual(chart["time_meta"]["standard_time"], "1988-07-15 11:00")
        self.assertTrue(chart["time_meta"]["mean_solar_time"])
        self.assertTrue(chart["time_meta"]["true_solar_time"])
        self.assertEqual(chart["time_meta"]["dst_note"], "已自动扣减中国夏令时 -60 分钟")

    def test_dst_subtracts_one_hour_before_solar(self) -> None:
        # 1990-07-15 00:30 with DST -> clock becomes 1990-07-14 23:30
        dt = datetime(1990, 7, 15, 0, 30)
        adj_no_dst = adjust_solar_datetime(dt, true_solar=False, dst=False)
        adj_dst = adjust_solar_datetime(dt, true_solar=False, dst=True)
        self.assertEqual(adj_no_dst["effective_time"], "1990-07-15 00:30")
        self.assertEqual(adj_dst["effective_time"], "1990-07-14 23:30")
        self.assertEqual(adj_dst["dst_offset_minutes"], -60.0)

    def test_late_zi_hour_next_day_vs_same_day(self) -> None:
        # 2024-01-01 is 甲子日; 2024-01-02 is 乙丑日
        # At 23:30 (晚子时), next_day advances Day Pillar to 乙丑; same_day keeps 甲子
        p_next = build_paipan(
            name="Test",
            birth_date="2024-01-01",
            birth_time="23:30",
            true_solar=False,
            late_zi="next_day",
            mode="simple",
        )
        p_same = build_paipan(
            name="Test",
            birth_date="2024-01-01",
            birth_time="23:30",
            true_solar=False,
            late_zi="same_day",
            mode="simple",
        )
        self.assertTrue(p_next["time_meta"]["late_zi_triggered"])
        self.assertEqual(p_next["day_pillar"], "乙丑")
        self.assertEqual(p_same["day_pillar"], "甲子")

    def test_pro_mode_hidden_stems_ten_gods_nayin(self) -> None:
        self.assertEqual(ten_god("甲", "甲"), "比肩")
        self.assertEqual(ten_god("甲", "乙"), "劫财")
        self.assertEqual(ten_god("甲", "己"), "正财")
        self.assertEqual(ten_god("甲", "辛"), "正官")
        self.assertEqual(nayin_for_pillar("甲子"), "海中金")
        self.assertEqual(nayin_for_pillar("戊午"), "天上火")

        pro = build_paipan(
            name="ProUser",
            birth_date="2024-01-01",
            birth_time="09:30",
            true_solar=True,
            city="北京",
            mode="pro",
        )
        self.assertEqual(len(pro["pillars"]), 4)
        for col in pro["pillars"]:
            self.assertIn("ten_god", col)
            self.assertIn("hidden_stems", col)
            self.assertIn("nayin", col)
            self.assertGreater(len(col["hidden_stems"]), 0)


class TestCLI(unittest.TestCase):
    def test_cli_dual_match_json_demo(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main([
                "--name-a", "林晓",
                "--zodiac-a", "天秤座",
                "--bazi-a", "甲子 丙寅 戊辰 庚申",
                "--name-b", "陈远",
                "--zodiac-b", "水瓶座",
                "--bazi-b", "乙丑 丁卯 癸酉 辛亥",
                "--provider", "demo",
                "--format", "json",
            ])
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["provider"], "demo")
        self.assertIn("overall_score", payload["result"])
        self.assertIn("analysis", payload)

    def test_cli_single_paipan_pro_json(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main([
                "--single",
                "--name-a", "测试命主",
                "--birth-a", "1990-07-15",
                "--time-a", "23:25",
                "--true-solar",
                "--city", "北京",
                "--dst",
                "--late-zi", "next_day",
                "--mode", "pro",
                "--provider", "demo",
                "--format", "json",
            ])
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["paipan"]["mode"], "pro")
        self.assertTrue(payload["paipan"]["time_meta"]["dst_applied"])
        self.assertTrue(payload["paipan"]["time_meta"]["true_solar_applied"])
        self.assertEqual(len(payload["paipan"]["pillars"]), 4)


if __name__ == "__main__":
    unittest.main()
