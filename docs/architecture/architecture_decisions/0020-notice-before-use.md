# ADR 0020: A notice before the first use

**Status:** Accepted. In use. **Date:** 28 December 2026

## Why
The portal records questions with the user's account and sends them to an AI provider outside it. Users should know this before their first question, not only from a privacy page.

## Decisions
- **Once, after the first login.** One button agrees, and one logs out. The full privacy notice can be read first.
- **The backend enforces it.** The question and recommendation routes answer 403 until it is accepted.
- **What is saved:** the user, the time and the version of the notice. The version contains the number of days, so a new wording or a new `LOG_RETENTION_DAYS` asks everybody again.
- **It is a notice, not a legal opinion.** Whether an agency also needs formal consent is a question for its legal adviser.
