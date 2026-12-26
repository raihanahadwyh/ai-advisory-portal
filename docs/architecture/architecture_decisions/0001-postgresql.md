# ADR 0001: PostgreSQL as the only database

**Status:** Accepted. In use for accounts, documents and page text.
**Date:** 26 December 2026

## Context and problem

The portal stores accounts, documents, page text, products, logs and embeddings. These records refer to each other.

## Requirements

R01, R12, R13, R14, R16. Must be easy for a reviewer to start.

## Alternatives considered

SQLite; PostgreSQL plus a separate vector database; MongoDB.

## Comparison

| Option | For | Against |
|---|---|---|
| SQLite | No server | Weaker concurrency with background jobs; vector support is an extra extension |
| Two databases | Specialised search | Two stores to keep consistent |
| MongoDB | Flexible records | The data is relational |
| **PostgreSQL** | Transactions, constraints, vectors through pgvector | One Docker service |

## Selected approach

PostgreSQL 16, accessed through SQLAlchemy, with Alembic migrations.

## Technical justification

Deleting a document must also remove its pages and chunks. One transaction and a cascading foreign key guarantee that; two databases would need clean-up code.

## Security and safety

The app signs in as a role that is not a superuser. It does own its tables, so it could change them; see `technical_debt.md`.

## Performance and scalability

Far above what about 500 pages need. No load test has been run.

## Consequences and trade-offs

Reviewers need Docker or a local PostgreSQL. Schema changes need a migration.

## Verification

Database tests run against real PostgreSQL. Tests cover the cascade, rollback after a failure halfway, and an outage. Revisit if measured load needs a second store.
