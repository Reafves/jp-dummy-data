#!/usr/bin/env python3
"""ブラウザー版を site/ に作る。

    python scripts/build_web.py           # 作るだけ
    python scripts/build_web.py --serve   # 作って http://localhost:8000 で開けるようにする

web/ の画面と、src/jpsynth を固めた jpsynth.zip を並べるだけで、追加のパッケージは要らない。
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "src" / "jpsynth"
WEB = ROOT / "web"


def build(out: Path) -> Path:
    files = sorted(p for p in PACKAGE.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    pages = sorted(p for p in WEB.iterdir() if p.is_file() and p.suffix != ".md")
    # 中身が変わったときだけ変わる印。更新したあと、ブラウザーに残った古いファイルと混ざらないようにする
    version = hashlib.sha256(b"".join(p.read_bytes() for p in files + pages)).hexdigest()[:10]
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    with zipfile.ZipFile(out / "jpsynth.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(PACKAGE.parent).as_posix())
    for p in pages:
        (out / p.name).write_text(p.read_text(encoding="utf-8").replace("__VERSION__", version), encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="ブラウザー版を site/ に作る")
    ap.add_argument("--serve", action="store_true", help="作ったあと、このパソコンの中だけで開けるようにする")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    out = build(ROOT / "site")
    print(f"作りました: {out}")
    if args.serve:
        print(f"http://localhost:{args.port} を開いてください（Ctrl+C で終了）")
        try:
            ThreadingHTTPServer(("127.0.0.1", args.port), partial(SimpleHTTPRequestHandler, directory=out)).serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
