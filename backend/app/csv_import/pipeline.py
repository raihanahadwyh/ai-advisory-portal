"""CSV -> file checks -> structure -> cleaning -> schema -> quality checks -> a report and clean records.

Rules: a value that cannot be read is an error, never a guess. A missing value stays missing. Nothing is dropped
silently.
"""

import csv
import io
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field

from app.ai.ingestion import injection
from app.csv_import.reader import read, simplify
from app.csv_import.report import Report

MISSING = {"", "null", "n/a", "na", "none", "nil", "-", "–", "—", "tiada", "tbc", "tba"}


class Invalid(ValueError):
    """The value cannot be read. The message is for the person who corrects the file."""


@dataclass(frozen=True)
class Column:
    name: str  # the portal's name
    headers: tuple[str, ...]  # every accepted header, listed on purpose: similar names are never merged by guessing
    meaning: str
    read: Callable[[str], object] = str
    required: bool = False  # the column and a value in every row
    unique: bool = False
    known: Callable[[object], bool] | None = None  # an unknown value is a warning, not an error


@dataclass(frozen=True)
class Schema:
    version: str
    columns: tuple[Column, ...]


@dataclass
class Cleaned:
    report: Report
    records: list[dict] = field(default_factory=list)
    lines: list[int] = field(default_factory=list)  # the original line of each record


def clean(filename: str, data: bytes, schema: Schema) -> Cleaned:
    report = Report(filename=filename, schema_version=schema.version)
    names = {simplify(h): column for column in schema.columns for h in (column.name, *column.headers)}
    header, rows = read(filename, data, set(names), report)
    if not header:
        return Cleaned(report)
    columns = _match_header(header, names, schema, report)
    result = Cleaned(report)
    for line, cells in rows:
        before = sum(i.level == "error" for i in report.issues)
        record = {column.name: None for column in schema.columns}
        for position, column in columns.items():
            record[column.name] = _value(cells[position], column, line, report)
        if sum(i.level == "error" for i in report.issues) > before:
            report.rows_rejected += 1
            continue
        result.records.append(record)
        result.lines.append(line)
    _find_duplicates(result, schema)
    report.rows_valid = report.rows - report.rows_rejected
    return result


def tidy(text: str) -> str:
    """Same words, without invisible characters, line breaks and double spaces."""
    text = unicodedata.normalize("NFC", text)
    text = "".join(" " if c.isspace() else "" if unicodedata.category(c) in ("Cc", "Cf") else c for c in text)
    return " ".join(text.split())


def _match_header(header: list[str], names: dict, schema: Schema, report: Report) -> dict[int, Column]:
    columns: dict[int, Column] = {}
    for position, original in enumerate(header):
        column = names.get(simplify(original))
        if not original.strip():
            report.error(f"Column {position + 1} has no name", row=1)
        elif column is None:
            report.warn("Unknown column", "Not used, unless you add it to the schema.", row=1, column=tidy(original))
        elif column in columns.values():
            report.error("The same column appears twice", row=1, column=column.name, original=original)
        else:
            columns[position] = column
            report.header_mapping[original] = column.name
            if original not in (column.name, *column.headers):
                report.corrected("Header written differently", f"Read as {column.name}.", 1, column.name, original)
    for column in schema.columns:
        if column not in columns.values():
            if column.required:
                report.error("A required column is missing", row=1, column=column.name)
            else:
                report.warn("The column is missing", "Its values are unknown.", row=1, column=column.name)
    return columns


def _value(original: str, column: Column, line: int, report: Report) -> object:
    text = tidy(original)
    if text != original:
        report.corrected("Extra spaces or invisible characters", "Removed.", line, column.name, original)
    if text.casefold() in MISSING:
        report.missing_values += 1
        if column.required:
            report.error("A required value is missing", line, column.name, original)
        else:
            report.warn("No value", "Kept as unknown.", line, column.name, original)
        return None
    if injection.find(text):
        report.error("The text contains instructions to an AI", line, column.name, text)
        return None
    if _formula(text):
        report.warn("Looks like a spreadsheet formula", "Kept as plain text, never run.", line, column.name, text)
    if re.search(r"<\s*[a-z/!]", text, re.IGNORECASE):
        report.warn("Looks like HTML", "Kept as plain text, never run.", line, column.name, text)
    try:
        value = column.read(text)
    except Invalid as exc:
        report.error(str(exc), line, column.name, text)
        return None
    if value != text:
        report.standardised[column.name] = report.standardised.get(column.name, 0) + 1
    if column.known and not column.known(value):
        report.warn("New value", "Check that it is not a typing mistake.", line, column.name, text)
    return value


def _find_duplicates(result: Cleaned, schema: Schema) -> None:
    keys = [c.name for c in schema.columns if c.unique]
    for key in keys:
        seen: dict[object, int] = {}
        for line, record in zip(result.lines, result.records, strict=True):
            value = str(record[key]).casefold()
            if value in seen:
                result.report.duplicates += 1
                result.report.rows_rejected += 1
                result.report.error(f"Already used in row {seen[value]}", line, key, str(record[key]))
            seen.setdefault(value, line)
    rows: dict[str, int] = {}
    for line, record in zip(result.lines, result.records, strict=True):
        content = repr([v for name, v in record.items() if name not in keys]).casefold()
        if content in rows:
            result.report.duplicates += 1
            result.report.warn(f"Same details as row {rows[content]}", "Kept. Check that both are needed.", line)
        rows.setdefault(content, line)


def _formula(text: str) -> bool:
    return text[0] in "=+@" or (text[0] == "-" and not re.match(r"-\s*[\d.]", text))


def to_csv(records: list[dict]) -> str:
    """The cleaned copy. A leading ' stops a spreadsheet from running a cell as a formula."""

    def cell(value: object) -> object:
        if isinstance(value, list | tuple):
            value = "/".join(value)
        elif isinstance(value, bool):
            value = "yes" if value else "no"
        return f"'{value}" if isinstance(value, str) and value and _formula(value) else value

    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(records[0]) if records else [], lineterminator="\n")
    writer.writeheader()
    writer.writerows({name: cell(value) for name, value in record.items()} for record in records)
    return out.getvalue()
