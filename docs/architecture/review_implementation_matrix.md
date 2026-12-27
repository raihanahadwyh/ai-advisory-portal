# UI/UX Review: Implementation Matrix

**As of:** 28 December 2026. Sources: the original review (issues 1 to 30) and the owner's engineering feedback (Part 5).

## Issues

| No. | Requirement | Before | Frontend | Backend | Database | Result | Checked by |
|---|---|---|---|---|---|---|---|
| 1 | Public access to Find a Solution (**replaced on 28 December: both features need a login, see ADR 0015**) | Login needed everywhere | Pages: `index`, `recommendations`; `middleware/auth.global.ts` | `deps.py`, `callers.py`, `query_log.py` | `query_logs.user_id` optional, `visitor`, `reference` | Done | API tests for visitors; browser |
| 2 | BM and EN, BM first | English only | `locales/*`, `usePreferences.ts`, every page | Codes instead of sentences | `documents.error_code` | Done | Dictionary tests; browser |
| 3 | ATA identity, footer, no crest | Name small and dim | `BrandLogo`, `SiteHeader`, `SiteFooter`, info pages | `/api/service` | None | Done. Real contact details are needed | Browser |
| 4 | Readable small text, contrast | 12 px labels | `tokens.css`, `main.css` | None | None | Done: body 16 px, labels 14 px. Picture labels are 13 px | Contrast scan, both themes |
| 5 | Light default, dark option | Dark only | `tokens.css`, `SitePreferences` | None | None | Done | Browser, with a device that prefers dark |
| 6 | Less robot, varied examples | Robot on four pages | `LandingHero`, `ProductPicture` | None | None | Done | Browser |
| 7 | Landing page explains the service | Slogan | `index.vue` | None | None | Done | Browser |
| 8 | Upload shortcut on overview | None | `overview.vue` | None | None | Done | Browser |
| 9 | Smaller headers | Large headings and art | `PageHeader`, `overview.vue` | None | None | Done | Position measured at 1366 x 768 |
| 10 | Privacy notice near inputs; hide emails (**emails are shown again: the brief wants the user in the log**) | Masking not explained | `ChatComposer`, `privacy.vue`, `AccountLabel` | Retention, masking of landlines and spaced IC numbers | `audit_events` | Done | Tests; search of logs, database and AI requests |
| 11 | Login help | None | `login.vue` | None | None | Partial: help text and show password. No online reset, because the portal sends no email | Browser |
| 12 | No product that meets nothing (**replaced: the brief asks for three, see ADR 0016**) | Shown as partial | `ResultView` | `ranking.py` | None | Done with labels: such a product is a "related option" and shows "Meets 0" | 270 rule combinations |
| 13 | Show and edit the interpretation | Silent "uses lifts" | `RequirementReview`, `RequirementEditor` | `graph.py`, `recalculate()` | None | Done | Both languages |
| 14 | Name other applicable documents; choose documents | One framework | `AnswerView`, `questions.vue` | `retrieval.py`, `graph.py` | None | Done. Quality depends on Gemini: rerun the evaluation | API tests; browser |
| 15 | Best match, then a table; label pictures | Three equal cards | `ResultView`, `ProductPicture` | `CriterionOut` | None | Done | Browser |
| 16 | Next steps; prominent safety note | Small note | `ResultView`, `OfficerLink` | Contact settings | None | Done. "Talk to an officer" appears only when contact details are set. The PDF is made by the browser's print dialog | Browser |
| 17 | Neutrality, matching, price date | None | `how-we-match.vue` | `catalogue_loaded_on` | None | Done. The catalogue gives no supplier date or price contents, and the page says so | Browser |
| 18 | Clear answers, wide evidence, honest controls | Repetition, small box | `AnswerView` | Introduction and exact quotes | None | Done | API tests; browser |
| 19 | Unread pages | Hidden behind "Searchable" | `documents.vue` | `page_summary()`, `mark_blank()` | `document_pages.confirmed_blank` | Done | API tests; browser |
| 20 | Safe upload and delete | Delete beside Rebuild | `UploadForm`, `documents.vue` | Limits in `/api/service` | None | Done | Browser |
| 21 | Official details; officer uploads | None | `DetailsDialog` | `update_details()` | `issuer`, `version`, `classification`, `superseded_at` | Done. No effective date, because it would have no effect | Test for each role |
| 22 | Useful query log | A plain list | `admin/logs.vue` | `filtered()`, `export_csv()` | `review`, `helpful` | Done | API tests; browser |
| 23 | Test at 100% zoom | Not shown | All | None | None | Done at 1366 x 768. Not tested on a projector | Browser |
| 24 | AI label and feedback | None | `ResultFeedback` | `/api/feedback` | `helpful`, `review` | Done | API tests; browser |
| 25 | Honest no-match messages | "I can't help" | `ResultView` | `explain_unmet()` | None | Done | API tests; browser |
| 26 | "Not found" with next steps | Dead end | `AnswerView` | `not_found()`, `not_covered` | None | Done | API tests; browser |
| 27 | Fuller product details | Repeats the card | `ProductDetails` | `CriterionOut` | None | Done. Missing facts show "Not provided" | Browser: Esc, focus |
| 28 | Stop, slow notice, retry | Spinner only | `useRequests.ts` | None | None | Done. Stop ends the wait; the server may still finish and log the request | Browser |
| 29 | Menu on small screens; pause control | Menu missing | `SiteHeader`, `LandingHero` | None | None | Done | Five widths |
| 30 | Clarifying step, end to end | Not shown | `recommendations.vue` | `CATEGORIES`, `category` | None | Done | Both languages |
| 5.10 | Mandatory document inspection | None | `ReviewPanel`, `documents.vue` | `ai/ingestion/*`, `inspection.py` | Migration 0005 | Done | 58 tests, one with real ClamAV |

## Conflicts and how they were settled

| Conflict | Decision |
|---|---|
| The brief wants a Public user account; the review wants no login | The brief. Both features need a login (ADR 0015) |
| The brief wants the top three; the first review said never pad | The brief. Always three, with honest labels (ADR 0016) |
| The review shows "Talk to an officer"; no contact exists | Hidden until `CONTACT_EMAIL` or `CONTACT_PHONE` is set. Nothing is invented |
| "Partial" with nothing met; "alternative" with the main purpose missed | Both labels replaced. See [ADR 0016](architecture_decisions/0016-always-three-with-honest-labels.md) |
| Inspection order: validate, then scan | Kept. Validation runs in a separate process, because the file is not yet scanned |

## Needs a product or governance decision

| Decision | Value used now |
|---|---|
| Log retention | 90 days, shown as a proposal |
| Which classifications are accepted | Terbuka only ([ADR 0017](architecture_decisions/0017-open-documents-only.md)) |
| Whether uploader and approver must differ | One administrator may do both. Each step is recorded |
| Contact details | None |
| Whether the free Gemini plan is acceptable | Named on the privacy page. Not suitable for confidential documents |
| Correctness of the Malay wording, including product descriptions | Needs a review by a Malay speaker |
