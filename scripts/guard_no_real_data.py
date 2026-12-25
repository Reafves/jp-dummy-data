#!/usr/bin/env python3
"""実データ混入を防ぐガード。

git で追跡されている（またはステージされた）ファイルを走査し、次を検出したら終了コード 1 を返す。
- データファイル拡張子
- 実在形式の携帯電話番号（070/080/090/060）
- メールアドレス形式の文字列（許可リストを除く）

使い方:
    python scripts/guard_no_real_data.py            # 追跡ファイル全体
    python scripts/guard_no_real_data.py --staged   # ステージ済みのみ（pre-commit 用）

安全網であり、保証ではない。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

DATA_EXTENSIONS = {
    ".csv", ".tsv", ".parquet", ".xlsx", ".xls", ".jsonl",
    ".feather", ".db", ".sqlite", ".duckdb", ".pkl", ".npy",
}
# 小さなテスト用フィクスチャだけを許可する
ALLOWED_DATA_DIRS = ("tests/fixtures/",)

MOBILE_RE = re.compile(r"(?<!\d)0[6-9]0[-‐ ]?\d{4}[-‐ ]?\d{4}(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ALLOWED_EMAIL_DOMAINS = ("example.com", "example.org", "example.net", "users.noreply.github.com")

# このファイル自身はパターンの説明を含むため除外する
SELF = "scripts/guard_no_real_data.py"


def list_files(staged: bool) -> list[str]:
    cmd = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"] if staged else ["git", "ls-files"]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return [line for line in out.splitlines() if line]


def check_file(path: str) -> list[str]:
    problems: list[str] = []
    p = Path(path)
    if p.suffix.lower() in DATA_EXTENSIONS and not path.startswith(ALLOWED_DATA_DIRS):
        problems.append(f"{path}: データファイルはコミットできません")
        return problems
    if path == SELF or not p.is_file():
        return problems
    try:
        text = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return problems  # バイナリは拡張子チェックのみ
    text = unicodedata.normalize("NFKC", text)
    for lineno, line in enumerate(text.splitlines(), 1):
        for m in MOBILE_RE.finditer(line):
            # テスト用の明らかなダミー（下8桁が 12345678）は許可
            if re.sub(r"\D", "", m.group(0)).endswith("12345678"):
                continue
            problems.append(f"{path}:{lineno}: 実在形式の携帯電話番号らしき文字列")
        for m in EMAIL_RE.finditer(line):
            if not m.group(0).lower().endswith(ALLOWED_EMAIL_DOMAINS):
                problems.append(f"{path}:{lineno}: メールアドレスらしき文字列 ({m.group(0)})")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--staged", action="store_true")
    args = ap.parse_args()
    problems = [msg for f in list_files(args.staged) for msg in check_file(f)]
    if problems:
        print("✗ 実データ混入の疑いがあります:", file=sys.stderr)
        for msg in problems:
            print("  " + msg, file=sys.stderr)
        return 1
    print("✓ guard_no_real_data: 問題なし")
    return 0


if __name__ == "__main__":
    sys.exit(main())
