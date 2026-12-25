"""公的統計から取った、時間に関わる一般的な傾向（合成データの生成と比較の両方で使う）。

- 初婚の年齢: 厚生労働省 人口動態統計（平成21年）「初婚の夫・妻の年齢（5歳階級）別 婚姻件数」
  https://www.mhlw.go.jp/toukei/saikin/hw/jinkou/suii09/marr3.html
- 引越し: 総務省 令和2年国勢調査「移動人口の男女・年齢等集計」の、5年前の常住地が現住所以外の人の割合
  https://www.stat.go.jp/data/kokusei/2020/kekka/pdf/outline_05.pdf

個人のデータではなく集計値だけを使う。
"""
from __future__ import annotations

import math
from functools import cache

# 初婚の件数: (年齢階級の下限, 上限, 夫, 妻)。最初の階級「～19歳」は 16〜19 歳、最後の「80歳～」は 80〜89 歳とみなす
FIRST_MARRIAGE = ((16, 20, 5764, 12556), (20, 25, 69558, 103746), (25, 30, 188214, 215422),
                  (30, 35, 133184, 115493), (35, 40, 61784, 43014), (40, 45, 19825, 9699),
                  (45, 50, 6739, 2117), (50, 55, 2673, 705), (55, 60, 1374, 291), (60, 65, 561, 171),
                  (65, 70, 150, 79), (70, 75, 38, 28), (75, 80, 16, 19), (80, 90, 11, 11))

# 5年前の常住地が現住所以外の割合: (5歳階級の下限, 割合)
MOVE_5Y = ((0, 0.333), (10, 0.173), (15, 0.198), (20, 0.441), (25, 0.566), (30, 0.538), (35, 0.407),
           (40, 0.270), (45, 0.185), (50, 0.149), (55, 0.123), (60, 0.101), (65, 0.079), (70, 0.067),
           (75, 0.069), (80, 0.093), (85, 0.194))


def marriage_cdf(sex: str | None, age: float) -> float:
    """初婚した人のうち、age 歳までに初婚した割合（階級の中は一様とみなす）。sex が不明なら夫婦を合わせる。"""
    cols = (2,) if sex == "M" else (3,) if sex == "F" else (2, 3)
    total = sum(row[c] for row in FIRST_MARRIAGE for c in cols)
    acc = 0.0
    for row in FIRST_MARRIAGE:
        lo, hi = row[0], row[1]
        n = sum(row[c] for c in cols)
        if age >= hi:
            acc += n
        elif age > lo:
            acc += n * (age - lo) / (hi - lo)
    return acc / total


@cache
def marriage_age_window(sex: str | None, central: float = 0.8) -> tuple[float, float]:
    """初婚年齢の中央 central の区間（歳）。central=0.8 なら 10% 点〜90% 点。"""
    tail = (1 - central) / 2
    return _quantile(sex, tail), _quantile(sex, 1 - tail)


def _quantile(sex: str | None, q: float) -> float:
    lo, hi = 16.0, 90.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if marriage_cdf(sex, mid) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def move_probability(age: float, years: float) -> float:
    """age 歳前後の人が years 年のうちに引越す確率（5年で MOVE_5Y の割合になる一定の率とみなす）。"""
    share = [v for lo, v in MOVE_5Y if lo <= age][-1] if age >= 0 else MOVE_5Y[0][1]
    rate = -math.log(1 - share) / 5
    return 1 - math.exp(-rate * max(0.0, years))
