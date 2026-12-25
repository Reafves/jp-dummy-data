"""汎用版: 姓名・住所・電話・メールと、桁数を指定した乱数の列を持つ、1 人 1 行の合成データ。

重複や表記ゆれを含むデータ（generator.py）とは別のもので、そちらの出力には影響しない。

- 姓は人口の多い順の上位 400、名は男女それぞれよく使われる 400。漢字とカナの組で持つ
- 指定した割合で外国人を混ぜられる。氏名は漢字かローマ字（people_foreign.py）
- 住所の町域までは日本郵便の郵便番号データの実在の地名（郵便番号も対応する）。番地と建物名は乱数
- 電話番号の範囲は自由に指定できる。既定は国内で割り当てられない 000 で始まる番号
- 口座番号・カード番号などは「名前:桁数」で好きなだけ列を足せる

列ごとに独立した乱数の流れを使うので、列を足したり電話番号の範囲を変えたりしても、ほかの列の値は変わらない。
"""
from __future__ import annotations

import csv
import random
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cache
from importlib import resources
from itertools import accumulate
from pathlib import Path
from typing import Iterable

from .addresses import load_towns
from .people_foreign import NATIONALITIES, parse_mix, pick_name

PEOPLE_FIELDS = [
    "id", "last_name_kanji", "first_name_kanji", "last_name_kana", "first_name_kana", "birth_date", "sex",
    "nationality", "postal_code", "prefecture", "city", "town", "street", "building", "address_kanji", "address_kana",
    "phone", "email",
]
DEFAULT_PHONE_RANGE = "000-0000-0000:000-9999-9999"
_BUILDINGS = ("ハイツ", "コーポ", "メゾン", "レジデンス", "パレス", "グランド", "サンライズ", "グリーンヒル")


# ---------------------------------------------------------------- 名前の表

def _resource(name: str) -> bytes:
    return resources.files("jpsynth").joinpath("resources", name).read_bytes()


@cache
def name_table(kind: str) -> tuple[tuple[str, str], ...]:
    """(漢字, カナ) の表。kind は surnames / given_male / given_female。"""
    return tuple(tuple(line.split()) for line in _resource(f"{kind}.txt").decode().splitlines())


# ---------------------------------------------------------------- 電話番号の範囲

@dataclass(frozen=True)
class PhoneRange:
    start: int
    end: int                    # この番号も含む
    groups: tuple[int, ...]     # ハイフンで区切る桁数。(11,) なら区切らない

    @property
    def size(self) -> int:
        return self.end - self.start + 1

    def format(self, n: int) -> str:
        digits, out = str(n).zfill(sum(self.groups)), []
        for g in self.groups:
            out.append(digits[:g])
            digits = digits[g:]
        return "-".join(out)


def parse_phone_range(text: str) -> PhoneRange:
    """「開始:終了」または末尾を x にした「090-1234-xxxx」を読む。区切り方は開始の番号の書き方に合わせる。"""
    s = unicodedata.normalize("NFKC", text).strip().lower()
    first, sep, last = s.partition(":")
    if not sep:
        if not re.fullmatch(r"[\d-]*[x-]*", first):
            raise ValueError(f"x は番号の末尾にだけ使えます: {text}")
        first, last = first.replace("x", "0"), first.replace("x", "9")
    if not all(re.fullmatch(r"\d+(-\d+)*", p.strip()) for p in (first, last)):
        raise ValueError(f"電話番号の範囲を読めません（例: 000-1234-0000:000-1234-9999、000-1234-xxxx）: {text}")
    groups = tuple(len(g) for g in first.strip().split("-"))
    a, b = (re.sub(r"\D", "", p) for p in (first, last))
    if len(a) != len(b) or len(a) not in (10, 11) or a[0] != "0" or b[0] != "0":
        raise ValueError(f"電話番号は 0 で始まる 10 桁か 11 桁で、開始と終了の桁数をそろえてください: {text}")
    if a > b:
        raise ValueError(f"開始の番号が終了より大きくなっています: {text}")
    return PhoneRange(int(a), int(b), groups)


