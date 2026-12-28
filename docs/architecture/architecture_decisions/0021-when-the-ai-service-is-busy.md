# ADR 0021: When the AI service is busy

**Status:** Accepted. In use. **Date:** 28 December 2026

## Why
In a real test Gemini was overloaded, and questions failed after 58 to 153 seconds. Each question uses up to three model calls, and each call had its own retries and a limit of 60 seconds.

## Decisions
- **A backup model,** `gemini-3.1-flash-lite`: stable, from the same family, with its own free quota. It is asked at once, without waiting. A model that was just overloaded goes last for a minute.
- **One time limit for the whole request,** 45 seconds, shared by all its calls. One call gets at most 20.
- **An earlier result, only if everything fails.** For a question: exactly the same words, the same documents and the same prompt version, and every quoted passage must still exist. For a need: the earlier reading is used, and the rules rank the products again.
- **It is always marked** with "The AI service is busy" and the date. Nothing is written in advance. The log shows which entries used it.
- **Deleting a document** also removes its passages from saved answers.

## Limits
Embeddings have no backup, because vectors from two models cannot be compared. The backup's answers were not yet evaluated.
