from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path


_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _col_letters_to_index(letters: str) -> int:
    n = 0
    for c in letters:
        n = n * 26 + (ord(c) - ord("A") + 1)
    return n - 1


def _parse_shared_strings(z: zipfile.ZipFile) -> list[str]:
    try:
        data = z.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    root = ET.fromstring(data)
    ns = {"m": _NS_MAIN}
    out: list[str] = []
    for si in root.findall("m:si", ns):
        parts: list[str] = []
        for t in si.findall(".//m:t", ns):
            if t.text:
                parts.append(t.text)
        out.append("".join(parts))
    return out


def _relationship_targets(z: zipfile.ZipFile) -> dict[str, str]:
    rels_root = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rmap: dict[str, str] = {}
    for r in rels_root:
        if r.tag.endswith("Relationship"):
            rmap[r.attrib["Id"]] = r.attrib["Target"]
    return rmap


def _sheet_xml_path(rmap: dict[str, str], sheet_el: ET.Element) -> str | None:
    rid = sheet_el.get(f"{{{_NS_REL}}}id")
    if not rid or rid not in rmap:
        return None
    target = rmap[rid].lstrip("/")
    if not target.startswith("xl/"):
        target = "xl/" + target
    return target


def _read_sheet_rows(
    z: zipfile.ZipFile,
    sheet_path: str,
    strings: list[str],
) -> list[list[str | None]]:
    root = ET.fromstring(z.read(sheet_path))
    ns = {"m": _NS_MAIN}
    rows_out: list[list[str | None]] = []
    for row in root.findall(".//m:sheetData/m:row", ns):
        cells: dict[int, str | None] = {}
        for c in row.findall("m:c", ns):
            ref = c.get("r", "")
            m = re.match(r"([A-Z]+)", ref)
            if not m:
                continue
            ci = _col_letters_to_index(m.group(1))
            v_el = c.find("m:v", ns)
            t = c.get("t")
            if t == "s" and v_el is not None and v_el.text is not None:
                val: str | None = strings[int(v_el.text)]
            elif v_el is not None and v_el.text is not None:
                val = v_el.text
            else:
                val = None
            cells[ci] = val
        if not cells:
            continue
        width = max(cells) + 1
        rows_out.append([cells.get(i) for i in range(width)])
    return rows_out


def iter_workbook_sheets(xlsx_path: Path) -> list[tuple[str, list[list[str | None]]]]:
    """Yield (sheet_name, rows) where each row is a list of string or None cells."""
    result: list[tuple[str, list[list[str | None]]]] = []
    with zipfile.ZipFile(xlsx_path) as z:
        strings = _parse_shared_strings(z)
        rmap = _relationship_targets(z)
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        for sh in wb.findall(f".//{{{_NS_MAIN}}}sheet"):
            name = sh.get("name")
            if not name:
                continue
            path = _sheet_xml_path(rmap, sh)
            if not path:
                continue
            rows = _read_sheet_rows(z, path, strings)
            result.append((name, rows))
    return result
