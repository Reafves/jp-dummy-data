"""汎用の個人データが使う住所の表（町域と郵便番号）。読み込みと更新。

元データは日本郵便の「郵便番号データ（UTF-8 形式）」。日本郵便は著作権を主張せず、自由に配布してよいとしている。
毎月末ごろに更新される。

    表を更新する入口は update() の 1 か所だけ（コマンドは jpsynth addresses update）。
    元データの置き場所が変わったら OFFICIAL_URL を、列の並びが変わったら _COLUMNS を直す。
"""
from __future__ import annotations

import csv
import gzip
import http.client
import io
import os
import re
import unicodedata
import urllib.request
import zipfile
import zlib
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Iterable, Iterator

OFFICIAL_URL = "https://www.post.japanpost.jp/service/search/zipcode/download/utf/zip/utf_ken_all.zip"
DOWNLOAD_PAGE = "https://www.post.japanpost.jp/service/search/zipcode/download/utf-zip.html"
# 使う列の位置（0 から数える）。全 15 列の意味は同じサイトの utf-readme.html にある
_COLUMNS = {"postal": 2, "pref_kana": 3, "city_kana": 4, "town_kana": 5, "pref": 6, "city": 7, "town": 8, "has_chome": 11}
_MIN_ROWS = 100_000     # これより少なければ、元データが途中で切れているとみなす


@dataclass(frozen=True)
class Town:
    postal: str
    prefecture: str
    city: str
    town: str           # 市区町村名のすぐ後に番地が来る所では空
    prefecture_kana: str
    city_kana: str
    town_kana: str
    chome_from: int     # 0 なら丁目なし
    chome_to: int


# ---------------------------------------------------------------- 読み込み

def _read(path: str | Path | None) -> tuple[str, list[str]]:
    """(元データの説明, 行)。path が None なら同梱の表。"""
    data = (resources.files("jpsynth").joinpath("resources", "addresses.tsv.gz") if path is None else Path(path)).read_bytes()
    try:
        lines = gzip.decompress(data).decode().splitlines()
    except (OSError, EOFError, UnicodeDecodeError) as e:
        raise ValueError(f"住所の表を読めません（jpsynth addresses update で作ったファイルを指定してください）: {path}") from e
    source = lines.pop(0)[2:] if lines and lines[0].startswith("# ") else "不明"
    return source, lines


@cache
def load_towns(path: str | None = None) -> tuple[Town, ...]:
    rows = [line.split("\t") for line in _read(path)[1]]
    if not rows or any(len(r) != 9 for r in rows):
        raise ValueError(f"住所の表の形式が違います: {path}")
    return tuple(Town(*r[:7], int(r[7]), int(r[8])) for r in rows)


def info(path: str | Path | None = None) -> dict[str, str]:
    source, lines = _read(path)
    return {"元データ": source, "町域の件数": str(len(lines)), "更新元のページ": DOWNLOAD_PAGE}


# ---------------------------------------------------------------- 更新

_CHOME_NOTE = re.compile(r"(\d+)(?:[〜~](\d+))?丁目")
# 「〇〇一円」は〇〇の全域、「〇〇の次に番地がくる場合」は〇〇のすぐ後に番地が来ることを表す。「一円」だけは実在の地名
_WHOLE_AREA = re.compile(r"(.+)(?:一円|の次に番地がくる場合)")
_WHOLE_AREA_KANA = re.compile(r"(?:イチエン|ノツギニバンチガクルバアイ)$")


def _join_split_rows(rows: Iterable[list[str]]) -> Iterator[list[str]]:
    """町域名の（ ）が複数の行に分かれているときは、1 行につなぐ。"""
    town, kana = _COLUMNS["town"], _COLUMNS["town_kana"]
    held: list[str] | None = None
    for row in rows:
        if held is None:
            held = list(row)
        else:
            held[town] += row[town]
            if row[kana] != held[kana]:
                held[kana] += row[kana]
        if "（" not in held[town] or "）" in held[town]:
            yield held
            held = None


