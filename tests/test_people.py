import csv
import http.client
import random
import re
import zipfile

import pytest

from jpsynth import PeopleConfig, addresses, generate_people
from jpsynth.addresses import load_towns
from jpsynth.cli import main
from jpsynth.people import (PEOPLE_FIELDS, could_be_real, name_table, parse_digit_column, parse_email_domain,
                            parse_phone_range, passes_luhn, passes_my_number, random_digits, romaji)
from jpsynth.people_foreign import NATIONALITIES, name_parts, parse_mix


@pytest.fixture(scope="module")
def rows():
    return generate_people(PeopleConfig(count=3000, seed=1, digit_columns=["口座番号:7", "カード番号:16"]))


def without(rows, *cols):
    return [{k: v for k, v in r.items() if k not in cols} for r in rows]


def test_name_tables():
    for kind in ("surnames", "given_male", "given_female"):
        table = name_table(kind)
        assert len(table) == len(set(table)) == 400
        assert all(re.fullmatch(r"[ァ-ヶー]+", kana) and romaji(kana).isalpha() for _, kana in table)


def test_town_table_is_clean():
    towns = load_towns()
    assert len({t.prefecture for t in towns}) == 47
    assert all(re.fullmatch(r"\d{7}", t.postal) and t.city for t in towns)
    assert all(bool(t.town) == bool(t.town_kana) for t in towns)
    assert 0 < sum(not t.town for t in towns) < 100     # 市区町村名のすぐ後に番地が来る所だけが空
    assert not any(re.search(r"[（）、〜]|以下に掲載|場合", t.town) for t in towns)
    assert all(0 <= t.chome_from <= t.chome_to for t in towns)


def test_deterministic_and_columns_are_independent(rows):
    cfg = PeopleConfig(count=3000, seed=1, phone_ranges=["000-1234-xxxx"], digit_columns=["カード番号:16"])
    assert generate_people(cfg) == generate_people(cfg)
    other = generate_people(cfg)
    assert without(other, "phone") == without(rows, "phone", "口座番号")


def test_address_matches_postal_code(rows):
    known = {(t.postal, t.prefecture, t.city, t.town) for t in load_towns()}
    for r in rows:
        assert (r["postal_code"].replace("-", ""), r["prefecture"], r["city"], r["town"]) in known
        assert r["address_kanji"].startswith(r["prefecture"] + r["city"] + r["town"] + r["street"])


def test_defaults_do_not_reach_real_people(rows):
    assert all(r["phone"].startswith("000-") and r["email"].endswith("@example.com") for r in rows)
    assert len({r["phone"] for r in rows}) == len({r["email"] for r in rows}) == len(rows)
    assert all(re.fullmatch(r"[a-z0-9._]+@example\.com", r["email"]) for r in rows)
    assert not any(passes_luhn(r["カード番号"]) for r in rows)


def test_uniform_surnames_gives_more_variety(rows):
    flat = generate_people(PeopleConfig(count=3000, seed=1, uniform_surnames=True))
    top = name_table("surnames")[0][0]
    assert sum(r["last_name_kanji"] == top for r in rows) > 3 * sum(r["last_name_kanji"] == top for r in flat) > 0


def test_phone_range_format_and_bounds():
    r = parse_phone_range("03-0000-0000:03-0000-0099")
    assert (r.size, r.format(r.start), r.format(r.end)) == (100, "03-0000-0000", "03-0000-0099")
    assert parse_phone_range("０００-1234-ＸＸＸＸ").size == 10000
    assert parse_phone_range("0001234xxxx").format(12340000 + 5) == "00012340005"
    rows = generate_people(PeopleConfig(count=110, phone_ranges=["000-0000-00xx", "03-0000-000x"]))
    phones = {r["phone"] for r in rows}
    assert len(phones) == 110       # ちょうど使い切る。どちらの範囲の端も含む
    assert {"000-0000-0000", "000-0000-0099", "03-0000-0000", "03-0000-0009"} <= phones


@pytest.mark.parametrize("bad", ["000-1234", "000-x234-5678", "100-0000-0000:100-0000-0001", "abc",
                                 "000-0000-0009:000-0000-0001", "03-0000-0000:000-0000-0001", ""])
