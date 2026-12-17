"""Spreadsheets as a short summary the model can read: columns, row count, first rows."""

import csv
from pathlib import Path

TABLE_ROWS = 50
MAX_CELL = 200  # characters kept from one cell


def _summary(rows: list[list[str]], total: int, sheet: str | None = None) -> str:
    head = rows[0] if rows else []
    lines = [f"sheet: {sheet}"] if sheet else []
    lines += [f"columns: {', '.join(head)}", f"rows: {total}"]
    lines += ["\t".join(r) for r in rows[1 : TABLE_ROWS + 1]]
    return "\n".join(lines)


def _cells(row) -> list[str]:
    return ["" if v is None else str(v)[:MAX_CELL] for v in row]


def _delimited(path: Path, delimiter: str) -> str:
    rows: list[list[str]] = []
    total = 0
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        for i, row in enumerate(csv.reader(f, delimiter=delimiter)):
            if i == 0 or i <= TABLE_ROWS:
                rows.append(_cells(row))
            if i > 0:
                total += 1
    return _summary(rows, total)


def _xlsx(path: Path) -> str:
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        out = []
        for sheet in book.worksheets:
            rows: list[list[str]] = []
            total = 0
            for i, row in enumerate(sheet.iter_rows(values_only=True)):
                if i == 0 or i <= TABLE_ROWS:
                    rows.append(_cells(row))
                if i > 0:
                    total += 1
            out.append(_summary(rows, total, sheet.title))
        return "\n\n".join(out)
    finally:
        book.close()


def read_table(path: Path) -> str:
    """CSV, TSV or XLSX as: sheet (XLSX), columns, rows, then the first TABLE_ROWS rows."""
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        return _xlsx(path)
    return _delimited(path, "\t" if suffix == ".tsv" else ",")
