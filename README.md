# aegis-lib-heat (Python 版)

熱中症警戒アラート (環境省 WBGT 電子情報提供サービス) の取り込み
ライブラリの Python 版。Node 版 `aegis-lib-heat` の移植で、外部の
開発者が自分のプログラムへ解析処理を組み込めるよう、両言語で同じ
挙動を提供する (二言語方針は `https://github.com/aegis-app/aegis-lib-core/blob/main/SPLIT-PLAN.md` 参照)。

- 変換 (`convert`): アラート発表情報 CSV の構造化解釈と候補 URL の
  組み立て。構造の番人 (判断記録 37): 空テキスト・ReportDate メタ行の
  欠落・表見出しの欠落は `WbgtFormatError` とし、形式変更を「発表なし
  (全解除)」と誤読しない
- 巡回 (`source`): `fetch_heat_snapshot()` が当日分→前日分の候補を
  順に試し、最初に取得できた CSV の下書き (HeatDraft) を返す。
  どの候補も取得できなければ None (季節外など)
- 型 (`types`): `HeatEvent` / `HeatDraft` / `HeatStation`
  (dataclass。属性は snake_case、`to_dict()` が Node 版と同一の
  camelCase 辞書を返す)

依存: `aegis-lib-core` (Python 版。数値解釈・テキスト取得)、
Python 標準ライブラリのみ (Python 3.11+)

## 使い方 (Python)

```python
from aegis_lib_heat import fetch_heat_snapshot

drafts = fetch_heat_snapshot()
if drafts is None:
    pass  # 季節外などでファイル自体が無い。前回状態を保持する
else:
    for draft in drafts:
        print(draft.area_name, draft.level_name, draft.max_wbgt)
```

変換だけを使う場合 (取得は自前で行う組み込み):

```python
from aegis_lib_heat import parse_wbgt_alert_csv

text = open("alert_20260815_17.csv", encoding="utf-8").read()
for draft in parse_wbgt_alert_csv(text):
    print(draft.area_name, draft.stations[0].name, draft.stations[0].wbgt)
```

## 使い方 (Node 版・参考)

```ts
import { fetchHeatSnapshot } from "aegis-lib-heat";

const drafts = await fetchHeatSnapshot();
for (const draft of drafts ?? []) {
  console.log(draft.areaName, draft.levelName, draft.maxWbgt);
}
```

## Node 版との契約 (言語間契約テスト)

- フィクスチャ (環境省の実 CSV) は Node 版と同一のものを同梱する
- `tests/fixtures/expected/` は Node 版の変換器 (dist ビルド) の
  出力そのもので、Python 版の出力が完全一致することを
  `tests/test_contract.py` で固定している。再生成手順: Node 版
  リポジトリで `npm run build` し、`dist/src/convert.js` の
  `parseWbgtAlertCsv` / `wbgtCandidateUrls` を実フィクスチャへ
  通して戻り値を JSON 化し、本フォルダへ置く
- 表現差として意図的に残しているもの: 数値は Python の float で
  持つ (Node 版の整数 33 は 33.0 になるが == では一致)、
  `wbgt_candidate_urls` の基準時刻は timezone-aware な datetime を
  要求する (naive は UTC 扱い)、既定の取得は Python 版基盤の
  fetch_text で curl フォールバックを持たない (Node 版の既定取得は
  403 時に curl へフォールバックする。候補巡回の作法は同一)

## テスト

```sh
python -m unittest discover -s tests   # 10件 (変換6 + 巡回2 + 契約2)
```

ローカル開発では未インストールでも回せるよう、テストが兄弟
リポジトリ `aegis-lib-core-py` の src を自動で参照する。配布時は
`pip install ../aegis-lib-core-py` のように依存を導入すること。