def test_bad_phone_range(bad):
    with pytest.raises(ValueError):
        parse_phone_range(bad)


def test_phone_range_too_small_or_overlapping():
    small = dict(count=11, phone_ranges=["000-0000-000x"])
    with pytest.raises(ValueError, match="足りません"):
        generate_people(PeopleConfig(**small))
    assert len(generate_people(PeopleConfig(**small, allow_duplicate_phones=True))) == 11
    with pytest.raises(ValueError, match="重なって"):
        generate_people(PeopleConfig(count=1, phone_ranges=["000-0000-xxxx", "000-0000-0005:000-0000-0006"]))


def test_random_digits():
    rng = random.Random(0)
    for length in (1, 7, 12, 16, 64):
        got = random_digits(length, 10, rng)
        assert len(set(got)) == 10 and all(len(s) == length and s.isdigit() for s in got)
    assert len(random_digits(2, 500, rng)) == 500       # 組み合わせが足りなければ重複する
    assert not any(could_be_real(s) for n in (12, 16) for s in random_digits(n, 2000, rng))
    assert any(could_be_real(s) for s in random_digits(16, 200, rng, allow_valid=True))


def test_check_digits():
    # 公開されているテスト用のカード番号と、検査数字の計算例として公開されている個人番号
    assert passes_luhn("4111111111111111") and not passes_luhn("4111111111111112")
    assert passes_my_number("123456789018") and not passes_my_number("123456789012")


def test_bad_columns():
    for bad in ("口座番号", "口座番号:0", "口座番号:65", ":7", "a:7:x"):
        with pytest.raises(ValueError):
            parse_digit_column(bad)
    with pytest.raises(ValueError, match="重なって"):
        generate_people(PeopleConfig(count=1, digit_columns=["phone:7"]))
    with pytest.raises(ValueError):
        parse_email_domain("not a domain")


def test_romaji():
    assert [romaji(k) for k in ("サトウ", "ハットリ", "ショウタ", "ジュンイチ", "リョウ", "イノウエ")] == \
        ["satou", "hattori", "shouta", "junichi", "ryou", "inoue"]


def test_cli(tmp_path, capsys):
    out = tmp_path / "people.csv"
    main(["people", "--count", "20", "--digits", "口座番号:7", "--out", str(out)])
    assert "注意" not in capsys.readouterr().err
    with out.open(encoding="utf-8") as f:
        got = list(csv.DictReader(f))
    assert len(got) == 20 and list(got[0]) == PEOPLE_FIELDS + ["口座番号"]

    main(["people", "--count", "5", "--phone-range", "03-0000-xxxx", "--email-domain", "mail.example.jp", "--out", str(out)])
    assert capsys.readouterr().err.count("注意") == 2
    with pytest.raises(SystemExit):
        main(["people", "--count", "5", "--phone-range", "zzz", "--out", str(out)])

    main(["digits", "--length", "7", "--count", "3", "--seed", "1"])
    assert all(re.fullmatch(r"\d{7}", s) for s in capsys.readouterr().out.split())


# ---------------------------------------------------------------- 外国人の氏名

def test_foreign_name_tables():
    for code in NATIONALITIES:
        for table in name_parts(code):
            assert len(table) >= 8 and len({(p.kanji, p.roman) for p in table}) == len(table)
            for p in table:
                assert re.fullmatch(r"[A-Z]+( [A-Z]+)*", p.roman) and re.fullmatch(r"[ァ-ヶー]+( [ァ-ヶー]+)*", p.kana), p
                assert bool(p.kanji) == (code in ("CN", "TW", "KR"))


def test_foreign_rate_changes_only_foreign_people(rows):
    got = generate_people(PeopleConfig(count=3000, seed=1, foreign_rate=0.2, digit_columns=["口座番号:7", "カード番号:16"]))
    foreign = [r for r in got if r["nationality"] != "JP"]
    assert 500 < len(foreign) < 700
    name_cols = ("last_name_kanji", "first_name_kanji", "last_name_kana", "first_name_kana", "nationality", "email")
    assert without(got, *name_cols) == without(rows, *name_cols)
    assert all(without([a], "email") == without([b], "email") for a, b in zip(got, rows) if a["nationality"] == "JP")
    assert len({r["email"] for r in got}) == len(got)
    assert all(re.fullmatch(r"[a-z0-9._]+@example\.com", r["email"]) for r in got)
    more = generate_people(PeopleConfig(count=3000, seed=1, foreign_rate=0.4))     # 割合を上げても前の外国人はそのまま
    assert all(b["last_name_kanji"] == a["last_name_kanji"] for a, b in zip(got, more) if a["nationality"] != "JP")


