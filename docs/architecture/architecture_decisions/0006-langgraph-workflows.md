# ADR 0006: Two LangGraph workflows for the AI steps

**Status:** Accepted. The question workflow is built (`app/ai/rag/graph.py`). The recommendation workflow is not.
**Date:** 26 December 2026

## Context and problem

Both AI features branch: refuse, abstain, retry once, or ask one question. Those paths should be visible and testable.

## Requirements

R03, R05, R11, R17.

## Alternatives considered

Plain Python functions; one general agent; two LangGraph graphs.

## Comparison

| Option | For | Against |
|---|---|---|
| Plain Python | Fewest dependencies | Branches hide inside nested conditions |
| One agent | Single entry point | The model picks the steps, so behaviour varies |
| **Two graphs** | Steps and branches are explicit | An extra library to learn |

## Selected approach

One graph for questions and one for recommendations. Nodes are thin and call ordinary functions.

## Technical justification

Plain Python would also work. LangGraph is chosen because the graph shows exactly where the system refuses, abstains or asks. Extraction is deliberately *not* a graph: it is a simple loop.

## Security and safety

The path is fixed in code. The model cannot skip the guard or the citation check.

## Performance and scalability

Model calls dominate the time, so the library's overhead should not matter.

## Consequences and trade-offs

State must be kept small and typed. If the library became a problem, the functions could be called directly.

## Verification

Tests force each branch of the question workflow using a fake model. Revisit if the graphs never branch in practice.
