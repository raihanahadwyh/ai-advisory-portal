# AI Advisory Portal

A portal for a fictional Malaysian agency, Agensi Teknologi Awam (ATA). It answers questions from official documents with page citations. It also recommends products from an 18-item catalogue.

> **Status: in development.** Both features work and have been evaluated on small question sets. Results and limits are in the [implementation status](docs/architecture/implementation_status.md).

## Architecture

```mermaid
flowchart LR
    B[Browser] --> N["Nuxt 4 server<br/>pages and /api proxy"]
    N --> F["FastAPI<br/>login, roles, services"]
    F --> P[("PostgreSQL<br/>+ pgvector")]
    F --> D[("PDF files")]
    F --> X["Background indexing<br/>pypdfium2, Tesseract"]
    X --> P
    F --> G["LangGraph<br/>two workflows"]
    G --> P
    G --> L["Gemini"]
    X --> L
```

The browser only talks to the Nuxt server. FastAPI checks permissions on every request.

## Run with Docker

You need Docker with Compose, and a free Gemini API key from https://aistudio.google.com/apikey.

1. Copy `.env.example` to `.env` and replace every `change-me`. `JWT_SECRET` needs at least 32 characters, and the two account passwords at least 10. Set `GEMINI_API_KEY`.
2. Run `docker compose up --build`.
3. Open http://localhost:3000 (or the `PORTAL_PORT` you set) and sign in with the admin or public account from `.env`.

If you change `POSTGRES_PASSWORD` later, run `docker compose down -v` first. **This deletes all stored data.**

## Run without Docker

You need Python 3.13, Node 22.12 or later, PostgreSQL 16 with pgvector, and Tesseract with the `eng` and `msa` languages.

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

**Or in the browser:** sign in as Admin, open **Documents** and upload them. The largest is 258 MB.

Indexing takes about 10 minutes, because it is paced to stay within the free per-minute limit. If it stops at a limit, run it again later and it continues.

**Free-tier limits.** The defaults were chosen to fit figures reported for late 2026: 500 Flash-Lite requests and 1,000 embeddings a day. Indexing uses 583 embeddings. Each question uses two Flash-Lite requests and one embedding. Check your own limits in Google AI Studio.

## Test

```bash
cd backend
pytest
```

Tests need the `portal_test` database, which they empty. The four tests on the official PDFs are skipped unless the files are in `data/documents` under the names listed in `tests/test_extraction.py`.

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

This asks 33 questions in both languages, including some that should be declined, and reports correct outcomes, languages and pages. `eval-recommend` does the same with 30 needs. Add `--show` to print every answer. Both use your Gemini quota.

## Tools

| Purpose | Tool |
|---|---|
| Frontend | Nuxt 4, Vue, TypeScript, Three.js (landing page animation) |
| Backend | FastAPI, SQLAlchemy, Alembic, Pydantic |
| Database | PostgreSQL 16, pgvector |
| PDF text and OCR | pypdfium2, Tesseract |
| Language model and embeddings | Gemini (`gemini-3.5-flash-lite`, `gemini-embedding-2`) |
| AI workflows | LangGraph |

Built with help from an AI coding assistant, as the brief allows.

## Privacy

Questions and document passages are sent to Google Gemini. Google says it uses free-tier content to improve its products, so use only public documents with a free key. IC numbers, phone numbers and email addresses are masked before sending and logging.

## Assumptions

- When printed and PDF page numbers differ, citations show both.
- If fewer than three products meet every requirement, partial matches are added under their own heading, with what they lack.
- Admin accounts can use both features, as Public users can.
- A budget is met only if the highest listed price fits. If only the lowest fits, the product is a partial match that may exceed the budget.

## Known limitations

- Recommendations use catalogue data only. They are not a site, safety or procurement assessment.
- Automatic checks cannot prove that every sentence is a faithful paraphrase. Check the cited page.
- Text order can be wrong on pages with diagrams or several columns.
- Background jobs run in the API process, so run one backend process only. Interrupted jobs are marked failed and can be run again.
- More in [technical debt](docs/architecture/technical_debt.md) and [deferred features](docs/architecture/deferred_features.md).

## Documentation

- **[Security note](docs/SECURITY_NOTE.md)** (also as a [one-page PDF](docs/SECURITY_NOTE.pdf))
- [System architecture](docs/architecture/system_architecture.md) and [AI workflows](docs/architecture/ai_workflows.md)
- [Security and safety controls](docs/architecture/security_and_safety.md) and [evaluation](docs/architecture/evaluation_strategy.md)
- [Requirements traceability](docs/architecture/requirements_traceability_matrix.md)
- [Roadmap](docs/architecture/implementation_roadmap.md)
- [Architecture plan](docs/architecture/AI_Advisory_Portal_Architecture_Plan.md) and [decisions](docs/architecture/architecture_decisions/README.md)
- [Database design](docs/architecture/database_design.md)
