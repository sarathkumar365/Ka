"""Spreadsheets as text the model can read: a short header (sheet, columns, row count), then every
row tab-separated. A short table goes to the model whole; a long one as an outline whose start is
the header and first rows, and files_read / files_search reach the rest."""

import csv
from pathlib import Path

MAX_CELL = 200  # characters kept from one cell


def _text(rows: list[list[str]], sheet: str | None = None) -> str:
    head = rows[0] if rows else []
    lines = [f"sheet: {sheet}"] if sheet else []
    lines += [f"columns: {', '.join(head)}", f"rows: {max(len(rows) - 1, 0)}"]
    lines += ["\t".join(r) for r in rows[1:]]
    return "\n".join(lines)


def _cells(row) -> list[str]:
    return ["" if v is None else str(v)[:MAX_CELL] for v in row]


def _delimited(path: Path, delimiter: str) -> str:
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        return _text([_cells(row) for row in csv.reader(f, delimiter=delimiter)])


def _xlsx(path: Path) -> str:
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        return "\n\n".join(
            _text([_cells(row) for row in sheet.iter_rows(values_only=True)], sheet.title)
            for sheet in book.worksheets
        )
    finally:
        book.close()


def read_table(path: Path) -> str:
    """CSV, TSV or XLSX as: sheet (XLSX), columns, rows, then every row."""
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        return _xlsx(path)
    return _delimited(path, "\t" if suffix == ".tsv" else ",")
