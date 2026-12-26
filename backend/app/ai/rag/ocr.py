"""Text recognition for pages without usable text.

Anything with a `recognise` method can replace Tesseract; nothing else needs to change.
"""

import io
import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Protocol

from PIL.Image import Image


@dataclass(frozen=True)
class OcrResult:
    text: str
    confidence: float  # mean word confidence, 0-100. This is not accuracy.


class OcrError(Exception):
    pass


class OcrEngine(Protocol):
    def recognise(self, image: Image) -> OcrResult: ...


class TesseractEngine:
    def __init__(self, languages: str, timeout_seconds: int):
        self.languages, self.timeout = languages, timeout_seconds

    def recognise(self, image: Image) -> OcrResult:
        binary = shutil.which("tesseract")
        if binary is None:
            raise OcrError("Tesseract is not installed")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", compress_level=1)
        try:
            result = subprocess.run(
                [binary, "stdin", "stdout", "-l", self.languages, "tsv"],
                input=buffer.getvalue(),
                capture_output=True,
                timeout=self.timeout,
                env={**os.environ, "OMP_THREAD_LIMIT": "1"},
                check=True,
            )
        except subprocess.TimeoutExpired as exc:
            raise OcrError("Tesseract timed out") from exc
        except subprocess.CalledProcessError as exc:
            raise OcrError("Tesseract could not read the page") from exc
        return parse_tsv(result.stdout.decode("utf-8", errors="replace"))


def parse_tsv(tsv: str) -> OcrResult:
    """Rebuild lines and paragraphs from Tesseract's one-word-per-row output."""
    text, confidences, previous = "", [], None
    for row in tsv.splitlines()[1:]:
        cells = row.split("\t")
        if len(cells) < 12 or not cells[11].strip():
            continue
        paragraph, line = tuple(cells[2:4]), tuple(cells[2:5])
        if previous is not None:
            text += " " if line == previous else "\n" if paragraph == previous[:2] else "\n\n"
        text += cells[11]
        confidences.append(float(cells[10]))
        previous = line
    return OcrResult(text, sum(confidences) / len(confidences) if confidences else 0.0)
