"""ブラウザー版の画面（app.js）と jpsynth をつなぐ。worker.js が Pyodide の中で読み込む。

画面との間は JSON の文字列でやり取りする。作った表はここに残し、ダウンロードのときにファイルにする。
"""
from __future__ import annotations

import csv
import io
import json
import random
from datetime import date

from jpsynth.people import (DEFAULT_PHONE_RANGE, PeopleConfig, generate_people, is_reserved_domain,
                            parse_email_domain, parse_phone_range, people_fields, random_digits)
from jpsynth.xlsx import to_xlsx

MAX_ROWS = 50_000       # ブラウザーのメモリーと待ち時間からの上限
PREVIEW_ROWS = 10

_rows: list[dict[str, str]] = []
_fields: list[str] = []


def _keep(rows: list[dict[str, str]], fields: list[str], warnings: list[str]) -> str:
    global _rows, _fields
    _rows, _fields = rows, fields
    preview = [[r[f] for f in fields] for r in rows[:PREVIEW_ROWS]]
    return json.dumps({"fields": fields, "preview": preview, "total": len(rows), "warnings": warnings}, ensure_ascii=False)


def _check_count(count: int) -> int:
    if not 1 <= count <= MAX_ROWS:
        raise ValueError(f"件数は 1〜{MAX_ROWS:,} にしてください")
    return count


def make_people(options: str) -> str:
    o = json.loads(options)
    cfg = PeopleConfig(count=_check_count(o["count"]), seed=o["seed"], phone_ranges=o["phones"] or [DEFAULT_PHONE_RANGE],
                       email_domain=o["domain"] or "example.com", digit_columns=o["digits"],
                       foreign_rate=o["foreignRate"], uniform_surnames=o["uniform"],
                       birth_from=date.fromisoformat(o["birthFrom"]), birth_to=date.fromisoformat(o["birthTo"]))
    rows = generate_people(cfg)
    warnings = []
    ranges = map(parse_phone_range, cfg.phone_ranges)
    if any(not r.format(n).startswith("000") for r in ranges for n in (r.start, r.end)):
        warnings.append("phone")
    if not is_reserved_domain(parse_email_domain(cfg.email_domain)):
        warnings.append("domain")
    return _keep(rows, people_fields(cfg), warnings)


def make_digits(options: str) -> str:
    o = json.loads(options)
    length, count = o["length"], _check_count(o["count"])
    if not 1 <= length <= 64:
        raise ValueError("桁数は 1〜64 にしてください")
    values = random_digits(length, count, random.Random())
    return _keep([{"number": v} for v in values], ["number"], ["duplicate"] if len(set(values)) < count else [])


def export(kind: str) -> bytes:
    if kind == "xlsx":
        return to_xlsx(_rows, _fields)
    f = io.StringIO(newline="")
    w = csv.DictWriter(f, fieldnames=_fields)
    w.writeheader()
    w.writerows(_rows)
    return f.getvalue().encode("utf-8-sig")     # BOM 付き。Excel で開いても文字化けしない
