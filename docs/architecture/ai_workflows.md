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
    E --> V[verify]
    V -->|nothing supported| N
    V --> Z[answer with citations]
```

- **retrieve:** searches only documents that the reader may see. Six passages in the user's language, four in the other, and the best of up to three documents not yet included. Passages that give orders to an AI are held back unless a person approved the document.
- **generate:** passages are marked as untrusted reference material. Each statement comes with an exact quote. The reply also names parts without evidence and other documents with their own answer.
- **validate:** each quote must really be in its passage, its figures must appear in the cited passages, and the language must be right. Statements that still fail after one retry are removed. Each keeps at most three citations unless more are needed to cover its figures.
- **verify:** a second model call compares each statement with its passages and removes unsupported ones. If it removes any, the answer is written once more and checked again, and the version with more accepted statements is shown. The page says so if a part was left out, or if the check could not run.

## Recommendations (`backend/app/ai/recommender/graph.py`)

```mermaid
flowchart TD
    A[language] --> B[understand]
    B -->|unsuitable| R[refuse]
    B -->|too vague, first time| Q[clarify]
    B --> C["rank_products (code only)"]
    C --> D[explain]
    D --> Z["three products: best match, alternative or related option"]
    Q -.->|reply| B
    Z -.->|"user corrects needs (no AI)"| C
```

- **understand:** fills typed fields. Its format has no field for a product. Settings, numbers and lift needs are ignored unless the user's words mention them. A number of floors becomes a question about lifts.
- **rank_products:** see [ADR 0007](architecture_decisions/0007-deterministic-recommender.md) and [ADR 0012](architecture_decisions/0012-honest-match-classes-and-editable-needs.md).
- **explain:** the model describes what a product is for. Shortfalls are written only by code. A reason with an unknown number or in the wrong language is replaced by plain wording.

## When things fail

| Failure | Result |
|---|---|
| Temporary provider fault | Two retries, then a clear message. Logged as `error` |
| Daily limit | Stops at once and says so |
| Unreadable reply | Questions: one retry, then "not found". Recommendations: error message |
| Fault while writing reasons | The ranking is still shown, with plain wording |

No step needs human approval, because the portal takes no action on anyone's behalf.
