"""PDF to page text. Each page is handled on its own: PDF text first, OCR only if needed."""

import re
import threading
import unicodedata
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium

from app.ai.rag.ocr import OcrEngine, OcrError
from app.database.models import ExtractionMethod

# PDFium is not thread-safe, and uploads and background jobs run in different
# threads. Every PDFium call must hold this lock. OCR runs outside it.
_PDFIUM_LOCK = threading.Lock()


class PdfError(Exception):
    """The file cannot be processed. The message is safe to show to an admin."""


@dataclass
class ExtractedPage:
    pdf_page: int
    text: str
    method: ExtractionMethod
    ocr_confidence: float | None = None
    printed_page: int | None = None
    ocr_error: str | None = None


def count_pages(path: Path) -> int:
    """Open the file to prove that it is a readable PDF."""
    with _PDFIUM_LOCK:
        pdf = _open(path)
        try:
            return len(pdf)
        finally:
            pdf.close()


def extract_pages(
    path: Path, ocr: OcrEngine, *, min_characters: int, min_confidence: float, dpi: int
) -> Iterator[ExtractedPage]:
    with _PDFIUM_LOCK:
        pdf = _open(path)
        total = len(pdf)
    try:
        for index in range(total):
            yield _extract_page(pdf, index, ocr, min_characters, min_confidence, dpi)
    finally:
        with _PDFIUM_LOCK:
            pdf.close()


def _open(path: Path) -> pdfium.PdfDocument:
    try:
        return pdfium.PdfDocument(path)
    except pdfium.PdfiumError as exc:
        if "password" in str(exc).lower():
            raise PdfError("The PDF is password-protected.") from exc
        raise PdfError("The file is damaged or is not a valid PDF.") from exc


def _extract_page(
    pdf, index: int, ocr: OcrEngine, min_characters: int, min_confidence: float, dpi: int
) -> ExtractedPage:
    with _PDFIUM_LOCK:
        page = pdf[index]
        try:
            raw = page.get_textpage().get_text_range()
            image = None if has_usable_text(raw, min_characters) else _render(page, dpi)
        finally:
            page.close()

    text = clean_text(raw)
    method = ExtractionMethod.TEXT if text else ExtractionMethod.EMPTY
    if image is None:
        return ExtractedPage(index + 1, text, method)
    try:
        result = ocr.recognise(image)
    except OcrError as exc:
        return ExtractedPage(index + 1, text, method, ocr_error=str(exc))
    recognised = clean_text(result.text)
    # A chapter cover may have little text but still be read correctly from the
    # PDF, so OCR wins only when it is confident and finds more.
    if result.confidence >= min_confidence and _characters(recognised) > _characters(text):
        return ExtractedPage(index + 1, recognised, ExtractionMethod.OCR, round(result.confidence, 1))
    return ExtractedPage(index + 1, text, method)


def _render(page, dpi: int):
    return page.render(scale=dpi / 72, grayscale=True).to_pil()


def _characters(text: str) -> int:
    return sum(c.isalnum() for c in text)


def has_usable_text(raw: str, min_characters: int) -> bool:
    if _characters(raw) < min_characters:
        return False
    # Fonts without a character map come out as replacement or private-use characters.
    broken = sum(c == "\ufffd" or "\ue000" <= c <= "\uf8ff" for c in raw)
    return broken < 0.2 * len(raw)


def clean_text(raw: str) -> str:
    text = unicodedata.normalize("NFC", raw).replace("\r\n", "\n").replace("\r", "\n")
    # PDFium marks a hyphen at a line break with U+FFFE.
    text = re.sub("\ufffe\n?", "", text).replace("\u00ad", "")
    text = "".join(c for c in text if c == "\n" or unicodedata.category(c) not in ("Cc", "Co"))
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def assign_printed_pages(pages: list[ExtractedPage]) -> None:
    """Infer the page numbers printed in headers and footers.

    Each number beginning or ending one of a page's outer lines votes for an offset
    (PDF page minus printed page). A real page number gives the same offset on
    many pages; a year or list number does not. Without a clear winner, printed
    pages stay unknown instead of being guessed.
    """
    offsets = {page.pdf_page: _candidate_offsets(page) for page in pages}
    votes = Counter(offset for found in offsets.values() for offset in found)
    if not votes:
        return
    offset, count = votes.most_common(1)[0]
    pages_with_text = sum(page.method != ExtractionMethod.EMPTY for page in pages)
    if count < max(5, pages_with_text * 0.4):
        return
    confirmed = [number for number, found in offsets.items() if offset in found]
    for page in pages:
        if confirmed[0] <= page.pdf_page <= confirmed[-1]:
            page.printed_page = page.pdf_page - offset


def _candidate_offsets(page: ExtractedPage) -> set[int]:
    lines = [line for line in page.text.split("\n") if line]
    found = set()
    for line in lines[:3] + lines[-3:]:
        for match in re.finditer(r"^\d{1,4}(?=\s|$)|(?<=\s)\d{1,4}$", line):
            printed = int(match.group())
            if 1 <= printed <= page.pdf_page:
                found.add(page.pdf_page - printed)
    return found
