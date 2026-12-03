"""熱中症警戒アラート (環境省 WBGT 電子情報提供サービス) の取り込み (Python 版)。

Node 版 aegis-lib-heat の source.ts の移植。環境省「熱中症予防情報
サイト」の暑さ指数 (WBGT) 電子情報提供サービスが公開するアラート
発表情報 CSV を使う (登録不要・公式)。本データは環境省熱中症予防
情報サイトからの提供情報を利用している。CSV は参考情報という
位置づけで、正式発表は環境省のサイト/報道発表が正である。変換は
convert が担い、本モジュールは候補ファイルの取得だけを行う。

📌 運用は季節限定 (4月第4水曜〜10月下旬) で、期間外は当日ファイル
自体が存在しない。取得できない場合は「発表なし (全解除)」ではなく
「状態不明」として前回状態を保持する (呼び出し側の契約)。

📌 Node 版との表現差: 既定の取得は aegis-lib-core (Python 版) の
fetch_text (User-Agent + 15秒) を使う。Node 版の既定取得
(createFetchText) が持つ 403 時の curl フォールバックは、Python 版
基盤にはまだ無い (SPLIT-PLAN §7 のとおり、必要とする種別の移植段で
足す)。候補巡回の作法 (取得失敗は次の候補、形式異常は例外) は同一。
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable

from aegis_lib_core import fetch_text as _core_fetch_text

from .convert import WbgtFormatError, parse_wbgt_alert_csv, wbgt_candidate_urls
from .types import HeatDraft

FetchText = Callable[[str], str]


def _fetch_text_default(url: str) -> str:
    """共有基盤 (aegis-lib-core) の fetch_text を使う。

    User-Agent + 15秒タイムアウト。エラーメッセージの名乗りは
    「環境省 WBGT」で Node 版と従来どおり。
    """
    return _core_fetch_text(url, label="環境省 WBGT")


def fetch_heat_snapshot(
    fetch_text: FetchText | None = None,
    now: datetime | None = None,
) -> list[HeatDraft] | None:
    """候補を順に試し、最初に取得できた CSV を変換して返す。

    どの候補も取得できなければ None を返す (季節外など。この場合
    呼び出し側はスナップショットを適用せず前回状態を保持すること)。
    🛡️ 取得できたのに変換できない候補があった場合は形式変更として
    例外にする (判断記録 37)。取得自体の失敗 (404 = その回の発表
    ファイルが無い) と、取得できたファイルの形式異常を区別するため。
    """
    fetch = fetch_text if fetch_text is not None else _fetch_text_default
    parse_error: WbgtFormatError | None = None
    for url in wbgt_candidate_urls(now):
        try:
            text = fetch(url)
        except Exception:
            # 📌 次の候補を試す (404 は「その回の発表ファイルが無い」だけの意味)
            continue
        try:
            return parse_wbgt_alert_csv(text)
        except WbgtFormatError as err:
            # 📌 形式異常の候補は読み飛ばして次の候補を試すが、取得できた
            # 候補がすべて形式異常なら「状態不明 (None)」ではなく失敗として
            # 呼び出し側へ伝える (全解除と誤認させないため)
            if parse_error is None:
                parse_error = err
    if parse_error is not None:
        raise parse_error
    return None
