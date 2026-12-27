# AI Advisory Portal

A portal for a fictional Malaysian agency, Agensi Teknologi Awam (ATA). After login, users ask questions about official documents and see the page and words behind each answer, or describe a need and get matches from an 18-item catalogue. Administrators manage the documents and read the query log. The interface is in Bahasa Melayu and English, light or dark.

> **Status: in development.** Both features work and have been evaluated on small question sets. Results and limits are in the [implementation status](docs/architecture/implementation_status.md).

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

1. Copy `.env.example` to `.env` and replace every `change-me`. `JWT_SECRET` needs at least 32 characters, and the two account passwords at least 10. Set `GEMINI_API_KEY`.
2. Run `docker compose up --build`.
3. Open http://localhost:3000 (or the `PORTAL_PORT` you set) . Choose **Log masuk** (Log in) and use an account from `.env`. The BM | EN switch is at the top.

### Accounts

| Account | Can do |
|---|---|
| Nobody logged in | Find a solution |
| Public (`PUBLIC_EMAIL`) | Ask questions of the documents, and get recommendations |
| Admin (`ADMIN_EMAIL`) | The same, plus upload, review, supersede and delete documents, and read the query log |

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

**One command:** copy the PDFs into `data/documents`, then run:

```bash
docker compose exec backend python -m app.cli index
```

**Or in the browser:** sign in as Admin, open **Dokumen** (Documents) and upload them. Only open (Terbuka) documents are accepted, so tick the box to confirm. The limit is 300 MB and 1,000 pages; the largest of these is 252 MB. The portal recognises the four official files by their content and fills in the issuer and year.

The command waits for the malware scanner, then inspects and indexes each file. Indexing takes about 10 minutes, because it is paced to stay within the free per-minute limit. If it stops at a limit, run it again later and it continues.

**Free-tier limits.** The defaults were chosen to fit figures reported for late 2026: 500 Flash-Lite requests and 1,000 embeddings a day. Indexing uses 583 embeddings. Each question uses three Flash-Lite requests (screen, answer, check) and one embedding. A need uses two, and changing its requirements uses none. Set `VERIFY_ANSWERS=false` to save the third request. Check your own limits in Google AI Studio.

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

This asks 33 questions in both languages, including some that should be declined, and reports correct outcomes, languages and pages. `eval-recommend` does the same with 33 needs. Add `--show` to print every answer. Both use your Gemini quota.

## Tools

| Purpose | Tool |
|---|---|
| Frontend | Nuxt 4, Vue, TypeScript, Three.js (landing page animation) |
| Backend | FastAPI, SQLAlchemy, Alembic, Pydantic |
| Database | PostgreSQL 16, pgvector |
| PDF text and OCR | pypdfium2, Tesseract |
| Document inspection | ClamAV, pikepdf |
| Language model and embeddings | Gemini (`gemini-3.5-flash-lite`, `gemini-embedding-2`) |
| AI workflows | LangGraph |

Built with help from an AI coding assistant, as the brief allows.

## Privacy

Questions and document passages are sent to Google Gemini. Google says it uses free-tier content to improve its products, so use only public documents with a free key. IC numbers, phone numbers and email addresses are masked before sending and logging. Names and addresses are not. Log entries are deleted after 90 days (`LOG_RETENTION_DAYS`, a proposed value). The portal shows all this on its privacy page.

## Assumptions

- When printed and PDF page numbers differ, citations show both.
- Three products are always shown, ranked by fixed rules and labelled **Best match**, **Alternative** or **Related option**. A related option is made for a different purpose and is never called a match. With 18 varied products, ranks 2 and 3 are often related options.
- Conditions without a column in the catalogue, such as SMS alerts, are looked up in the product description, using a word list in both languages. A wording outside that list shows as "Not known".
- A detail that only suggests a requirement ("3 floors" suggests lifts) becomes a question to the user. It is not checked until they confirm it.
- A budget is met only if the highest listed price fits. If only the lowest fits, the result is "not known", because it depends on the quotation.
- Superseded documents stay in the list but are never used for answers.

## Known limitations

- The inspection reduces risk; it does not prove that a file is safe. The check for hidden instructions looks for known wording and can miss new attacks.
- Recommendations use catalogue data only. They are not a site, safety or procurement assessment.
- Automatic checks cannot prove that every sentence is a faithful paraphrase. Check the cited page.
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
