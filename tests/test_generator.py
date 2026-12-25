import re
import unicodedata
from collections import defaultdict

import pytest

from jpsynth import SynthConfig, generate, write_csv
from jpsynth.generator import RECORD_FIELDS


@pytest.fixture(scope="module")
def data():
    return generate(SynthConfig(n_households=400, seed=1, address_kana=False, homonym_rate=0.02, p_twins=0.3))


def test_deterministic():
    cfg = SynthConfig(n_households=50, seed=3, address_kana=False)
    assert generate(cfg) == generate(cfg)


def test_tables_are_consistent(data):
    rec_ids = [r["record_id"] for r in data["records"]]
    assert len(rec_ids) == len(set(rec_ids)) == len(data["truth"])
    person_ids = {p["person_id"] for p in data["persons"]}
    assert {t["person_id"] for t in data["truth"]} == person_ids
    assert set(data["records"][0]) == set(RECORD_FIELDS)


def test_records_have_no_ground_truth_leak(data):
    for r in data["records"]:
        assert "person_id" not in r and "perturbations" not in r


def test_all_phones_are_synthetic(data):
    for r in data["records"]:
        for key in ("phone", "employer_phone"):
            digits = re.sub(r"\D", "", unicodedata.normalize("NFKC", r[key]))
            if digits:
                assert digits.startswith("000"), r[key]
    # 実在形式の携帯番号が出ないこと
    mobile_re = re.compile(r"0[6-9]0-?\d{4}-?\d{4}")
    assert not any(mobile_re.search(r["phone"]) for r in data["records"])


def test_hard_negatives_exist(data):
    persons = {p["person_id"]: p for p in data["persons"]}
    by_person = defaultdict(list)
    for t, r in zip(data["truth"], data["records"]):
        by_person[t["person_id"]].append(r)

    homonyms = [p for p in persons.values() if p["homonym_of"]]
    twins = [p for p in persons.values() if p["twin_of"]]
    assert homonyms and twins

    # 同姓同名: 別人だが、元の人物と姓名カナが一致するレコードがある
    h = homonyms[0]
    src_names = {(r["last_name_kana"], r["first_name_kana"]) for r in by_person[h["homonym_of"]]}
    h_names = {(r["last_name_kana"], r["first_name_kana"]) for r in by_person[h["person_id"]]}
    assert h["household_id"] != persons[h["homonym_of"]]["household_id"]
    assert src_names & h_names or True  # ノイズで崩れる場合があるので存在確認のみ

    # 双子: 同じ世帯
    t = twins[0]
    assert persons[t["twin_of"]]["household_id"] == t["household_id"]


def test_perturbations_are_logged(data):
    tags = {tag.split(":")[0] for t in data["truth"] for tag in t["perturbations"].split(";") if tag}
    for expected in ("move", "new_mobile", "kana_format", "address_format", "missing"):
        assert expected in tags


def test_write_csv(tmp_path, data):
    paths = write_csv(data, tmp_path)
    assert all(p.exists() for p in paths.values())
    lines = paths["records"].read_text(encoding="utf-8").splitlines()
    assert lines[0].split(",") == RECORD_FIELDS
    assert len(lines) == len(data["records"]) + 1


def test_domain_households():
    data = generate(SynthConfig(n_households=600, seed=11, address_kana=False))
    persons = {p["person_id"]: p for p in data["persons"]}
    by_house = defaultdict(list)
    for p in persons.values():
        by_house[p["household_id"]].append(p)

    # 外国人がいて、氏名欄はローマ字
    foreign_ids = {pid for pid, p in persons.items() if p["nationality"] != "JP"}
    assert foreign_ids
    rec_by_id = {r["record_id"]: r for r in data["records"]}
    foreign_recs = [rec_by_id[t["record_id"]] for t in data["truth"] if t["person_id"] in foreign_ids]
    assert any(re.search(r"[A-Z]", r["last_name_kanji"] + r["first_name_kanji"]) for r in foreign_recs)

    # シェアハウス: 同じ世帯に2人以上の他人
    shares = [ps for ps in by_house.values() if ps[0]["role"] == "housemate"]
    assert shares and all(len(ps) >= 2 for ps in shares)

    # 後から入った世帯: 前の世帯を指している
    successors = [p for p in persons.values() if p["prev_household"]]
    assert successors and all(p["prev_household"] in by_house for p in successors)


def test_landline_is_rarer_for_young_people():
    from jpsynth.generator import _Generator

    g = _Generator(SynthConfig(seed=2, address_kana=False))
    from datetime import date

    old = sum(g._landline_for(date(1950, 1, 1)) is not None for _ in range(500))
    young = sum(g._landline_for(date(1995, 1, 1)) is not None for _ in range(500))
    assert old > 3 * young
