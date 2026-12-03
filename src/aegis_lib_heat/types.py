"""熱中症警戒アラートのイベント型 (Node 版 aegis-lib-heat の types の Python 版)。

📌 封筒 (A2sEventBase) を含むフィールド名・規則は Node 版と同一に
保ち、`to_dict()` は Node 版のオブジェクトと同じ camelCase の
フィールド名で辞書を返す (言語間契約。tests/test_contract.py で
Node 版の出力と一致することを固定している)。
📌 同一視キーは "heat:<府県予報区等コード>" (例 "heat:130000")。
warning と同じ有効集合型で、ストアは発表中の区域だけを保持する。
📌 本データは環境省熱中症予防情報サイトからの提供情報を利用して
いる。CSV は参考情報という位置づけで、正式発表は環境省のサイト/
報道発表が正である。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class HeatStation:
    """地点別の日最高 WBGT (環境省 CSV の地点別列の1地点分)。"""

    # 📍 地点名 (CSV 原表記)
    name: str
    # 🌡️ 日最高 WBGT (発表回ごとの列を通じた最大値)
    wbgt: float

    def to_dict(self) -> dict:
        """Node 版のオブジェクトと同一形状 (camelCase) の辞書。"""
        return {"name": self.name, "wbgt": self.wbgt}


@dataclass
class HeatTarget:
    """対象日 (当日 / 翌日) とそのフラグ。"""

    # 🗓️ 対象日 (CSV 原表記 "2026/08/15")
    date: str
    # 📌 フラグ (9=発表時間外は 0 に正規化済み)
    flag: int

    def to_dict(self) -> dict:
        return {"date": self.date, "flag": self.flag}


@dataclass
class HeatDraft:
    """熱中症アラートイベントの下書き (封筒の id / source / sources /
    received_at / updated_at を除いたもの。Node 版 HeatDraft 相当)。
    """

    kind: Literal["heat"]
    # 🌍 同一視キー ("heat:<府県予報区等コード>")
    key: str
    # 📍 府県予報区等コード (CSV の「府県予報区等コード」)
    area_code: str
    # 📍 府県予報区名 (例「東京都」「石狩・空知・後志地方」)
    area_name: str
    # 📍 都道府県名 (CSV の「都道府県名」)
    pref_name: str
    # 📌 レベル (対象日1/2 フラグの最大値): 0=発表なし /
    # 1=熱中症警戒アラート / 2=熱中症特別警戒アラートの判定 /
    # 3=熱中症特別警戒アラート
    level: int
    # 📌 レベル名 (level の表示名。解除イベントでは「発表なし」)
    level_name: str
    # 🎯 対象日1 (当日) とそのフラグ
    target1: HeatTarget
    # 🎯 対象日2 (翌日) とそのフラグ
    target2: HeatTarget
    # 🌡️ 日最高 WBGT (区域内の地点別値の最大値)。地点別値が無ければ None
    max_wbgt: float | None
    # 🌡️ 日最高 WBGT を記録した地点名。無ければ None
    max_wbgt_station: str | None
    # 🌡️ 地点別の日最高 WBGT の全件 (値の降順)。地点別値が無ければ空
    stations: list[HeatStation] = field(default_factory=list)
    # 🕐 発表日 (CSV ファイルの ReportDate 原表記 "2026/08/15")
    report_date: str = ""
    # 🕐 発表時刻 (CSV ファイル名の時刻に対応する ReportTime 原表記)
    report_time: str = ""
    # 🕐 発表日時 (ISO 8601)
    report_datetime: str = ""
    # 🕐 代表時刻 (= report_datetime)
    time: str = ""
    # 📌 解除イベントかどうか。ストアに保持されるのは常に False で、
    # True のものはストア側が配信専用に生成する
    released: bool = False

    def to_dict(self) -> dict:
        """Node 版のオブジェクトと同一形状 (camelCase) の辞書。"""
        return {
            "kind": self.kind,
            "key": self.key,
            "areaCode": self.area_code,
            "areaName": self.area_name,
            "prefName": self.pref_name,
            "level": self.level,
            "levelName": self.level_name,
            "target1": self.target1.to_dict(),
            "target2": self.target2.to_dict(),
            "maxWbgt": self.max_wbgt,
            "maxWbgtStation": self.max_wbgt_station,
            "stations": [s.to_dict() for s in self.stations],
            "reportDate": self.report_date,
            "reportTime": self.report_time,
            "reportDatetime": self.report_datetime,
            "time": self.time,
            "released": self.released,
        }


@dataclass
class HeatEvent(HeatDraft):
    """熱中症警戒アラートイベント (封筒つき。Node 版 HeatEvent 相当)。

    封筒フィールド (id / source / sources / received_at /
    updated_at) はハブのストアが割り当てるため、下書き
    (HeatDraft) には含まれない。
    """

    id: str = ""
    source: str = ""
    sources: tuple[str, ...] = ()
    received_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict:
        base = super().to_dict()
        return {
            "kind": base["kind"],
            "id": self.id,
            "key": base["key"],
            "source": self.source,
            "sources": list(self.sources),
            **{k: v for k, v in base.items() if k not in ("kind", "key")},
            "receivedAt": self.received_at,
            "updatedAt": self.updated_at,
        }
