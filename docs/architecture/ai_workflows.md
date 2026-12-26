# AI Workflows

Two fixed LangGraph workflows. The model never chooses the next step.

## Questions (`backend/app/ai/rag/graph.py`)

```mermaid
flowchart TD
    A[language] --> B[guard]
    B -->|unsuitable| R[refuse]
    B -->|allowed| C[retrieve]
    C -->|nothing similar| N[not found]
    C --> D[generate]
    D -->|not answerable| N
    D --> E[validate]
    E -->|problems, first time| D
    E -->|nothing supported| N
    E --> Z[answer with citations]
```

- **retrieve:** six passages in the user's language and four in the other.
- **validate:** each statement needs a valid evidence number, its figures must appear in the cited passages, and the language must be right. Statements that still fail after one retry are removed. Each keeps at most three citations unless more are needed to cover its figures.

## Recommendations (`backend/app/ai/recommender/graph.py`)

```mermaid
flowchart TD
    A[language] --> B[understand]
    B -->|unsuitable| R[refuse]
    B -->|too vague, first time| Q[clarify]
    B -->|purpose not in catalogue| N[no match]
    B --> C["rank_products (code only)"]
    C --> D[explain]
    D --> Z[exact, then partial]
    Q -.->|reply| B
```

- **understand:** fills typed fields. Its format has no field for a product. An indoor or outdoor setting is ignored unless the user's words mention it.
- **rank_products:** see [ADR 0007](architecture_decisions/0007-deterministic-recommender.md).
- **explain:** the model describes what a product is for. Shortfalls are written only by code. A reason with an unknown number or in the wrong language is replaced by plain wording.

## When things fail

| Failure | Result |
|---|---|
| Temporary provider fault | Two retries, then a clear message. Logged as `error` |
| Daily limit | Stops at once and says so |
| Unreadable reply | Questions: one retry, then "not found". Recommendations: error message |
| Fault while writing reasons | The ranking is still shown, with plain wording |

No step needs human approval, because the portal takes no action on anyone's behalf.
