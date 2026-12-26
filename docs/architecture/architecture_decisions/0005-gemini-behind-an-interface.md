# ADR 0005: Gemini for language and embeddings, behind a small interface

**Status:** Accepted. Not yet built.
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

Gemini for both, called only from `llm.py` and `embeddings.py`. The model name is a setting.

## Technical justification

The app must run on a reviewer's machine from the README. One API key is the lowest barrier.

## Security and safety

Google states that free-tier content is used to improve its products and paid-tier content is not. Only the public assessment documents should be sent on the free tier. A ministry would need a paid contract or a local model.

## Performance and scalability

Free-tier limits may slow the first indexing. Calls will be batched and retried with increasing waits.

## Consequences and trade-offs

If Gemini is down, AI features stop with a clear error. Login, documents and logs keep working.

## Verification

Provider-outage and invalid-output tests on 28 December; the eval set on real calls. Revisit for any non-public document.
