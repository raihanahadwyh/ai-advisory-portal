# Architecture Decision Records

| ADR | Decision | Built? |
|---|---|---|
| [0001](0001-postgresql.md) | PostgreSQL as the only database | Yes |
| [0002](0002-api-first-data-access.md) | Fixed service functions, not model-written SQL | Yes |
| [0003](0003-rag-with-page-provenance.md) | Retrieval with page provenance and OCR fallback | Yes; quality not yet measured |
| [0004](0004-pgvector-exact-search.md) | pgvector with exact search | Yes |
| [0005](0005-gemini-behind-an-interface.md) | Gemini behind a small interface | Yes; not yet run against Gemini |
| [0006](0006-langgraph-workflows.md) | Two LangGraph workflows | Questions only |
| [0007](0007-deterministic-recommender.md) | Code ranks, the model reads and explains | No |
| [0008](0008-cookie-sessions-and-server-roles.md) | Cookie sessions, roles checked on the server | Yes |
