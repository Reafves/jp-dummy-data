"""合成データ v0.6: 番地の形・同じ建物の別の部屋・部屋番号の省略・勤務先の住所。"""
from jpsynth import SynthConfig, generate
from jpsynth.generator import Address


def test_address_rendering():
    chiban = Address("東京都", "横浜市西区", "松ケ谷", 0, 1234, 0, None, None, style="chiban")
    assert chiban.kanji() == "東京都横浜市西区大字松ケ谷1234番地"
    assert chiban.kanji("hyphen") == "東京都横浜市西区松ケ谷1234"
    apt = Address("東京都", "横浜市西区", "松ケ谷", 3, 5, 2, "松ケ谷ハイツ", None)
    assert apt.kanji() == "東京都横浜市西区松ケ谷3丁目5番2号 松ケ谷ハイツ"


def test_generator_address_variety():
    base = generate(SynthConfig(n_households=80, seed=3, address_kana=False, legacy_addresses=True, timeline=True))
    assert "jigyosyo" not in base
    data = generate(SynthConfig(n_households=400, seed=3, address_kana=False, legacy_addresses=True, timeline=True,
                                p_join_spouse=0.8, address_variety=True))
    tags = [t["perturbations"] for t in data["truth"]]
    assert any("office_address:jigyosyo" in t for t in tags) and any("drop_room" in t for t in tags)
    assert any("番地" in r["address_kanji"] and "丁目" not in r["address_kanji"] for r in data["records"])
    area = {r["postal_code"] for r in data["postal"]}
    assert data["jigyosyo"] and not area & {r["postal_code"] for r in data["jigyosyo"]}
    assert any(p["building_id"] for p in data["persons"])
