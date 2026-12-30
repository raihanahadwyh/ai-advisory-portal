"""Opens an untrusted CSV: is it really a CSV, can it be read reliably, and does every row have the same columns?"""

import csv
import hashlib
import io
from pathlib import PurePath

from app.csv_import.report import Report

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000
DELIMITERS = (",", ";", "\t")
_OTHER_FORMATS = {
    b"PK\x03\x04": "excel", b"\xd0\xcf\x11\xe0": "excel", b"%PDF": "not_csv",
    b"\xff\xfe": "not_utf8", b"\xfe\xff": "not_utf8",
}  # fmt: skip


def read(filename: str, data: bytes, known_headers: set[str], report: Report) -> tuple[list[str], list[tuple]]:
    """The header and (line number, cells) for each row. Anything unreliable is an error in the report."""
    nothing: tuple[list[str], list[tuple]] = ([], [])
    report.sha256 = hashlib.sha256(data).hexdigest()
    if PurePath(filename).name != filename or "\\" in filename or not filename.lower().endswith(".csv"):
        report.error("bad_name")
        return nothing
    if not data.strip():
        report.error("empty_file")
        return nothing
    if len(data) > MAX_BYTES:
        report.error("too_big", mb=MAX_BYTES // 1024 // 1024)
        return nothing
    other = next((code for start, code in _OTHER_FORMATS.items() if data.startswith(start)), None)
    if other or b"\x00" in data:
        report.error(other or "not_csv")
        return nothing
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Guessing the encoding could silently change names and prices.
        report.error("not_utf8")
        return nothing
    report.encoding = "UTF-8 with BOM" if data.startswith(b"\xef\xbb\xbf") else "UTF-8"
    if "\ufffd" in text:
        report.error("damaged_text")

    delimiter = _delimiter(text, known_headers)
    if delimiter is None:
        report.error("no_header")
        return nothing
    report.delimiter = delimiter
    return _rows(text, delimiter, report)


def simplify(header: str) -> str:
    """For comparing headers only: 'Lead time (wks)' and 'LEAD_TIME  WKS' are equal."""
    return " ".join("".join(c if c.isalnum() else " " for c in header.casefold()).split())


def _delimiter(text: str, known_headers: set[str]) -> str | None:
    """The separator that finds the most known columns, so a comma inside a description cannot mislead it."""
    found = {}
    for delimiter in DELIMITERS:
        try:
            header = next(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True), [])
        except csv.Error:
            continue
        found[delimiter] = sum(simplify(cell) in known_headers for cell in header)
    best = max(found, key=found.get, default=None)
    return best if best is not None and found[best] else None


def _rows(text: str, delimiter: str, report: Report) -> tuple[list[str], list[tuple]]:
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    rows, start = [], 1
    try:
        for cells in reader:
            rows.append((start, cells))
            start = reader.line_num + 1
            if len(rows) > MAX_ROWS + 1:
                report.error("too_many_rows", n=MAX_ROWS)
                return [], []
    except csv.Error:
        report.error("broken_row", row=start)
        return [], []
    header, body = rows[0][1], []
    while header and not header[-1].strip() and all(not c.strip() for _, r in rows[1:] for c in r[len(header) - 1 :]):
        header = header[:-1]  # Excel often leaves empty columns at the end
        report.corrected("empty_column")
    for line, cells in rows[1:]:
        if not any(cell.strip() for cell in cells):
            report.corrected("empty_row", row=line)
            continue
        report.rows += 1
        extra = cells[len(header) :]
        if len(cells) < len(header) or any(cell.strip() for cell in extra):
            report.error("row_length", row=line, found=len(cells), wanted=len(header))
            report.rows_rejected += 1
            continue
        body.append((line, cells[: len(header)]))
    if not report.rows:
        report.error("no_rows")
    return header, body
