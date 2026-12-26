# Initial Assessment, Gap Analysis and Roadmap

**Date:** 26 December 2026. **Phase:** assessment only; no source code written.
**Companion:** `requirements_traceability_matrix.md`

> **Update, 26 December (afternoon).** All six changes in section 9 are approved. The deadline is 29 December, 11:59 pm. There is no existing codebase. The PDFs and CSV have arrived. B1 and B3 are closed; B2 is closed except for the English MyDIGITAL file, which has no readable text; B4 is open. The matrix now uses revised columns, and `implementation_roadmap.md` replaces section 7. The rest is kept as the original record.

## 1. Verdict

The plan's core is sound and proportionate: a modular monolith, two separate workflows, and code rather than the LLM deciding eligibility and ranking. Keep it.

It should not be built exactly as written. Two gaps in the recommender (G1, G2) threaten a 20% scoring area, Nuxt 3 is out of support, and the nine-stage scope in the execution prompt is larger than the brief rewards.

## 2. Blockers

| ID | Blocker | Why it matters | Needed from you |
|---|---|---|---|
| B1 | **Deadline.** The brief is dated 14 December. If that was Day 0, Day 5 was **19 December**, a week ago. | Decides whether this is a submission or a portfolio/interview build | The date you received the email, or any extension |
| B2 | **Missing inputs.** The official PDFs and `catalogue.csv` were not attached. | The brief requires those exact files. Extraction, chunking and citations cannot be tested without them | Attach them all |
| B3 | **No repository found.** The workspace holds only the reference files, no computer folder is linked, and GitHub is not connected. | If code exists elsewhere, section 3 is wrong | Confirm greenfield, or share the code |
| B4 | **No model access here.** This workspace blocks the Gemini API, Hugging Face and Docker Hub. | I can test code, database and permissions here, but not live answer quality or the Docker build | Run those checks on your machine, or allow the hosts in Settings > Capabilities |

## 3. Current state

| Category | Finding |
|---|---|
| Implemented | Nothing found |
| Partially implemented | Nothing found |
| Missing | Frontend, backend, schema, API, auth, AI workflows, ingestion, configuration, tests, deployment |
| Inconsistent with plan | Not applicable without code |
| Technical risks | Sections 4, 5 and 8 |

## 4. Gaps in the architecture plan

### High impact

**G1. Strict filtering cannot deliver "top 3".** The plan filters on hard constraints, then picks up to three. I applied strict filters for eight realistic needs to the brief's 18 products. **None returned three.**

