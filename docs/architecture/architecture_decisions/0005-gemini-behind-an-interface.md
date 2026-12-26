# ADR 0005: Gemini for language and embeddings, behind a small interface

**Status:** Accepted, revised the same day after the first real run. Indexing with Gemini worked until the daily limit; the revised models have been tested only against a local stand-in.
**Date:** 26 December 2026

## Context and problem

The portal needs a language model for BM and English, and multilingual embeddings.

## Requirements

R02, R03, R07, R09, R18. The brief gives no marks for the choice of model.

## Alternatives considered

Gemini; Ollama with a local model; a separate local embedding model.

## Comparison

| Option | For | Against |
|---|---|---|
| **Gemini** | One key; small install; free tier | Data leaves the machine; rate limits |
| Ollama | Data stays local | Large download; reviewer needs strong hardware; BM quality unknown |
| Local embeddings | No embedding limits | Extra download of about 0.2 to 2.4 GB |

## Selected approach

Gemini for both, called only from `app/ai/gemini.py`. Model names are settings: `gemini-3.5-flash-lite` for language and `gemini-embedding-2` for embeddings.

## Technical justification

The app must run on a reviewer's machine from the README. One API key is the lowest barrier.

## Security and safety

Google states that free-tier content is used to improve its products and paid-tier content is not. Only the public assessment documents should be sent on the free tier. A ministry would need a paid contract or a local model.

## Performance and scalability

Free-tier limits shaped this design. Google shows limits per project in AI Studio and does not publish them, so these are figures reported by users in late 2026:

| Model | Requests a day |
|---|---:|
| Gemini 3.8 Flash | 20 |
| Gemini 3.5 Flash-Lite | 500 |
| Gemini Embedding 001 and 2 | 1,000 each; every passage and question counts |

A question uses two language calls and one embedding, so Flash would allow about 10 questions a day and Flash-Lite about 250. The documents use 583 of 1,000 embeddings. Indexing is paced to about 25,000 tokens a minute, which takes about 10 minutes. Temporary limits are retried; daily limits stop at once with a clear message, and work continues where it stopped.

## Consequences and trade-offs

If Gemini is down, AI features stop with a clear error. Login, documents and logs keep working.

## Verification

Tests cover outages, rate limits and invalid output. The evaluation set must still be run on real calls. Revisit for any non-public document, or if the evaluation shows that Flash-Lite answers are not good enough. A paid key with `gemini-3.8-flash` is the first thing to try.
