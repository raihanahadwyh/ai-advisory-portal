# System Architecture

A modular monolith: one backend, one frontend, one database. Reasons are in the [decision records](architecture_decisions/README.md).

```mermaid
flowchart LR
    B[Browser] --> N["Nuxt 4 server"]
    N -->|/api| F["FastAPI"]
    F --> S["Services"]
    S --> Q["Question workflow"]
    S --> R["Recommendation workflow"]
    S --> I["Background indexing"]
    Q --> G["gemini.py"]
    R --> G
    I --> G
    G --> X["Google Gemini"]
    S --> P[("PostgreSQL + pgvector")]
    I --> D[("PDF files")]
```

| Part | Folder | Responsibility |
|---|---|---|
| Frontend | `frontend/app` | Public landing page and signed-in pages. Hides what a role cannot use, but does not enforce it |
| Landing animation | `frontend/app/particles` | Decorative. Has no access to application data |
| Proxy | `frontend/server/api` | Forwards `/api` on the same origin, streaming large uploads |
| API | `backend/app/api` | Input checks, login, roles |
| Services | `backend/app/services` | Business rules, database access, the query log |
| AI | `backend/app/ai` | Workflows, prompts, retrieval, ranking. No access to user accounts |
| Provider | `backend/app/ai/gemini.py` | The only code that calls Gemini |
| Data | `backend/app/database`, `backend/migrations` | Tables and their history |

## What decides what

| Decision | Made by |
|---|---|
| Who may do what | Code, from the role in the database |
| Which pages are cited | Code, from stored page records |
| Which products match, and their order | Code |
| Prices, limits and shortfalls shown | Code, from the catalogue |
| Whether a request is suitable | Gemini, plus pattern masking |
| What a request means; wording of answers and reasons | Gemini, checked by code |

## Limits

One backend process. Background jobs, the login limit and the request limit live in memory (see [technical debt](technical_debt.md)).

## Room for robots later

Fleet monitoring would be a separate service with its own device identities and storage (D01 in [deferred features](deferred_features.md)). It could show status in this portal through the API. Robot control and safety stay on the robot. No part of this portal, and no language model, would send motion commands.