def test_foreign_mix_and_kanji_rate():
    def names(**kw):
        return generate_people(PeopleConfig(count=1000, foreign_rate=1, **kw))
    default = names()
    assert set(NATIONALITIES) >= {r["nationality"] for r in default} >= {"CN", "VN", "KR", "PH", "NP"}
    mixed = names(foreign_mix="cn=3, VN=1", foreign_kanji_rate=1)
    cn = [r for r in mixed if r["nationality"] == "CN"]
    assert {r["nationality"] for r in mixed} == {"CN", "VN"} and 680 < len(cn) < 820
    assert all(re.fullmatch(r"[一-龥]+", r["last_name_kanji"] + r["first_name_kanji"]) for r in cn)
    assert all(r["last_name_kanji"].isascii() for r in mixed if r["nationality"] == "VN")
    assert all(r["last_name_kanji"].isascii() for r in names(foreign_mix="KR", foreign_kanji_rate=0))


@pytest.mark.parametrize("bad", ["XX=1", "CN=a", "CN=-1", "CN=0", "CN=1,CN=2", "CN=nan", ","])
def test_bad_mix(bad):
    with pytest.raises(ValueError):
        parse_mix(bad)


def test_bad_rates():
    for kw in ({"foreign_rate": 1.1}, {"foreign_rate": -0.1}, {"foreign_kanji_rate": 2}):
        with pytest.raises(ValueError):
            generate_people(PeopleConfig(count=1, **kw))


# ---------------------------------------------------------------- 住所の表の更新

def ken_all_row(postal, city, town, kana, chome="0"):
    return ["01101", "060  ", postal, "ホッカイドウ", "シ", kana, "北海道", city, town, "0", "0", chome, "0", "0", "0"]


KEN_ALL = [
    ken_all_row("0600000", "札幌市中央区", "以下に掲載がない場合", "イカニケイサイガナイバアイ"),
    ken_all_row("0640941", "札幌市中央区", "旭ケ丘", "アサヒガオカ", "1"),
    ken_all_row("0600042", "札幌市中央区", "大通西（１～１９丁目）", "オオドオリニシ（１－１９チョウメ）", "1"),
    ken_all_row("0600043", "札幌市中央区", "盤渓", "バンケイ"),
    ken_all_row("0600044", "札幌市中央区", "駒込（月見野）", "コマゴメ（ツキミノ）"),
    ken_all_row("0600045", "札幌市中央区", "長い町（一番地、", "ナガイマチ（イチバンチ、"),       # 2 行に分かれた町域
    ken_all_row("0600045", "札幌市中央区", "二番地）", "ニバンチ）"),
    ken_all_row("0600046", "札幌市中央区", "種市第１地割～第３地割", "タネイチダイ１チワリ－ダイ３チワリ"),
    ken_all_row("0600047", "札幌市中央区", "栄村一円", "サカエムライチエン"),
    ken_all_row("0600048", "札幌市中央区", "一円", "イチエン"),
]


def write_ken_all(path, rows=KEN_ALL, encoding="utf-8"):
    text = "\r\n".join(",".join(f'"{c}"' for c in r) for r in rows) + "\r\n"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("utf_ken_all.csv", (2026, 11, 30, 0, 0, 0)), text.encode(encoding))
    return str(path)


def test_update_addresses(tmp_path):
    out = addresses.update(write_ken_all(tmp_path / "utf_ken_all.zip"), tmp_path / "a.tsv.gz", min_rows=1)
    towns = {t.town: (t.town_kana, t.chome_from, t.chome_to) for t in load_towns(str(out))}
    assert towns == {"旭ケ丘": ("アサヒガオカ", 1, 1), "大通西": ("オオドオリニシ", 1, 19), "盤渓": ("バンケイ", 0, 0),
                     "栄村": ("サカエムラ", 0, 0), "一円": ("イチエン", 0, 0)}
    assert "2026-11-30" in addresses.info(out)["元データ"]
    got = generate_people(PeopleConfig(count=20, address_file=str(out)))
    assert {r["town"] for r in got} <= set(towns)


