# ADR 0004: pgvector with exact search

**Status:** Accepted. In use.
**Date:** 26 December 2026

## Context and problem

Questions must be matched to page text by meaning, across Bahasa Melayu and English.

## Requirements

R02, R04.

## Alternatives considered

pgvector exact search; pgvector with an HNSW index; Qdrant or Chroma.

## Comparison

| Option | For | Against |
|---|---|---|
| **Exact search** | Never misses a nearer match | Time grows with the number of chunks |
| HNSW index | Fast at large scale | Can miss results; needs tuning |
| Separate vector database | Specialised | Another service to run and keep consistent |

## Selected approach

A vector column in PostgreSQL, compared exactly, with no index. Each chunk records its embedding model, and search ignores chunks from any other model.

## Technical justification

The official documents give 1,025 chunks, which is few. An approximate index would trade away accuracy, worth 25% of the marks, for speed that is not needed.

## Security and safety

Only fully indexed documents are searched.

## Performance and scalability

Expected to be fast at this size, but not yet measured.

## Consequences and trade-offs

The vector size is fixed in the schema. Changing the embedding model means re-indexing, because vectors from different models cannot be compared.

## Verification

Will measure whether the right page is in the top five, and the search time. Add HNSW if exact search becomes slow.
