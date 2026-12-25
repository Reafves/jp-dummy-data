"""日本の個人データを模した合成データ生成器。

出力は3つのテーブルに分ける。正解ラベルが入力に紛れ込まないようにするため。

- records.csv : レコード本体（正解ラベルなし）
- truth.csv   : record_id → person_id の正解と、そのレコードに加えた変化・ノイズの記録
- persons.csv : 人物のメタ情報（世帯、続柄、双子・同姓同名の元など）

難例として、家族（同住所・同固定電話・同姓）、双子（同生年月日）、同姓同名（別世帯）、
シェアハウス（同住所・別姓の他人）、同じ住所に後から入った同姓の別世帯、外国人（ローマ字・カナ氏名、
漢字圏の漢字氏名、夫婦別姓、通名）を意図的に作る。同一人物の側には、引越し・改姓・携帯変更・勤務先変更（状態の変化）と、
カナ誤り・異体字・生年月日誤り・書式ゆれ・欠損、外国人の氏名の順序・ミドルネーム・カナ表記のゆれ
（入力ノイズ）を加える。

確率の初期値は、次の前提（一般的な傾向）にもとづく。
- 固定電話は減っており、主に年配の世帯にある
- 生年月日は本人確認書類で確認されることが多く、誤りは少ない
- 本人が自分の氏名を入力するので、カナの誤入力は少ない（異体字を常用漢字で入力するゆれはある）
- 改姓は結婚に伴うことが多く、住所の変更を伴うことが多い
"""
from __future__ import annotations

import csv
import hashlib
import math
import random
from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import accumulate
from pathlib import Path

from faker.providers.address.ja_JP import Provider as _AddressData
from faker.providers.company.ja_JP import Provider as _CompanyData

from . import names_foreign, names_ja, noise
from .stats_ja import marriage_cdf, move_probability

SYNTHETIC_PREFIX = "000"   # 国内で割り当てられない番号帯。実在の番号と衝突しない

RECORD_FIELDS = [
    "record_id", "recorded_at",
    "last_name_kanji", "first_name_kanji", "last_name_kana", "first_name_kana",
    "birth_date", "sex", "postal_code", "address_kanji", "address_kana",
    "phone", "employer_name", "employer_phone",
]
TRUTH_FIELDS = ["record_id", "person_id", "perturbations"]
PERSON_FIELDS = ["person_id", "household_id", "role", "nationality", "twin_of", "homonym_of", "prev_household",
                 "building_id"]

_KANJI_CHOME = "〇一二三四五六七八九"


@dataclass
class SynthConfig:
    n_households: int = 1000
    seed: int = 42
    start: date = date(2005, 1, 1)
    end: date = date(2026, 12, 1)

    # 世帯構成
    p_single: float = 0.35
    p_couple: float = 0.20          # 残りは子どものいる世帯
    p_twins: float = 0.05           # 子ども2人以上の世帯のうち
    p_apartment: float = 0.45
    # 固定電話を持つ確率を、世帯主の生年で変える: (この年より前に生まれた, 確率) を順に見る
    landline_by_birth_year: tuple[tuple[int, float], ...] = ((1960, 0.75), (1975, 0.4), (10000, 0.1))
    p_mobile: float = 0.97
    # 特殊な世帯（世帯数に対する割合）
    p_foreign_household: float = 0.04   # 外国人の世帯
    p_intl_marriage: float = 0.03       # 夫婦世帯のうち、配偶者が外国籍で別姓
    p_sharehouse: float = 0.03          # 他人どうしが同じ住所（シェアハウス・寮）
    p_successor: float = 0.02           # 既存世帯と同じ住所に後から入る同姓の別世帯
    p_employer: float = 0.45
    p_employer_phone: float = 0.6

    # 1人あたりの追加レコード数（ポアソン分布の平均）
    mean_extra_records: float = 1.2

    # 状態の変化（以後のレコードに引き継がれる）
    p_move: float = 0.30
    p_surname_change: float = 0.10  # 20歳以上の日本人女性のみ
    p_move_on_surname_change: float = 0.8  # 改姓と同時に引越す確率
    # 改姓（結婚）のとき、同じ姓の配偶者の住所に移る確率（配偶者も顧客として登録される）。
    # 0 なら従来どおり無関係な住所に引越す（v0.2 までのデータと同じ乱数の流れ）
    p_join_spouse: float = 0.0
    p_mukoyoshi: float = 0.05       # 生活の出来事を有効にしたとき、男性の改姓（婿入り）の起きやすさ（女性に対する比）
    # 時間の流れ（v0.4）。True のとき:
    # - 引越しは、レコードの間の年数と年齢から決める（国勢調査 2020 の「5年前の常住地が現住所以外」の割合）
    # - 改姓（結婚）は、未婚の人が初婚年齢の分布（人口動態統計 平成21年）に沿って起こす。既婚者は離婚・再婚で少し
    # - 同じ住所に後から入る同姓の別世帯は、前の世帯が出た後に入る（前の世帯はその日以降は別の住所）
    timeline: bool = False
    # 古いデータらしい住所（v0.5）。True のとき:
    # - 市町村合併: 一部の市区町村は、ある日より前は旧名（〜郡〜町）で登録され、その後も一部は旧名のまま書かれる
    # - 書き方の乱れ: 「番地の」、漢数字、都道府県の省略、「大字」、ケ/ヶ/が、「8の22の19」
    # - 郵便番号と住所の食い違い: 1桁の誤り、引越し前の郵便番号のまま
    legacy_addresses: bool = False
    p_merged_city: float = 0.15         # 合併でできた市区町村の割合
    p_old_name_after_merger: float = 0.2
    p_legacy_format: float = 0.3
    p_postal_mismatch: float = 0.05
    p_new_mobile: float = 0.20
    p_employer_change: float = 0.20
    # 住所の種類を増やす（v0.6）。True のとき:
    # - 番地の形: 「3丁目5番2号」だけでなく、丁目のない「12番3号」、地番の「大字〇〇1234番地5」「1234番地」
    # - 同じ建物の別の部屋に住む別の世帯（集合住宅の隣人）
    # - 建物名は残して部屋番号だけ省いた書き方
    # - 勤務先の住所（会社名入り）で登録されたレコード。会社の一部は事業所の個別郵便番号を持つ
    address_variety: bool = False
    p_style_ban_gou: float = 0.15       # 丁目のない住居表示（12番3号）
    p_style_chiban: float = 0.20        # 地番（1234番地5）
    p_chiban_branch: float = 0.6        # 地番に枝番（「5」）がある
    p_same_building: float = 0.3        # 集合住宅の新しい住所が、既存の建物の別の部屋になる
    p_drop_room: float = 0.08           # 建物名は残して部屋番号だけ省く（レコードごと）
    p_jigyosyo_code: float = 0.3        # 会社が事業所の個別郵便番号を持つ
    p_office_address: float = 0.05     # 勤務先のある人のレコードが、勤務先の住所で登録される

    # 入力ノイズ（そのレコードだけ）
    p_kana_typo: float = 0.01        # 本人入力なので少ない
    p_kana_format: float = 0.15
    p_kanji_variant: float = 0.08
    p_dob_typo: float = 0.005        # 本人確認書類で確認されるので少ない
    p_sex_typo: float = 0.005
    p_phone_format: float = 0.5
    p_address_format: float = 0.4
    p_company_format: float = 0.3
    p_missing: float = 0.12
    # 外国人の氏名のゆれ
    p_name_order: float = 0.15       # 姓と名が逆の欄に入る
    p_middle_drop: float = 0.15      # ミドルネームが省かれる
    p_foreign_kana: float = 0.2      # カナ表記のゆれ（ヴ/ブ など）
    p_kana_reading: float = 0.3      # 漢字圏の氏名で、カナが日本語の音読みになる（金 キム → キン）
    p_alias: float = 0.3             # 韓国・朝鮮籍の人が日本式の通名を持つ
    p_use_alias: float = 0.4         # 通名を持つ人のレコードが通名で登録されている
    # 別人の難例: 人数に対して追加で作る同姓同名の割合
    homonym_rate: float = 0.01
    # 同姓同名の別人を、姓・名のよくある度とその年の出生数に比例して作る（False なら全員から一様に選ぶ）
    homonym_by_frequency: bool = True
    # 名を生まれた年代に合った流行から選ぶ（古い世代ほど特定の名に集中する）
    era_given_names: bool = True
    # 姓・名の頻度の偏り（Zipf の指数）
    zipf_s: float = 1.0
    # 住所カナを SudachiPy で生成する（未インストールなら空欄）
    address_kana: bool = True