def _phones(ranges: list[PhoneRange], n: int, rng: random.Random, allow_duplicates: bool) -> list[str]:
    ordered = sorted(ranges, key=lambda r: (sum(r.groups), r.start))
    for x, y in zip(ordered, ordered[1:]):
        if sum(x.groups) == sum(y.groups) and y.start <= x.end:
            raise ValueError(f"電話番号の範囲が重なっています: {x.format(x.start)}〜 と {y.format(y.start)}〜")
    total = sum(r.size for r in ranges)
    if n <= total:
        picks = rng.sample(range(total), n)
    elif allow_duplicates:
        picks = [rng.randrange(total) for _ in range(n)]
    else:
        raise ValueError(f"電話番号の範囲には {total} 個しかなく、{n} 人に足りません"
                         "（範囲を広げるか、--allow-duplicate-phones で重複を許してください）")
    out = []
    for i in picks:
        for r in ranges:
            if i < r.size:
                out.append(r.format(r.start + i))
                break
            i -= r.size
    return out


# ---------------------------------------------------------------- 桁数を指定した乱数

@dataclass(frozen=True)
class DigitColumn:
    name: str
    length: int
    allow_valid: bool = False   # True なら検査数字の確認をせず、完全な乱数にする


def parse_digit_column(text: str) -> DigitColumn:
    """「名前:桁数」または「名前:桁数:any」。"""
    m = re.fullmatch(r"([^:]+):(\d+)(:any)?", unicodedata.normalize("NFKC", text).strip())
    if not m or not 1 <= int(m[2]) <= 64:
        raise ValueError(f"「名前:桁数」（1〜64 桁）で指定してください（例: 口座番号:7）: {text}")
    return DigitColumn(m[1].strip(), int(m[2]), bool(m[3]))


def passes_luhn(digits: str) -> bool:
    total = 0
    for i, c in enumerate(reversed(digits)):
        d = int(c) * (2 if i % 2 else 1)
        total += d - 9 if d > 9 else d
    return total % 10 == 0


def passes_my_number(digits: str) -> bool:
    """個人番号（12 桁）の検査用数字が合っているか（番号法の総務省令の計算式）。"""
    total = sum(int(c) * (n + 1 if n <= 6 else n - 5) for n, c in enumerate(reversed(digits[:11]), 1))
    check = 11 - total % 11 if total % 11 > 1 else 0
    return check == int(digits[11])


def could_be_real(digits: str) -> bool:
    """実在するカード番号（13〜19 桁）・個人番号（12 桁）として、検査数字が通ってしまうか。"""
    if len(digits) == 12:
        return passes_my_number(digits)
    return 13 <= len(digits) <= 19 and passes_luhn(digits)


def random_digits(length: int, n: int, rng: random.Random, allow_valid: bool = False) -> list[str]:
    """length 桁の数字列を n 個。先頭の 0 も残す。組み合わせが足りるかぎり重複しない。

    既定では、カード番号・個人番号の検査数字が通る値を避ける（偶然に実在の番号になるのを防ぐ）。
    """
    space = 10 ** length
    if length <= 11:            # 検査数字を見ない桁数
        picks = rng.sample(range(space), n) if n <= space else [rng.randrange(space) for _ in range(n)]
        return [str(p).zfill(length) for p in picks]
    out: dict[str, None] = {}
    while len(out) < n:
        s = str(rng.randrange(space)).zfill(length)
        if allow_valid or not could_be_real(s):
            out[s] = None
    return list(out)


# ---------------------------------------------------------------- メール

