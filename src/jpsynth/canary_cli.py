"""jpsynth canary のコマンド。

    jpsynth canary keygen --out canary.key
    jpsynth canary make --key-file canary.key --recipients 委託先A,委託先B --per-recipient 3 \\
        --phones my_phones.txt --email-domain canary.example.com --out data/canary
    jpsynth canary scan --key-file canary.key --registry data/canary/registry.csv leaked.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import canary


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="jpsynth canary", description="カナリアレコード（自分のシステムに埋める、追跡できる架空の顧客）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    k = sub.add_parser("keygen", help="指紋に使う秘密鍵を作る")
    k.add_argument("--out", required=True)

    m = sub.add_parser("make", help="カナリアレコードと登録簿を作る")
    m.add_argument("--key-file", help=f"秘密鍵（省略時は環境変数 {canary.KEY_ENV}）")
    m.add_argument("--recipients", default="default", help="割り当て先（委託先・出力の回）。カンマ区切り")
    m.add_argument("--per-recipient", type=int, default=3)
    m.add_argument("--phones", help="自分が管理している電話番号の一覧（1 行 1 つ）。省略時は 000 で始まる架空の番号")
    m.add_argument("--email-domain", help="自分が管理しているメールのドメイン。省略時は example.com")
    m.add_argument("--addresses", help="自分が管理している住所の一覧（1 行に「郵便番号,住所」）。省略時は架空の住所")
    m.add_argument("--avoid", help="自分の顧客データの CSV（同じ氏名・生年月日のカナリアを作らない。手元でだけ使う）")
    m.add_argument("--seed", type=int, help="テスト用。省略すると毎回ちがうレコードになる")
    m.add_argument("--out", required=True)

    s = sub.add_parser("scan", help="データの中からカナリアを探す")
    s.add_argument("--key-file")
    s.add_argument("--registry", required=True)
    s.add_argument("--text", action="store_true", help="表ではないデータとして、メール・電話番号だけを探す")
    s.add_argument("files", nargs="+")

    args = ap.parse_args(argv)
    if args.cmd == "keygen":
        path = Path(args.out)
        if path.exists():
            sys.exit(f"{path} はすでにあります（上書きしません）")
        path.write_text(canary.new_key() + "\n", encoding="utf-8")
        path.chmod(0o600)
        print(f"鍵を作りました: {path}（漏れると登録簿の指紋が照合できてしまうので、登録簿とは別に保管してください）")
        return

    key = canary.load_key(args.key_file)
    if args.cmd == "make":
        phones = _lines(args.phones) if args.phones else None
        addresses = [tuple(x.split(",", 1)) for x in _lines(args.addresses)] if args.addresses else None
        avoid = canary.avoid_set(canary.read_csv(args.avoid), key) if args.avoid else set()
        cfg = canary.CanaryConfig(recipients=[x.strip() for x in args.recipients.split(",") if x.strip()],
                                  per_recipient=args.per_recipient, seed=args.seed, phones=phones,
                                  email_domain=args.email_domain, addresses=addresses, avoid=avoid)
        records, registry = canary.generate_canaries(cfg, key)
        out = Path(args.out)
        rp = canary.write_csv(records, out / "canaries.csv", canary.CANARY_FIELDS)
        gp = canary.write_csv(registry, out / "registry.csv", canary.REGISTRY_FIELDS)
        print(f"カナリア {len(records)} 件: {rp}")
        print(f"登録簿: {gp}（登録したら record_id を埋めて、集計や重複チェックの対象外にしてください）")
        for flag, what in ((phones is None, "電話番号は 000 で始まる架空の番号"),
                           (not args.email_domain, "メールは example.com"),
                           (addresses is None, "住所は架空の組み合わせ")):
            if flag:
                print(f"  注意: {what}です。検出はできますが、見る人が見れば架空と分かります。")
        return

    registry = canary.read_csv(args.registry)
    total = 0
    for f in args.files:
        if args.text:
            hits = canary.scan_text(Path(f).read_text(encoding="utf-8", errors="replace"), registry, key)
        else:
            hits = canary.scan_rows(canary.read_csv(f), registry, key)
        for h in hits:
            print(f"{f}:{h.where}\tcanary={h.canary_id}\trecipient={h.recipient}\tmatched={','.join(h.matched)}")
        total += len(hits)
    print(f"見つかったカナリア: {total} 件", file=sys.stderr)
    sys.exit(1 if total else 0)


def _lines(path: str) -> list[str]:
    return [x.strip() for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
