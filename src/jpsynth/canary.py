"""カナリアレコード: 自分のシステムに埋めておく、追跡できる架空の顧客レコード。

正規の業務では誰も触らないレコードなので、次のことが起きたら、そのデータが漏れた（または不正に使われた）と分かる。

- 漏えいしたデータの中に、そのレコードが見つかる（`scan`）
- そのレコードの電話番号・メールアドレスに連絡が来る（番号・ドメインを自分で管理している場合）

委託先・出力の回ごとに別のレコードを割り当てておけば、どこから漏れたかも分かる（`recipient`）。

登録簿（registry）には、氏名・生年月日・電話・メール・住所そのものではなく、秘密鍵で作った HMAC だけを残す。
登録簿を監視の担当に渡しても、レコードの中身は分からない。

注意:
- 自分のシステムの中だけで使う。外部（漏えいデータの流通先など）に偽の個人情報を流すことはしない。
- 電話番号・メール・住所は、自分が管理しているもの（`phones` / `email_domain` / `addresses`）を使うのが基本。
  指定しなければ、架空と分かる値（000 で始まる番号、example.com、存在しない組み合わせの住所）になる。
  それでも検出（scan）はできるが、見る人が見れば架空だと分かる。
- 他人の実在の電話番号・住所を使ってはいけない。その人に迷惑や被害が及ぶ。
- 重複チェックや顧客統合では、カナリアレコードを実在の顧客とまとめないようにする（登録簿の record_id を対象外にする）。
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import re
import secrets
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Mapping

from .generator import RECORD_FIELDS, SynthConfig, _Generator

CANARY_FIELDS = [f for f in RECORD_FIELDS if f != "record_id"] + ["email"]
REGISTRY_FIELDS = ["canary_id", "recipient", "created_at", "record_id",
                   "fp_name_dob", "fp_phone", "fp_email", "fp_name_postal"]
KEY_ENV = "JPSYNTH_CANARY_KEY"


# ---------------------------------------------------------------- 鍵

def new_key() -> str:
    return secrets.token_hex(32)


def load_key(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> bytes:
    """鍵ファイル、または環境変数 JPSYNTH_CANARY_KEY から鍵を読む。"""
    if path:
        text = Path(path).read_text(encoding="utf-8").strip()
    else:
        import os
        text = (env if env is not None else os.environ).get(KEY_ENV, "").strip()
    if len(text) < 32:
        raise ValueError(f"カナリアの鍵がない、または短すぎます（--key-file か環境変数 {KEY_ENV}）")
    return text.encode()


# ---------------------------------------------------------------- 正規化と指紋

_KANA_SEP = re.compile(r"[\s　・･]+")


def norm_kana(s: str | None) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s)   # ひらがな → カタカナ
    return _KANA_SEP.sub("", s)


def norm_dob(s: str | None) -> str:
    digits = re.findall(r"\d+", unicodedata.normalize("NFKC", s or ""))
    if len(digits) == 3:
        y, m, d = digits
        return f"{int(y):04d}{int(m):02d}{int(d):02d}"
    if len(digits) == 1 and len(digits[0]) == 8:
        return digits[0]
    return ""


def norm_digits(s: str | None) -> str:
    return re.sub(r"\D", "", unicodedata.normalize("NFKC", s or ""))


def norm_email(s: str | None) -> str:
    return unicodedata.normalize("NFKC", s or "").strip().lower()


def _hmac(key: bytes, kind: str, value: str) -> str:
    if not value:
        return ""
    return hmac.new(key, f"{kind}|{value}".encode(), hashlib.sha256).hexdigest()[:32]


def fingerprints(row: Mapping[str, str], key: bytes) -> dict[str, str]:
    """レコードの指紋。氏名カナは姓・名をつなげて比べる（欄の分け方の違いに強くする）。"""
    kana = norm_kana(row.get("last_name_kana")) + norm_kana(row.get("first_name_kana"))
    kana = kana or norm_kana(row.get("name_kana"))
    dob = norm_dob(row.get("birth_date"))
    phone = norm_digits(row.get("phone"))
    postal = norm_digits(row.get("postal_code"))
    return {
        "fp_name_dob": _hmac(key, "name_dob", f"{kana}|{dob}") if kana and dob else "",
        "fp_phone": _hmac(key, "phone", phone) if len(phone) >= 10 else "",
        "fp_email": _hmac(key, "email", norm_email(row.get("email"))) if "@" in (row.get("email") or "") else "",
        "fp_name_postal": _hmac(key, "name_postal", f"{kana}|{postal}") if kana and len(postal) == 7 else "",
    }


# ---------------------------------------------------------------- 生成

@dataclass
class CanaryConfig:
    recipients: list[str] = field(default_factory=lambda: ["default"])
    per_recipient: int = 3
    seed: int | None = None                 # None なら毎回ちがう（本番用）。テストでは固定する
    phones: list[str] | None = None         # 自分が管理している電話番号（1 件に 1 つ、使い回さない）
    email_domain: str | None = None         # 自分が管理しているメールのドメイン
    addresses: list[tuple[str, str]] | None = None   # 自分が管理している住所（郵便番号, 住所）
    avoid: set[str] = field(default_factory=set)     # 実データの fp_name_dob（同じ氏名・生年月日を避ける）
    min_age: int = 25
    max_age: int = 75
    as_of: date | None = None


def generate_canaries(cfg: CanaryConfig, key: bytes) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """(カナリアレコード, 登録簿) を返す。レコードは自分のシステムに登録し、登録簿の record_id を埋めて保管する。"""
    n = cfg.per_recipient * len(cfg.recipients)
    if cfg.phones is not None and len(cfg.phones) < n:
        raise ValueError(f"電話番号が足りません（{n} 件に {len(cfg.phones)} 個）。番号は使い回しません")
    seed = cfg.seed if cfg.seed is not None else secrets.randbits(64)
    g = _Generator(SynthConfig(n_households=1, seed=seed, address_kana=False))
    r = g.rng
    today = cfg.as_of or date.today()
    phones = list(cfg.phones or [])
    r.shuffle(phones)
    used_tokens: set[str] = set()
    records, registry = [], []
    for recipient in cfg.recipients:
        for _ in range(cfg.per_recipient):
            for _attempt in range(100):
                rec, token = _one(g, cfg, today, phones, used_tokens)
                fps = fingerprints(rec, key)
                if fps["fp_name_dob"] not in cfg.avoid:
                    break
            else:
                raise RuntimeError("実データと重ならない氏名・生年月日が作れませんでした")
            if cfg.phones is not None:
                phones.pop()
            used_tokens.add(token)
            records.append(rec)
            registry.append({"canary_id": token, "recipient": recipient, "created_at": today.isoformat(),
                             "record_id": "", **fps})
    return records, registry


def _one(g: _Generator, cfg: CanaryConfig, today: date, phones: list[str], used: set[str]) -> tuple[dict[str, str], str]:
    r = g.rng
    while True:
        token = "".join(r.choice("abcdefghijkmnpqrstuvwxyz23456789") for _ in range(10))
        if token not in used:
            break
    sex = r.choice("MF")
    oldest = today - timedelta(days=round(365.25 * (cfg.max_age + 1)))
    youngest = today - timedelta(days=round(365.25 * cfg.min_age))
    dob = oldest + timedelta(days=r.randint(0, (youngest - oldest).days))
    last_kanji, last_kana = g._surname("JP")
    first_kanji, first_kana = g._given(sex, dob=dob)
    if cfg.addresses:
        postal, address = r.choice(cfg.addresses)
    else:
        a = g._new_address()
        postal, address = a.postal_code(), a.kanji()
    if cfg.phones is not None:
        phone_text = phones[-1]                    # 自分の番号は書かれたとおりに使う
    else:
        d = g._new_phone(True)
        phone_text = f"{d[:3]}-{d[3:-4]}-{d[-4:]}"
    rec = {
        "recorded_at": today.isoformat(),
        "last_name_kanji": last_kanji, "first_name_kanji": first_kanji,
        "last_name_kana": last_kana, "first_name_kana": first_kana,
        "birth_date": dob.isoformat(), "sex": sex,
        "postal_code": postal, "address_kanji": address, "address_kana": "",
        "phone": phone_text, "employer_name": "", "employer_phone": "",
        "email": f"{token}@{cfg.email_domain or 'example.com'}",
    }
    return rec, token


def avoid_set(rows: Iterable[Mapping[str, str]], key: bytes) -> set[str]:
    """実データ（自分の顧客データ）の氏名・生年月日の指紋。カナリアがこれと重ならないようにする。"""
    return {fp for row in rows if (fp := fingerprints(_canonical(row), key)["fp_name_dob"])}


# ---------------------------------------------------------------- 検出

# 漏えいデータの列名はばらばらなので、よくある名前を対応づける
COLUMN_ALIASES = {
    "last_name_kana": ["last_name_kana", "last_kana", "sei_kana", "姓カナ", "セイ", "姓（カナ）"],
    "first_name_kana": ["first_name_kana", "first_kana", "mei_kana", "名カナ", "メイ", "名（カナ）"],
    "name_kana": ["name_kana", "kana", "氏名カナ", "フリガナ", "ふりがな", "氏名（カナ）"],
    "birth_date": ["birth_date", "birthday", "dob", "生年月日", "誕生日"],
    "phone": ["phone", "tel", "mobile", "電話番号", "携帯電話", "電話"],
    "email": ["email", "mail", "e-mail", "メールアドレス", "メール"],
    "postal_code": ["postal_code", "zip", "zipcode", "郵便番号", "〒"],
}


def _canonical(row: Mapping[str, str]) -> dict[str, str]:
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    out = {}
    for name, aliases in COLUMN_ALIASES.items():
        for a in aliases:
            if a.lower() in lowered and lowered[a.lower()]:
                out[name] = lowered[a.lower()]
                break
    return out


@dataclass
class Hit:
    where: str            # 行番号（CSV）または「text」
    canary_id: str
    recipient: str
    matched: list[str]    # 一致した指紋の種類


def _index(registry: Iterable[Mapping[str, str]]) -> dict[tuple[str, str], Mapping[str, str]]:
    idx = {}
    for row in registry:
        for kind in ("fp_name_dob", "fp_phone", "fp_email", "fp_name_postal"):
            if row.get(kind):
                idx[(kind, row[kind])] = row
    return idx


def scan_rows(rows: Iterable[Mapping[str, str]], registry: Iterable[Mapping[str, str]], key: bytes) -> list[Hit]:
    """表形式のデータ（漏えいデータ、出力ファイルなど）からカナリアを探す。"""
    idx = _index(registry)
    hits = []
    for i, row in enumerate(rows, 1):
        found: dict[str, list[str]] = {}
        meta = {}
        for kind, fp in fingerprints(_canonical(row), key).items():
            if fp and (kind, fp) in idx:
                reg = idx[(kind, fp)]
                found.setdefault(reg["canary_id"], []).append(kind)
                meta[reg["canary_id"]] = reg
        for cid, kinds in found.items():
            hits.append(Hit(str(i), cid, meta[cid]["recipient"], kinds))
    return hits


_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<!\d)0\d{1,4}[-‐ ]?\d{1,4}[-‐ ]?\d{3,4}(?!\d)")


def scan_text(text: str, registry: Iterable[Mapping[str, str]], key: bytes) -> list[Hit]:
    """表になっていないデータ（ダンプ、ログなど）から、カナリアのメールアドレス・電話番号を探す。"""
    idx = _index(registry)
    text = unicodedata.normalize("NFKC", text)
    hits: dict[str, Hit] = {}
    for kind, values in (("fp_email", {norm_email(m) for m in _EMAIL.findall(text)}),
                         ("fp_phone", {norm_digits(m) for m in _PHONE.findall(text)})):
        label = kind.split("_")[1]
        for v in values:
            reg = idx.get((kind, _hmac(key, label, v)))
            if reg:
                h = hits.setdefault(reg["canary_id"], Hit("text", reg["canary_id"], reg["recipient"], []))
                h.matched.append(kind)
    return list(hits.values())


# ---------------------------------------------------------------- ファイル

def write_csv(rows: list[dict[str, str]], path: str | Path, fields: list[str]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return path


def read_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
