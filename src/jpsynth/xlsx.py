"""表を Excel ファイル（.xlsx）にする。標準ライブラリだけを使う。

すべてのセルを文字列として書く。CSV を Excel で直接開いたときのように、文字化けしたり、
電話番号・口座番号の先頭の 0 や、16 桁の番号の末尾が失われたりしない。
"""
from __future__ import annotations

import io
import re
import zipfile
from typing import Iterable
from xml.sax.saxutils import escape

_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG = "http://schemas.openxmlformats.org/package/2006"
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_MAIN = "application/vnd.openxmlformats-officedocument.spreadsheetml"
_PARTS = {
    "[Content_Types].xml":
        f'<Types xmlns="{_PKG}/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{_MAIN}.sheet.main+xml"/>'
        f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{_MAIN}.worksheet+xml"/>'
        f'<Override PartName="/xl/styles.xml" ContentType="{_MAIN}.styles+xml"/></Types>',
    "_rels/.rels":
        f'<Relationships xmlns="{_PKG}/relationships">'
        f'<Relationship Id="rId1" Type="{_REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
    "xl/workbook.xml":
        f'<workbook xmlns="{_NS}" xmlns:r="{_REL}"><sheets><sheet name="data" sheetId="1" r:id="rId1"/></sheets></workbook>',
    "xl/_rels/workbook.xml.rels":
        f'<Relationships xmlns="{_PKG}/relationships">'
        f'<Relationship Id="rId1" Type="{_REL}/worksheet" Target="worksheets/sheet1.xml"/>'
        f'<Relationship Id="rId2" Type="{_REL}/styles" Target="styles.xml"/></Relationships>',
    # 書式 1 は文字列（@）、2 は見出し（文字列・太字）
    "xl/styles.xml":
        f'<styleSheet xmlns="{_NS}"><fonts count="2"><font><sz val="11"/><name val="Yu Gothic"/></font><font><b/><sz val="11"/><name val="Yu Gothic"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="49" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        '<xf numFmtId="49" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/></cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        '</styleSheet>',
}
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")     # XML に書けない文字


def _column(n: int) -> str:
    """1 → A、27 → AA。"""
    name = ""
    while n:
        n, r = divmod(n - 1, 26)
        name = chr(65 + r) + name
    return name


def to_xlsx(rows: Iterable[dict[str, str]], fields: list[str]) -> bytes:
    cols = [_column(i) for i in range(1, len(fields) + 1)]

    def line(number: int, values: Iterable[str], style: int) -> str:
        cells = "".join(
            f'<c r="{c}{number}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{escape(_CONTROL.sub("", v))}</t></is></c>'
            for c, v in zip(cols, values) if v)
        return f'<row r="{number}">{cells}</row>'

    rows = list(rows)
    # 全角は半角の 2 倍の幅として、列の幅を決める
    widths = [min(60, 2 + max(sum(2 if ord(ch) > 0xFF else 1 for ch in v) for v in [f, *(r[f] for r in rows[:100])]))
              for f in fields]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in _PARTS.items():
            z.writestr(name, _HEAD + body)
        with z.open("xl/worksheets/sheet1.xml", "w") as f:
            f.write((f'{_HEAD}<worksheet xmlns="{_NS}"><sheetViews><sheetView workbookViewId="0">'
                     '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>'
                     + "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1))
                     + "</cols><sheetData>" + line(1, fields, 2)).encode())
            for start in range(0, len(rows), 1000):
                f.write("".join(line(i, (r[k] for k in fields), 1)
                                for i, r in enumerate(rows[start:start + 1000], start + 2)).encode())
            # 「数値が文字列として保存されています」の緑の印を出さない
            f.write((f'</sheetData><ignoredErrors><ignoredError sqref="A1:{cols[-1]}{len(rows) + 1}" numberStoredAsText="1"/>'
                     '</ignoredErrors></worksheet>').encode())
    return out.getvalue()
