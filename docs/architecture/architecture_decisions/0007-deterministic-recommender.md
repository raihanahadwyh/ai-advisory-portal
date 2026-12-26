# ADR 0007: Code ranks products; the model reads and explains

**Status:** Accepted. Built. The rules are tested; in the latest run with Gemini, the first product was right in 23 of 23 cases.
**Date:** 26 December 2026

## Context and problem

Several products overlap on purpose. The ranking must be repeatable, and the facts must match the catalogue.

## Requirements

R07 to R12.

## Alternatives considered

LLM ranks directly; embedding similarity; rules with fixed need tags.

## Comparison

| Option | For | Against |
|---|---|---|
| LLM ranks | Little code | Results vary; may invent specifications |
| Similarity only | Simple | Cannot enforce a payload or budget limit |
| **Rules and tags** | Repeatable, explainable, testable | Each product must be tagged by a person |

## Selected approach

The model fills typed requirements and picks need tags from a fixed list. Code checks mandatory limits, scores tag matches and forms two groups: exact matches, then partial matches with each unmet requirement named. A product is exact only if it is *designed for* the purpose. Order: exact first, then designed for the purpose, then fewest failures (a price that may fit counts as half), then score (purpose 50, preferences 25, price 15, lead time 10). The model writes only the reasons, after ranking. If a reason fails a check or the service is down, plain wording replaces it.

## Technical justification

Strict filters alone gave three products for none of the eight needs tried, and two for the brief's own example. Labelled partial matches meet "top 3" without hiding a failure.

## Security and safety

A result is not approval to deploy. The page will say that site and safety assessment is still needed.

## Performance and scalability

Eighteen products fit in memory, so ranking time is negligible.

## Consequences and trade-offs

Tags and weights are judgements. Tags sit in `data/product_tags.json`. For a request with one purpose and no conditions, the first choice stays the same under four very different weightings; lower places can change.

## Verification

Rule tests, plus 30 scenarios in `backend/evals/recommendations.json` that cover all 18 products. Revisit if the catalogue grows beyond manual tagging.
