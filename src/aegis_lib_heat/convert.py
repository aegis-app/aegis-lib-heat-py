"""熱中症警戒アラートの変換 (環境省 WBGT) (Python 版)。

Node 版 aegis-lib-heat の convert.ts の移植。公開関数・検証規則・
失敗理由の文面は Node 版と一致させ、同一フィクスチャに対する
出力の一致を tests/test_contract.py で固定している (言語間契約)。

📌 環境省「熱中症予防情報サイト」の暑さ指数 (WBGT) 電子情報提供
サービスが公開するアラート発表情報 CSV を共通フォーマットへ変換
する (登録不要・公式)。取得は source の領分で、ここは URL の
組み立てと純粋な変換だけを行う。
📌 本データは環境省熱中症予防情報サイトからの提供情報を利用して
いる。CSV は参考情報という位置づけで、正式発表は環境省のサイト/
報道発表が正である。
🔍 形式 (2026/08/15 17時発表分の実ファイルで確認):
- URL: https://www.wbgt.env.go.jp/alert/dl/<年>/alert_<YYYYMMDD>_<HH>.csv
  (HH は発表タイミング 05 / 10 / 14 / 17)
- 文字コードは UTF-8 (ファイル冒頭の "Encoding,UTF-8" 宣言どおり)
- 先頭はキー,値 形式のメタ行 (ReportDate / ReportTime /
  TargetDate1 / TargetDate2 等)、続いて府県予報区ごとの表
- フラグ: 0=発表なし / 1=熱中症警戒アラート / 2=熱中症特別警戒
  アラートの判定 / 3=熱中症特別警戒アラート / 9=発表時間外
📌 運用は季節限定 (4月第4水曜〜10月下旬) で、期間外は当日ファイル
自体が存在しない。取得できない場合は「発表なし (全解除)」ではなく
「状態不明」として前回状態を保持する (ストアへ流す側の契約)

⚠️ JavaScript との表現差 (契約テストで固定している範囲外):
- 数値は Python の float で持つ (例: 33.0)。Node 版の数値 (33) とは
  == で一致し、JSON 化した期待値との比較でも数値として一致する
- wbgt_candidate_urls の基準時刻は timezone-aware な datetime を
  要求する (naive な datetime は UTC として扱う。Node 版の Date は
  常に時刻点である)
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone

from aegis_lib_core import num_or_null

from .types import HeatDraft, HeatStation, HeatTarget


class WbgtFormatError(Exception):
    """CSV の構造が想定から外れている (形式変更の疑い)。

    Node 版 parseWbgtAlertCsv が送出する Error に相当する。形式が
    変わった CSV を「発表なし (全解除)」として適用しないための
    番人 (判断記録 37)。
    """


# 🌐 アラート発表情報 CSV の配置ベース
WBGT_ALERT_BASE = "https://www.wbgt.env.go.jp/alert/dl"

# 🕐 発表タイミング (新しい順に試すため降順)
_PUBLISH_HOURS = ("17", "14", "10", "05")


def heat_level_name(level: int) -> str:
    """レベルの表示名。2 は「特別警戒アラートの判定 (発表の前段階)」。"""
    if level == 3:
        return "熱中症特別警戒アラート"
    if level == 2:
        return "熱中症特別警戒アラート判定"
    if level == 1:
        return "熱中症警戒アラート"
    return "発表なし"


def _normalize_flag(raw: object) -> int:
    """フラグの正規化: 9 (発表時間外) は「その対象日については発表の
    対象外」であり、アラートの強さではないため 0 として扱う。"""
    n = num_or_null(raw)
    if n is None or n == 9:
        return 0
    return math.trunc(n)


def build_wbgt_alert_url(year: int, yyyymmdd: str, hour: str) -> str:
    """CSV の URL を作る (日付は JST の年月日)。"""
    return f"{WBGT_ALERT_BASE}/{year}/alert_{yyyymmdd}_{hour}.csv"


def _jst_yyyymmdd(d: datetime) -> str:
    """時刻点から JST の年月日文字列 (YYYYMMDD) を作る。

    日本は夏時間が無いため UTC+9 の固定オフセットで足りる。
    """
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    jst = d.astimezone(timezone.utc) + timedelta(hours=9)
    return f"{jst.year}{jst.month:02d}{jst.day:02d}"


def wbgt_candidate_urls(now: datetime | None = None) -> list[str]:
    """候補ファイルの URL 一覧: 当日分の新しい順 → 前日分の新しい順。

    発表タイミング (5時/10時/14時/17時) のうち、まだ来ていない回は
    存在しないため 404 になるが、順に試して最初に取得できたものを
    正とする (候補は最大8件)。
    """
    if now is None:
        now = datetime.now(timezone.utc)
    urls: list[str] = []
    for day_offset in (0, -1):
        d = now + timedelta(days=day_offset)
        ymd = _jst_yyyymmdd(d)
        year = int(ymd[0:4])
        for hour in _PUBLISH_HOURS:
            urls.append(build_wbgt_alert_url(year, ymd, hour))
    return urls


def _parse_meta(lines: list[str]) -> dict[str, str]:
    """メタ行 (キー,値) を読む。

    値はカンマを含みうるため、最初のカンマでだけ割り、末尾の
    区切りカンマ列は落とす。
    """
    meta: dict[str, str] = {}
    for line in lines:
        idx = line.find(",")
        if idx < 0:
            continue
        key = line[:idx].strip()
        if not key or key == "府県予報区":
            break  # 表の開始行でメタは終わる
        meta[key] = re.sub(r",+$", "", line[idx + 1 :]).strip()
    return meta


def _max_wbgt_of(cells: list[str]) -> tuple[float | None, str | None]:
    """地点別 WBGT 列 ("地点名:値/地点名:値/...") 群から最大値を取る。"""
    value: float | None = None
    station: str | None = None
    for cell in cells:
        for part in cell.split("/"):
            idx = part.rfind(":")
            if idx < 0:
                continue
            v = num_or_null(part[idx + 1 :])
            if v is None:
                continue
            if value is None or v > value:
                value = v
                station = part[:idx].strip() or None
    return value, station


def station_wbgt_of(cells: list[str]) -> list[HeatStation]:
    """地点別 WBGT 列の全地点を読む (判断記録 23)。

    列は発表回ごと (5時/10時/14時/17時) に分かれ、同じ地点が複数列に
    現れるため、地点ごとの値は列を通じた最大値に寄せる
    (_max_wbgt_of の最大値と定義を揃え、全体の最大値 = 地点別
    リストの最大値に保つ)。並びは値の降順 (同値は CSV の初出順。
    JavaScript の安定ソートと同じ規則を Python の安定ソートで再現)。
    """
    by_name: dict[str, float] = {}
    for cell in cells:
        for part in cell.split("/"):
            idx = part.rfind(":")
            if idx < 0:
                continue
            name = part[:idx].strip()
            v = num_or_null(part[idx + 1 :])
            if not name or v is None:
                continue
            prev = by_name.get(name)
            if prev is None or v > prev:
                by_name[name] = v
    ordered = sorted(by_name.items(), key=lambda kv: kv[1], reverse=True)
    return [HeatStation(name=name, wbgt=wbgt) for name, wbgt in ordered]


def _cell(cells: list[str], i: int) -> str:
    """列を取り出す (範囲外は空文字。Node 版の (cells[i] ?? "") 相当)。"""
    return cells[i] if i < len(cells) else ""


def parse_wbgt_alert_csv(text: str) -> list[HeatDraft]:
    """アラート発表情報 CSV を熱中症アラートの下書きに変換する。

    フラグが両対象日とも 0 の区域は下書きを作らない (有効集合に
    含めない。warning の「発表中ゼロの区域は作らない」と同じ規則)。
    🛡️ 構造の番人 (判断記録 37): 空テキスト・メタ行 (ReportDate) の
    欠落・表の見出し行の欠落は形式変更として WbgtFormatError に
    する。形式が変わった CSV が「発表なし (全解除)」として適用
    されるのを防ぐためで、正当な0件は「見出し行があり、全区域の
    フラグが 0」の形でのみ生じる。
    """
    # 📌 JavaScript の trim は BOM (U+FEFF) も落とすため、空判定は
    # BOM を含めて行う
    if not text or not text.strip().strip("\ufeff"):
        raise WbgtFormatError("環境省 WBGT の CSV が空です (形式変更の疑い)")
    body = text[1:] if text.startswith("\ufeff") else text
    lines = re.split(r"\r?\n", body)
    meta = _parse_meta(lines)
    if not meta.get("ReportDate"):
        raise WbgtFormatError("環境省 WBGT の CSV に ReportDate メタ行がありません (形式変更の疑い)")
    report_date = meta.get("ReportDate", "")
    report_time = meta.get("ReportTime", "")
    target_date1 = meta.get("TargetDate1", "")
    target_date2 = meta.get("TargetDate2", "")
    # 🕐 発表日時の ISO 表記 (JST)。読めない場合は空文字にせず、ファイル
    # 名の日付が別途 reportDate に残るため、代表時刻は reportDate 由来で作る
    iso_date = report_date.replace("/", "-")
    if iso_date and report_time:
        report_datetime = f"{iso_date}T{report_time}+09:00"
    elif iso_date:
        report_datetime = f"{iso_date}T00:00:00+09:00"
    else:
        report_datetime = ""

    header_idx = next((i for i, l in enumerate(lines) if l.startswith("府県予報区,")), -1)
    if header_idx < 0:
        raise WbgtFormatError("環境省 WBGT の CSV に府県予報区の表見出しがありません (形式変更の疑い)")
    out: list[HeatDraft] = []
    for line in lines[header_idx + 1 :]:
        if not line.strip():
            continue
        cells = line.split(",")
        # 📌 列: 0=府県予報区名 / 3=府県予報区等コード / 4=都道府県名 /
        # 6=TargetDate1フラグ / 7=TargetDate2フラグ / 8〜=地点別WBGT
        area_name = _cell(cells, 0).strip()
        area_code = _cell(cells, 3).strip()
        if not area_name or not area_code:
            continue
        flag1 = _normalize_flag(cells[6] if len(cells) > 6 else None)
        flag2 = _normalize_flag(cells[7] if len(cells) > 7 else None)
        level = max(flag1, flag2)
        if level <= 0:
            continue
        max_value, max_station = _max_wbgt_of(cells[8:])
        out.append(
            HeatDraft(
                kind="heat",
                key=f"heat:{area_code}",
                area_code=area_code,
                area_name=area_name,
                pref_name=_cell(cells, 4).strip(),
                level=level,
                level_name=heat_level_name(level),
                target1=HeatTarget(date=target_date1, flag=flag1),
                target2=HeatTarget(date=target_date2, flag=flag2),
                max_wbgt=max_value,
                max_wbgt_station=max_station,
                stations=station_wbgt_of(cells[8:]),
                report_date=report_date,
                report_time=report_time,
                report_datetime=report_datetime,
                time=report_datetime,
                released=False,
            )
        )
    return out
