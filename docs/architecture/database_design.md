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
`id`, `email` (unique, lower case), `password_hash` (Argon2), `role` (`admin` or `public`, enforced by a check), `created_at`

### documents
| Column | Purpose |
|---|---|
| `name` | Name shown in citations |
| `original_filename` | What the admin uploaded; never used as a path |
| `storage_name` | Random name on disk |
| `sha256` | Unique, so the same file cannot be stored twice, even if renamed |
| `size_bytes`, `page_count` | Shown to the admin |
| `status` | `uploaded`, `processing`, `extracted`, `indexing`, `indexed` or `failed` |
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

### document_chunks
A searchable passage within one page. `document_id`, `pdf_page`, `printed_page`, `chunk_index`, `language` (detected for each passage, because the Malay MyDIGITAL file contains some English), `text`, `embedding` (768 numbers, empty until embedded) and `index_id` (embedding model and passage size, so incompatible passages are never compared).

### query_logs
One row per question, whatever the outcome: time, user, masked question, answer, sources, language, `status` (`answered`, `not_found`, `refused`, `error`), model, duration and request ID. `details` holds each workflow stage with its time, the passages found, rejected statements, token counts and the prompt version. Recommendations use the same table with `kind` = `recommendation`, and store the requirements as understood and every score.

## Status flow

```mermaid
stateDiagram-v2
    [*] --> uploaded
    uploaded --> processing : background job claims it
    processing --> indexing : pages and passages saved
    processing --> extracted : no API key
    indexing --> indexed : every passage embedded
    processing --> failed
    indexing --> failed : finished passages are kept
    extracted --> uploaded : continue
    failed --> uploaded : continue
    indexed --> uploaded : rebuild from the start
```

A restart marks unfinished documents as failed. Only `indexed` documents are searched.

## products

The catalogue, copied from `data/catalogue.csv` and `data/product_tags.json` at every start, so the files are the source of truth. Prices are stored as `price_min`, `price_max` and `price_per_site`. A payload of 0 means the product does not carry loads.

`query_logs.parent_id` links the reply to a clarifying question with the original request.