def test_update_addresses_without_town_name(tmp_path):
    """市町村名のすぐ後に番地が来る所では町域名を空にし、「泊村泊村」のように重ねない。"""
    src = write_ken_all(tmp_path / "utf_ken_all.zip", [
        ken_all_row("3940091", "岡谷市", "岡谷市の次に番地がくる場合", "オカヤシノツギニバンチガクルバアイ"),
        ken_all_row("3060433", "猿島郡境町", "境町の次に番地がくる場合", "サカイマチノツギニバンチガクルバアイ"),
        ken_all_row("0450200", "古宇郡泊村", "泊村一円", "トマリムライチエン"),
        ken_all_row("8572427", "西海市", "大島町の次に番地がくる場合", "オオシマチョウノツギニバンチガクルバアイ"),
    ])
    out = addresses.update(src, tmp_path / "a.tsv.gz", min_rows=1)
    assert {t.city: (t.town, t.town_kana) for t in load_towns(str(out))} == {
        "岡谷市": ("", ""), "猿島郡境町": ("", ""), "古宇郡泊村": ("", ""), "西海市": ("大島町", "オオシマチョウ")}
    for r in generate_people(PeopleConfig(count=50, address_file=str(out))):
        assert r["address_kanji"].startswith(r["prefecture"] + r["city"] + r["town"] + r["street"])


def test_bundled_table_has_no_repeated_municipality():
    towns = {t.postal: t.town for t in load_towns() if t.postal in ("3940091", "3060433", "8572427")}
    assert towns == {"3940091": "", "3060433": "", "8572427": "大島町"}


@pytest.mark.parametrize("damage", ["truncated", "corrupted"])
def test_update_cli_reports_broken_zip(tmp_path, damage):
    src, out = tmp_path / "utf_ken_all.zip", tmp_path / "a.tsv.gz"
    write_ken_all(src)
    data = bytearray(src.read_bytes())
    if damage == "truncated":
        data = data[:len(data) // 2]
    else:
        data[100] ^= 0xFF       # 中身だけが変わり、CRC が合わなくなる
    src.write_bytes(data)
    out.write_bytes(b"old")
    with pytest.raises(SystemExit, match="jpsynth addresses: zip が壊れています"):
        main(["addresses", "update", "--source", str(src), "--out", str(out)])
    assert out.read_bytes() == b"old"


def test_update_cli_reports_interrupted_download(tmp_path, monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            raise http.client.IncompleteRead(b"PK", 100)

    monkeypatch.setattr(addresses.urllib.request, "urlopen", lambda *a, **kw: Response())
    out = tmp_path / "a.tsv.gz"
    out.write_bytes(b"old")
    with pytest.raises(SystemExit, match="ダウンロードが途中で切れました"):
        main(["addresses", "update", "--out", str(out)])
    assert out.read_bytes() == b"old"


def test_update_keeps_old_table_on_bad_source(tmp_path):
    out = tmp_path / "a.tsv.gz"
    out.write_bytes(b"old")
    with pytest.raises(ValueError, match="途中で切れて"):
        addresses.update(write_ken_all(tmp_path / "few.zip"), out)
    with pytest.raises(ValueError, match="列の数"):
        addresses.update(write_ken_all(tmp_path / "cols.zip", [r[:9] for r in KEN_ALL]), out)
    with pytest.raises(ValueError, match="UTF-8"):
        addresses.update(write_ken_all(tmp_path / "sjis.zip", encoding="cp932"), out)
    assert out.read_bytes() == b"old"
    with pytest.raises(ValueError, match="読めません"):
        load_towns(str(out))


def test_addresses_cli(tmp_path, capsys):
    main(["addresses", "info"])
    out = capsys.readouterr().out
    assert "日本郵便" in out and str(len(load_towns())) in out
    with pytest.raises(SystemExit):
        main(["addresses", "update", "--source", str(tmp_path / "missing.zip"), "--out", str(tmp_path / "x.gz")])
