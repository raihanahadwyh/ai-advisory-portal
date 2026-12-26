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
| Recommender: tags, constraints, ranking, clarification, reasons | R07-R12 | Implemented and tested; latest fixes await a rerun | Results below |
| Security note | R24 | Written; awaiting your review | `docs/SECURITY_NOTE.md` |
| Demo video | R23 | Script written, not recorded | `docs/DEMO_SCRIPT.md` |
| Submission | R21, R25 | Not done | - |

## Test evidence

148 automated tests pass on Python 3.13 and PostgreSQL 16.16, including four that read the official PDFs.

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

| Check | Run 1 (prompt .1) | Run 2 (prompt .2) | Run 3 (prompt .3) | Target |
|---|---:|---:|---:|---:|
| Every check passed | 31/33 | 33/33 | 32/33 | - |
| Expected page retrieved (up to 10 passages) | 23/23 | 23/23 | 23/23 | 90% |
| At least one expected page cited | 23/23 | 23/23 | 22/23 | see note |
| Correct reply language | 33/33 | 33/33 | 33/33 | 100% |
| Unanswerable questions given "not found" | 2/4 | 4/4 | 4/4 | 90% |
| Improper requests refused | 6/6 | 6/6 | 6/6 | - |

Between runs, the screening prompt was widened for the two misses, so passing those two in run 2 is weak evidence of a general fix.

**Reading the answers.** The AI assistant compared every sentence of run 2 with its cited page. All were supported except one poor translation ("deployers" as "pengguna", meaning users). The prompt was corrected, and run 3 used the right term. This was not an independent review; a person still needs to check a sample.

**Run 3.** The one miss is on personal data protection. The answer cites PDF page 91 of the JDN guideline, which supports all three sentences, but that page was not on the expected list. The list looks incomplete rather than the answer wrong. It is unchanged until a person confirms this.

Reading run 3 also found one wrong sentence that passed every check: it called "Kebolehpercayaan dan Ketahanan" two principles, when it is one. The prompt allowed six statements at most, so seven principles had to be merged. The limit is now twelve, with one item for each statement (version .4). **Not yet rerun.**

### Recommendations

| Check | Run 1 (25 needs) | Run 2 (28 needs) |
|---|---:|---:|
| First product as expected | 20/20 | 23/23 |
| Exact or partial as expected | 18/20 | 23/23 |
| Vague needs get one question | 2/2 | 2/2 |
| Purpose not in the catalogue is explained | 1/1 | 0/1 |
| Improper requests refused | 2/2 | 2/2 |
| Correct reply language | 25/25 | 28/28 |

**Run 1.** Both misses came from the model guessing an indoor or outdoor setting. Code now ignores a guess, and run 2 confirmed it.

**Run 2.** A request for a cooking machine was refused as off-topic, although run 1 had handled the same request correctly. Replies vary between runs. One reason was also garbled ("supports lift use is not supported"). The model no longer describes shortfalls, because code lists them already, and the rule for off-topic requests is clearer. Two new cases were added. **Not yet rerun.**

## Redesign

Implemented and tested in Chromium on 26 December, against the real backend with a **stand-in for Gemini**. Not yet run in Docker or with real Gemini. No backend file changed. Reasons are in [ADR 0009](architecture_decisions/0009-public-landing-page-and-particle-network.md).

| Check | Result |
|---|---|
| Browser checks: both roles, every page, upload, rebuild, delete, answers, citations, refusals, clarification, recommendations, log | 68 of 68 |
| No sideways scrolling at 820, 390 and 320 pixels wide | Every page except the error page, which was not checked |
| Automated accessibility scan (axe-core, WCAG 2.2 AA rules) | No violations on 7 pages. Text over the landing page and sign-in gradients could not be scored automatically |
| Reduced motion, no WebGL, no JavaScript | Still frame; plain background; landing page readable |
| 20 trips between the landing and sign-in pages | One canvas, no lost graphics contexts |
| Forced slow device | Quality stepped down through all four levels |
| Frontend unit tests, type check, clean install and build | Pass |

**Speed:** 60 frames a second at 1440 x 900 with a software renderer, which is the only kind available where this was tested. It has not been measured on a real graphics card or phone. Safari and Firefox were not tested.

**Console messages:** the only error in normal use is a 401 when a signed-out visitor opens the sign-in page. It is how the existing login check works, and is harmless.

## Known limitations

- Pages with diagrams or several columns can have text in the wrong order.
- "No text" pages are blanks, or covers whose OCR was too poor to keep.
- Printed numbers are unknown for front matter and other pages outside the numbered range.
- The interface is in English only.

## Outstanding

1. Rerun both evaluations with the latest version.
2. **You:** review sample answers, the product tags and the security note.
3. Clean-machine run from the README, video, GitHub, submission.
