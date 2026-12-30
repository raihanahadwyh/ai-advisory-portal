# Architecture Decision Records

| ADR | Decision | Built? |
|---|---|---|
| [0001](0001-postgresql.md) | PostgreSQL as the only database | Yes |
| [0002](0002-api-first-data-access.md) | Fixed service functions, not model-written SQL | Yes |
| [0003](0003-rag-with-page-provenance.md) | Retrieval with page provenance and OCR fallback | Yes |
| [0004](0004-pgvector-exact-search.md) | pgvector with exact search | Yes |
| [0005](0005-gemini-behind-an-interface.md) | Gemini behind a small interface | Yes |
| [0006](0006-langgraph-workflows.md) | Two LangGraph workflows | Yes |
| [0007](0007-deterministic-recommender.md) | Code ranks, the model reads and explains | Yes |
| [0008](0008-cookie-sessions-and-server-roles.md) | Cookie sessions, roles checked on the server | Yes |
| [0009](0009-public-landing-page-and-particle-network.md) | Public landing page, mixed rendering, WebGL particle network | Yes, partly replaced by 0010 |
| [0010](0010-dark-experience-and-conversations.md) | One dark theme, two conversations, a particle story | Replaced by 0014, except the animation |
| [0011](0011-document-inspection-before-indexing.md) | Quarantine, scan, sanitise and review before indexing | Yes |
| [0012](0012-honest-match-classes-and-editable-needs.md) | Match classes from checks; assumptions the user confirms | Partly; see 0016 |
| [0013](0013-public-access-and-document-classification.md) | Public recommendations; access applied before retrieval | Partly; see 0015 and 0017 |
| [0014](0014-bilingual-light-first-public-service.md) | Bahasa Melayu first, light first, one set of tokens | Yes, except the page layout; see 0018 |
| [0015](0015-two-roles-and-login-for-both-features.md) | Two roles, as in the brief; login for both features | Yes; replaces part of 0013 |
| [0016](0016-always-three-with-honest-labels.md) | Always three products, with honest labels | Yes; replaces part of 0012 |
| [0017](0017-open-documents-only.md) | Open documents only; size checked in the browser and the backend | Yes; replaces part of 0013 |
| [0018](0018-chat-interface.md) | Chat interface for both AI features | Yes; replaces part of 0014 |
| [0019](0019-centred-home-page.md) | Centred home page with full-screen particles | Yes; replaces part of 0014 |
| [0020](0020-notice-before-use.md) | A notice before the first use | Yes |
| [0021](0021-when-the-ai-service-is-busy.md) | Backup model, one time limit, earlier results | Yes |
| [0022](0022-checked-catalogue-imports.md) | A catalogue is checked before it is used | Yes |
| [0023](0023-any-document-any-catalogue.md) | Any document and any catalogue | Yes; replaces part of 0022 |
