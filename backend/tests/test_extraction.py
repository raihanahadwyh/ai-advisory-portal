from concurrent.futures import ThreadPoolExecutor

import pytest

from app.ai.ingestion import sandbox
from app.ai.rag.extraction import ExtractedPage, assign_printed_pages, clean_text, extract_pages, has_usable_text
from app.ai.rag.ocr import OcrError, OcrResult, TesseractEngine, parse_tsv
from app.core.config import REPO_ROOT
from tests.pdfs import BODY, make_pdf

OPTIONS = {"min_characters": 100, "min_confidence": 60, "dpi": 200}


class FakeOcr:
    def __init__(self, text="", confidence=90.0, error=None):
        self.result, self.error, self.calls = OcrResult(text, confidence), error, 0

    def recognise(self, image):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


def run(tmp_path, content, ocr):
    path = tmp_path / "file.pdf"
    path.write_bytes(content)
    return list(extract_pages(path, ocr, **OPTIONS))


def test_ocr_runs_only_on_pages_that_need_it(tmp_path):
    ocr = FakeOcr("Recognised text from the scan")
    pages = run(tmp_path, make_pdf([BODY], ("image", "scan"), [BODY]), ocr)
    assert [p.method for p in pages] == ["text", "ocr", "text"]
    assert ocr.calls == 1 and pages[1].ocr_confidence == 90


def test_short_real_text_beats_worse_ocr(tmp_path):
    [page] = run(tmp_path, make_pdf(["CHAPTER 2 THE DIGITAL ECONOMY"]), FakeOcr("CHAPT"))
    assert page.method == "text" and page.text == "CHAPTER 2 THE DIGITAL ECONOMY"


def test_low_confidence_ocr_is_discarded(tmp_path):
    [page] = run(tmp_path, make_pdf(None), FakeOcr("ee J, noise from a picture", 43))
    assert page.method == "empty" and page.text == ""


def test_ocr_failure_is_recorded_and_other_pages_continue(tmp_path):
    pages = run(tmp_path, make_pdf(None, [BODY]), FakeOcr(error=OcrError("Tesseract is not installed")))
    assert pages[0].ocr_error and pages[1].method == "text"


def test_real_tesseract_reads_a_scanned_page(tmp_path):
    [page] = run(tmp_path, make_pdf(("image", "Kerajaan Malaysia 2025")), TesseractEngine("eng+msa", 60))
    assert page.method == "ocr" and "Kerajaan Malaysia 2025" in page.text


def test_parallel_extraction_is_safe(tmp_path):
    """PDFium cannot run in two threads, so each file gets its own process."""
    path = tmp_path / "file.pdf"
    path.write_bytes(make_pdf(*[[f"{BODY} page {n}"] for n in range(15)]))
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda _: [p.text for p in sandbox.extract(path)], range(4)))
    assert all(r == results[0] and len(r) == 15 for r in results)


def test_cleaning():
    assert (
        clean_text("per\ufffe\nkhidmatan\r\n  awam \t digital\x00\n\n\n\nakhir")
        == "perkhidmatan\nawam digital\n\nakhir"
    )


def test_unreadable_font_counts_as_no_text():
    assert not has_usable_text("a" * 120 + "\ue001" * 60, 100)
    assert has_usable_text("a" * 120, 100)


def test_tsv_keeps_lines_and_ignores_blank_words():
    row = "5\t1\t{}\t1\t{}\t1\t0\t0\t0\t0\t{}\t{}"
    words = [(1, 1, 90, "AI"), (1, 1, 80, "Governance"), (1, 2, 70, "Guide"), (1, 2, -1, " "), (2, 1, 60, "End")]
    tsv = "\n".join(["header", *(row.format(*word) for word in words)])
    assert parse_tsv(tsv) == OcrResult("AI Governance\nGuide\n\nEnd", 75)


def _pages(texts):
    return [ExtractedPage(i, t, "text") for i, t in enumerate(texts, 1)]


def test_printed_numbers_are_inferred_from_a_constant_offset():
    # Two unnumbered front pages, then 1, 2, 3...; page 5 has no visible number.
    pages = _pages(
        ["Cover", "Contents"] + [f"Header\nBody 2025\n{n}" if n != 3 else "Picture page" for n in range(1, 11)]
    )
    assign_printed_pages(pages)
    assert [p.printed_page for p in pages] == [None, None, *range(1, 11)]


def test_printed_numbers_stay_unknown_without_agreement():
    pages = _pages([f"Budget\n{n * n}" for n in range(1, 13)])
    assign_printed_pages(pages)
    assert all(p.printed_page is None for p in pages)


# Measured on the official files, December 2026. Skipped when the files are absent.
OFFICIAL = {
    "Garis_Panduan_Pengadaptasian_Kecerdasan_Buatan_AI_Sektor_Awam.pdf": (158, 1, 31, "Memahami keupayaan"),
    "Rangka_Tindakan_Blueprint_Ekonomi_Digital_Malaysia_MyDIGITAL.pdf": (104, 0, 45, "MAMPU"),
    "National_Guidelines_on_AI_Governance_and_Ethics_AIGE.pdf": (140, 10, 49, "ACCOUNTABILITY"),
    "Malaysia_Digital_Economy_Blueprint_MyDIGITAL.pdf": (104, 0, 45, "MAMPU"),
}


@pytest.mark.official
@pytest.mark.parametrize("filename", OFFICIAL)
def test_official_documents(filename):
    path = REPO_ROOT / "data" / "documents" / filename
    if not path.exists():
        pytest.skip("official PDF not present")
    count, offset, sample, phrase = OFFICIAL[filename]
    pages = list(extract_pages(path, TesseractEngine("eng+msa", 60), **OPTIONS))
    assign_printed_pages(pages)
    assert len(pages) == count and phrase in pages[sample - 1].text
    assert {p.pdf_page - p.printed_page for p in pages if p.printed_page} == {offset}
    assert sum(p.method == "text" for p in pages) >= count * 0.95 - 1