@dataclass(frozen=True)
class Address:
    pref: str
    city: str
    town: str
    chome: int
    ban: int
    gou: int
    building: str | None
    room: int | None
    # 番地の形: "chome"（3丁目5番2号）/ "ban_gou"（12番3号）/ "chiban"（大字〇〇1234番地5。gou=0 は枝番なし）
    style: str = "chome"

    def town_text(self, oaza: bool = True) -> str:
        return f"大字{self.town}" if self.style == "chiban" and oaza else self.town

    def numbers(self, fmt: str = "kanji") -> str:
        """番地の部分。fmt: kanji / hyphen / kanji_chome / banchi_no / short_no / kanji_all"""
        c, b, g = self.chome, self.ban, self.gou
        if self.style == "chiban":
            if fmt == "hyphen":
                return f"{b}-{g}" if g else f"{b}"
            if fmt in ("banchi_no", "short_no"):
                return f"{b}番地の{g}" if g else f"{b}番地"
            return f"{b}番地{g}" if g else f"{b}番地"    # 地番は桁が大きいので漢数字にしない
        if self.style == "ban_gou":
            return {"hyphen": f"{b}-{g}", "banchi_no": f"{b}番地の{g}", "short_no": f"{b}の{g}",
                    "kanji_all": f"{_kanji_number(b)}番{_kanji_number(g)}号"}.get(fmt, f"{b}番{g}号")
        return {"hyphen": f"{c}-{b}-{g}", "kanji_chome": f"{_KANJI_CHOME[c]}丁目{b}番{g}号",
                "banchi_no": f"{c}丁目{b}番地の{g}", "short_no": f"{c}の{b}の{g}",
                "kanji_all": f"{_kanji_number(c)}丁目{_kanji_number(b)}番{_kanji_number(g)}号"}.get(fmt, f"{c}丁目{b}番{g}号")

    def building_text(self) -> str:
        if not self.building:
            return ""
        return f" {self.building}{self.room}" if self.room else f" {self.building}"

    def kanji(self, fmt: str = "kanji") -> str:
        return f"{self.pref}{self.city}{self.town_text(fmt != 'hyphen')}{self.numbers(fmt)}{self.building_text()}"

    def postal_code(self) -> str:
        """同じ市区町村・町域なら同じ番号になるように、ハッシュから決める（実在の対応ではない）。"""
        city = int(hashlib.md5(f"{self.pref}{self.city}".encode()).hexdigest(), 16) % 1000
        town = int(hashlib.md5(f"{self.pref}{self.city}{self.town}".encode()).hexdigest(), 16) % 10000
        return f"{city:03d}-{town:04d}"


@dataclass
class Person:
    person_id: str
    household_id: str
    role: str
    last_kanji: str
    last_kana: str
    first_kanji: str
    first_kana: str
    sex: str
    dob: date
    address: Address
    landline: str | None
    mobile: str | None
    employer: tuple[str, str | None] | None  # (会社名, 会社電話)
    nationality: str = "JP"
    twin_of: str | None = None
    homonym_of: str | None = None
    prev_household: str | None = None
    alias: tuple[str, str, str, str] | None = None  # 通名（姓漢字, 姓カナ, 名漢字, 名カナ）
    # 時間の流れ（SynthConfig.timeline）でだけ使う
    leave_at: date | None = None           # この日以降は、元の住所から別の住所に移っている
    arrive_at: date | None = None          # この日以降は arrive_address に住む
    arrive_address: "Address | None" = None
    married: bool = False


