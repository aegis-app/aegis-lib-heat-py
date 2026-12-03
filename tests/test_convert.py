"""テスト: 熱中症警戒アラートの変換 (環境省 WBGT)。

Node 版 aegis-lib-heat の tests/convert.test.ts の鏡像。
フィクスチャ wbgt-alert-20260815-17.csv は 2026/08/15 17時発表分の
実ファイル (UTF-8)。この回は 京都府 (当日フラグ1)・和歌山県
(当日1・翌日1)・八重山地方 (当日1・翌日1) の3区域に発表があった。
候補 URL の検証は基準時刻を引数で固定する (実時計に依存しない)。
"""

import re
import unittest
from datetime import datetime, timezone
from pathlib import Path

import _bootstrap  # noqa: F401
from aegis_lib_heat import (
    WbgtFormatError,
    heat_level_name,
    parse_wbgt_alert_csv,
    wbgt_candidate_urls,
)

FIXTURES = Path(__file__).parent / "fixtures"
CSV = (FIXTURES / "wbgt-alert-20260815-17.csv").read_text(encoding="utf-8")


class HeatLevelNameTest(unittest.TestCase):
    def test_レベル0から3の名前(self):
        self.assertEqual(heat_level_name(0), "発表なし")
        self.assertEqual(heat_level_name(1), "熱中症警戒アラート")
        self.assertEqual(heat_level_name(2), "熱中症特別警戒アラート判定")
        self.assertEqual(heat_level_name(3), "熱中症特別警戒アラート")


class CsvConversionTest(unittest.TestCase):
    def test_発表中の区域だけが下書きになる_実フィクスチャ(self):
        drafts = parse_wbgt_alert_csv(CSV)
        self.assertEqual(len(drafts), 3)
        kyoto = next(d for d in drafts if d.area_code == "260000")
        self.assertEqual(kyoto.key, "heat:260000")
        self.assertEqual(kyoto.area_name, "京都府")
        self.assertEqual(kyoto.pref_name, "京都")
        self.assertEqual(kyoto.level, 1)
        self.assertEqual(kyoto.level_name, "熱中症警戒アラート")
        self.assertEqual(kyoto.target1.to_dict(), {"date": "2026/08/15", "flag": 1})
        self.assertEqual(kyoto.target2.to_dict(), {"date": "2026/08/16", "flag": 0})
        self.assertEqual(kyoto.report_date, "2026/08/15")
        self.assertEqual(kyoto.report_time, "17:00:00")
        self.assertEqual(kyoto.report_datetime, "2026-08-15T17:00:00+09:00")
        self.assertEqual(kyoto.time, kyoto.report_datetime)
        # 🌡️ 和歌山県の日最高 WBGT は 17時列の友ケ島 33 が最大
        wakayama = next(d for d in drafts if d.area_code == "300000")
        self.assertEqual(wakayama.level, 1)
        self.assertEqual(wakayama.target2.to_dict(), {"date": "2026/08/16", "flag": 1})
        self.assertEqual(wakayama.max_wbgt, 33)
        self.assertEqual(wakayama.max_wbgt_station, "友ケ島")

    def test_地点別の日最高wbgtを全件保持する_実フィクスチャ(self):
        drafts = parse_wbgt_alert_csv(CSV)
        # 🌡️ 和歌山県は全11地点。値の降順で、先頭は全体の最大と一致する
        wakayama = next(d for d in drafts if d.area_code == "300000")
        self.assertEqual(
            [(s.name, s.wbgt) for s in wakayama.stations],
            [
                ("友ケ島", 33),
                ("かつらぎ", 29),
                ("川辺", 29),
                ("栗栖川", 29),
                ("新宮", 29),
                ("潮岬", 29),
                ("清水", 28),
                ("西川", 28),
                ("和歌山", 27),
                ("龍神", 27),
                ("高野山", 24),
            ],
        )
        self.assertEqual(wakayama.stations[0].wbgt, wakayama.max_wbgt)
        self.assertEqual(wakayama.stations[0].name, wakayama.max_wbgt_station)
        # 🌡️ 京都府は全8地点
        kyoto = next(d for d in drafts if d.area_code == "260000")
        self.assertEqual(len(kyoto.stations), 8)
        self.assertEqual((kyoto.stations[0].name, kyoto.stations[0].wbgt), ("宮津", 29))

    def test_候補urlは当日分の新しい順から前日分(self):
        urls = wbgt_candidate_urls(datetime(2026, 8, 15, 8, 0, tzinfo=timezone.utc))  # JST 17:00
        self.assertEqual(len(urls), 8)
        self.assertTrue(urls[0].endswith("/2026/alert_20260815_17.csv"))
        self.assertTrue(urls[1].endswith("/2026/alert_20260815_14.csv"))
        self.assertTrue(urls[4].endswith("/2026/alert_20260814_17.csv"))


class StructureGuardTest(unittest.TestCase):
    """構造の番人 (判断記録 37)。"""

    def test_構造が壊れたcsvは全解除と誤読せず例外になる(self):
        # 🛡️ 空テキスト・メタ行の欠落・表見出しの欠落は形式変更として
        # 例外にする (「発表なし」の空スナップショットに化けさせない)
        with self.assertRaises(WbgtFormatError):
            parse_wbgt_alert_csv("")
        with self.assertRaises(WbgtFormatError):
            parse_wbgt_alert_csv("   \n")
        with self.assertRaises(WbgtFormatError):
            parse_wbgt_alert_csv("<html>error</html>")
        no_meta = "\n".join(l for l in CSV.split("\n") if not l.startswith("ReportDate,"))
        with self.assertRaisesRegex(WbgtFormatError, "ReportDate"):
            parse_wbgt_alert_csv(no_meta)
        no_header = "\n".join(l for l in CSV.split("\n") if not l.startswith("府県予報区,"))
        with self.assertRaisesRegex(WbgtFormatError, "見出し"):
            parse_wbgt_alert_csv(no_header)

    def test_全区域フラグ0は正当な0件(self):
        # 📌 メタ行と見出し行があり、全区域のフラグが 0 なら構造が
        # 保証する正当な0件 (全解除) として空リストを返す。データ行は
        # 4列目が6桁の区域コード、7・8列目が対象日フラグで見分ける
        def zero_flags(line: str) -> str:
            cols = line.split(",")
            if (
                len(cols) >= 8
                and re.fullmatch(r"[0-9]{6}", cols[3])
                and re.fullmatch(r"[0-9]+", cols[6])
                and re.fullmatch(r"[0-9]+", cols[7])
            ):
                cols[6] = "0"
                cols[7] = "0"
                return ",".join(cols)
            return line

        lines = [zero_flags(l) for l in CSV.split("\n")]
        self.assertEqual(parse_wbgt_alert_csv("\n".join(lines)), [])


if __name__ == "__main__":
    unittest.main()
