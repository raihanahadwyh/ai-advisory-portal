# Implementation Status

**As of:** 26 December 2026, end of the foundation session (Day 2).

| Capability | Requirements | Status | Evidence |
|---|---|---|---|
| Login, logout, two roles | R13 | Implemented and tested | `tests/test_auth.py`; browser run |
| Server-side permissions on document routes | R14 | Implemented and tested | Every document route, signed out and as public user |
| Upload, list, delete, process again | R01, R14 | Implemented and tested | `tests/test_documents_api.py`; all four official PDFs uploaded in a browser |
| Page extraction with OCR fallback | R01, R06 | Implemented and tested | `tests/test_extraction.py`; results below |
| Printed and PDF page numbers | R04 | Implemented and tested for storage; not yet used in citations | Offsets checked on all four files |
| Secrets kept out of Git | R18 | Implemented and tested | `.gitignore`, `.env.example`, history scan |
| Request IDs, JSON logs, health check, safe errors | - | Implemented and tested | API tests and outage checks |
| Setup guide | R22 | Partially implemented | Local steps run from a fresh clone |
| **Docker Compose** | R22 | **Implemented but not tested** | Configuration parses. Images have never been built, because this workspace cannot reach Docker Hub |
| Chunking, embeddings, search, cited answers | R02-R05 | Proposed but not implemented | 27 December |
| Guardrails and query log | R16, R17 | Proposed but not implemented | 27-28 December |
| Recommender | R07-R12 | Proposed but not implemented | 28 December |
| Security note, video, submission | R23-R25 | Proposed but not implemented | 28-29 December |

## Test evidence

47 automated tests pass on Python 3.13 and PostgreSQL 16.16, including four that read the official PDFs.

| Document | Pages | PDF text | OCR | No text | Printed page |
|---|---:|---:|---:|---:|---|
| JDN guideline (BM) | 158 | 156 | 1 | 1 | PDF page minus 1 |
| AIGE (English) | 140 | 136 | 1 | 3 | PDF page minus 10 |
| MyDIGITAL (BM) | 104 | 99 | 0 | 5 | Same |
| MyDIGITAL (English) | 104 | 99 | 0 | 5 | Same |

Failure checks run by hand against the live app: duplicate file, upload cancelled halfway, process killed during OCR, backend down, database down. Each gave a controlled result.

**These tests do not show** that answers are correct, that the app copes with many users, or that Docker works.

## Known limitations

- Pages with diagrams or several columns can have text in the wrong order.
- "No text" pages are blanks, or covers whose OCR was too poor to keep.
- Printed numbers are unknown for front matter and other pages outside the numbered range.
- The interface is in English only.

## Outstanding

1. Build and run Docker Compose on a machine with internet access.
2. Everything planned for Days 3 to 5.
