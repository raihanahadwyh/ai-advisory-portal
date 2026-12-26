# Requirements Traceability Matrix

**Revision:** 4, 26 December 2026, after document Q&A was built. Evidence is in `implementation_status.md`.
**Source of requirements:** Robopreneur assessment PDF. The six architecture changes approved on 26 December are included.

**Priority**
- **Mandatory**: required for submission.
- **Important**: demonstrates technical quality; assessed in the live session, not in the submitted files.
- **Optional**: future enhancement. No brief requirement falls here; see `deferred_features.md`.

**Status** uses the execution prompt's five labels.
**Day** in the Proposed Solution column refers to `implementation_roadmap.md`.

## A. Document Q&A (citations 25%, language 10%)

| ID | Original Requirement | Functional/Technical Category | Proposed Solution | Priority | Implementation Status | Verification Method |
|---|---|---|---|---|---|---|
| R01 | Admin uploads PDF documents | Functional: ingestion | Admin upload streamed to disk; background processing with visible status; limit 300 MB, because the JDN file is 258 MB. pypdfium2 first, then Tesseract only on pages without usable text. Day 2 | Mandatory | Implemented but not fully tested: indexing needs a run with Gemini | API tests: valid, non-PDF, oversize, duplicate; public user gets 403; the real JDN file uploads |
| R02 | Users ask questions in BM or English | Functional: language | Multilingual embeddings; search covers both languages. Day 3 | Mandatory | Implemented but not fully tested: needs the evaluation run with Gemini | BM, English and cross-language items in the eval set |
| R03 | Answers are in the question's language | Functional: language | Language detected before the guardrail and carried in graph state; applies to refusals and abstentions too. Day 3 | Mandatory | Implemented but not fully tested: needs the evaluation run with Gemini | Output-language check on every eval item |
| R04 | Every answer cites document name and page number | Functional: grounding | One chunk never spans two pages. The model returns evidence IDs; code maps them to document and page. Shows printed and PDF page when they differ. Day 3 | Mandatory | Implemented but not fully tested: needs the evaluation run with Gemini | Labelled pages; citations resolve; manual check that the page supports the claim |
| R05 | If the answer is not in the documents, say so and never invent | Functional: grounding | Evidence check, statement-level validation, one retry, then abstain. Day 3 | Mandatory | Implemented but not fully tested: needs the evaluation run with Gemini | Unanswerable and near-topic questions |
| R06 | Load the three official documents (four files; MyDIGITAL has two editions) | Data | Ingest the official files. The original English MyDIGITAL PDF has been supplied and has real text. Files and extracted text stay out of Git: all four are marked all rights reserved. Day 2-3 | Mandatory | Implemented but not fully tested: needs the evaluation run with Gemini | Page counts 158, 104, 140, 104; text and page-offset checks in `test_extraction.py` |

## B. Solution recommender (20%)

| ID | Original Requirement | Functional/Technical Category | Proposed Solution | Priority | Implementation Status | Verification Method |
|---|---|---|---|---|---|---|
| R07 | User describes a need in plain language | Functional: NLU | LLM extracts typed requirements and fixed need tags; Pydantic validates. Day 4 | Mandatory | Proposed but not implemented | Labelled needs, scored field by field |
| R08 | Recommend the top 3 products | Functional: ranking | Exact matches first, then separately headed partial matches naming each unmet requirement. Fewer than three only when nothing else is related, with the reason. Day 4 | Mandatory | Proposed but not implemented | 20 scenarios, including the brief's hospital example |
| R09 | Give a short reason for each product | Functional: explanation | LLM writes from verified catalogue fields; code checks facts and falls back to a template. Day 4 | Mandatory | Proposed but not implemented | Numbers and capabilities in each reason compared with the CSV |
| R10 | Ranking reasons about the need, as products overlap on purpose | Technical: scoring | Reviewed product-to-tag map plus deterministic score. Day 4 | Mandatory | Proposed but not implemented | Paired scenarios that must change the order (P01/P02/P03 and P04/P05/P06) |
| R11 | If the need is too vague, ask one clarifying question first | Functional: dialogue | Asked only when no need tag can be identified; the reply is linked to the original request; never asked twice. Day 4 | Mandatory | Proposed but not implemented | "We need a robot" gives one question; a second vague reply gives results with assumptions |
| R12 | Use the 18 catalogue products | Data | Load the official CSV; parse price ranges, per-site prices and mixed settings. Day 4 | Mandatory | Proposed but not implemented; CSV checked against the brief: 18 rows, no differences in the numeric, lift and language fields | Loader test against the CSV |

## C. Portal basics (15%)

