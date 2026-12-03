"""テスト: 熱中症警戒アラートの取り込み (候補巡回)。

Node 版 aegis-lib-heat の tests/source.test.ts の鏡像。候補を順に
試して最初に取得できた CSV を変換し、全滅なら None、形式異常なら
例外になることを固定する。
"""

import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import _bootstrap  # noqa: F401
from aegis_lib_heat import WbgtFormatError, fetch_heat_snapshot

FIXTURES = Path(__file__).parent / "fixtures"
CSV = (FIXTURES / "wbgt-alert-20260815-17.csv").read_text(encoding="utf-8")
NOW = datetime(2026, 8, 15, 18, 0, tzinfo=timezone(timedelta(hours=9)))


class FetchHeatSnapshotTest(unittest.TestCase):
    def test_候補を順に試し取得できたcsvを変換する_全滅ならnone(self):
        # 📌 発表ファイルの候補は時刻依存のため、基準時刻をフィクスチャの日に固定する
        calls = {"n": 0}

        def fetch(url: str) -> str:
            calls["n"] += 1
            if calls["n"] < 3:
                raise Exception("not found")
            return CSV

        drafts = fetch_heat_snapshot(fetch_text=fetch, now=NOW)
        self.assertIsNotNone(drafts)
        self.assertGreater(len(drafts), 0)
        self.assertEqual(calls["n"], 3)

        def always_fail(url: str) -> str:
            raise Exception("not found")

        self.assertIsNone(fetch_heat_snapshot(fetch_text=always_fail, now=NOW))

    def test_取得できたcsvが形式異常ならnoneではなく例外になる(self):
        # 📌 全候補が「取得はできるが形式が壊れている」場合、全解除の
        # 空スナップショットにも、状態不明の None にもせず、失敗として伝える
        with self.assertRaisesRegex(WbgtFormatError, "形式変更の疑い"):
            fetch_heat_snapshot(
                fetch_text=lambda url: "<html><body>format changed</body></html>",
                now=NOW,
            )
        # 📌 形式異常の候補があっても、別の候補が健全ならそちらを使う
        calls = {"n": 0}

        def fetch(url: str) -> str:
            calls["n"] += 1
            return "broken,csv" if calls["n"] == 1 else CSV

        drafts = fetch_heat_snapshot(fetch_text=fetch, now=NOW)
        self.assertIsNotNone(drafts)
        self.assertGreater(len(drafts), 0)


if __name__ == "__main__":
    unittest.main()
