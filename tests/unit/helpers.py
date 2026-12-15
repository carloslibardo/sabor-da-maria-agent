"""Builders shared by the unit tests."""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
REAL_SHEET = ROOT / "data" / "despensa_dona_maria.xlsx"

_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def write_xlsx(path: Path, sheets: dict[str, list[list[object]]], shared: bool = False) -> Path:
    """Write a minimal workbook, with inline or shared strings."""
    strings: list[str] = []

    def cell(ref: str, value: object) -> str:
        if value is None:
            return ""
        if isinstance(value, (int, float)):
            return f'<c r="{ref}"><v>{value}</v></c>'
        if shared:
            strings.append(str(value))
            return f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(value))}</t></is></c>'

    with zipfile.ZipFile(path, "w") as book:
        names = list(sheets)
        tabs = "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(names, 1))
        book.writestr("xl/workbook.xml", f'<workbook xmlns="{_NS}" xmlns:r="{_REL}"><sheets>{tabs}</sheets></workbook>')
        rels = "".join(f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i, _ in enumerate(names, 1))
        book.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>',
        )
        for index, name in enumerate(names, 1):
            rows = "".join(
                f'<row r="{r}">' + "".join(cell(f"{'ABCDEFG'[c]}{r}", v) for c, v in enumerate(row)) + "</row>"
                for r, row in enumerate(sheets[name], 1)
            )
            book.writestr(
                f"xl/worksheets/sheet{index}.xml", f'<worksheet xmlns="{_NS}"><sheetData>{rows}</sheetData></worksheet>'
            )
        if shared:
            items = "".join(f"<si><t>{escape(s)}</t></si>" for s in strings)
            book.writestr("xl/sharedStrings.xml", f'<sst xmlns="{_NS}">{items}</sst>')
    return path


STOCK_HEADER = ["Ingrediente", "Quantidade em estoque", "Unidade"]
PRICE_HEADER = ["Ingrediente", "Quantidade comprada", "Unidade", "Preço total pago (R$)"]
