# Implementation Roadmap: 25-29 December 2026

**Deadline:** 29 December, 11:59 pm. **Internal target:** 6 pm the same day.
**Status:** approved 26 December. Day 2 is complete except for the items marked open.

## Starting position

Day 1 (25 December) passed without code, and today is Day 2. The plan therefore fits the build into **three and a half days**. That is workable against the brief's 12-15 hour estimate, but there is no spare day.

Two rules protect the deadline:
1. **Feature freeze at the end of 28 December.** Day 5 is only for fixes and submission.
2. **Every day ends with a runnable app** pushed to GitHub.

## What testing the real files changed

| Finding | Evidence | Effect on the plan |
|---|---|---|
| pypdfium2 passes its test | Text totals within 2% of PyMuPDF on the three documents with real text | Keep it, as approved |
| First English MyDIGITAL file had no readable text | It was a browser print made that day | **Resolved:** the original was supplied and has real text |
| OCR is a workable fallback | Checked against the real text, it recovered a median of 96% of distinct words per page | **Approved and built**, page by page |
| Printed and PDF pages differ | JDN: PDF page 31 is printed 30. AIGE: PDF page 49 is printed 39. MyDIGITAL BM: the same | Show both, for example "p. 39 (PDF page 49)" |
| JDN file is 258 MB | GitHub blocks files above 100 MiB | PDFs stay out of the repository; README says where to put them; upload limit 300 MB |
| About 990 chunks in total | Estimate at 1,200 characters per chunk | Free-tier limits could slow a reviewer's first indexing. Pre-indexed data cannot be shipped (see below) |
| Diagrams and multi-column pages extract out of order | Seen on JDN page 80 | Include such pages in the eval set; list as a known limitation |

## Pre-indexed data: not shipped

Your approval depended on redistribution rights. All four documents carry an "all rights reserved" notice (JDN page 157, both MyDIGITAL editions page 3, AIGE page 2), and the notices restrict copying without permission. No permission is on file, so your fallback applies:

- Git ignores the PDFs, extracted text and any index.
- On Day 3, one documented command will index every PDF in `data/documents`. It will show progress and resume after an interruption.
- Each chunk will record its document, pages, extraction method and embedding model. Search will refuse vectors from a different model.

If written permission arrives, a pre-built index can be added. This is a reading of the notices, not legal advice.

## Day by day

### Day 1: Friday 25 December (passed)
No build work. Assessment and planning moved to Day 2.

### Day 2: Saturday 26 December - decisions and foundation

| Task | Requirements | Depends on |
|---|---|---|
| **You:** email the panel; create the Gemini key and GitHub repository. **Open** | R18, R21 | - |
| Eight ADRs. Done | - | Approval |
| Repository, Docker Compose, configuration, `.env.example`, schema and migrations, health check, request IDs | R18, R22 | Approval |
| Login, two roles, server-side permission checks | R13, R14 | Schema |
| Nuxt 4 shell: login and role-based navigation | R13 | API |
| Upload endpoint and per-page extraction | R01, R06 | Schema |
| Tests for login, roles and extraction. Done | R01, R13, R14 | Above |
| First Docker Compose run on your machine. **Open** | R22 | Docker |
| Challenges and interview record started; updated every day from here | R19 | - |

**Deliverable:** both roles can log in; a PDF uploads and its pages are extracted.

### Day 3: Sunday 27 December - document Q&A

| Task | Requirements | Depends on |
|---|---|---|
| Chunking, embeddings, background indexing, status page, delete and re-index | R01, R06, R14 | Day 2, Gemini key |
| Retrieval over both languages | R02 | Index |
| Q&A graph: language, guard, retrieve, answer, validate, abstain, log | R03, R04, R05, R16, R17 | Retrieval |
| One command to index all official PDFs, with resume | R06, R22 | Embeddings |
| Question page with citations | R04, R15 | Graph |
| About 30 eval questions; **you verify the expected pages** | R02-R05 | Real PDFs |
| Run the eval, fix, rerun | R02-R05, R17 | Live Gemini access |
| Code walkthrough with you | R19 | - |