def parse_ken_all(rows: Iterable[list[str]]) -> list[tuple[str, ...]]:
    """郵便番号データの行から、住所の表の行を作る。町域名でない行（以下に掲載がない場合、小字・階・通り名など）は使わない。"""
    out = set()
    for row in _join_split_rows(rows):
        r = {name: row[i] for name, i in _COLUMNS.items()}
        town, _, note = r["town"].partition("（")
        town_kana = re.split(r"[（(]", r["town_kana"])[0]
        if not town:
            continue
        if m := _WHOLE_AREA.fullmatch(town):
            town, town_kana = m[1], _WHOLE_AREA_KANA.sub("", town_kana)
            if town == re.sub("^.+?郡", "", r["city"]):     # 〇〇が市町村そのものなら、町域名はない
                town = town_kana = ""
        if re.search(r"以下に掲載|場合|地割|[（）()、〜～「」]", town):
            continue
        if note:
            # 「（１〜１９丁目）」のように、丁目の範囲だけが書かれた行は使う
            m = _CHOME_NOTE.fullmatch(unicodedata.normalize("NFKC", note.rstrip("）")).replace("～", "〜"))
            if not m:
                continue
            chome = (int(m[1]), int(m[2] or m[1]))
        else:
            # 丁目があるが範囲が書かれていない町域は、まず確実に存在する 1 丁目だけにする
            chome = (1, 1) if r["has_chome"] == "1" and not town.endswith("丁目") else (0, 0)
        out.add((r["postal"], r["pref"], r["city"], town, r["pref_kana"], r["city_kana"], town_kana,
                 str(chome[0]), str(chome[1])))
    return sorted(out)


def _fetch(source: str) -> tuple[list[list[str]], str]:
    """(CSV の行, 元データの説明)。source は zip か CSV のパス、または URL。"""
    if re.match(r"https://", source):
        try:
            with urllib.request.urlopen(source, timeout=60) as res:
                data = res.read()
        except http.client.HTTPException as e:
            raise ValueError(f"ダウンロードが途中で切れました。もう一度実行してください: {source}") from e
    else:
        data = Path(source).read_bytes()
    label = f"日本郵便 郵便番号データ {source.rsplit('/', 1)[-1]}"
    if data[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                member = next((m for m in z.infolist() if m.filename.lower().endswith(".csv")), None)
                if member is None:
                    raise ValueError("zip の中に CSV がありません")
                data = z.read(member)
                label += " {}-{:02d}-{:02d} 版".format(*member.date_time[:3])
        except (zipfile.BadZipFile, zlib.error, EOFError) as e:
            raise ValueError(f"zip が壊れています（ダウンロードが途中で切れたおそれがあります）。取得し直してください: {source}") from e
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ValueError("UTF-8 の郵便番号データ（utf_ken_all.zip）を指定してください。KEN_ALL.ZIP（Shift_JIS）は使えません") from e
    return list(csv.reader(io.StringIO(text))), label


def update(source: str = OFFICIAL_URL, out: str | Path = "data/addresses.tsv.gz", min_rows: int = _MIN_ROWS) -> Path:
    """郵便番号データから住所の表を作る。元データがおかしいときは、いまある表を残してエラーにする。"""
    rows, label = _fetch(source)
    if any(len(r) != 15 for r in rows):
        raise ValueError("郵便番号データの列の数が 15 ではありません（別のファイルか、形式が変わっています）")
    towns = parse_ken_all(rows)
    if len(towns) < min_rows:
        raise ValueError(f"町域が {len(towns)} 件しかありません（元データが途中で切れているおそれがあります）")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join([f"# {label}", *("\t".join(t) for t in towns)]) + "\n"
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_bytes(gzip.compress(text.encode(), 9, mtime=0))
    os.replace(tmp, out)
    load_towns.cache_clear()
    return out