class _KanaReader:
    """SudachiPy（Apache-2.0）で地名の読みを得る。使えなければ None を返す。"""

    def __init__(self, enabled: bool) -> None:
        self._tok = None
        self._cache: dict[str, str] = {}
        if not enabled:
            return
        try:
            from sudachipy import Dictionary

            d = Dictionary()
            self._tok = d.tokenizer() if hasattr(d, "tokenizer") else d.create()
        except Exception:  # 未インストール・辞書なし
            self._tok = None

    def read(self, text: str) -> str | None:
        if self._tok is None:
            return None
        if text not in self._cache:
            self._cache[text] = "".join(m.reading_form() for m in self._tok.tokenize(text))
        return self._cache[text]


class _Generator:
    def __init__(self, cfg: SynthConfig) -> None:
        self.cfg = cfg
        self.rng = random.Random(cfg.seed)
        self.kana = _KanaReader(cfg.address_kana)
        self._used_phones: set[str] = set()
        self._addresses_used: list[Address] = []
        self._buildings: list[Address] = []                       # 集合住宅（address_variety）
        self._rooms: dict[Address, set[int]] = {}                  # 建物（部屋なし）→ 使った部屋番号
        self._offices: dict[str, tuple[Address, str | None]] = {}  # 会社名 → (所在地, 事業所の個別郵便番号)
        self._jigyosyo: dict[str, str] = {}                        # 個別郵便番号 → 会社名
        self._surnames = self._zipf(names_ja.SURNAMES)
        self._male = self._zipf(names_ja.MALE_GIVEN)
        self._female = self._zipf(names_ja.FEMALE_GIVEN)
        self._given_era = {
            (sex, era): self._zipf(items, names_ja.GIVEN_ERA_ZIPF[era])
            for sex in "MF" for era, items in names_ja.given_by_era(sex).items()
        }
        self._regions = list(names_foreign.REGION_WEIGHTS)
        self._region_w = list(names_foreign.REGION_WEIGHTS.values())
        self.persons: list[Person] = []
        self._companies = [self._new_company() for _ in range(max(30, cfg.n_households // 5))]

    # ------------------------------------------------------------ 基本部品

    def _zipf(self, items: list[tuple[str, str]], s: float | None = None):
        s = self.cfg.zipf_s if s is None else s
        cum = list(accumulate(1.0 / (i + 1) ** s for i in range(len(items))))
        return items, cum

    @staticmethod
    def _share(table, item) -> float:
        """Zipf の表での、item の出現確率。"""
        items, cum = table
        i = items.index(item)
        return (cum[i] - (cum[i - 1] if i else 0.0)) / cum[-1]

    def _pick(self, table) -> tuple[str, str]:
        items, cum = table
        return self.rng.choices(items, cum_weights=cum, k=1)[0]

    def _date_between(self, a: date, b: date) -> date:
        return a + timedelta(days=self.rng.randint(0, max(0, (b - a).days)))

    def _poisson(self, lam: float) -> int:
        limit, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= self.rng.random()
            if p <= limit:
                return k
            k += 1

    def _new_phone(self, mobile: bool) -> str:
        while True:
            if mobile:
                digits = f"{SYNTHETIC_PREFIX}{self.rng.randint(1, 4)}{self.rng.randint(0, 9_999_999):07d}"
            else:
                digits = f"{SYNTHETIC_PREFIX}{self.rng.randint(5, 9)}{self.rng.randint(0, 999_999):06d}"
            if digits not in self._used_phones:
                self._used_phones.add(digits)
                return digits

    def _new_address(self, apartment: bool | None = None) -> Address:
        r = self.rng
        apt = r.random() < self.cfg.p_apartment if apartment is None else apartment
        if self.cfg.address_variety:
            return self._new_address_v06(apt)
        return Address(
            pref=r.choice(_AddressData.prefectures),
            city=r.choice(_AddressData.cities),
            town=r.choice(_AddressData.towns),
            chome=r.randint(1, 9),
            ban=r.randint(1, 30),
            gou=r.randint(1, 25),
            building=(r.choice(_AddressData.towns) + r.choice(_AddressData.building_names)) if apt else None,
            room=(r.randint(1, 12) * 100 + r.randint(1, 10)) if apt else None,
        )

    def _new_address_v06(self, apt: bool) -> Address:
        r, cfg = self.rng, self.cfg
        if apt and self._buildings and r.random() < cfg.p_same_building:
            src = r.choice(self._buildings)          # 同じ建物の別の部屋
            return replace(src, room=self._new_room(replace(src, room=None)))
        v = r.random()
        if v < cfg.p_style_chiban:
            style, chome, ban = "chiban", 0, r.randint(1, 3000)
            gou = r.randint(1, 20) if r.random() < cfg.p_chiban_branch else 0
        elif v < cfg.p_style_chiban + cfg.p_style_ban_gou:
            style, chome, ban, gou = "ban_gou", 0, r.randint(1, 60), r.randint(1, 30)
        else:
            style, chome, ban, gou = "chome", r.randint(1, 9), r.randint(1, 30), r.randint(1, 25)
        towns = _AddressData.towns
        a = Address(pref=r.choice(_AddressData.prefectures), city=r.choice(_AddressData.cities),
                    town=r.choice(towns), chome=chome, ban=ban, gou=gou,
                    building=(r.choice(towns) + r.choice(_AddressData.building_names)) if apt else None,
                    room=None, style=style)
        if not apt:
            return a
        a = replace(a, room=self._new_room(a))
        self._buildings.append(a)
        return a

    def _new_room(self, building: Address) -> int:
        used = self._rooms.setdefault(building, set())
        while True:
            room = self.rng.randint(1, 12) * 100 + self.rng.randint(1, 10)
            if room not in used or len(used) >= 120:
                used.add(room)
                return room

    def _new_company(self) -> tuple[str, str | None]:
        r = self.rng
        surname = self._pick(self._surnames)[0]
        category = r.choice(_CompanyData.company_categories)
        legal = r.choice(_CompanyData.company_prefixes)
        name = f"{legal}{surname}{category}" if r.random() < 0.5 else f"{surname}{category}{legal}"
        phone = self._new_phone(mobile=False) if r.random() < self.cfg.p_employer_phone else None
        if self.cfg.address_variety and name not in self._offices:
            office = replace(self._new_address(apartment=False), building=r.choice(_AddressData.towns) + "ビル")
            code = None
            if r.random() < self.cfg.p_jigyosyo_code:
                head = office.postal_code()[:3]
                for _ in range(50):
                    c = f"{head}-{r.randint(8000, 9999)}"   # 実際の個別番号も 8xxx・9xxx が多い
                    if c not in self._jigyosyo:
                        code = c
                        self._jigyosyo[c] = name
                        break
            self._offices[name] = (office, code)
        return name, phone

    def _employer(self) -> tuple[str, str | None] | None:
        return self.rng.choice(self._companies) if self.rng.random() < self.cfg.p_employer else None

    def _landline_for(self, dob: date) -> str | None:
        for year, p in self.cfg.landline_by_birth_year:
            if dob.year < year:
                return self._new_phone(False) if self.rng.random() < p else None
        return None

    def _region(self) -> str:
        return self.rng.choices(self._regions, weights=self._region_w, k=1)[0]

    def _surname(self, nationality: str = "JP") -> tuple[str, str]:
        if nationality == "JP":
            return self._pick(self._surnames)
        return self.rng.choice(names_foreign.FOREIGN_NAMES[nationality][0])

    def _given_table(self, sex: str, dob: date | None):
        if self.cfg.era_given_names and dob is not None:
            return self._given_era[(sex, names_ja.era_of_year(dob.year))]
        return self._male if sex == "M" else self._female

    def _given(self, sex: str, avoid: set[str] = frozenset(), nationality: str = "JP",
               dob: date | None = None) -> tuple[str, str]:
        if nationality != "JP":
            _, male, female = names_foreign.FOREIGN_NAMES[nationality]
            return self.rng.choice(male if sex == "M" else female)
        table = self._given_table(sex, dob)
        for _ in range(20):
            g = self._pick(table)
            if g[0] not in avoid:
                return g
        return g

    # ------------------------------------------------------------ 人物・世帯

    def _person(self, hid: str, role: str, surname, sex: str, dob: date, addr: Address,
                landline: str | None, avoid_given: set[str] = frozenset(), nationality: str = "JP") -> Person:
        given = self._given(sex, avoid_given, nationality, dob)
        p = Person(
            person_id=f"P{len(self.persons) + 1:07d}", household_id=hid, role=role,
            last_kanji=surname[0], last_kana=surname[1], first_kanji=given[0], first_kana=given[1],
            sex=sex, dob=dob, address=addr, landline=landline,
            mobile=self._new_phone(True) if self.rng.random() < self.cfg.p_mobile else None,
            employer=self._employer(), nationality=nationality,
        )
        if nationality == "KR" and self.rng.random() < self.cfg.p_alias:
            sn, gn = self._surname("JP"), self._given(sex, dob=dob)
            p.alias = (sn[0], sn[1], gn[0], gn[1])
        self.persons.append(p)
        return p

    def _household(self, idx: int) -> None:
        r, cfg = self.rng, self.cfg
        hid = f"H{idx:07d}"
        v = r.random()
        if v < cfg.p_sharehouse:
            self._sharehouse(hid)
            return
        if v < cfg.p_sharehouse + cfg.p_successor and self.persons:
            self._successor(hid)
            return
        nat = self._region() if r.random() < cfg.p_foreign_household else "JP"
        addr = self._new_address()
        surname = self._surname(nat)
        u = r.random()
        if u < cfg.p_single:
            sex = r.choice("MF")
            dob = self._date_between(date(1945, 1, 1), date(2004, 12, 31))
            self._person(hid, "single", surname, sex, dob, addr, self._landline_for(dob), nationality=nat)
            return
        husband_dob = self._date_between(date(1945, 1, 1), date(1990, 12, 31))
        wife_dob = husband_dob + timedelta(days=r.randint(-3 * 365, 8 * 365))
        landline = self._landline_for(husband_dob)
        self._person(hid, "head", surname, "M", husband_dob, addr, landline, nationality=nat)
        # 夫婦別姓: 外国人どうしの世帯（地域によって）と、配偶者が外国籍の国際結婚
        wife_nat, wife_surname = nat, surname
        if nat == "JP" and r.random() < cfg.p_intl_marriage:
            wife_nat = self._region()
            wife_surname = self._surname(wife_nat)
        elif nat in ("VN", "NP", "ID", "CN", "KR"):
            wife_surname = self._surname(nat)
        wife = self._person(hid, "spouse", wife_surname, "F", wife_dob, addr, landline, nationality=wife_nat)
        if u < cfg.p_single + cfg.p_couple:
            return
        n_children = r.choice([1, 2, 2, 3])
        names_used: set[str] = set()
        first_child: Person | None = None
        twins = n_children >= 2 and r.random() < cfg.p_twins
        for k in range(n_children):
            is_twin = twins and k == 1 and first_child is not None
            if is_twin:
                dob, sex = first_child.dob, r.choice([first_child.sex, r.choice("MF")])
            else:
                dob, sex = wife.dob + timedelta(days=r.randint(22 * 365, 40 * 365)), r.choice("MF")
            if dob > date(2006, 12, 31):  # 成人の顧客データを想定
                continue
            child = self._person(hid, "child", surname, sex, dob, addr, landline, names_used, nationality=nat)
            names_used.add(child.first_kanji)
            if is_twin:
                child.twin_of = first_child.person_id
            if k == 0:
                first_child = child

    def _sharehouse(self, hid: str) -> None:
        """他人どうしが同じ住所に住む世帯（シェアハウス・寮）。姓はばらばらで、固定電話はない。"""
        r = self.rng
        addr = self._new_address(apartment=True)
        for _ in range(r.randint(2, 4)):
            nat = self._region() if r.random() < 0.5 else "JP"
            self._person(hid, "housemate", self._surname(nat), r.choice("MF"),
                         self._date_between(date(1980, 1, 1), date(2004, 12, 31)), addr, None, nationality=nat)

    def _successor(self, hid: str) -> None:
        """既存の世帯と同じ住所に、後から入った同姓の別世帯（前の住人とは無関係）。"""
        r = self.rng
        prev = r.choice([p for p in self.persons if p.role in ("single", "head") and p.nationality == "JP"])
        surname = (prev.last_kanji, prev.last_kana)
        dob = self._date_between(date(1975, 1, 1), date(2002, 12, 31))
        if r.random() < 0.5:
            p = self._person(hid, "single", surname, r.choice("MF"), dob, prev.address, None)
            p.prev_household = prev.household_id
            self._timed_move_in([p], prev)
            return
        head = self._person(hid, "head", surname, "M", dob, prev.address, None)
        wife = self._person(hid, "spouse", surname, "F", dob + timedelta(days=r.randint(-3 * 365, 5 * 365)),
                            prev.address, None)
        head.prev_household = wife.prev_household = prev.household_id
        self._timed_move_in([head, wife], prev)

    def _timed_move_in(self, newcomers: list[Person], prev: Person) -> None:
        """時間の流れがあるとき: 前の世帯が出た日に、新しい世帯が入る。それより前は、新しい世帯は別の住所にいる。"""
        if not self.cfg.timeline:
            return
        moved = self._date_between(date(2008, 1, 1), date(2022, 12, 31))
        for q in self.persons:
            if q.household_id == prev.household_id:
                q.leave_at = moved
        before = self._new_address()
        for p in newcomers:
            p.arrive_at, p.arrive_address, p.address = moved, p.address, before

    def _homonym_weight(self, p: Person) -> float:
        """偶然の同姓同名が起きやすさ: 姓の割合 × その年代の名の割合 × その年の出生数。"""
        if p.nationality != "JP":
            return 0.0
        try:
            sur = self._share(self._surnames, (p.last_kanji, p.last_kana))
            given = self._share(self._given_table(p.sex, p.dob), (p.first_kanji, p.first_kana))
        except ValueError:  # 通名・改姓などで表にない
            return 0.0
        return sur * given * names_ja.births(p.dob.year)

    def _homonyms(self) -> None:
        """別世帯に、同姓同名（生年月日も同じ、または近い）の別人を作る。"""
        base = [p for p in self.persons if p.role != "homonym"]
        n = round(len(base) * self.cfg.homonym_rate)
        weights = [self._homonym_weight(p) for p in base] if self.cfg.homonym_by_frequency else None
        for i in range(n):
            src = self.rng.choices(base, weights=weights, k=1)[0] if weights else self.rng.choice(base)
            dob = src.dob if self.rng.random() < 0.5 else src.dob + timedelta(days=self.rng.choice([-1, 1]) * self.rng.randint(1, 30))
            hid = f"HX{i + 1:06d}"
            addr = self._new_address()
            p = self._person(hid, "homonym", (src.last_kanji, src.last_kana), src.sex, dob, addr,
                             self._landline_for(dob), nationality=src.nationality)
            p.first_kanji, p.first_kana = src.first_kanji, src.first_kana
            p.homonym_of = src.person_id

    # ------------------------------------------------------------ レコード

    def _address_kana(self, a: Address) -> str | None:
        head = self.kana.read(f"{a.pref}{a.city}{a.town}")
        if head is None:
            return None
        s = f"{head}{a.numbers('hyphen')}"
        if a.building:
            b = self.kana.read(a.building)
            s += f" {b}{a.room or ''}"
        return s

    def _render(self, p: Person, recorded_at: date) -> dict[str, str]:
        r = self.rng
        if p.mobile and (not p.landline or r.random() < 0.75):
            phone = p.mobile
        else:
            phone = p.landline or p.mobile
        emp_name, emp_phone = p.employer if p.employer else (None, None)
        return {
            "recorded_at": recorded_at.isoformat(),
            "last_name_kanji": p.last_kanji, "first_name_kanji": p.first_kanji,
            "last_name_kana": p.last_kana, "first_name_kana": p.first_kana,
            "birth_date": p.dob.isoformat(), "sex": p.sex,
            "postal_code": p.address.postal_code(),
            "address_kanji": p.address.kanji(),
            "address_kana": self._address_kana(p.address) or "",
            "phone": _hyphenate(phone) if phone else "",
            "employer_name": emp_name or "",
            "employer_phone": _hyphenate(emp_phone) if emp_phone else "",
        }

    # ------------------------------------------------------------ 古いデータらしい住所（legacy_addresses）

    def _merger(self, a: Address) -> tuple[str, date] | None:
        """この市区町村が合併でできたなら（旧名, 合併の日）。住所ごとに決まる（乱数の流れを変えない）。"""
        h = int(hashlib.md5(f"merge:{a.pref}{a.city}".encode()).hexdigest(), 16)
        if (h % 10000) / 10000 >= self.cfg.p_merged_city:
            return None
        towns = _AddressData.towns
        old = f"{towns[(h >> 20) % len(towns)]}郡{towns[(h >> 40) % len(towns)]}町"
        on = date(2003, 1, 1) + timedelta(days=(h >> 60) % (365 * 10))   # 2003〜2012 年（平成の大合併のころ）
        return old, on

    def mergers(self) -> list[dict[str, str]]:
        seen = {}
        for a in self._addresses_used:
            m = self._merger(a)
            if m and (a.pref, m[0]) not in seen:
                seen[(a.pref, m[0])] = {"pref": a.pref, "old_city": m[0], "new_city": a.city, "merged_on": m[1].isoformat()}
        return sorted(seen.values(), key=lambda d: (d["pref"], d["old_city"]))

    def postal_table(self) -> list[dict[str, str]]:
        rows = {a.postal_code(): {"postal_code": a.postal_code(), "pref": a.pref, "city": a.city, "town": a.town}
                for a in self._addresses_used}
        return [rows[k] for k in sorted(rows)]

    def _legacy_address(self, rec: dict[str, str], a: Address, t: date, prev_postal: str) -> list[str]:
        r, cfg, log = self.rng, self.cfg, []
        self._addresses_used.append(a)
        city = a.city
        m = self._merger(a)
        if m and (t < m[1] or r.random() < cfg.p_old_name_after_merger):
            city = m[0]
            log.append("old_city_name")
        if r.random() < cfg.p_legacy_format:
            styles = r.sample(["banchi_no", "kanji_all", "no_pref", "oaza", "short_no", "ke"], k=r.choice([1, 1, 2]))
            pref, town = a.pref, a.town_text()
            fmt = "kanji"
            for style in ("banchi_no", "short_no", "kanji_all"):   # 後のものが優先
                if style in styles:
                    fmt = style
            nums = a.numbers(fmt)
            if "no_pref" in styles:
                pref = ""
            if "oaza" in styles and not town.startswith("大字"):
                town = "大字" + town
            if "ke" in styles:
                town = town.translate(str.maketrans({"ケ": "ヶ", "ヶ": "ケ", "が": "ヶ"}))
            text = f"{pref}{city}{town}{nums}{a.building_text()}"
            rec["address_kanji"] = text
            log.append("legacy_address")
        elif city != a.city:
            rec["address_kanji"] = rec["address_kanji"].replace(a.city, city, 1)
        if rec["postal_code"] and r.random() < cfg.p_postal_mismatch:
            if prev_postal and prev_postal != rec["postal_code"] and r.random() < 0.5:
                rec["postal_code"] = prev_postal                 # 引越し前の郵便番号のまま
            else:
                digits = list(rec["postal_code"].replace("-", ""))
                i = r.randrange(7)
                digits[i] = str((int(digits[i]) + r.randint(1, 9)) % 10)
                rec["postal_code"] = f"{''.join(digits[:3])}-{''.join(digits[3:])}"
            log.append("postal_mismatch")
        return log

    def _address_v06(self, rec: dict[str, str], p: Person) -> list[str]:
        """部屋番号の省略と、勤務先の住所での登録（address_variety）。"""
        r, cfg = self.rng, self.cfg
        if p.employer and r.random() < cfg.p_office_address:
            name = p.employer[0]
            office, code = self._offices[name]
            self._addresses_used.append(office)
            dept = r.choice(["", "内", " 総務部", " 人事部", " 経理部"])
            rec["address_kanji"] = f"{office.kanji(r.choice(['kanji', 'hyphen']))} {name}{dept}"
            rec["address_kana"] = ""
            rec["postal_code"] = code or office.postal_code()
            return ["office_address:jigyosyo" if code else "office_address"]
        a = p.address
        if a.building and a.room and r.random() < cfg.p_drop_room:
            room = str(a.room)
            text = rec["address_kanji"]
            i = text.rfind(room)
            if i > 0 and text[:i].rstrip().endswith(a.building):   # 書き方のゆれの後でも、末尾の部屋番号だけを除く
                rec["address_kanji"] = text[:i].rstrip()
                if rec["address_kana"].endswith(room):
                    rec["address_kana"] = rec["address_kana"][: -len(room)].rstrip()
                return ["drop_room"]
        return []

    def _address_variant(self, a: Address) -> str:
        r = self.rng
        style = r.choice(["hyphen", "fullwidth", "kanji_chome", "drop_building"])
        if style == "drop_building" and a.building:
            return replace(a, building=None, room=None).kanji()
        s = a.kanji("kanji_chome" if style == "kanji_chome" else "hyphen")
        if style == "fullwidth":
            s = s.translate(str.maketrans("0123456789-", "０１２３４５６７８９－"))
        return s

    def _foreign_name_noise(self, rec: dict[str, str], p: Person, log: list[str]) -> None:
        """外国人の氏名のゆれ。書式のゆれ（半角カナなど）より先に加える。"""
        r, cfg = self.rng, self.cfg
        if p.nationality in names_foreign.KANJI_REGIONS:
            if p.alias and r.random() < cfg.p_use_alias:
                (rec["last_name_kanji"], rec["last_name_kana"],
                 rec["first_name_kanji"], rec["first_name_kana"]) = p.alias
                log.append("alias_name")
                return
            if r.random() < cfg.p_kana_reading:
                part = r.choice(["last", "first"])
                kanji = rec[f"{part}_name_kanji"]
                onyomi = names_foreign.ONYOMI.get(kanji)
                if onyomi and onyomi != rec[f"{part}_name_kana"]:
                    rec[f"{part}_name_kana"] = onyomi
                    log.append(f"kana_reading:{part}_name_kana")
            return
        if " " in rec["first_name_kanji"] and r.random() < cfg.p_middle_drop:
            alpha, kana = rec["first_name_kanji"].split(), rec["first_name_kana"].split()
            keep = r.choice([0, -1])
            if len(alpha) == len(kana):
                rec["first_name_kanji"], rec["first_name_kana"] = alpha[keep], kana[keep]
                log.append("middle_name_drop")
        if r.random() < cfg.p_foreign_kana:
            key = r.choice(["last_name_kana", "first_name_kana"])
            options = [(a, b) for a, b in names_foreign.KANA_VARIANTS if a in rec[key]]
            if options:
                a, b = r.choice(options)
                rec[key] = rec[key].replace(a, b)
                log.append(f"foreign_kana:{key}")
        if r.random() < cfg.p_name_order:
            rec["last_name_kanji"], rec["first_name_kanji"] = rec["first_name_kanji"], rec["last_name_kanji"]
            rec["last_name_kana"], rec["first_name_kana"] = rec["first_name_kana"], rec["last_name_kana"]
            log.append("name_order")

    def _apply_noise(self, rec: dict[str, str], p: Person) -> list[str]:
        r, cfg, log = self.rng, self.cfg, []
        if p.nationality != "JP":
            self._foreign_name_noise(rec, p, log)

        if r.random() < cfg.p_kana_typo:
            key = r.choice(["last_name_kana", "first_name_kana"])
            out = noise.kana_typo(rec[key], r)
            if out:
                rec[key] = out
                log.append(f"kana_typo:{key}")
        if r.random() < cfg.p_kanji_variant:
            for key in r.sample(["last_name_kanji", "first_name_kanji"], 2):
                out = noise.kanji_variant(rec[key], r)
                if out:
                    rec[key] = out
                    log.append(f"kanji_variant:{key}")
                    break
        if r.random() < cfg.p_dob_typo:
            res = noise.dob_typo(p.dob, r)
            if res:
                rec["birth_date"] = res[0].isoformat()
                log.append(f"dob_typo:{res[1]}")
        if r.random() < cfg.p_sex_typo:
            rec["sex"] = "F" if rec["sex"] == "M" else "M"
            log.append("sex_typo")

        # 意味を変えない書式ゆれ
        if r.random() < cfg.p_kana_format:
            fmt = r.choice([noise.to_halfwidth_kana, noise.to_hiragana])
            rec["last_name_kana"], rec["first_name_kana"] = fmt(rec["last_name_kana"]), fmt(rec["first_name_kana"])
            log.append("kana_format")
        if r.random() < cfg.p_address_format:
            rec["address_kanji"] = self._address_variant(p.address)
            log.append("address_format")
        for key in ("phone", "employer_phone"):
            if rec[key] and r.random() < cfg.p_phone_format:
                out = noise.phone_format(rec[key].replace("-", ""), r)
                if out != rec[key]:
                    rec[key] = out
                    log.append(f"phone_format:{key}")
        if rec["employer_name"] and r.random() < cfg.p_company_format:
            out = noise.company_format(rec["employer_name"], r)
            if out is not None:
                rec["employer_name"] = out
                log.append("company_format")

        # 欠損
        if r.random() < cfg.p_missing:
            target = r.choice(["name_kanji", "address_kana", "postal_code", "phone", "employer"])
            if target == "name_kanji":
                rec["last_name_kanji"] = rec["first_name_kanji"] = ""
            elif target == "employer":
                rec["employer_name"] = rec["employer_phone"] = ""
            else:
                rec[target] = ""
            log.append(f"missing:{target}")
        return log

    def _records_for(self, p: Person) -> list[tuple[dict[str, str], list[str]]]:
        r, cfg = self.rng, self.cfg
        adult = _add_years(p.dob, 18)
        first_ok = max(cfg.start, adult)
        n = 1 + self._poisson(cfg.mean_extra_records)
        times = sorted(self._date_between(first_ok, cfg.end) for _ in range(n)) if first_ok <= cfg.end else [cfg.end]
        state = replace(p)
        out = []
        prev_t, arrived = times[0], False
        prev_postal = ""
        for k, t in enumerate(times):
            events: list[str] = []
            if p.arrive_at and t >= p.arrive_at and not arrived:
                arrived = True
                state.address, state.landline = p.arrive_address, None   # 前の住人が出た後に入る
                if k > 0:
                    events.append("move")
            if p.leave_at and t >= p.leave_at and state.address is p.address:
                state.address = self._new_address()                    # 後の住人に住所を明け渡す
                state.landline = self._landline_for(state.dob)
                if k > 0:
                    events.append("move")
            if k > 0:
                p_move = self._p_move(state.dob, prev_t, t) if cfg.timeline else cfg.p_move
                if r.random() < p_move and "move" not in events:
                    state.address = self._new_address()
                    state.landline = self._landline_for(state.dob)
                    events.append("move")
                # 婿入り（夫が妻の姓になる）は、生活の出来事を有効にしたときだけ（従来の乱数の流れを変えない）
                mukoyoshi = (cfg.p_join_spouse > 0 and state.sex == "M" and state.nationality == "JP"
                             and _age(state.dob, t) >= 20 and r.random() < cfg.p_surname_change * cfg.p_mukoyoshi)
                if cfg.timeline:
                    changes = r.random() < self._p_surname_change(state, prev_t, t)
                    mukoyoshi = changes and state.sex == "M"
                else:
                    changes = (state.nationality == "JP" and _age(state.dob, t) >= 20
                               and (mukoyoshi or (state.sex == "F" and r.random() < cfg.p_surname_change)))
                if changes:
                    state.married = True
                    for _ in range(10):
                        sn = self._pick(self._surnames)
                        if sn[0] != state.last_kanji:
                            state.last_kanji, state.last_kana = sn
                            events.append("surname_change")
                            break
                    # 改姓は結婚に伴うことが多く、住所も変わることが多い
                    if "surname_change" in events and cfg.p_join_spouse > 0 and r.random() < cfg.p_join_spouse:
                        spouse = self._spouse_for(state)
                        state.address, state.landline = spouse.address, spouse.landline
                        if "move" not in events:
                            events.append("move")
                        events.append("join_spouse")
                    elif "surname_change" in events and "move" not in events \
                            and r.random() < cfg.p_move_on_surname_change:
                        state.address = self._new_address()
                        state.landline = None
                        events.append("move")
                if r.random() < cfg.p_new_mobile:
                    state.mobile = self._new_phone(True)
                    events.append("new_mobile")
                if r.random() < cfg.p_employer_change:
                    state.employer = self._employer()
                    events.append("employer_change")
            rec = self._render(state, t)
            log = events + self._apply_noise(rec, state)
            if cfg.legacy_addresses:
                log += self._legacy_address(rec, state.address, t, prev_postal)
            if cfg.address_variety:
                log += self._address_v06(rec, state)
            prev_postal = rec["postal_code"] or prev_postal
            out.append((rec, log))
            prev_t = t
        return out

    _EVER_MARRY = 0.8          # 生涯に結婚する割合（おおよそ。50歳時の未婚割合は2割前後）
    _WIFE_TAKES_NAME = 0.95    # 夫の姓を選ぶ夫婦の割合（おおよそ）
    _MARRIED_RATE = 0.004      # 既婚者の改姓（離婚・再婚）、1年あたり（女性。男性はその婿入りの比）

    def _p_move(self, dob: date, t0: date, t1: date) -> float:
        """t0 から t1 の間に引越す確率。年齢は中間の時点で見る（stats_ja.MOVE_5Y）。"""
        return move_probability(_age(dob, t0 + (t1 - t0) / 2), (t1 - t0).days / 365.25)

    def _p_surname_change(self, state: Person, t0: date, t1: date) -> float:
        """t0 から t1 の間に改姓する確率（日本人のみ）。"""
        if state.nationality != "JP":
            return 0.0
        share = self._WIFE_TAKES_NAME if state.sex == "F" else (1 - self._WIFE_TAKES_NAME)
        if state.married or state.role in ("head", "spouse"):
            years = max(0.0, (t1 - t0).days / 365.25)
            ratio = 1.0 if state.sex == "F" else self.cfg.p_mukoyoshi
            return 1 - math.exp(-self._MARRIED_RATE * ratio * years)
        a0 = (t0 - state.dob).days / 365.25
        a1 = (t1 - state.dob).days / 365.25
        life = self._EVER_MARRY * share
        f0, f1 = marriage_cdf(state.sex, a0), marriage_cdf(state.sex, a1)
        return max(0.0, life * (f1 - f0) / (1 - life * f0))

    # 初婚夫妻の年齢差（夫が何歳年上か）の分布。厚生労働省 人口動態統計（平成21年）の区分の構成割合。
    # 端の区分（妻4歳以上年上・夫7歳以上年上）は、その中で一様に選ぶ。
    _SPOUSE_GAP = ((-8, -4, 6.1), (-3, -3, 3.2), (-2, -2, 4.9), (-1, -1, 9.6), (0, 0, 19.9), (1, 1, 13.8),
                   (2, 2, 10.0), (3, 3, 7.6), (4, 4, 6.1), (5, 5, 4.7), (6, 6, 3.6), (7, 15, 10.5))

    def _spouse_for(self, p: Person) -> Person:
        """結婚で改姓した人の配偶者（新しい姓・新しい住所の世帯主）。配偶者のレコードも作られる。"""
        r = self.rng
        lo, hi, _ = r.choices(self._SPOUSE_GAP, weights=[w for *_, w in self._SPOUSE_GAP], k=1)[0]
        older = r.uniform(lo, hi + 1)                 # 夫が何歳年上か
        days = round(older * 365.25)
        sex = "F" if p.sex == "M" else "M"
        dob = p.dob - timedelta(days=days) if sex == "M" else p.dob + timedelta(days=days)
        hid = f"HM{sum(x.household_id.startswith('HM') for x in self.persons) + 1:06d}"
        return self._person(hid, "head", (p.last_kanji, p.last_kana), sex, dob, self._new_address(),
                            self._landline_for(dob))

    # ------------------------------------------------------------ 全体

    def run(self) -> dict[str, list[dict[str, str]]]:
        for i in range(1, self.cfg.n_households + 1):
            self._household(i)
        self._homonyms()

        rows: list[tuple[dict[str, str], str, list[str]]] = []
        for p in self.persons:
            for rec, log in self._records_for(p):
                rows.append((rec, p.person_id, log))
        self.rng.shuffle(rows)  # record_id の並びから同一人物が推測できないようにする

        records, truth = [], []
        for i, (rec, pid, log) in enumerate(rows, 1):
            rid = f"R{i:08d}"
            records.append({"record_id": rid, **rec})
            truth.append({"record_id": rid, "person_id": pid, "perturbations": ";".join(log)})
        building_of = self._shared_buildings()
        persons = [
            {"person_id": p.person_id, "household_id": p.household_id, "role": p.role,
             "nationality": p.nationality, "twin_of": p.twin_of or "", "homonym_of": p.homonym_of or "",
             "prev_household": p.prev_household or "", "building_id": building_of.get(p.person_id, "")}
            for p in self.persons
        ]
        data = {"records": records, "truth": truth, "persons": persons}
        if self.cfg.legacy_addresses:
            data["postal"], data["mergers"] = self.postal_table(), self.mergers()
        if self.cfg.address_variety:
            data["jigyosyo"] = self.jigyosyo_table()
        return data

    def _shared_buildings(self) -> dict[str, str]:
        """別の世帯と同じ建物（部屋は別）に住んだことのある人 → 建物の ID。persons.csv の building_id になる。"""
        households: dict[Address, set[str]] = {}
        lived: dict[str, set[Address]] = {}
        for p in self.persons:
            for a in (p.address, p.arrive_address):
                if a is not None and a.building and a.room:
                    key = replace(a, room=None)
                    households.setdefault(key, set()).add(p.household_id)
                    lived.setdefault(p.person_id, set()).add(key)
        ids = {key: f"B{i:06d}" for i, key in enumerate(
            sorted((k for k, h in households.items() if len(h) >= 2), key=lambda k: k.kanji()), 1)}
        out = {}
        for pid, keys in lived.items():
            shared = sorted(ids[k] for k in keys if k in ids)
            if shared:
                out[pid] = shared[0]
        return out

    def jigyosyo_table(self) -> list[dict[str, str]]:
        """事業所の個別郵便番号の表（日本郵便の JIGYOSYO.CSV に当たるもの）。"""
        rows = []
        for name, (office, code) in self._offices.items():
            if code:
                rows.append({"postal_code": code, "name": name, "pref": office.pref, "city": office.city,
                             "town": office.town, "numbers": office.numbers()})
        return sorted(rows, key=lambda d: d["postal_code"])


# ---------------------------------------------------------------- 補助関数

def _kanji_number(n: int) -> str:
    """1〜99 を漢数字に（十二、二十三）。"""
    tens, ones = divmod(n, 10)
    head = ("" if tens == 1 else _KANJI_CHOME[tens]) + "十" if tens else ""
    return head + (_KANJI_CHOME[ones] if ones else "")


def _hyphenate(digits: str) -> str:
    return f"{digits[:3]}-{digits[3:-4]}-{digits[-4:]}"


def _add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 2/29
        return d.replace(year=d.year + years, day=28)


def _age(dob: date, at: date) -> int:
    return at.year - dob.year - ((at.month, at.day) < (dob.month, dob.day))


# ---------------------------------------------------------------- 公開 API

def generate(cfg: SynthConfig | None = None) -> dict[str, list[dict[str, str]]]:
    """合成データを生成する。同じ設定・同じ seed なら同じ結果になる。"""
    return _Generator(cfg or SynthConfig()).run()


def write_csv(data: dict[str, list[dict[str, str]]], outdir: str | Path) -> dict[str, Path]:
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    paths = {}
    tables = [("records", RECORD_FIELDS), ("truth", TRUTH_FIELDS), ("persons", PERSON_FIELDS)]
    if "postal" in data:  # 郵便番号の表と市町村合併の表
        tables += [("postal", ["postal_code", "pref", "city", "town"]),
                   ("mergers", ["pref", "old_city", "new_city", "merged_on"])]
    if "jigyosyo" in data:
        tables += [("jigyosyo", ["postal_code", "name", "pref", "city", "town", "numbers"])]
    for name, fields in tables:
        path = outdir / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(data[name])
        paths[name] = path
    return paths
