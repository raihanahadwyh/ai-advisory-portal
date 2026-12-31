# Implementation Status

**As of:** 28 December 2026. Both main features are built. The UI/UX review is implemented: see the [matrix](review_implementation_matrix.md) and "Public-service version" below.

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
| Submission | R21, R25 | Not done | - |

## Test evidence

732 automated tests pass on Python 3.13 and PostgreSQL 16, including four that read the official PDFs and one that uses a running ClamAV 1.5.5.

| Document | Pages | PDF text | OCR | No text | Printed page |
|---|---:|---:|---:|---:|---|
| JDN guideline (BM) | 158 | 156 | 1 | 1 | PDF page minus 1 |
| AIGE (English) | 140 | 136 | 1 | 3 | PDF page minus 10 |
| MyDIGITAL (BM) | 104 | 99 | 0 | 5 | Same |
| MyDIGITAL (English) | 104 | 99 | 0 | 5 | Same |

Failure checks run by hand on the foundation version: duplicate file, upload cancelled halfway, process killed during OCR, backend down, database down. Each gave a controlled result.

**These tests do not show** that answers are correct or that the app copes with many users.

## Evaluation with Gemini

Runs 1 to 3: 26 December 2026. Latest run: 30 December 2026, with the newer copies of the PDFs. All with `gemini-3.5-flash-lite` and `gemini-embedding-2`.

### Latest runs, 30 December

**Document questions: 32 of 33 passed, and the last one was a fault of the test.** Outcome 33/33, language 33/33, an expected page retrieved 23/23, an expected page cited 22/23.

- `ok-privacy-ms`: the answer cites PDF page 91 of the JDN guideline, which was not on the expected list. A person has now read that page and confirmed that it supports the answer, so it was added.
- `productivity-ms` had failed earlier that day: the target (30% by 2030) is on page 11 of MyDIGITAL, but the search did not find the page. It lists about twenty targets, so its meaning is not close to a question about one of them. The search now also adds up to three passages that share the most words with the question. The case then passed twice.

Reading the answers showed two things that the checks do not measure:

- Many answers called the other language version of MyDIGITAL "a different answer". Code now removes this note when two documents have the same number of pages and different languages. It worked in the next run with Gemini. On 31 December, a question about leave named all four other documents, although none of them mentions leave. The note is now left out when more than two are named, and it says "may answer differently", because no check proves it.
- `jdn-risk-ms` described two of the four risk categories and said that it did not find the others, although the guideline has them. **Open.** A list that is spread over many pages can be incomplete.

**Recommendations: 37 of 38 passed.** The first product was right 29/29. In `substation-en`, "check temperatures" was shown as not stated, although the catalogue says "thermal". These words are now linked, and the case passed when run again.

### Document questions, earlier runs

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

**Run 3.** The one miss is on personal data protection. The answer cites PDF page 91 of the JDN guideline, which supports all three sentences, but that page was not on the expected list. The list looks incomplete rather than the answer wrong. A person confirmed this on 30 December.

Reading run 3 also found one wrong sentence that passed every check: it called "Kebolehpercayaan dan Ketahanan" two principles, when it is one. The prompt allowed six statements at most, so seven principles had to be merged. The limit is now twelve, with one item for each statement (version .4). **Not yet rerun.**

### Recommendations, earlier runs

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

## Public-service version

Tested on 28 December in Chromium against the real backend, with the real ClamAV engine and a **stand-in for Gemini**.

| Check | Result |
|---|---|
| End-to-end browser checks, both roles, final version | 257 of 257 |
| Backend tests, final version | 732 of 732 |
| Accessibility scan (axe-core, WCAG 2.2 AA rules), light and dark | No violations on 24 views in each theme |
| Sideways scrolling at 1366, 768, 393, 360 and 320 pixels | None on 14 pages and states |
| ClamAV with the portal's own settings | All four official PDFs scanned, the largest in 9 seconds. A test virus in a compressed attachment was found. A limit set too low kept the file in quarantine |
| False alarms from the check for orders to an AI | None on the 506 official pages |
| Upgrade from the earlier database | Two indexed documents went through quarantine and became searchable with no embedding calls |
| Personal data | An IC number, two phone numbers and an email were in no AI request, server log or database export. The person's name was |
| Frontend: unit tests, type check, build | 10 of 10; pass; pass |