| Need | Strict matches |
|---|---|
| Medicine across 3 floors (the brief's own example) | 2: P01, P02 |
| Heavy supplies between floors, RM100k, whole price range must fit | 0 |
| Same, but only the lowest price must fit | 1: P01 |
| Outdoor perimeter security | 1: P07 |
| Clean offices on several floors | 1: P11 |
| Disinfect wards | 1: P12 |
| Digitise scanned records | 1: P15 |
| Front counter needing BM and Tamil | 2: P04, P05 |

*Recommendation:* adopt the fallback the plan already allows in 6.3. Rank in tiers: **Meets your needs**, then **Partial match** with the failed requirement stated. A partial match never outranks a full one. If nothing else is functionally related, show fewer than three and say why. For the hospital example: P01, P02, then P03 marked "no lift support".

**G2. The plan never says how a need is matched to a product's purpose.** `application` is free text, so Python has nothing to compare it with. `mandatory_constraints: list[str]` is also free text, so code cannot enforce it. This matching is what separates P01 from P02 and P03.

*Recommendation:* a fixed list of need tags (for example `medicine_delivery`, `heavy_transport`, `perimeter_patrol`). The LLM picks tags from the list; a small reviewed file maps each product to primary and related tags, based only on catalogue text. Constraints become typed fields: lift, payload, runtime, setting, languages, budget. *Trade-off:* a new product must be tagged. That is acceptable for 18.

**G3. A valid citation is not necessarily a correct one.** The plan's runtime check only proves the page exists.

*Recommendation:* the model returns each statement with evidence IDs. Code maps IDs to pages, drops statements without one, and checks that any figure in a statement appears in the cited text. One retry, then abstain. This catches wrong numbers, not every wrong paraphrase, so manual review of the eval set stays.

### Medium impact

| ID | Gap | Recommendation |
|---|---|---|
| G4 | "Page number" is ambiguous: printed numbers often differ from PDF positions. MyDIGITAL also has BM and English editions, so near-identical chunks can crowd results | Never let a chunk cross pages. Store both numbers and show both when they differ. Link editions and prefer the one in the user's language |
| G5 | Guardrails run before language detection, so a refusal cannot reliably use the user's language. The guardrail is also absent from the node list in Plan 7 | Detect language first. Add a `guard` node to both graphs |
| G6 | The clarification loop has no limit and, with request-only state, forgets the original need | Send the original request's ID with the reply. Never ask twice; proceed with stated assumptions |
| G7 | Catalogue quirks: payload 0 means "not applicable"; P13 is Indoor/Outdoor and P15 Cloud/On-premise; P13 and P14 are priced per site; prices are ranges | Model them explicitly. Budget rule: top price within budget = fits; only the low price within budget = may fit, flagged; otherwise fails |
| G8 | `recommendation_logs` has no answer field. Neither log table has request ID, model or latency, though Plan 11 asks for them | One `query_logs` table with a `kind` column and a JSON detail field. Log refusals, abstentions and errors too |
| G9 | `documents` has no file hash, page count or error text, and chunks lack `embedding_model`, despite Plan 5.1 and 13 needing them. Synchronous ingestion may time out on long PDFs or rate limits | Add the columns. Use FastAPI background tasks with status polling; mark interrupted jobs as failed on restart. No Redis |

## 5. Conflicts between documents

| ID | Conflict | Implication | Recommended resolution |
|---|---|---|---|
| C1 | The execution prompt asks for nine stages. The brief expects 12-15 hours and says a smaller app that works scores higher | Breadth costs reliability, and you must explain every line live | Build the core in section 7; document the rest as production proposals |
| C2 | The brief's scenario has *officers* asking questions; its role list and the plan give that to the public user | Admin could be locked out of Q&A | Allow both roles to use both features; keep management and logs Admin-only |
| C3 | The brief says "top 3"; the plan says "up to three"; Prep says report no match when true | See G1 | Tiers: always honest, three whenever related products exist |
| C4 | The brief wants the question logged; the plan wants minimal personal data | A pasted IC number would sit in the log | Mask IC, phone and email patterns before logging and before calling the model |
| C5 | ADR folder: `decisions/` in the plan, `architecture_decisions/` in the prompt | Trivial | Use `architecture_decisions/` |

## 6. Technology decisions

| Decision | Alternatives | Assessment | Verdict |
|---|---|---|---|
| Nuxt 3 + FastAPI | Nuxt 4; Streamlit; Next.js | Nuxt 3 reached end of life on 31 July 2026 and gets no security fixes, a poor look for a ministry. The plan's `frontend/app/` layout is already Nuxt 4 style. Streamlit is quicker but weak on roles | **Change to Nuxt 4** |
| Modular monolith | Microservices; serverless | Fewest things to break when a reviewer runs it | Keep |
| LangGraph | Plain Python functions | Honest view: plain Python would work. LangGraph earns its place through visible branching (guard, abstain, clarify, retry). Keep nodes thin so the logic is testable without it | Keep, two graphs |
| PostgreSQL | SQLite | SQLite is easier to set up, but one database for records and vectors is worth one Docker service | Keep |
| pgvector | Chroma; Qdrant | A few long PDFs are small. Exact search is enough and avoids approximate-index recall loss | Keep, **no vector index yet** |
| API-first data access | Text-to-SQL; SQL agent; MCP | Every operation is known in advance | Keep; add none of the others |
| RAG | Whole PDFs in the prompt; fine-tuning | Gives page provenance and controlled context | Keep; add keyword search only if tests show misses |
| Rules rank, LLM extracts and explains | LLM ranks | Repeatable and testable, once G1 and G2 are fixed | Keep with changes |
| PyMuPDF | pypdfium2; pdfplumber | PyMuPDF is AGPL or commercial, which complicates ministry reuse | **Change to pypdfium2**, if it extracts the real PDFs equally well |
| Gemini for LLM and embeddings | Ollama; local embeddings | One key and a small install. Local multilingual options need roughly 0.2-2.4 GB downloads. Free-tier content **is used to improve Google's products**; paid is not | Keep behind a small interface; disclose in README. Public documents only on the free tier |

**Compatibility, checked today.** The backend set (FastAPI 0.168.5, LangGraph 1.3.6, Pydantic 2.14.4, SQLAlchemy 2.1.10, pgvector 0.5.1, google-genai 3.12.0 and others) resolves without conflicts on Python 3.12 and 3.13. This proves the versions agree, not that the app works. Latest Nuxt is 4.7.1. Vector size must be fixed before the first migration, because changing the embedding model means re-indexing.

**ADRs.** After approval I will record eight: database selection, database interaction, RAG, vector storage, LLM integration, LangGraph, recommendation engine, and security/access control.

## 7. Roadmap

Each phase ends with passing tests, updated status documents, and a stop for your review.

| Phase | Prompt stages | Builds | Exit check |
|---|---|---|---|
| 0. Inputs | n/a | Resolve B1-B4; inspect the real PDFs and CSV; write the ADRs; draft the eval set | Page mapping confirmed on real files; you approve the ADRs |
| 1. Foundation | 1, 2, part of 6 | Compose, config, migrations, health check, login, roles, logging, minimal UI | Role x endpoint tests pass; app starts from the README |
| 2. Document Q&A | 3, 5 | Ingestion, retrieval, guard, answer, citations, abstention | Thresholds below met on the eval set |
| 3. Recommender | 4, 5 | Catalogue, tags, extraction, clarification, tiers, explanations | All scenario tests pass |
| 4. Hardening | 6, 7, 8 (core only) | Injection tests, rate limit on login and AI calls, failure handling, admin log view | Provider-down, bad JSON and failed-ingestion tests pass |
| 5. Submission | 8, 9 (documents only) | README, one-page security note, remaining architecture documents, clean-clone run, demo script | A fresh clone runs using only the README |

If time is short, protect phases 1-3 and the README. Phases 2 and 3 carry the largest feature scores.

**Proposed acceptance thresholds** (targets, not results): about 30 Q&A items and 20 recommender scenarios, reviewed by you.

| Check | Target |
|---|---|
| Correct page among the top 5 retrieved | at least 90% |
| Citations that support their statement | at least 95% |
| Unanswerable questions declined | at least 90% |
| Reply in the correct language | 100% |
| Hard-constraint and role tests | 100% |
| Catalogue facts in explanations correct | 100% |

**Documented, not built:** error-tracking and monitoring services, malware scanning, backups, human approval gates (no action here needs one), MCP, SQL agents, robot telemetry.

## 8. Main risks

| Risk | Area | Response |
|---|---|---|
| Free-tier rate limits interrupt ingestion or the live demo | Reliability | Batch and back off; resume ingestion; check your project's current limits in AI Studio before the demo |
| Instructions hidden in a PDF | Security | Evidence is delimited as data; the model has no tools; output is validated by code |
| Fluent answer, wrong page | Accuracy | G3 and G4, plus manual claim review |
| BM question about an English-only document | Accuracy | Dedicated cross-language eval items |
| Guardrail refuses legitimate questions | Accuracy | Test false refusals, not only correct ones |
| Catalogue match read as deployment approval | Safety | Fixed notice: site and safety assessment is still required |
| Token theft from the browser | Security | HttpOnly, SameSite cookie through a same-origin proxy; Argon2 hashes; short expiry |
| You cannot explain generated code | Assessment | Walk through each phase with you; you complete one Prep exercise yourself |

**For the security note:** legal commentary says the PDPA 2010 does not apply to the federal and state governments, while the Data Sharing Act 2025 governs sharing between federal agencies. Do not simply write "PDPA compliant". Confirm the position before submitting; this is not legal advice.

## 9. Decisions requested

1. Nuxt 4 instead of Nuxt 3.
2. Tiered top 3 with labelled partial matches (G1) and fixed need tags (G2).
3. pypdfium2 instead of PyMuPDF, subject to a test on the real PDFs.
4. Both roles may ask questions and get recommendations (C2).
5. One combined log table (G8) and background ingestion (G9).
6. The reduced scope in section 7.

## Sources

- Nuxt 3 end of life: https://nuxt.com/docs/3.x/migration/overview
- Gemini pricing and data use: https://aistudio.google.com/docs/pricing
- PDPA and Data Sharing Act: https://www.dfdl.com/insights/legal-and-tax-updates/data-sharing-act-2025/
- Data Sharing Act scope: https://conventuslaw.com/report/malaysia-overview-on-the-data-sharing-act-2025/
- Package versions and licences: PyPI and npm, checked 26 December 2026
