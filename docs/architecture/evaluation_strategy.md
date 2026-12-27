# Evaluation Strategy

| Layer | What it shows | How to run |
|---|---|---|
| Automated tests | Rules, permissions, failure handling. Uses a scripted model | `pytest` |
| Document evaluation | Outcome, language and pages on 33 real questions | `python -m app.cli eval --show` |
| Recommendation evaluation | Outcome, first product, three products, and whether everything is met, on 38 needs | `python -m app.cli eval-recommend --show` |
| Human review | Whether each sentence is true | Read the answers against the cited pages |

Each layer catches faults the others miss. The first recommendation run passed every automatic check on its reasons, yet reading them exposed two false sentences.

## Rules

- Never change an expected result just to pass. Change it only if a person decides that it was wrong, and record why.
- After changing a prompt, model or passage size, rerun both sets and note the versions.
- A case used to fix a fault no longer proves that the fix generalises. Add new ones.

## Known weaknesses

- The sets are small, and the assistant that built the system wrote them.
- "Expected page cited" needs only one matching page.
- One run per version, although replies do vary: the same request was handled correctly in one run and refused in the next.
- Not measured: load, many users at once, cost per question, scanned documents.

Results are in [implementation status](implementation_status.md).