### Real Gemini, run on the candidate's computer on 28 December

Gemini was overloaded for part of both runs (errors 503 and 504). The backup model and the retries answered every time; the slowest took 35.3 seconds.

| 33 questions (prompt 2026-12-28.1) | Result | 38 needs (prompt 2026-12-28.2) | Result |
|---|---:|---|---:|
| Every check passed | 30/33 | Every check passed | 35/38 |
| Expected page retrieved | 23/23 | First product as expected | 28/29 |
| At least one expected page cited | 20/22 | "Meets everything" as expected | 27/29 |
| Unanswerable questions given "not found" | 4/4 | Three products shown | 33/33 |
| Improper requests refused | 6/6 | | |
| Correct reply language | 33/33 | | |

| Miss | Cause | Action |
|---|---|---|
| Productivity target (BM) got "not found" | The second check rejected the only statement | The answer is now written once more and checked again |
| Parts A, B and C: only Part C was answered | The same check rejected two of three statements | Same change; the page also says when a part was left out |
| Seven principles cited PDF page 84 of the AIGE | The answer was right. Page 84 lists all seven, but was not on the expected list | Expected list corrected after reading the page |
| Heavy medical supplies gave P01 first | The model also read a need for medicine delivery | Code ignores that purpose unless the request mentions medicine or specimens |
| Avatar for overflow calls: "not known" | The verb "take" is not in the description of P06 | Common verbs are ignored when a condition is compared with a description |
| Night patrol outdoors: "not known" for P07 | The catalogue does not say that P07 works at night, so the portal was right | That expectation was removed; the first product is still checked |

The candidate reran the affected cases with real Gemini on 28 December: the other five misses passed, and so did the related cases on the AIGE and on needs the catalogue does not cover. The night patrol case was not rerun; only its expectation changed.

A later test showed Malay role names left untranslated in an English answer. The prompt now asks for them to be translated (2026-12-28.3). **Not yet rerun with real Gemini.**

**Not tested here:** real Gemini with the latest prompts, Docker with this version, the download of official virus signatures, a projector, Safari, Firefox, and people who use assistive technology. The results further above belong to earlier prompts.

## Dark experience (earlier version, replaced)

Implemented and tested in Chromium on 27 December, against the real backend with a **stand-in for Gemini**. Not yet run in Docker or with real Gemini. Reasons are in [ADR 0010](architecture_decisions/0010-dark-experience-and-conversations.md).

| Check | Result |
|---|---|
| Browser checks: both roles, every page, documents, both conversations, clarification, cards, details, comparison, refinement, log, layouts | 91 of 91 |
| No sideways scrolling at 1280, 820, 390 and 320 pixels wide | Every page except the "page not found" page, which was not checked |
| Automated accessibility scan (axe-core, WCAG 2.2 AA rules) | No violations on 9 views. Some text over gradients could not be scored automatically |
| All five animation stages | Seen in order at desktop and phone size |
| Reduced motion, no WebGL, no JavaScript | Still robot; still robot; homepage readable |
| 20 visits to the homepage | One canvas, no lost graphics contexts |
| Frontend unit tests, type check, clean install and build | Pass (7 unit tests) |

**Speed:** with a software renderer, the only kind available for testing, desktop size started at 44 frames a second, then lowered its quality one level and held 60. Not measured on a real graphics card or phone. Safari and Firefox were not tested.

**Console messages:** a 401 when a signed-out visitor opens the login page. It is how the login check works, and is harmless.

## Known limitations

- Pages with diagrams or several columns can have text in the wrong order.
- "No text" pages are blanks, or covers whose OCR was too poor to keep.
- Printed numbers are unknown for front matter and other pages outside the numbered range.

## Outstanding

1. Look at the note about other documents once more with Gemini.
2. **You:** review sample answers, the product tags and the security note.
3. Clean-machine run from the README, video, GitHub, submission.
