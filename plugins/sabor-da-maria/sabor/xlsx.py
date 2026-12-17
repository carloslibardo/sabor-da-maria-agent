"""Minimal .xlsx reader: cell text by sheet. Hermes does not ship openpyxl, and plugins do not install packages."""

from __future__ import annotations

import posixpath
import re
import zipfile
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree

_S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def read_sheets(path: Path) -> dict[str, list[list[str]]]:
    """Rows of every sheet as text. Empty cells between values are empty strings."""
    try:
        with zipfile.ZipFile(path) as book:
            return _read(book)
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc:
        raise ValueError(f"não consegui ler a planilha {Path(path).name}: {exc}") from exc


def _read(book: zipfile.ZipFile) -> dict[str, list[list[str]]]:
    shared = []
    if "xl/sharedStrings.xml" in book.namelist():
        shared = [_text(item) for item in _xml(book, "xl/sharedStrings.xml").iter(f"{_S}si")]
    targets = {rel.get("Id"): rel.get("Target") for rel in _xml(book, "xl/_rels/workbook.xml.rels")}
    sheets = {}
    for sheet in _xml(book, "xl/workbook.xml").iter(f"{_S}sheet"):
        target = posixpath.normpath(posixpath.join("/xl", targets[sheet.get(f"{_R}id")])).lstrip("/")
        sheets[sheet.get("name")] = [_row(row, shared) for row in _xml(book, target).iter(f"{_S}row")]
    return sheets


def _xml(book: zipfile.ZipFile, name: str) -> ElementTree.Element:
    return ElementTree.fromstring(book.read(name))


def _row(row: ElementTree.Element, shared: list[str]) -> list[str]:
    cells: list[str] = []
    for cell in row.iter(f"{_S}c"):
        column = _column(cell.get("r", ""), len(cells))
        cells.extend([""] * (column - len(cells)))
        cells.append(_value(cell, shared))
    return cells


def _column(reference: str, default: int) -> int:
    letters = re.match(r"[A-Z]+", reference)
    if not letters:
        return default
    index = 0
    for letter in letters[0]:
        index = index * 26 + ord(letter) - 64
    return index - 1


def _value(cell: ElementTree.Element, shared: list[str]) -> str:
    if cell.get("t") == "inlineStr":
        return _text(cell)
    raw, kind = (cell.findtext(f"{_S}v") or "").strip(), cell.get("t", "n")
    if kind == "s" and raw:
        return shared[int(raw)]
    return _number(raw) if kind == "n" and raw else raw


def _number(raw: str) -> str:
    """A numeric cell as she would write it. In the file, 0.125 uses a point, which in Brazil separates thousands."""
    try:
        return format(Decimal(raw), "f").replace(".", ",")
    except InvalidOperation:
        return raw


def _text(node: ElementTree.Element) -> str:
    return "".join(t.text or "" for t in node.iter(f"{_S}t")).strip()
