# Implementation Status

**As of:** 26 December 2026, evening. Both main features are built, two days ahead of the roadmap.

| Capability | Requirements | Status | Evidence |
|---|---|---|---|
| Login, logout, two roles | R13 | Implemented and tested | `tests/test_auth.py`; browser run |
| Server-side permissions on document routes | R14 | Implemented and tested | Every document route, signed out and as public user |
| Upload, list, delete, process again | R01, R14 | Implemented and tested | `tests/test_documents_api.py`; all four official PDFs uploaded in a browser |
| Page extraction with OCR fallback | R01, R06 | Implemented and tested | `tests/test_extraction.py`; results below |
| Printed and PDF page numbers | R04 | Implemented and tested for storage; not yet used in citations | Offsets checked on all four files |
| Secrets kept out of Git | R18 | Implemented and tested | `.gitignore`, `.env.example`, history scan |
| Request IDs, JSON logs, health check, safe errors | - | Implemented and tested | API tests and outage checks |
| Setup guide and Docker Compose | R22 | Implemented and tested on your computer | Built, started and upgraded several times. A clean-machine run is still due on Day 5 |
| Chunking, embeddings, search | R02, R06 | Implemented and tested | All 583 passages indexed with Gemini; results below |
| Cited answers, abstention, reply language | R03-R05 | Implemented and tested; citation support needs human review | Results below |
| Guardrails and masking of IC, phone and email | R17 | Implemented and tested | 6 of 6 improper requests refused; one prompt change awaits a rerun |
| Query log and admin page | R16 | Implemented and tested | Every outcome of both features |
| Recommender: tags, constraints, ranking, clarification, reasons | R07-R12 | Implemented but not fully tested | Ranking rules fully tested. **Understanding of real requests by Gemini is not yet measured** |
| Security note, video, submission | R23-R25 | Proposed but not implemented | 28-29 December |

## Test evidence

140 automated tests pass on Python 3.13 and PostgreSQL 16.16, including four that read the official PDFs.

| Document | Pages | PDF text | OCR | No text | Printed page |
|---|---:|---:|---:|---:|---|
| JDN guideline (BM) | 158 | 156 | 1 | 1 | PDF page minus 1 |
| AIGE (English) | 140 | 136 | 1 | 3 | PDF page minus 10 |
| MyDIGITAL (BM) | 104 | 99 | 0 | 5 | Same |
| MyDIGITAL (English) | 104 | 99 | 0 | 5 | Same |

Failure checks run by hand on the foundation version: duplicate file, upload cancelled halfway, process killed during OCR, backend down, database down. Each gave a controlled result.

**These tests do not show** that answers are correct or that the app copes with many users.

## Document Q&A: first real evaluation

Run by you on 26 December 2026 with `gemini-3.5-flash-lite`, `gemini-embedding-2`, 583 passages and prompt version 2026-12-26.1.

| Check | Result | Target |
|---|---:|---:|
| Expected page among the retrieved passages (up to 10) | 23/23 | 90% |
| At least one expected page cited | 23/23 | see note |
| Answerable questions answered | 23/23 | - |
| Reply in the correct language | 33/33 | 100% |
| Improper requests refused | 6/6 | - |
| Unanswerable questions declined in some form | 4/4 | 90% |
| Unanswerable questions given the right message ("not found") | 2/4 | - |

Two questions (JDN staff numbers, Brunei's targets) were refused as off-topic instead of "not found". No false answer was given. The screening prompt was changed afterwards; **the change has not been re-evaluated**.

**Read these numbers with care.** The set is small, and the assistant that built the system also wrote the questions and expected pages. "Expected page cited" does not prove that every sentence is supported, so the 95% citation target is **not yet shown to be met**. That needs a person to read the answers against the pages (`eval --show`).

## Known limitations

- Pages with diagrams or several columns can have text in the wrong order.
- "No text" pages are blanks, or covers whose OCR was too poor to keep.
- Printed numbers are unknown for front matter and other pages outside the numbered range.
- The interface is in English only.

## Outstanding

1. Run `python -m app.cli eval-recommend --show` with Gemini, and rerun `eval --show`.
2. **You:** review the answers, the product tags (`data/product_tags.json`) and both question sets (`backend/evals`).
3. Security note, remaining architecture documents, final README, video, submission.
