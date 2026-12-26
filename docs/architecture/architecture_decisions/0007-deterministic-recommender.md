# ADR 0007: Code ranks products; the model reads and explains

**Status:** Accepted. Not yet built.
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

The model fills typed requirements and picks need tags from a fixed list. Code checks mandatory limits, scores tag matches and forms two groups: exact matches, then partial matches with each unmet requirement named.

## Technical justification

Strict filters alone gave three products for none of the eight needs tried, and two for the brief's own example. Labelled partial matches meet "top 3" without hiding a failure.

## Security and safety

A result is not approval to deploy. The page will say that site and safety assessment is still needed.

## Performance and scalability

Eighteen products fit in memory, so ranking time is negligible.

## Consequences and trade-offs

Tags and weights are judgements. They will sit in one reviewed file and be tested for sensitivity.

## Verification

Twenty scenarios, including pairs that must change the order. Revisit if the catalogue grows beyond manual tagging.
