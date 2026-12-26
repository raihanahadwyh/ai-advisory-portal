# ADR 0002: Fixed service functions, not model-written SQL

**Status:** Accepted. In use.
**Date:** 26 December 2026

## Context and problem

Something must turn user requests into database queries. A language model could write SQL, or the code could offer fixed operations.

## Requirements

R14, R15, R16. The LLM must never hold database access.

## Alternatives considered

Service functions; Text-to-SQL; SQL agent; MCP tools.

## Comparison

| Option | For | Against |
|---|---|---|
| **Service functions** | Permissions and queries are testable | A new question needs new code |
| Text-to-SQL | Flexible | Wrong queries, data exposure |
| SQL agent | Multi-step analysis | More of the same risk, unpredictable cost |
| MCP | Reuse by other AI clients | There is one client; it does not make queries safe |

## Selected approach

Routes call service functions, which use SQLAlchemy with bound parameters.

## Technical justification

Every query the brief needs is known in advance, so flexibility would add risk without meeting a requirement.

## Security and safety

User text never becomes part of a SQL statement. The model will receive text and return text; it gets no connection or tools.

## Performance and scalability

Queries are fixed, so they can be indexed when measurements call for it.

## Consequences and trade-offs

Free-form analytics is not possible. See D12 and D13 in `deferred_features.md`.

## Verification

The permission test compares its list with the API's real document routes, so a new route cannot be missed. Revisit if administrators prove a need for ad hoc analysis.
