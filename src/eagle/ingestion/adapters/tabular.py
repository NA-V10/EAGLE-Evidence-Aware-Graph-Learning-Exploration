"""CSV and XLSX adapters. Tables become TABLE -> ROW -> CELL with exact cell references.

Header detection: the first non-empty row is treated as the header (recorded as an assumption
in attributes so downstream components can tell it was inferred).
"""

from __future__ import annotations

import csv
import io

from eagle.canonical.models import CanonicalDocument, Element, ElementKind, SourceLocation, SourceType
from eagle.ingestion.base import decode_text, new_document


def col_letter(idx: int) -> str:
    """0-based column index -> spreadsheet letters (0 -> A, 26 -> AA)."""
    s = ""
    idx += 1
    while idx:
        idx, rem = divmod(idx - 1, 26)
        s = chr(65 + rem) + s
    return s


def _build_table(b, rows: list[list[str]], *, sheet: str | None, first_row_number: int = 1,
                 formulas: dict[tuple[int, int], str] | None = None) -> Element:
    rows = [r for r in rows]
    width = max((len(r) for r in rows), default=0)
    table = b.make(ElementKind.TABLE, title=sheet,
                   location=SourceLocation(sheet=sheet,
                                           cell_range=f"A{first_row_number}:{col_letter(max(width - 1, 0))}"
                                                      f"{first_row_number + len(rows) - 1}" if rows else None))
    if not rows:
        return table
    header = [h.strip() or f"column_{col_letter(j)}" for j, h in enumerate(rows[0])]
    table.attributes.update({"columns": header, "header_inferred": True})
    for i, r in enumerate(rows):
        rownum = first_row_number + i
        rng = f"A{rownum}:{col_letter(max(len(r) - 1, 0))}{rownum}"
        row = b.make(ElementKind.ROW, location=SourceLocation(sheet=sheet, row_index=rownum, cell_range=rng),
                     attributes={"is_header": i == 0})
        for j, v in enumerate(r):
            attrs: dict = {"column": header[j] if j < len(header) else f"column_{col_letter(j)}"}
            if formulas and (i, j) in formulas:
                attrs["formula"] = formulas[(i, j)]
            row.children.append(b.make(ElementKind.CELL, v, location=SourceLocation(
                sheet=sheet, row_index=rownum, cell_range=f"{col_letter(j)}{rownum}"), attributes=attrs))
        if i == 0:
            row.text = " | ".join(r)
        else:
            values = {header[j] if j < len(header) else f"column_{col_letter(j)}": v
                      for j, v in enumerate(r) if v != ""}
            row.attributes["values"] = values
            row.text = "; ".join(f"{k}: {v}" for k, v in values.items())
        table.children.append(row)
    return table


class CsvAdapter:
    name = "eagle.csv@1"
    source_type = SourceType.CSV
    extensions = (".csv", ".tsv")

    def parse(self, data: bytes, uri: str, *, workspace_id: str = "default") -> CanonicalDocument:
        text, warnings = decode_text(data)
        doc, b = new_document(data, uri, self.source_type, self.name, workspace_id=workspace_id)
        doc.warnings.extend(warnings)
        delimiter = "\t" if uri.lower().endswith(".tsv") else ","
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
            delimiter = dialect.delimiter
        except csv.Error:
            doc.warnings.append(f"could not sniff CSV dialect; using '{delimiter}'")
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=delimiter)]
        while rows and not any(c.strip() for c in rows[0]):
            rows.pop(0)
        doc.root.children.append(_build_table(b, rows, sheet=None))
        return doc


class XlsxAdapter:
    name = "eagle.openpyxl@1"
    source_type = SourceType.XLSX
    extensions = (".xlsx", ".xlsm")

    def parse(self, data: bytes, uri: str, *, workspace_id: str = "default") -> CanonicalDocument:
        import openpyxl  # optional dependency (extra: parsers)

        doc, b = new_document(data, uri, self.source_type, self.name, workspace_id=workspace_id)
        # Two passes: cached values (what a human sees) and formulas (provenance of computed numbers).
        # keep_vba=False: macros are never loaded or executed.
        wb_values = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        wb_formulas = openpyxl.load_workbook(io.BytesIO(data), data_only=False, read_only=True)
        for ws in wb_values.worksheets:
            wsf = wb_formulas[ws.title]
            sheet_el = b.make(ElementKind.SHEET, title=ws.title, location=SourceLocation(sheet=ws.title))
            raw_rows = list(ws.iter_rows(values_only=True))
            frm_rows = list(wsf.iter_rows(values_only=True))
            # find first non-empty row
            start = next((i for i, r in enumerate(raw_rows) if any(v is not None for v in r)), None)
            if start is None:
                doc.root.children.append(sheet_el)
                continue
            rows = [["" if v is None else str(v) for v in r] for r in raw_rows[start:]]
            # trim trailing empty rows/cols
            while rows and not any(rows[-1]):
                rows.pop()
            formulas: dict[tuple[int, int], str] = {}
            for i, r in enumerate(frm_rows[start:start + len(rows)]):
                for j, v in enumerate(r):
                    if isinstance(v, str) and v.startswith("="):
                        formulas[(i, j)] = v
                        if rows[i][j] == "" or rows[i][j] == v:
                            doc.warnings.append(
                                f"{ws.title}!{col_letter(j)}{start + i + 1}: formula without cached value")
            sheet_el.children.append(_build_table(b, rows, sheet=ws.title, first_row_number=start + 1,
                                                  formulas=formulas))
            doc.root.children.append(sheet_el)
        wb_values.close()
        wb_formulas.close()
        return doc
