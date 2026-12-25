"""レコード表面に加えるノイズ（入力ゆれ・誤入力）。

どの関数も「適用できない場合は None を返す」という約束にしている。
呼び出し側は None なら別のノイズを試すか、何もしない。
"""
from __future__ import annotations

import random
import unicodedata
from datetime import date

from .itaiji import ITAIJI_TO_STANDARD

# 標準字 → 異体字（表記ゆれを作るための逆引き）
STANDARD_TO_ITAIJI: dict[str, list[str]] = {}
for variant, std in ITAIJI_TO_STANDARD.items():
    STANDARD_TO_ITAIJI.setdefault(std, []).append(variant)

# ---------------------------------------------------------------- カナ


def _build_halfwidth_table() -> dict[str, str]:
    table: dict[str, str] = {}
    for code in range(0xFF61, 0xFFA0):
        half = chr(code)
        full = unicodedata.normalize("NFKC", half)
        if len(full) == 1:
            table.setdefault(full, half)
    return table


_FULL_TO_HALF = _build_halfwidth_table()
_DAKUTEN_HALF = {"゙": "ﾞ", "゚": "ﾟ"}


def to_halfwidth_kana(s: str) -> str:
    out = []
    for ch in s:
        for part in unicodedata.normalize("NFD", ch):
            out.append(_FULL_TO_HALF.get(part) or _DAKUTEN_HALF.get(part) or part)
    return "".join(out)


def to_hiragana(s: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


_SMALL_TO_LARGE = dict(zip("ァィゥェォッャュョ", "アイウエオツヤユヨ"))
_VOICE_SWAP = dict(zip("カキクケコサシスセソタチツテトハヒフヘホガギグゲゴザジズゼゾダヂヅデドバビブベボ",
                       "ガギグゲゴザジズゼゾダヂヅデドバビブベボカキクケコサシスセソタチツテトハヒフヘホ"))
_O_ROW = set("オコソトノホモヨロゴゾドボポョ")
_U_ROW = set("ウクスツヌフムユルグズヅブプュ")


def kana_typo(s: str, rng: random.Random) -> str | None:
    """カナの典型的な誤入力・表記ゆれを1つ加える。"""
    candidates = []
    if any(c in _SMALL_TO_LARGE for c in s):
        candidates.append("small_to_large")
    if any(c in "ジズ" for c in s):
        candidates.append("ji_zu")
    if any(s[i] == "ウ" and s[i - 1] in (_O_ROW | _U_ROW) for i in range(1, len(s))):
        candidates.append("long_vowel_bar")
    if any(c in _VOICE_SWAP for c in s[1:]):
        candidates.append("voice_swap")
    if len(s) >= 3:
        candidates += ["drop_char", "swap_adjacent"]
    if not candidates:
        return None
    kind = rng.choice(candidates)
    chars = list(s)
    if kind == "small_to_large":
        idx = [i for i, c in enumerate(chars) if c in _SMALL_TO_LARGE]
        i = rng.choice(idx)
        chars[i] = _SMALL_TO_LARGE[chars[i]]
    elif kind == "ji_zu":
        idx = [i for i, c in enumerate(chars) if c in "ジズ"]
        i = rng.choice(idx)
        chars[i] = {"ジ": "ヂ", "ズ": "ヅ"}[chars[i]]
    elif kind == "long_vowel_bar":
        idx = [i for i in range(1, len(chars)) if chars[i] == "ウ" and chars[i - 1] in (_O_ROW | _U_ROW)]
        chars[rng.choice(idx)] = "ー"
    elif kind == "voice_swap":
        idx = [i for i in range(1, len(chars)) if chars[i] in _VOICE_SWAP]
        i = rng.choice(idx)
        chars[i] = _VOICE_SWAP[chars[i]]
    elif kind == "drop_char":
        del chars[rng.randrange(1, len(chars))]
    elif kind == "swap_adjacent":
        i = rng.randrange(0, len(chars) - 1)
        chars[i], chars[i + 1] = chars[i + 1], chars[i]
    out = "".join(chars)
    return out if out != s else None


def kana_format(s: str, rng: random.Random) -> str:
    """半角カナ・ひらがななど、意味を変えない表記ゆれ。"""
    return rng.choice([to_halfwidth_kana, to_hiragana])(s)


# ---------------------------------------------------------------- 漢字


def kanji_variant(s: str, rng: random.Random) -> str | None:
    idx = [i for i, c in enumerate(s) if c in STANDARD_TO_ITAIJI]
    if not idx:
        return None
    i = rng.choice(idx)
    return s[:i] + rng.choice(STANDARD_TO_ITAIJI[s[i]]) + s[i + 1:]


# ---------------------------------------------------------------- 生年月日


def dob_typo(d: date, rng: random.Random) -> tuple[date, str] | None:
    kinds = ["day_digit", "year_off"]
    if d.day <= 12 and d.day != d.month:
        kinds.append("month_day_swap")
    for _ in range(5):
        kind = rng.choice(kinds)
        try:
            if kind == "month_day_swap":
                return date(d.year, d.day, d.month), kind
            if kind == "year_off":
                return date(d.year + rng.choice([-1, 1]), d.month, d.day), kind
            day = d.day + rng.choice([-10, -1, 1, 10])
            return date(d.year, d.month, day), kind
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------- 電話番号


def phone_format(digits: str, rng: random.Random) -> str:
    """数字列を、よくある書式のどれかで書き出す。"""
    a, b, c = digits[:3], digits[3:-4], digits[-4:]
    style = rng.choice(["hyphen", "plain", "paren", "fullwidth"])
    if style == "hyphen":
        return f"{a}-{b}-{c}"
    if style == "plain":
        return digits
    if style == "paren":
        return f"{a}({b}){c}"
    return f"{a}-{b}-{c}".translate(str.maketrans("0123456789-", "０１２３４５６７８９－"))


# ---------------------------------------------------------------- 会社名

LEGAL_FORMS = [("株式会社", ["(株)", "㈱", "（株）"]), ("有限会社", ["(有)", "㈲"]), ("合同会社", ["(同)"])]


def company_format(name: str, rng: random.Random) -> str | None:
    for full, abbrs in LEGAL_FORMS:
        if full in name:
            return name.replace(full, rng.choice(abbrs + [""]))
    return None
