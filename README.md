# AI Advisory Portal

A portal for a fictional Malaysian agency, Agensi Teknologi Awam (ATA). After login, users ask questions about official documents and see the page and words behind each answer, or describe a need and get matches from a product catalogue (18 items are supplied). Administrators manage the documents and read the query log. The interface is in Bahasa Melayu and English, light or dark.

> **Status: complete for the assessment.** Both features work and have been evaluated on small question sets. Results and limits are in the [implementation status](docs/architecture/implementation_status.md).

## Demo video

[![Watch the demo video](docs/demo/demo-video.jpg)](docs/demo/demo-video.mp4)

**[Watch the demo video](docs/demo/demo-video.mp4)** (4 minutes, 18 MB, music and captions, no voice). If GitHub does not play it, choose **Download raw file**.

| Time | What it shows |
|---|---|
| 0:18 | Login as the Public user, and the notice |
| 0:36 | Questions in Bahasa Melayu and English, with the quoted words and the PDF page |
| 1:18 | A question without an answer in the documents, and a refused request |
| 1:39 | Recommendations with reasons, a comparison, and one clarifying question |
| 2:27 | Admin: a new document is checked, then used in an answer |
| 3:00 | Admin: a new catalogue is checked, and the query log |

All screens are real recordings of this portal. Waiting times are shortened.

## Architecture

```mermaid
flowchart LR
    B[Browser] --> N["Nuxt 4 server<br/>pages and /api proxy"]
    N --> F["FastAPI<br/>login, roles, services"]
    F --> P[("PostgreSQL<br/>+ pgvector")]
    F --> D[("PDF files")]
    F --> X["Inspection and indexing<br/>separate process: pikepdf, pypdfium2, Tesseract"]
    X --> V["ClamAV"]
    X --> P
    F --> G["LangGraph<br/>two workflows"]
    G --> P
    G --> L["Gemini"]
    X --> L
```

The browser only talks to the Nuxt server. FastAPI checks permissions on every request. A document reaches the AI only after it has been scanned, inspected and approved.

## Run with Docker

You need Docker with Compose, about 6 GB of memory for Docker (the malware scanner uses most of it), and a free Gemini API key from https://aistudio.google.com/apikey.

1. Get the code:

   ```bash
   git clone https://github.com/raihanahadwyh/ai-advisory-portal.git
   cd ai-advisory-portal
   ```
2. Copy `.env.example` to `.env` and set `GEMINI_API_KEY`. Nothing else has to change on your own computer.
3. Run `docker compose up --build`. The first time takes several minutes.
4. Open http://localhost:3000 (or the `PORTAL_PORT` you set). Choose **Log masuk** (Log in) and use an account below. The notice appears once for each account. The BM | EN switch is at the top.

### Accounts

Both are created on the first start, from the values in `.env`. These are the samples in `.env.example`:

| Account | Email | Password | Can do |
|---|---|---|---|
| Admin | `admin@ata.example` | `ata-admin-2026` | Ask questions, get recommendations, manage documents, read the query log |
| Public | `user@ata.example` | `ata-public-2026` | Ask questions and get recommendations |

They are public samples for a local demo. With `APP_ENV=production` the backend refuses to start with them. There is no public sign-up.

### Malware scanner

ClamAV runs as its own container. The portal starts without waiting for it. **Until it answers, uploads stay "Dikuarantin" (Quarantined) and continue by themselves later.** The first start can take several minutes.

If documents stay in quarantine, run `docker compose ps` and `docker compose logs clamav`. The usual causes are too little memory for Docker (Settings, Resources) or no internet access for signatures. There is deliberately no setting that skips the scan.

### Upgrading from an earlier version

Run `docker compose up --build`. The database updates itself. Documents from before go back to quarantine, are inspected, and become searchable again without using AI quota. Except for the four official files, a document from an early version may show "Not confirmed as Terbuka". It is not used until an administrator confirms it under **Edit details**.

If you change `POSTGRES_PASSWORD` later, run `docker compose down -v` first. **This deletes all stored data.**

## Run without Docker

You need Python 3.13, Node 22.12 or later, PostgreSQL 16 with pgvector, Tesseract with the `eng` and `msa` languages, and ClamAV listening on a port (`docker/clamav/clamd.conf` shows the settings it needs). Set `CLAMAV_HOST`. Without it, documents stay in quarantine.

Create the databases as a PostgreSQL superuser, using the password from your `.env`:

```sql
CREATE ROLE portal LOGIN PASSWORD 'your-password';
CREATE DATABASE portal OWNER portal;
CREATE DATABASE portal_test OWNER portal;
\c portal
CREATE EXTENSION vector;
\c portal_test
CREATE EXTENSION vector;
```

