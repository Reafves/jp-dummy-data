"""jpsynth people / jpsynth digits のコマンド。

    jpsynth people --count 1000 --phone-range 000-1234-xxxx --digits 口座番号:7 --digits カード番号:16
    jpsynth digits --length 7 --count 10
    jpsynth addresses info | update
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import date

from . import addresses
from .people import (DEFAULT_PHONE_RANGE, PeopleConfig, generate_people, is_reserved_domain, parse_email_domain,
                     parse_phone_range, people_fields, random_digits, write_people)
from .people_foreign import NATIONALITIES


def people_main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="jpsynth people", description="汎用の個人データを作る（1 人 1 行）")
    ap.add_argument("--count", type=int, default=1000, help="人数")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data/people.csv", help="出力する CSV")
    ap.add_argument("--phone-range", action="append", metavar="範囲",
                    help="電話番号の範囲。「開始:終了」か、末尾を x にした番号（例: 000-1234-xxxx）。"
                         f"何度でも指定できる。既定は {DEFAULT_PHONE_RANGE}")
    ap.add_argument("--allow-duplicate-phones", action="store_true", help="範囲が人数より狭いとき、番号の重複を許す")
    ap.add_argument("--email-domain", default="example.com", help="メールのドメイン（既定: example.com）")
    ap.add_argument("--digits", action="append", default=[], metavar="名前:桁数",
                    help="桁数を指定した乱数の列を足す（例: 口座番号:7、カード番号:16）。何度でも指定できる。"
                         "カード番号・個人番号の検査数字が通る値は避ける。避けたくないときは「名前:桁数:any」")
    ap.add_argument("--uniform-surnames", action="store_true",
                    help="400 の姓を同じ割合で使う（既定は人口の多い姓ほど多く出る）")
    ap.add_argument("--foreign-rate", type=float, default=0.0, metavar="0〜1", help="外国人の割合（既定: 0）")
    ap.add_argument("--foreign-mix", default="", metavar="CN=5,VN=3",
                    help="外国人の国・地域の比。書いた国だけを使う。既定は在留外国人統計（令和7年末）の人数の比。"
                         "コード: " + " ".join(f"{c}={name}" for c, (name, _) in NATIONALITIES.items()))
    ap.add_argument("--foreign-kanji-rate", type=float, default=PeopleConfig.foreign_kanji_rate, metavar="0〜1",
                    help="中国・台湾・韓国の人のうち、氏名の欄を漢字にする割合。残りはローマ字（既定: 0.7）")
    ap.add_argument("--address-file", help="jpsynth addresses update で作った住所の表。省略すると同梱の表を使う")
    ap.add_argument("--birth-from", type=date.fromisoformat, default=PeopleConfig.birth_from, metavar="YYYY-MM-DD")
    ap.add_argument("--birth-to", type=date.fromisoformat, default=PeopleConfig.birth_to, metavar="YYYY-MM-DD")
    args = ap.parse_args(argv)
    cfg = PeopleConfig(count=args.count, seed=args.seed, phone_ranges=args.phone_range or [DEFAULT_PHONE_RANGE],
                       allow_duplicate_phones=args.allow_duplicate_phones, email_domain=args.email_domain,
                       digit_columns=args.digits, uniform_surnames=args.uniform_surnames, foreign_rate=args.foreign_rate,
                       foreign_mix=args.foreign_mix, foreign_kanji_rate=args.foreign_kanji_rate,
                       address_file=args.address_file,
                       birth_from=args.birth_from, birth_to=args.birth_to)
    try:
        rows = generate_people(cfg)
    except (ValueError, OSError) as e:
        ap.error(str(e))
    path = write_people(rows, args.out, people_fields(cfg))
    print(f"{len(rows)} 人: {path}")
    if any(not r.format(n).startswith("000") for r in map(parse_phone_range, cfg.phone_ranges) for n in (r.start, r.end)):
        print("注意: 000 以外の電話番号は、実在の人の番号と重なることがあります。発信や SMS の送信には使わないでください。",
              file=sys.stderr)
    if not is_reserved_domain(parse_email_domain(cfg.email_domain)):
        print("注意: 指定したドメインが自分の管理するものでなければ、実在の人の宛先と重なることがあります。送信には使わないでください。",
              file=sys.stderr)


def digits_main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="jpsynth digits", description="指定した桁数の乱数を 1 行に 1 つ出す")
    ap.add_argument("--length", type=int, required=True, help="桁数（1〜64）")
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--seed", type=int, help="省略すると毎回ちがう値になる")
    ap.add_argument("--any", action="store_true", help="カード番号・個人番号の検査数字が通る値も避けない")
    args = ap.parse_args(argv)
    if not 1 <= args.length <= 64 or args.count < 0:
        ap.error("桁数は 1〜64、個数は 0 以上にしてください")
    for s in random_digits(args.length, args.count, random.Random(args.seed), args.any):
        print(s)


def addresses_main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="jpsynth addresses", description="住所の表（日本郵便の郵便番号データ）の確認と更新")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("info", help="表の元データと件数を出す")
    i.add_argument("--address-file", help="省略すると同梱の表")
    u = sub.add_parser("update", help="郵便番号データから表を作り直す")
    u.add_argument("--source", default=addresses.OFFICIAL_URL,
                   help="日本郵便の utf_ken_all.zip（または中の CSV）のパスか URL。既定は日本郵便のサイトから取得")
    u.add_argument("--out", default="data/addresses.tsv.gz", help="作る表の置き場所")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "update":
            path = addresses.update(args.source, args.out)
            print(f"住所の表を作りました: {path}（jpsynth people --address-file {path} で使えます）")
        else:
            path = args.address_file
        for key, value in addresses.info(path).items():
            print(f"{key}: {value}")
    except (ValueError, OSError) as e:
        sys.exit(f"jpsynth addresses: {e}")
