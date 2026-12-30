"""What happened to a file: every correction, warning and error, with its row and column."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from app.csv_import.messages import MESSAGES

PIPELINE_VERSION = "1"  # change it when the cleaning rules change


class Level(StrEnum):
    CORRECTED = "corrected"  # fixed safely; the meaning did not change
    WARNING = "warning"  # a person must look, then accept it
    ERROR = "error"  # nothing from this file is imported


class Issue(BaseModel):
    level: Level
    code: str
    params: dict[str, str | int] = {}
    row: int | None = None  # line in the original file, as a spreadsheet shows it
    column: str | None = None
    original: str | None = None

    def problem(self, language: str = "en") -> str:
        return MESSAGES[self.code][language == "ms"].format(**self.params)

    def action(self, language: str = "en") -> str:
        return MESSAGES[self.code][2][language == "ms"]


class Report(BaseModel):
    filename: str
    sha256: str = ""
    processed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    pipeline_version: str = PIPELINE_VERSION
    schema_version: str = ""
    encoding: str = ""
    delimiter: str = ""
    header_mapping: dict[str, str] = {}  # original header -> the portal's name
    rows: int = 0
    rows_valid: int = 0
    rows_rejected: int = 0
    missing_values: int = 0
    duplicates: int = 0
    standardised: dict[str, int] = {}  # field -> values rewritten in the portal's format
    issues: list[Issue] = []

    def add(self, level: Level, code: str, row=None, column=None, original: str | None = None, **params) -> None:
        if original is not None and len(original) > 120:
            original = original[:117] + "..."
        self.issues.append(Issue(level=level, code=code, params=params, row=row, column=column, original=original))

    def error(self, code: str, row=None, column=None, original: str | None = None, **params) -> None:
        self.add(Level.ERROR, code, row, column, original, **params)

    def warn(self, code: str, row=None, column=None, original: str | None = None, **params) -> None:
        self.add(Level.WARNING, code, row, column, original, **params)

    def corrected(self, code: str, row=None, column=None, original: str | None = None, **params) -> None:
        self.add(Level.CORRECTED, code, row, column, original, **params)

    def count(self, level: Level) -> int:
        return sum(issue.level == level for issue in self.issues)

    @property
    def importable(self) -> bool:
        return not self.count(Level.ERROR)

    @property
    def needs_a_person(self) -> bool:
        return bool(self.count(Level.WARNING))

    @property
    def verdict(self) -> str:
        if not self.importable:
            return "REJECTED"
        return "NEEDS APPROVAL" if self.needs_a_person else "READY"

    def text(self) -> str:
        """For the command line."""
        lines = [
            f"File          {self.filename} ({self.encoding or 'unknown encoding'}, separator {self.delimiter!r})",
            f"SHA-256       {self.sha256}",
            f"Checked       {self.processed_at:%Y-%m-%d %H:%M} UTC, "
            f"pipeline {self.pipeline_version}, schema {self.schema_version}",
            f"Rows          {self.rows} read, {self.rows_valid} valid, {self.rows_rejected} rejected",
            f"Values        {self.missing_values} missing, {self.duplicates} duplicates, "
            f"{sum(self.standardised.values())} put in the portal's format",
            f"Issues        {self.count(Level.ERROR)} errors, {self.count(Level.WARNING)} warnings, "
            f"{self.count(Level.CORRECTED)} corrected",
            f"Result        {self.verdict}",
        ]
        for level in (Level.ERROR, Level.WARNING, Level.CORRECTED):
            for issue in (i for i in self.issues if i.level == level):
                place = ", ".join(
                    part for part in (f"row {issue.row}" if issue.row else "", issue.column or "") if part
                )
                value = f" [{issue.original!r}]" if issue.original is not None else ""
                start = f"  {level.upper():9} {place + ': ' if place else ''}"
                lines.append(f"{start}{issue.problem()}{value}. {issue.action()}")
        return "\n".join(lines)
