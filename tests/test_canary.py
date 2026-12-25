"""カナリアレコード。"""
import pytest

from jpsynth import canary
from jpsynth.canary import CanaryConfig, fingerprints, generate_canaries, scan_rows, scan_text

KEY = b"k" * 64


def _make(**kw):
    cfg = CanaryConfig(recipients=["A", "B"], per_recipient=3, seed=1, **kw)
    return generate_canaries(cfg, KEY)


def test_records_and_registry():
    records, registry = _make()
    assert len(records) == len(registry) == 6
    assert {r["recipient"] for r in registry} == {"A", "B"}
    assert len({r["canary_id"] for r in registry}) == 6
    # 登録簿には中身を残さない（HMAC だけ）
    flat = " ".join(" ".join(r.values()) for r in registry)
    for rec in records:
        assert rec["last_name_kanji"] not in flat and rec["phone"] not in flat
    # 既定は架空と分かる値
    assert all(r["phone"].startswith("000") and r["email"].endswith("@example.com") for r in records)
    assert set(records[0]) == set(canary.CANARY_FIELDS)


def test_controlled_contacts():
    phones = [f"03-5555-{i:04d}" for i in range(6)]
    records, _ = _make(phones=phones, email_domain="canary.example.org", addresses=[("1000001", "東京都千代田区架空1-1")])
    assert sorted(r["phone"] for r in records) == sorted(phones)       # 使い回さない
    assert all(r["email"].endswith("@canary.example.org") and r["postal_code"] == "1000001" for r in records)
    with pytest.raises(ValueError):
        _make(phones=phones[:2])


def test_scan_finds_canaries_despite_formatting():
    records, registry = _make()
    leaked = [{"セイ": "ﾀﾅｶ", "メイ": "ﾀﾛｳ", "生年月日": "1980/1/2", "電話番号": "000-0000-0000"}]   # 関係ない行
    rec = records[4]
    leaked.append({   # 列名・書式が違う漏えいデータ
        "フリガナ": rec["last_name_kana"] + " " + rec["first_name_kana"],
        "誕生日": rec["birth_date"].replace("-", "/"),
        "TEL": rec["phone"].replace("-", ""),
    })
    hits = scan_rows(leaked, registry, KEY)
    assert len(hits) == 1
    h = hits[0]
    assert h.where == "2" and h.recipient == registry[4]["recipient"] and set(h.matched) == {"fp_name_dob", "fp_phone"}
    # 別の鍵では見つからない
    assert not scan_rows(leaked, registry, b"x" * 64)


def test_scan_text():
    records, registry = _make()
    dump = f"user: {records[0]['email'].upper()} / tel {records[2]['phone']}\nnoise 090-1234-5678"
    hits = {h.canary_id for h in scan_text(dump, registry, KEY)}
    assert hits == {registry[0]["canary_id"], registry[2]["canary_id"]}


def test_avoid_real_name_dob():
    records, _ = _make()
    avoid = canary.avoid_set([records[0]], KEY)
    records2, _ = _make(avoid=avoid)
    assert all(fingerprints(r, KEY)["fp_name_dob"] not in avoid for r in records2)


def test_key_loading(tmp_path):
    with pytest.raises(ValueError):
        canary.load_key(env={})
    p = tmp_path / "k"
    p.write_text(canary.new_key())
    assert len(canary.load_key(p)) == 64


def test_cli_roundtrip(tmp_path, capsys):
    from jpsynth.cli import main
    key = tmp_path / "canary.key"
    main(["canary", "keygen", "--out", str(key)])
    main(["canary", "make", "--key-file", str(key), "--recipients", "A", "--per-recipient", "2", "--seed", "3",
          "--out", str(tmp_path / "c")])
    with pytest.raises(SystemExit) as e:
        main(["canary", "scan", "--key-file", str(key), "--registry", str(tmp_path / "c" / "registry.csv"),
              str(tmp_path / "c" / "canaries.csv")])
    assert e.value.code == 1
    assert capsys.readouterr().out.count("recipient=A") == 2
