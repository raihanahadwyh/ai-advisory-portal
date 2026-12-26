# ADR 0003: Retrieval with page-level provenance and an OCR fallback

**Status:** Accepted. Built and evaluated once with Gemini; results are in `implementation_status.md`.
**Date:** 26 December 2026

## Context and problem

Answers must cite a document and page, in two languages, over four PDFs totalling 506 pages. Any page may be an image without text.

## Requirements

R01 to R06.

## Alternatives considered

Whole PDFs in the prompt; fine-tuning; retrieval. For PDF text: PyMuPDF, pypdfium2, OCR on every page.

## Comparison

| Option | For | Against |
|---|---|---|
| Whole PDFs in the prompt | No index | Slow and costly per question; page claims come from the model |
| Fine-tuning | None here | Cannot cite; must retrain for each document |
| **Retrieval** | Code knows the source page | Needs indexing and evaluation |
| PyMuPDF | Mature | AGPL or commercial licence |
| **pypdfium2** | Permissive licence; text totals within 2% of PyMuPDF on three official files | Not thread-safe |
| OCR everywhere | Uniform | Slow, and less accurate than real text |

## Selected approach

Extract each page with pypdfium2. If it has fewer than 100 letters and digits, or a broken font map, run Tesseract on that page only. Keep the OCR text if its confidence is at least 60 and it found more. Store the PDF page, printed page and method for every page. Chunks of up to 2,400 characters (about one page) never cross pages. Search takes six passages in the user's language and four in the other, so the two MyDIGITAL editions cannot crowd out everything else.

## Technical justification

The citation is known before the model runs, because it comes from the page record. The model chooses evidence numbers, never page numbers. Code rejects statements with no evidence, with figures missing from the cited passage, or in the wrong language.

## Security and safety

PDF text is untrusted. It is passed as data, the model has no tools, and code checks its output.

## Performance and scalability

The 258 MB JDN file extracts in about 3 seconds. An image-only file of 104 pages took 110 seconds with OCR here.

## Consequences and trade-offs

A sentence that continues onto the next page is split. Diagrams and multi-column pages can extract out of order.

## Verification

Tests on the official files check page counts, sample text and the printed-page offset. Compared with the real text, OCR recovered a median of 96% of distinct words per page. In the first evaluation, an expected page was retrieved and cited for all 23 answerable questions.
