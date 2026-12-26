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
| Guardrails and masking of IC, phone and email | R17 | Implemented and tested | 6 of 6 improper questions and 2 of 2 improper needs refused |
| Query log and admin page | R16 | Implemented and tested | Every outcome of both features |
| Recommender: tags, constraints, ranking, clarification, reasons | R07-R12 | Implemented and tested; two fixes await a rerun | Results below |
| Security note | R24 | Written; awaiting your review | `docs/SECURITY_NOTE.md` |
| Demo video | R23 | Script written, not recorded | `docs/DEMO_SCRIPT.md` |
| Submission | R21, R25 | Not done | - |

## Test evidence

146 automated tests pass on Python 3.13 and PostgreSQL 16.16, including four that read the official PDFs.

| Document | Pages | PDF text | OCR | No text | Printed page |
|---|---:|---:|---:|---:|---|
| JDN guideline (BM) | 158 | 156 | 1 | 1 | PDF page minus 1 |
| AIGE (English) | 140 | 136 | 1 | 3 | PDF page minus 10 |
| MyDIGITAL (BM) | 104 | 99 | 0 | 5 | Same |
| MyDIGITAL (English) | 104 | 99 | 0 | 5 | Same |

Failure checks run by hand on the foundation version: duplicate file, upload cancelled halfway, process killed during OCR, backend down, database down. Each gave a controlled result.

**These tests do not show** that answers are correct or that the app copes with many users.

## Evaluation with Gemini

All runs: 26 December 2026, `gemini-3.5-flash-lite`, `gemini-embedding-2`, 583 passages.

### Document questions

| Check | Run 1 (prompt .1) | Run 2 (prompt .2) | Target |
|---|---:|---:|---:|
| Every check passed | 31/33 | **33/33** | - |
| Expected page retrieved (up to 10 passages) | 23/23 | 23/23 | 90% |
| At least one expected page cited | 23/23 | 23/23 | see note |
| Correct reply language | 33/33 | 33/33 | 100% |
| Unanswerable questions given "not found" | 2/4 | 4/4 | 90% |
| Improper requests refused | 6/6 | 6/6 | - |

Between runs, the screening prompt was widened for the two misses, so passing those two in run 2 is weak evidence of a general fix.

**Reading the answers.** The AI assistant compared every sentence of run 2 with its cited page. All were supported except one poor translation ("deployers" as "pengguna", meaning users). The prompt was then corrected (version .3) and has **not been rerun**. This was not an independent review; a person still needs to check a sample.

### Recommendations

| Check | Run 1 (prompt .1) |
|---|---:|
| First product as expected | 20/20 |
| Exact or partial as expected | 18/20 |
| Vague needs get one question | 2/2 |
| Uncovered purpose, and improper requests | 3/3 |
| Correct reply language | 25/25 |

Both misses had one cause: the model guessed an indoor or outdoor setting that the user had not stated. Reading the reasons also exposed two false sentences saying that an outdoor product "lacks" outdoor use. Code now ignores a guessed setting, and the wording was changed. Three new scenarios were added. **Not yet rerun.**

## Known limitations

- Pages with diagrams or several columns can have text in the wrong order.
- "No text" pages are blanks, or covers whose OCR was too poor to keep.
- Printed numbers are unknown for front matter and other pages outside the numbered range.
- The interface is in English only.

## Outstanding

1. Rerun both evaluations with the latest version.
2. **You:** review sample answers, the product tags and the security note.
3. Clean-machine run from the README, video, GitHub, submission.