_ROMAJI = {
    "ア": "a", "イ": "i", "ウ": "u", "エ": "e", "オ": "o", "カ": "ka", "キ": "ki", "ク": "ku", "ケ": "ke", "コ": "ko",
    "サ": "sa", "シ": "shi", "ス": "su", "セ": "se", "ソ": "so", "タ": "ta", "チ": "chi", "ツ": "tsu", "テ": "te",
    "ト": "to", "ナ": "na", "ニ": "ni", "ヌ": "nu", "ネ": "ne", "ノ": "no", "ハ": "ha", "ヒ": "hi", "フ": "fu",
    "ヘ": "he", "ホ": "ho", "マ": "ma", "ミ": "mi", "ム": "mu", "メ": "me", "モ": "mo", "ヤ": "ya", "ユ": "yu",
    "ヨ": "yo", "ラ": "ra", "リ": "ri", "ル": "ru", "レ": "re", "ロ": "ro", "ワ": "wa", "ヲ": "o", "ン": "n",
    "ガ": "ga", "ギ": "gi", "グ": "gu", "ゲ": "ge", "ゴ": "go", "ザ": "za", "ジ": "ji", "ズ": "zu", "ゼ": "ze",
    "ゾ": "zo", "ダ": "da", "ヂ": "ji", "ヅ": "zu", "デ": "de", "ド": "do", "バ": "ba", "ビ": "bi", "ブ": "bu",
    "ベ": "be", "ボ": "bo", "パ": "pa", "ピ": "pi", "プ": "pu", "ペ": "pe", "ポ": "po",
}
_SMALL_Y = {"ャ": "a", "ュ": "u", "ョ": "o"}


def romaji(kana: str) -> str:
    """カナをヘボン式に近いローマ字にする。長音は書いてあるとおり（サトウ → satou）。"""
    out, double = "", False
    for c in kana:
        if c in _SMALL_Y and out.endswith("i"):
            out = out[:-1] + ("" if out.endswith(("shi", "chi", "ji")) else "y") + _SMALL_Y[c]
        elif c == "ッ":
            double = True
        elif c != "ー":
            r = _ROMAJI[c]
            out += ("t" if r.startswith("ch") else r[0]) * double + r
            double = False
    return out


def parse_email_domain(text: str) -> str:
    d = text.strip().lstrip("@").lower()
    if not re.fullmatch(r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]", d):
        raise ValueError(f"メールのドメインを読めません（例: example.com）: {text}")
    return d


def is_reserved_domain(domain: str) -> bool:
    """文書や試験のために予約され、実在の宛先にならないドメインか（RFC 2606）。"""
    return bool(re.search(r"(^|\.)(example\.(com|net|org)|example|test|invalid)$", domain))


def _email(last: str, first: str, birth: date, domain: str, rng: random.Random, used: set[str]) -> str:
    base = rng.choice((f"{first}.{last}", f"{last}.{first}", f"{first[0]}.{last}", f"{last}{birth.year}",
                       f"{first}{birth:%m%d}", f"{last}_{first}"))
    local, n = base, 1
    while local in used:
        n += rng.randint(1, 9)
        local = f"{base}{'' if base[-1].isalpha() else '_'}{n}"
    used.add(local)
    return f"{local}@{domain}"


# ---------------------------------------------------------------- 生成

@dataclass
class PeopleConfig:
    count: int = 1000
    seed: int = 42
    phone_ranges: list[str] = field(default_factory=lambda: [DEFAULT_PHONE_RANGE])
    allow_duplicate_phones: bool = False
    email_domain: str = "example.com"
    digit_columns: list[str] = field(default_factory=list)      # 「名前:桁数」
    uniform_surnames: bool = False      # True なら 400 の姓を同じ割合で使う（組み合わせが増える）
    foreign_rate: float = 0.0           # 外国人の割合（0〜1）
    foreign_mix: str = ""               # 国・地域の比「CN=5,VN=3」。空なら在留外国人統計の人数の比
    foreign_kanji_rate: float = 0.7     # 中国・台湾・韓国の人のうち、氏名の欄が漢字の割合。残りはローマ字
    address_file: str | None = None     # 住所の表。None なら同梱の表（作り方は addresses.py）
    birth_from: date = date(1940, 1, 1)
    birth_to: date = date(2008, 12, 31)
    p_building: float = 0.4


def people_fields(cfg: PeopleConfig) -> list[str]:
    names = PEOPLE_FIELDS + [parse_digit_column(c).name for c in cfg.digit_columns]
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        raise ValueError(f"列の名前が重なっています: {', '.join(sorted(dup))}")
    return names


