# AI Advisory Portal

A portal for a fictional Malaysian agency, Agensi Teknologi Awam (ATA). When finished, it will answer questions from official documents with page citations, and recommend products from an 18-item catalogue.

> **Status: foundation only.** Working now: login, two roles, PDF upload, and page extraction with OCR. **Not built yet:** document questions, recommendations, guardrails and the query log. See [implementation status](docs/architecture/implementation_status.md).

## Architecture

```mermaid
flowchart LR
    B[Browser] --> N["Nuxt 4 server<br/>pages and /api proxy"]
    N --> F["FastAPI<br/>login, roles, services"]
    F --> P[("PostgreSQL<br/>+ pgvector")]
    F --> D[("PDF files")]
    F --> X["Background extraction<br/>pypdfium2, then Tesseract"]
    X --> P
    F -.->|planned| G["LangGraph workflows"]
    G -.->|planned| L["Gemini"]
```

The browser only talks to the Nuxt server. FastAPI checks permissions on every request.

## Run with Docker

> Not yet tested end to end.

You need Docker with Compose.

1. Copy `.env.example` to `.env` and replace every `change-me`. `JWT_SECRET` needs at least 32 characters, and the two account passwords at least 10.
2. Run `docker compose up --build`.
3. Open http://localhost:3000 and sign in with the admin or public account from `.env`.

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

The PDFs are not in this repository because they are marked "all rights reserved". Use the files from the assessment email: sign in as Admin, open **Documents** and upload them. The largest is 258 MB.

## Test

```bash
cd backend
pytest
```

Tests need the `portal_test` database, which they empty. The four tests on the official PDFs are skipped unless the files are in `data/documents` under the names listed in `tests/test_extraction.py`.

## Tools

| Purpose | Tool |
|---|---|
| Frontend | Nuxt 4, Vue, TypeScript |
| Backend | FastAPI, SQLAlchemy, Alembic, Pydantic |
| Database | PostgreSQL 16, pgvector |
| PDF text and OCR | pypdfium2, Tesseract |
| Language model and embeddings | Gemini (planned) |
| AI workflows | LangGraph (planned) |

Built with help from an AI coding assistant, as the brief allows.

## Known limitations

- Text order can be wrong on pages with diagrams or several columns.
- Background jobs run in the API process, so run one backend process only. Interrupted jobs are marked failed and can be run again.
- More in [technical debt](docs/architecture/technical_debt.md) and [deferred features](docs/architecture/deferred_features.md).

## Documentation

- [Requirements traceability](docs/architecture/requirements_traceability_matrix.md)
- [Roadmap](docs/architecture/implementation_roadmap.md)
- [Architecture plan](docs/architecture/AI_Advisory_Portal_Architecture_Plan.md) and [decisions](docs/architecture/architecture_decisions/README.md)
- [Database design](docs/architecture/database_design.md)
