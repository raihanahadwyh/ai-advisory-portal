"""PDF to page text. Each page is handled on its own: PDF text first, OCR only if needed."""

import ctypes
import re
import unicodedata
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as raw

from app.ai.ingestion.injection import find
from app.ai.rag.ocr import OcrEngine, OcrError
from app.database.models import ExtractionMethod

# Runs only inside ingestion/worker.py, in a process with a single thread: PDFium is not thread-safe.
_MAX_PIXELS = 60_000_000  # a page with absurd dimensions must not fill the memory


class PdfError(Exception):
    """The file cannot be processed. The message is a short code, safe to show to an admin."""


@dataclass
class ExtractedPage:
    pdf_page: int
    text: str
    method: ExtractionMethod
    ocr_confidence: float | None = None
    printed_page: int | None = None
    ocr_error: str | None = None
    hidden: bool = False  # text that a reader cannot see gives orders to an AI


def extract_pages(
    path: Path, ocr: OcrEngine, *, min_characters: int, min_confidence: float, dpi: int, only: list[int] | None = None
) -> Iterator[ExtractedPage]:
    pdf = _open(path)
    try:
        for index in range(len(pdf)) if only is None else [number - 1 for number in only]:
            yield _extract_page(pdf, index, ocr, min_characters, min_confidence, dpi)
    finally:
        pdf.close()


def _open(path: Path) -> pdfium.PdfDocument:
    try:
        return pdfium.PdfDocument(path)
    except pdfium.PdfiumError as exc:
        if "password" in str(exc).lower():
            raise PdfError("encrypted") from exc
        raise PdfError("damaged") from exc


def _extract_page(
    pdf, index: int, ocr: OcrEngine, min_characters: int, min_confidence: float, dpi: int
) -> ExtractedPage:
    page = pdf[index]
    try:
        found = page.get_textpage().get_text_range()
        image = None if has_usable_text(found, min_characters) else _render(page, dpi)
        hidden = bool(find(found)) and _is_hidden(page)
    finally:
        page.close()

    text = clean_text(found)
    method = ExtractionMethod.TEXT if text else ExtractionMethod.EMPTY
    if image is None:
        return ExtractedPage(index + 1, text, method, hidden=hidden)
    try:
        result = ocr.recognise(image)
    except OcrError as exc:
        return ExtractedPage(index + 1, text, method, ocr_error=str(exc), hidden=hidden)
    recognised = clean_text(result.text)
    # A chapter cover may have little text but still be read correctly from the
    # PDF, so OCR wins only when it is confident and finds more.
    if result.confidence >= min_confidence and _characters(recognised) > _characters(text):
        return ExtractedPage(index + 1, recognised, ExtractionMethod.OCR, round(result.confidence, 1))
    return ExtractedPage(index + 1, text, method, hidden=hidden)


def _render(page, dpi: int):
    width, height = page.get_size()
    scale = min(dpi / 72, (_MAX_PIXELS / max(width * height, 1)) ** 0.5)
    return page.render(scale=scale, grayscale=True).to_pil()


def _is_hidden(page) -> bool:
    """Whether the orders to an AI are in text that a reader would not see: tiny, white or invisible."""
    text, unseen = page.get_textpage(), []
    for index in range(text.count_chars()):
        red, green, blue, alpha = (ctypes.c_uint() for _ in range(4))
        raw.FPDFText_GetFillColor(text, index, red, green, blue, alpha)
        faint = min(red.value, green.value, blue.value) >= 240 or alpha.value < 25
        tiny = raw.FPDFText_GetFontSize(text, index) < 4
        invisible = raw.FPDFTextObj_GetTextRenderMode(raw.FPDFText_GetTextObject(text, index)) == 3
        if faint or tiny or invisible:
            unseen.append(chr(raw.FPDFText_GetUnicode(text, index)))
    return bool(find("".join(unseen)))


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
    text = "".join(c for c in text if c == "\n" or unicodedata.category(c) not in ("Cc", "Cf", "Co"))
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