| ID | Original Requirement | Functional/Technical Category | Proposed Solution | Priority | Implementation Status | Verification Method |
|---|---|---|---|---|---|---|
| R13 | Login with two roles, Admin and Public user | Security: authentication | Seeded accounts, Argon2 hashes, HttpOnly cookie. Day 2 | Mandatory | Implemented and tested | Login, wrong password, expiry, logout |
| R14 | Admin uploads and manages documents and views logs | Security: authorisation | Server-side role checks on every route; list, status, delete, re-index. Day 2-3 | Mandatory | Implemented and tested | Role x endpoint test matrix |
| R15 | Public user asks questions and gets recommendations | Security: authorisation | Both roles may use both AI features (approved change 4). Day 3-4 | Mandatory | Partially implemented: questions work for both roles; recommendations on 28 December | Both roles succeed; public user still blocked from admin routes |
| R16 | Query log with user, time, question, answer and sources, visible to Admin | Functional: audit | One `query_logs` table; also records refusals, abstentions and errors; admin page. Day 3-4 | Mandatory | Partially implemented: tested for questions; recommendations will use the same log | Each outcome type writes one complete row |
| R17 | Politely refuse off-topic, unsafe or personal-data requests | Safety: guardrails | Pattern checks plus LLM classification, before retrieval; identifiers masked in logs. Day 3-4 | Mandatory | Implemented but not fully tested: needs the evaluation run with Gemini | Refusal set in BM and English, plus legitimate questions that must pass |

## D. Rules, submission and live session (README run 20%, documents 10%)

| ID | Original Requirement | Functional/Technical Category | Proposed Solution | Priority | Implementation Status | Verification Method |
|---|---|---|---|---|---|---|
| R18 | Do not commit API keys; use `.env.example` | Security: secrets | `.env` ignored from the first commit. Day 2 | Mandatory | Implemented and tested | Secret scan of full Git history |
| R19 | Explain the code and make a small change live | Assessment: live session | Small modules; daily walkthrough; Prep exercises A-D. Day 3-5 | Important | Proposed but not implemented | You complete one exercise without help |
| R20 | Work alone (AI assistants allowed) | Rule | Your responsibility; disclose AI assistance in the README | Mandatory | Not a build item | Your confirmation |
| R21 | GitHub repository link, public or shared | Submission | Local Git repository ready; you create the GitHub repository and push | Mandatory | Partially implemented | Link opened while signed out, or by the reviewer account |
| R22 | README: setup, architecture, model and tools, known limitations; app runs from it | Submission | Docker Compose; one documented command to index the official PDFs locally, since extracted text cannot be shipped. Day 2, 3 and 5 | Mandatory | Partially implemented: you ran the foundation version with Docker; final clean-machine run on Day 5 | Fresh clone, README steps only |
| R23 | Demo video of 5 minutes or less, both features and both roles | Submission | Script Day 4, record Day 5 | Mandatory | Proposed but not implemented | Length and coverage checklist |
| R24 | One-page security note: residency, access control, audit trail, personal data | Submission | Draft Day 4 using the JDN and AIGE guidelines, final Day 5 | Mandatory | Proposed but not implemented | Four topics present; one page |
| R25 | Submit by Day 5, 11:59 pm Malaysia time | Submission | Reply to the brief's email by 6 pm on 29 December | Mandatory | Proposed but not implemented | Sent email |
| R26 | Discuss connecting a robot fleet with live heartbeat, location and speed | Assessment: live session | Spoken answer only, from Plan 14 and 22 | Important | Deferred for future development; discussion only | Rehearsed answer |

## Additional deliverable requested by you

This is not a requirement of the brief, so it does not change the count of 26.

| ID | Deliverable | Supports | Status | Verification Method |
|---|---|---|---|---|
| A01 | `docs/engineering/challenges_and_interview_preparation.md`, updated each day | R19, R26 | Partially implemented: real entries to date | You can explain each entry without reading it; every claim traces to a test, file or decision |

## Coverage summary

| Priority | Count | IDs |
|---|---:|---|
| Mandatory | 24 | All except R19 and R26 |
| Important | 2 | R19, R26 |
| Optional | 0 | None |

## How the 26 were counted

The brief does not number its requirements, so this list is my reading of it.

- **Split:** "Login with two roles" became R13-R15, because login and each role's permissions fail and are tested separately. R08-R10 separate the count, the reason and the ranking quality.
- **Combined:** the four README contents and "runs end to end from your README" are one row (R22), as they share one check.
- **Interpreted:** R15 also allows Admin, because the scenario says *officers* ask questions. R08 may show fewer than three in rare cases. You have decided both; the panel has not confirmed them.
- **Not counted:** free choice of language, framework and model is a permission, not a requirement.
