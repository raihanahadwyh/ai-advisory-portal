# Implementation Status

**As of:** 26 December 2026, evening. Document Q&A was built a day early.

| Capability | Requirements | Status | Evidence |
|---|---|---|---|
| Login, logout, two roles | R13 | Implemented and tested | `tests/test_auth.py`; browser run |
| Server-side permissions on document routes | R14 | Implemented and tested | Every document route, signed out and as public user |
| Upload, list, delete, process again | R01, R14 | Implemented and tested | `tests/test_documents_api.py`; all four official PDFs uploaded in a browser |
| Page extraction with OCR fallback | R01, R06 | Implemented and tested | `tests/test_extraction.py`; results below |
| Printed and PDF page numbers | R04 | Implemented and tested for storage; not yet used in citations | Offsets checked on all four files |
| Secrets kept out of Git | R18 | Implemented and tested | `.gitignore`, `.env.example`, history scan |
| Request IDs, JSON logs, health check, safe errors | - | Implemented and tested | API tests and outage checks |
| Setup guide and Docker Compose | R22 | Implemented but not fully tested | You ran the foundation with `docker compose up --build` on your computer and uploaded all four PDFs. This version still needs the same run |
| Chunking, embeddings, search | R02, R06 | Implemented but not fully tested | Automated tests; all four PDFs indexed (583 passages) with a stand-in service. The first real run indexed 995 of 1,025 passages under the old settings, then reached the free daily limit; settings since changed |
| Cited answers, abstention, reply language | R03-R05 | Implemented but not fully tested | Rules tested with a scripted model. **Answer quality is unknown until the evaluation runs** |
| Guardrails and masking of IC, phone and email | R17 | Implemented but not fully tested | Refusal paths and masking tested; Gemini's judgement is not |
| Query log and admin page | R16 | Implemented and tested for questions | Every outcome type; public user blocked |
| Recommender | R07-R12 | Proposed but not implemented | 28 December |
| Security note, video, submission | R23-R25 | Proposed but not implemented | 28-29 December |

## Test evidence

86 automated tests pass on Python 3.13 and PostgreSQL 16.16, including four that read the official PDFs.

| Document | Pages | PDF text | OCR | No text | Printed page |
|---|---:|---:|---:|---:|---|
| JDN guideline (BM) | 158 | 156 | 1 | 1 | PDF page minus 1 |
| AIGE (English) | 140 | 136 | 1 | 3 | PDF page minus 10 |
| MyDIGITAL (BM) | 104 | 99 | 0 | 5 | Same |
| MyDIGITAL (English) | 104 | 99 | 0 | 5 | Same |

Failure checks run by hand on the foundation version: duplicate file, upload cancelled halfway, process killed during OCR, backend down, database down. Each gave a controlled result.

**These tests do not show** that answers are correct or that the app copes with many users.

## Known limitations

- Pages with diagrams or several columns can have text in the wrong order.
- "No text" pages are blanks, or covers whose OCR was too poor to keep.
- Printed numbers are unknown for front matter and other pages outside the numbered range.
- The interface is in English only.

## Outstanding

1. Index the documents with Gemini and run `python -m app.cli eval` on your computer.
2. Review the expected pages in `backend/evals/questions.json`, which the assistant drafted.
3. Tune the similarity floor and prompts from the results.
4. Recommender, security note, video and submission.
