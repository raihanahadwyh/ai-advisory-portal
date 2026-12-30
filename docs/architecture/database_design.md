# Database Design

PostgreSQL 16. The schema is defined in `backend/app/database/models.py` and created by the migrations in `backend/migrations/versions`.

## Tables that exist

```mermaid
erDiagram
    users ||--o{ documents : uploads
    documents ||--o{ document_pages : contains
    documents ||--o{ document_chunks : "is searched through"
    users ||--o{ query_logs : asks
```

### users
`id`, `email` (unique, lower case), `password_hash` (Argon2), `role` (`admin` or `public`, enforced by a check), `consent_version` and `consent_at` (which notice the user accepted, and when), `created_at`

### documents
| Column | Purpose |
|---|---|
| `name` | Name shown in citations |
| `original_filename` | What the admin uploaded; never used as a path |
| `storage_name` | Random name on disk |
| `sha256` | Unique, so the same file cannot be stored twice, even if renamed |
| `size_bytes`, `page_count` | Shown to the admin |
| `status`, `stage` | See the status flow. `stage` is the step running now |
| `error_code`, `error`, `warning` | A code that the interface words in either language, and details for administrators |
| `classification` | `terbuka`. `terhad` only on entries from before 28 December that nobody has confirmed as open; they are never used |
| `issuer`, `version` | Shown beside each citation |
| `superseded_at` | When set, the document is never searched |
| `sanitised_name` | The copy without active content, if one was needed |
| `findings` | Suspicious text waiting for a person. Emptied after the decision |
| `approved_at`, `approved_by` | Set only when inspection passes. `approved_by` is empty if the checks approved it |
| `uploaded_by`, `created_at` | Audit |

### document_pages
One row per PDF page; deleted with its document.

| Column | Purpose |
|---|---|
| `pdf_page` | Position in the file, from 1. Unique per document |
| `printed_page` | Number printed on the page, or null when it cannot be inferred |
| `text` | Cleaned text |
| `method` | `text`, `ocr` or `empty` |
| `ocr_confidence` | 0-100 for OCR pages. This is not accuracy |
| `confirmed_blank`, `excluded` | A person confirmed an unread page is blank, or left a page out |

This table is an addition to plan revision 2.1. It records how each page was read, and lets chunk settings change without running OCR again.

### document_chunks
A searchable passage within one page. `document_id`, `pdf_page`, `printed_page`, `chunk_index`, `language` (detected for each passage, because the Malay MyDIGITAL file contains some English), `text`, `embedding` (768 numbers, empty until embedded) and `index_id` (embedding model and passage size, so incompatible passages are never compared).

### query_logs
One row per request, whatever the outcome: time, user (empty only in old entries, from before both features needed a login), `reference` (random, used to continue a request), masked question, answer, sources, language, `status` (`answered`, `not_found`, `refused`, `error`), model, duration and request ID. `details` holds each workflow stage with its time, the passages found, rejected statements, token counts and the prompt version. Recommendations use the same table with `kind` = `recommendation`, and store the requirements as understood and every score.

`helpful` is the user's feedback and `review` is `open` or `resolved`. Rows are deleted after `LOG_RETENTION_DAYS`.

### audit_events
What was done to documents and the log: time, actor, document number, file hash, event, outcome and details. It holds no document text and no questions, and it outlives a deleted document.

## Status flow

```mermaid
stateDiagram-v2
    [*] --> quarantined
    quarantined --> rejected : damaged, encrypted, malware or over a limit
    quarantined --> sanitising : active content found
    sanitising --> quarantined
    quarantined --> review : orders to an AI found
    review --> rejected : a person rejects
    review --> ready : a person approves
    quarantined --> ready : every check passed
    ready --> processing
    processing --> searchable
    processing --> failed
    failed --> ready : continue
    searchable --> quarantined : inspect or read again
```

The check `ck_documents_approved` refuses `ready`, `processing`, `searchable` and `failed` for a document without `approved_at`. A restart puts an unfinished inspection back at the start.

## products

The catalogue in use, written only by a checked import (see [CSV data pipeline](csv_data_pipeline.md)). Prices are stored as `price_min`, `price_max` and `price_per_site`. A payload of 0 means the product does not carry loads. An empty value means that the catalogue does not say.

`catalogue_imports` keeps every catalogue that was put in use: original file, cleaned copy, report and SHA-256. A unique index allows only one active row. It also keeps the purposes and who approved them.

`catalogue_drafts` holds at most one uploaded catalogue that waits for approval. Nothing in it is used.

`query_logs.parent_id` links the reply to a clarifying question with the original request.
