# ADR 0023: Any document and any catalogue

**Status:** Accepted. In use. **Date:** 28 December 2026

## Why
Any PDF could be uploaded, but the first AI check allowed only questions about AI and the digital economy, so a question about another document could be refused. The 18 purposes of the supplied catalogue, the quick replies and the examples were written in code.

## Decisions
- **The first check reads the titles of the documents in the portal,** not a fixed list of subjects. Titles are data, and one that gives orders to an AI is left out.
- **Purposes come with the catalogue.** The recommender, its prompt, the quick replies and the examples use only those of the catalogue in use.
- **AI suggests, a person approves, rules decide.** AI proposes a purpose for a new description. An administrator confirms it. The ranking itself still uses no AI.
- **Administrators replace the catalogue in the portal.** This replaces "Not done" in ADR 0022.
- **The supplied documents and catalogue stay the default,** so the assessment runs as before.

## Limits
The search threshold and the evaluation were tuned on the four supplied documents. A PDF on another subject works, but its answers were not evaluated.