**Deliverable:** cited answers in both languages, with clear abstention.
**Checkpoint:** if citations miss target tonight, Day 4 morning goes to fixing them. They carry the most marks.

### Day 4: Monday 28 December - recommender, logs, hardening

| Task | Requirements | Depends on |
|---|---|---|
| Catalogue loader and product tag map; **you review the tags** | R10, R12 | CSV |
| Extraction, constraints, scoring, tiers, clarification, reasons | R07-R11, R17 | Tag map |
| Recommendation page; admin log page | R08, R09, R15, R16 | API |
| 20 scenarios and regression tests | R07-R12 | Engine |
| Prompt-injection, provider-down, bad-JSON and rate-limit tests | R05, R17 | Both graphs |
| Draft security note, README and demo script | R22, R23, R24 | - |
| Code walkthrough with you | R19 | - |
| **Feature freeze** | - | - |

**Deliverable:** every feature works end to end.

### Day 5: Tuesday 29 December - prove and submit

| When | Task | Requirements |
|---|---|---|
| Morning | **You:** fresh clone on a clean machine, README steps only. Fix what breaks | R22 |
| Morning | Full test and eval run; record real results | R01-R17 |
| Midday | Final README, one-page security note, status, technical-debt and architecture documents; secret scan | R18, R22, R24 |
| Afternoon | **You:** complete one Prep exercise unaided; record the video | R19, R23 |
| By 6 pm | **You:** open the repository link signed out, confirm R20, reply to the brief's email | R20, R21, R25 |
| 6 pm to 11:59 pm | Buffer for problems only | - |

R26 needs no build. Rehearse it before the live session (Days 8-10, or 1-3 January).

## Critical path

Approval -> Gemini key and schema -> indexing -> cited answers -> eval -> freeze -> clean-clone run -> video -> submit

The recommender depends only on Day 2 and the key, so it can move earlier if document Q&A is blocked.

## If time runs short, cut in this order

1. Visual polish beyond clean and readable
2. Re-index button (delete and upload again does the same)
3. Extra log filters

Never cut: citations, abstention, both languages, role checks, the log, the clean-clone run, or the video.

## Acceptance targets

Goals, not results. Real numbers go in `implementation_status.md`.

| Check | Target |
|---|---|
| Correct page in the top 5 retrieved | at least 90% |
| Citations supporting their statement | at least 95% |
| Unanswerable questions declined | at least 90% |
| Correct reply language | 100% |
| Role and mandatory-constraint tests | 100% |
| Catalogue facts in reasons correct | 100% |

## Risks

| ID | Risk | Response |
|---|---|---|
| K1 | A reviewer's first indexing hits free-tier limits | Batching, back-off and resume; README states the expected time once measured |
| K2 | This workspace cannot reach Gemini or Docker Hub | Allow the hosts in Settings > Capabilities, or you run the eval and Docker checks locally each evening |
| K3 | Free-tier limits interrupt indexing, eval or demo | Batching, back-off, cached embeddings; a small paid balance is the fallback |
| K4 | One day already lost | Freeze, cut list, daily runnable app |
| K5 | You cannot explain parts of the code | Daily walkthroughs; simple modules |
| K6 | Tag map or eval labels are wrong | Your review on Days 3 and 4 |

## Assumptions

- You can run Docker, and are available on all remaining days for the tasks marked **You**.
- Only the public assessment documents go to Gemini's free tier.
- pgvector uses exact search, which should suffice for about 1,000 chunks; latency will be measured.

## Email to send the panel today

The question window is Days 1-2, so it closes today. You have chosen an answer to each question, but only the panel can confirm what it will accept.

> Subject: AI Advisory Portal assessment: three short questions
>
> Hi,
>
> I'm working on the AI Advisory Portal and would like to check three points so that my build matches what you'll test.
>
> 1. When a document's printed page number differs from its PDF page number, which should citations use? I plan to show both.
> 2. If fewer than three products meet every requirement, may I fill the top 3 with clearly labelled partial matches?
> 3. The scenario mentions officers asking questions. Should Admin accounts be able to use Q&A as well as Public users?
>
> If I don't hear back, I'll go with the approaches above and note them in the README.
>
> Thank you,
> [Your name]
