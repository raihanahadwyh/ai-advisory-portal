# Database Design

PostgreSQL 16. The schema is defined in `backend/app/database/models.py` and created by `backend/migrations/versions/0001_*.py`.

## Tables that exist

```mermaid
erDiagram
    users ||--o{ documents : uploads
    documents ||--o{ document_pages : contains
```

### users
`id`, `email` (unique, lower case), `password_hash` (Argon2), `role` (`admin` or `public`, enforced by a check), `created_at`

### documents
| Column | Purpose |
|---|---|
| `name` | Name shown in citations |
| `original_filename` | What the admin uploaded; never used as a path |
| `storage_name` | Random name on disk |
| `sha256` | Unique, so the same file cannot be stored twice, even if renamed |
| `size_bytes`, `page_count` | Shown to the admin |
| `status` | `uploaded`, `processing`, `extracted` or `failed` |
| `error`, `warning` | Safe messages for the admin |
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

This table is an addition to plan revision 2.1. It records how each page was read, and lets chunk settings change without running OCR again.

## Status flow

```mermaid
stateDiagram-v2
    [*] --> uploaded
    uploaded --> processing : background job claims it
    processing --> extracted : all pages saved in one transaction
    processing --> failed : error, no pages saved
    uploaded --> failed : restart
    processing --> failed : restart
    failed --> uploaded : process again
    extracted --> uploaded : process again
```

`extracted` means text is stored but not searchable. An `indexed` status will follow it once embeddings exist.

## Tables still to come

| Table | Planned for | Purpose |
|---|---|---|
| `document_chunks` | 27 December | Text pieces with embedding, embedding model and page reference |
| `query_logs` | 27 December | One log for answers, recommendations, clarifications, refusals and errors |
| `products` | 28 December | Catalogue and need tags |

Fields are listed in section 8 of the architecture plan. Each table gets its own migration alongside the code that uses it.
