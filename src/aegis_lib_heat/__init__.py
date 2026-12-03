"""aegis-lib-heat (Python 版): 熱中症警戒アラート (環境省 WBGT) の取り込みライブラリ。

Node 版 aegis-lib-heat の Python 移植。公開 API は Node 版の
index.ts (types / convert / source の全公開) と揃え、同一
フィクスチャに対する出力の一致を契約テストで固定している。
"""

from .convert import (
    WBGT_ALERT_BASE,
    WbgtFormatError,
    build_wbgt_alert_url,
    heat_level_name,
    parse_wbgt_alert_csv,
    station_wbgt_of,
    wbgt_candidate_urls,
)
from .source import fetch_heat_snapshot
from .types import HeatDraft, HeatEvent, HeatStation, HeatTarget

__all__ = [
    "WBGT_ALERT_BASE",
    "HeatDraft",
    "HeatEvent",
    "HeatStation",
    "HeatTarget",
    "WbgtFormatError",
    "build_wbgt_alert_url",
    "fetch_heat_snapshot",
    "heat_level_name",
    "parse_wbgt_alert_csv",
    "station_wbgt_of",
    "wbgt_candidate_urls",
]

__version__ = "0.1.1"
