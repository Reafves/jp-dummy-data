"""ブラウザー版: Excel ファイルの出力・画面とのつなぎ・組み立て。"""
import importlib.util
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest

from jpsynth.people import PEOPLE_FIELDS
from jpsynth.xlsx import _column, to_xlsx

ROOT = Path(__file__).resolve().parent.parent
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def bridge():
    return load("web/bridge.py")


def options(**kw):
    return json.dumps({"count": 20, "seed": 42, "phones": [], "domain": "", "digits": [], "foreignRate": 0, "uniform": False,
                       "birthFrom": "1940-01-01", "birthTo": "2008-12-31", **kw})


def read_cells(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        for name in z.namelist():
            ElementTree.fromstring(z.read(name))
        sheet = ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))
    return {c.get("r"): (c.get("t"), "".join(c.itertext())) for c in sheet.iter(f"{NS}c")}


def test_xlsx_keeps_every_value_as_text():
    cells = read_cells(to_xlsx([{"番号": "0012", "a<b": "=1+1 & \x01𠮷"}, {"番号": "", "a<b": "x"}], ["番号", "a<b"]))
    assert cells == {"A1": ("inlineStr", "番号"), "B1": ("inlineStr", "a<b"), "A2": ("inlineStr", "0012"),
                     "B2": ("inlineStr", "=1+1 & 𠮷"), "B3": ("inlineStr", "x")}


def test_xlsx_column_names():
    assert [_column(n) for n in (1, 26, 27, 52, 53, 703)] == ["A", "Z", "AA", "AZ", "BA", "AAA"]


def test_people_preview_and_downloads(bridge):
    got = json.loads(bridge.make_people(options(digits=["口座番号:7"], foreignRate=0.5)))
    assert got["fields"] == PEOPLE_FIELDS + ["口座番号"] and got["total"] == 20 and len(got["preview"]) == 10
    assert got["warnings"] == []
    text = bridge.export("csv")
    assert text.startswith(b"\xef\xbb\xbf") and len(text.decode("utf-8-sig").splitlines()) == 21
    assert read_cells(bridge.export("xlsx"))["A21"] == ("inlineStr", "P0000020")


def test_people_warnings_and_errors(bridge):
    got = json.loads(bridge.make_people(options(phones=["03-5555-xxxx"], domain="mydomain.jp")))
    assert got["warnings"] == ["phone", "domain"]
    for bad in ({"count": 0}, {"count": bridge.MAX_ROWS + 1}, {"phones": ["abc"]}, {"digits": ["phone:3"]}):
        with pytest.raises(ValueError):
            bridge.make_people(options(**bad))


def test_digits(bridge):
    got = json.loads(bridge.make_digits(json.dumps({"length": 7, "count": 30})))
    assert got["fields"] == ["number"] and got["total"] == 30 and got["warnings"] == []
    assert all(len(v) == 7 for [v] in got["preview"])
    assert json.loads(bridge.make_digits(json.dumps({"length": 1, "count": 30})))["warnings"] == ["duplicate"]


def test_people_does_not_need_faker():
    """ブラウザー版は Faker を読み込まないので、people だけなら Faker なしで動くこと。"""
    code = ("import sys; sys.modules['faker'] = None\n"
            "from jpsynth import PeopleConfig, generate_people\n"
            "assert len(generate_people(PeopleConfig(count=3))) == 3")
    subprocess.run([sys.executable, "-c", code], check=True)


def test_build(tmp_path):
    out = load("scripts/build_web.py").build(tmp_path / "site")
    assert {p.name for p in out.iterdir()} == {p.name for p in (ROOT / "web").iterdir() if p.is_file() and p.suffix != ".md"} | {"jpsynth.zip"}
    names = zipfile.ZipFile(out / "jpsynth.zip").namelist()
    assert {"jpsynth/people.py", "jpsynth/xlsx.py", "jpsynth/resources/addresses.tsv.gz"} <= set(names)
    assert not any("__VERSION__" in p.read_text(encoding="utf-8") for p in out.iterdir() if p.suffix != ".zip")