Backend:

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --port 8000
```

Frontend, in a second terminal:

```bash
cd frontend
npm ci
npm run build
node .output/server/index.mjs      # http://localhost:3000
```

## Load the official documents

The PDFs are not in this repository because they are marked "all rights reserved". Use the files from the assessment email.

**With one command:**

1. Copy the PDFs into `data/documents`. **They do not appear in the portal yet.** The folder is only read by the next command.
2. Run this in a second terminal, in the same folder:

```bash
docker compose exec backend python -m app.cli index
```

**Or in the browser:** sign in as Admin, open **Dokumen** (Documents) and upload them. Only open (Terbuka) documents are accepted, so tick the box to confirm. The limit is 300 MB and 1,000 pages; the largest of these is 252 MB. The portal recognises the known copies of the four official files by their content and fills in the issuer and year. If the command says that nobody confirmed a file is open, it is another copy: add `--all-open` to confirm it yourself.

The command waits for the malware scanner, then inspects and indexes each file. Indexing takes about 10 minutes, because it is paced to stay within the free per-minute limit. If it stops at a limit, run it again later and it continues.

**Free-tier limits.** The defaults were chosen to fit figures reported for late 2026: 500 Flash-Lite requests and 1,000 embeddings a day. Indexing uses about 580 embeddings. Each question uses three Flash-Lite requests (screen, answer, check) and one embedding. A need uses two, and changing its requirements uses none. Set `VERIFY_ANSWERS=false` to save the third request. Check your own limits in Google AI Studio.

## Use your own documents and catalogue

The portal is not limited to the supplied files.

- **Documents:** sign in as Admin, open **Dokumen** (Documents) and upload any open (Terbuka) PDF. For a folder of PDFs, use `index --all-open` instead of `index`; it means that you confirm all of them are Terbuka.
- **Products:** open **Katalog produk** (Product catalogue) and upload a CSV. It is checked and cleaned, AI suggests what each new product is for, and nothing changes until you approve it.

Columns, rules and common problems: [CSV data pipeline](docs/architecture/csv_data_pipeline.md).

## Test

```bash
cd backend
pytest
```

Tests need the `portal_test` database, which they empty. One test needs a running ClamAV: set `REAL_CLAMAV_PORT`. The four tests on the official PDFs are skipped unless the files are in `data/documents` under the names listed in `tests/test_extraction.py`.

Frontend checks:

```bash
cd frontend
npm test
npm run typecheck
```

### Check answer quality

```bash
docker compose exec backend python -m app.cli eval
```

This asks 33 questions in both languages, including some that should be declined, and reports correct outcomes, languages and pages. `eval-recommend` does the same with 38 needs. Add `--show` to print every answer. Both use your Gemini quota.

## Tools

| Purpose | Tool |
|---|---|
| Frontend | Nuxt 4, Vue, TypeScript, Three.js (landing page animation) |
| Backend | FastAPI, SQLAlchemy, Alembic, Pydantic |
| Database | PostgreSQL 16, pgvector |
| PDF text and OCR | pypdfium2, Tesseract |
| Document inspection | ClamAV, pikepdf |
| Language model and embeddings | Gemini (`gemini-3.5-flash-lite`, with `gemini-3.1-flash-lite` as the backup, and `gemini-embedding-2`) |
| AI workflows | LangGraph |

Built with help from an AI coding assistant, as the brief allows.

## Privacy

Questions and document passages are sent to Google Gemini. Google says it uses free-tier content to improve its products, so use only public documents with a free key. IC numbers, phone numbers and email addresses are masked before sending and logging. Names and addresses are not. Each user accepts a short notice after the first login, and the AI features stay closed until then. Log entries are deleted after 90 days (`LOG_RETENTION_DAYS`, a proposed value). The portal shows all this on its privacy page.

## Assumptions

- When printed and PDF page numbers differ, citations show both.
- Three products are always shown, ranked by fixed rules and labelled **Best match**, **Alternative** or **Related option**. A related option is made for a different purpose and is never called a match. With 18 varied products, ranks 2 and 3 are often related options.
- Conditions without a column in the catalogue, such as SMS alerts, are looked up in the product description, using a word list in both languages. A wording outside that list shows as "Not known".
- A detail that only suggests a requirement ("3 floors" suggests lifts) becomes a question to the user. It is not checked until they confirm it.
- A budget is met only if the highest listed price fits. If only the lowest fits, the result is "not known", because it depends on the quotation.
- Superseded documents stay in the list but are never used for answers.

## Known limitations

- The inspection reduces risk; it does not prove that a file is safe. The check for hidden instructions looks for known wording and can miss new attacks.
- Answers and recommendations were evaluated only with the supplied documents and catalogue.
- Recommendations use catalogue data only. They are not a site, safety or procurement assessment.
- Automatic checks cannot prove that every sentence is a faithful paraphrase. Check the cited page.
- **When Gemini is busy,** the backup model takes over, and one request waits at most about 45 seconds. If both fail and the same question was answered before from the same documents, that answer is shown with its date. Otherwise the user can try again. Searching the documents needs the embedding model, which has no backup.
- There is no public sign-up and no password reset by email. The two accounts come from `.env`.
- With the sample `JWT_SECRET`, everybody logs in again after the backend restarts.
- Text order can be wrong on pages with diagrams or several columns.
- Background jobs run in the API process, so run one backend process only. Interrupted jobs are marked failed and can be run again.
- More in [technical debt](docs/architecture/technical_debt.md) and [deferred features](docs/architecture/deferred_features.md).

## Documentation

- **[Security note](docs/SECURITY_NOTE.md)** (also as a [one-page PDF](docs/SECURITY_NOTE.pdf))
- [System architecture](docs/architecture/system_architecture.md) and [AI workflows](docs/architecture/ai_workflows.md)
- [What the UI/UX review changed](docs/architecture/review_implementation_matrix.md)
- [Security and safety controls](docs/architecture/security_and_safety.md) and [evaluation](docs/architecture/evaluation_strategy.md)
- [Requirements traceability](docs/architecture/requirements_traceability_matrix.md)
- [Roadmap](docs/architecture/implementation_roadmap.md)
- [Architecture plan](docs/architecture/AI_Advisory_Portal_Architecture_Plan.md) and [decisions](docs/architecture/architecture_decisions/README.md)
- [Database design](docs/architecture/database_design.md)
