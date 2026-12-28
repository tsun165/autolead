"""Read an .xlsx / .csv into a header row and data rows, whatever banners and merged cells sit on top."""

import csv
import io
from dataclasses import dataclass

from openpyxl import load_workbook

from src.imports.mapping import header_score, match

MAX_ROWS = 200
SCAN_ROWS = 20  # the header row is looked for in the first rows only


class FileUnsupportedError(ValueError):
    pass


class NoHeaderError(ValueError):
    pass


class TooManyRowsError(ValueError):
    pass


@dataclass
class Sheet:
    header_row: int  # 1-based, as the consultant sees it in Excel
    headers: list[str]
    rows: list[tuple[int, dict[str, object]]]  # (row number, {header: original value})


def _grid(filename: str, data: bytes) -> list[list[object]]:
    name = filename.lower()
    if name.endswith(".xlsx"):
        try:
            sheet = load_workbook(io.BytesIO(data), data_only=True).worksheets[0]
        except Exception as error:
            raise FileUnsupportedError(filename) from error
        return [list(row) for row in sheet.iter_rows(values_only=True)]
    if name.endswith(".csv"):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise FileUnsupportedError(filename) from error
        return [list(row) for row in csv.reader(io.StringIO(text))]
    raise FileUnsupportedError(filename)


def _blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def read(filename: str, data: bytes) -> Sheet:
    grid = _grid(filename, data)
    scores = [header_score(row) for row in grid[:SCAN_ROWS]]
    if not scores or max(scores) < 2:
        raise NoHeaderError(filename)
    index = scores.index(max(scores))
    width = len(grid[index])
    headers = [str(h).strip() if not _blank(h) else f"Cột {i + 1}" for i, h in enumerate(grid[index])]
    rows = []
    for offset, row in enumerate(grid[index + 1 :], start=index + 2):
        cells = list(row) + [None] * (width - len(row))
        if all(_blank(c) for c in cells):
            continue
        rows.append((offset, {h: c for h, c in zip(headers, cells, strict=False) if not _blank(c)}))
    if len(rows) > MAX_ROWS:
        raise TooManyRowsError(filename)
    fields = {match(h)[0] for h in headers}
    if "full_name" not in fields or not {"phone", "zalo", "messenger", "zalo_messenger"} & fields:
        raise NoHeaderError(filename)  # a name column and a contact column at least
    return Sheet(header_row=index + 1, headers=headers, rows=rows)
