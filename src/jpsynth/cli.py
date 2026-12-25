"""コマンドライン。

    jpsynth generate --households 1000 --seed 42 --out data/synth   # 重複・表記ゆれを含むデータ
    jpsynth people --count 1000 --out data/people.csv               # 汎用の個人データ
    jpsynth digits --length 7 --count 10                            # 桁数を指定した乱数
    jpsynth addresses info | update                                 # 住所の表の確認と更新
    jpsynth canary keygen | make | scan                             # カナリアレコード
"""
from __future__ import annotations

import argparse
from collections import Counter

from .generator import SynthConfig, generate, write_csv


def main(argv: list[str] | None = None) -> None:
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "canary":
        from .canary_cli import main as canary_main
        canary_main(argv[1:])
        return
    if argv and argv[0] in ("people", "digits", "addresses"):
        from . import people_cli
        getattr(people_cli, f"{argv[0]}_main")(argv[1:])
        return
    if argv and argv[0] == "generate":
        argv = argv[1:]
    generate_main(argv)


def generate_main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="jpsynth generate", description="日本の個人データを模した合成データを生成する")
    ap.add_argument("--households", type=int, default=1000, help="世帯数（人数はおよそ 2.2 倍）")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data/synth", help="出力ディレクトリ（.gitignore 対象の data/ 以下を推奨）")
    ap.add_argument("--no-address-kana", action="store_true", help="住所カナを生成しない（SudachiPy 不要）")
    ap.add_argument("--life-events", action="store_true",
                    help="結婚で改姓した人が、同じ姓の配偶者の住所に移る（配偶者も登録される。婿入りも少し。v0.3）")
    ap.add_argument("--timeline", action="store_true",
                    help="--life-events に加えて時間の流れを入れる（年齢と年数による引越し・初婚年齢に沿った改姓・"
                         "同じ住所の後の住人は前の世帯が出た後に入る。v0.4）")
    ap.add_argument("--legacy-addresses", action="store_true",
                    help="--timeline に加えて、古いデータらしい住所（合併前の旧市町村名・書き方の乱れ・郵便番号の食い違い）と、"
                         "郵便番号の表 postal.csv・合併の表 mergers.csv を出す（v0.5）")
    ap.add_argument("--address-variety", action="store_true",
                    help="--legacy-addresses に加えて、住所の種類を増やす（丁目のない番地・地番、同じ建物の別の部屋の世帯、"
                         "部屋番号の省略、勤務先の住所での登録と事業所の個別郵便番号の表 jigyosyo.csv。v0.6）")
    args = ap.parse_args(argv)
    if args.address_variety:
        args.legacy_addresses = True
    if args.legacy_addresses:
        args.timeline = True

    cfg = SynthConfig(n_households=args.households, seed=args.seed, address_kana=not args.no_address_kana,
                      p_join_spouse=0.8 if (args.life_events or args.timeline) else 0.0,
                      timeline=args.timeline, legacy_addresses=args.legacy_addresses,
                      address_variety=args.address_variety)
    data = generate(cfg)
    paths = write_csv(data, args.out)

    roles = Counter(p["role"] for p in data["persons"])
    tags = Counter(t.split(":")[0] for row in data["truth"] for t in row["perturbations"].split(";") if t)
    print(f"persons: {len(data['persons'])}  records: {len(data['records'])}")
    print("roles:", dict(roles))
    print("perturbations:", dict(tags.most_common()))
    for name, path in paths.items():
        print(f"  {name}: {path}")


if __name__ == "__main__":
    main()
