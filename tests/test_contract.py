"""契約テスト: Node 版 aegis-lib-heat との出力一致 (言語間契約)。

tests/fixtures/expected/ は Node 版 (dist ビルド) の変換器を実
フィクスチャへ通して得た出力そのもの。Python 版の出力
(to_dict() の辞書) がこれと完全一致することを固定する。
期待値の再生成は Node 版リポジトリで変換器をビルドし、
parseWbgtAlertCsv / wbgtCandidateUrls の戻り値を JSON 化する
(手順は README 参照)。

📌 表現差の扱い:
- フィールド名は Node 版と同じ camelCase (to_dict が変換する)
- 数値は IEEE 754 倍精度で両言語とも同一に往復する。Node 版の
  整数 (33) は Python では float (33.0) になるが、期待値 JSON を
  読み込んだ数値とは == で一致する
"""

import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

import _bootstrap  # noqa: F401
from aegis_lib_heat import parse_wbgt_alert_csv, wbgt_candidate_urls

FIXTURES = Path(__file__).parent / "fixtures"
EXPECTED = FIXTURES / "expected"
CSV = (FIXTURES / "wbgt-alert-20260815-17.csv").read_text(encoding="utf-8")


def load_expected(name: str):
    return json.loads((EXPECTED / name).read_text(encoding="utf-8"))


class NodeContractTest(unittest.TestCase):
    def test_下書き全3件が_node版と完全一致する(self):
        drafts = parse_wbgt_alert_csv(CSV)
        actual = [d.to_dict() for d in drafts]
        self.assertEqual(actual, load_expected("drafts.json"))

    def test_候補urlが_node版と完全一致する(self):
        urls = wbgt_candidate_urls(datetime(2026, 8, 15, 8, 0, tzinfo=timezone.utc))
        self.assertEqual(urls, load_expected("candidate_urls.json"))


if __name__ == "__main__":
    unittest.main()