def generate_people(cfg: PeopleConfig | None = None) -> list[dict[str, str]]:
    cfg = cfg or PeopleConfig()
    if cfg.count < 0:
        raise ValueError("人数は 0 以上にしてください")
    if cfg.birth_from > cfg.birth_to:
        raise ValueError("生年月日の範囲が逆になっています")
    if not 0 <= cfg.foreign_rate <= 1 or not 0 <= cfg.foreign_kanji_rate <= 1:
        raise ValueError("外国人の割合と漢字の割合は 0〜1 で指定してください")
    mix = parse_mix(cfg.foreign_mix) if cfg.foreign_mix else {c: float(n) for c, (_, n) in NATIONALITIES.items()}
    people_fields(cfg)      # 列の名前を先に確かめる
    domain = parse_email_domain(cfg.email_domain)
    n = cfg.count

    def stream(name: str) -> random.Random:
        return random.Random(f"{cfg.seed}:{name}")

    phones = _phones([parse_phone_range(r) for r in cfg.phone_ranges], n, stream("phone"), cfg.allow_duplicate_phones)
    digit_values = {}
    for c in map(parse_digit_column, cfg.digit_columns):
        digit_values[c.name] = random_digits(c.length, n, stream(f"digits:{c.name}"), c.allow_valid)

    surnames, towns = name_table("surnames"), load_towns(cfg.address_file)
    # 姓の人数は順位でおおよそ近似できる（1 位を 1 とすると、100 位で約 0.1、400 位で約 0.03）
    weights = list(accumulate(1.0 if cfg.uniform_surnames else 1 / (rank + 10) for rank in range(1, len(surnames) + 1)))
    r_name, r_birth, r_addr, r_mail = stream("name"), stream("birth"), stream("address"), stream("email")
    r_foreign = stream("foreign")
    days = (cfg.birth_to - cfg.birth_from).days
    used_mail: set[str] = set()
    out = []
    for i in range(n):
        last, last_kana = r_name.choices(surnames, cum_weights=weights)[0]
        sex = r_name.choice("MF")
        first, first_kana = r_name.choice(name_table("given_male" if sex == "M" else "given_female"))
        last_roman, first_roman, nationality = romaji(last_kana), romaji(first_kana), "JP"
        if cfg.foreign_rate:
            # 毎回同じ数の乱数を使い、割合を変えても、外国人になる人以外の値が変わらないようにする
            is_foreign, use_kanji = r_foreign.random() < cfg.foreign_rate, r_foreign.random() < cfg.foreign_kanji_rate
            code = r_foreign.choices(list(mix), weights=list(mix.values()))[0]
            f_last, f_first = pick_name(code, sex, r_foreign)
            if is_foreign:
                nationality = code
                kanji = use_kanji and f_last.kanji
                last, first = (f_last.kanji, f_first.kanji) if kanji else (f_last.roman, f_first.roman)
                last_kana, first_kana = f_last.kana, f_first.kana
                last_roman, first_roman = (re.sub(r"[^a-z]", "", p.roman.lower()) for p in (f_last, f_first))
        birth = cfg.birth_from + timedelta(days=r_birth.randint(0, days))
        t = r_addr.choice(towns)
        street = f"{r_addr.randint(1, 40)}-{r_addr.randint(1, 30)}"
        if t.chome_from:
            street = f"{r_addr.randint(t.chome_from, t.chome_to)}丁目{street}"
        building = ""
        if r_addr.random() < cfg.p_building:
            building = (f"{r_addr.choice(_BUILDINGS)}{r_addr.choice(surnames)[0]}"
                        f"{r_addr.randint(1, 9)}{r_addr.randint(1, 12):02d}号室")
        out.append({
            "id": f"P{i + 1:07d}",
            "last_name_kanji": last, "first_name_kanji": first,
            "last_name_kana": last_kana, "first_name_kana": first_kana,
            "birth_date": birth.isoformat(), "sex": sex, "nationality": nationality,
            "postal_code": f"{t.postal[:3]}-{t.postal[3:]}", "prefecture": t.prefecture, "city": t.city,
            "town": t.town, "street": street, "building": building,
            "address_kanji": f"{t.prefecture}{t.city}{t.town}{street}" + (f" {building}" if building else ""),
            "address_kana": f"{t.prefecture_kana}{t.city_kana}{t.town_kana}",
            "phone": phones[i],
            "email": _email(last_roman, first_roman, birth, domain, r_mail, used_mail),
            **{name: values[i] for name, values in digit_values.items()},
        })
    return out


def write_people(rows: Iterable[dict[str, str]], path: str | Path, fields: list[str]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return path
