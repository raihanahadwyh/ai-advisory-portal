# AI Advisory Portal --- Technical Architecture and Implementation Plan

**Project:** Robopreneur Technical Assessment\
**System:** AI Advisory Portal for Agensi Teknologi Awam (ATA)\
**Recommended stack:** Nuxt 4 + FastAPI + LangGraph +
PostgreSQL/pgvector\
**Architecture style:** API-first modular monolith with two independent AI
workflows
**Document revision:** 2.2 — 26 December 2026; adds page-level OCR and local indexing

------------------------------------------------------------------------

## Changes in revision 2.1

| # | Approved change | Sections |
|---|---|---|
| 1 | Nuxt 4 replaces Nuxt 3 | Header, 2, 3 |
| 2 | Tiered top 3 and fixed need tags | 1, 6 |
| 3 | pypdfium2 replaces PyMuPDF, tested on the real documents | 2, 5.1 |
| 4 | Both roles may use Q&A and recommendations | 9 |
| 5 | One `query_logs` table; in-process background ingestion | 7, 8, 13 |
| 6 | Reduced scope | 15; see `implementation_roadmap.md` and `deferred_features.md` |

Revision 2.2 adds page-level OCR with Tesseract, the `document_pages` table, and local indexing in place of shipped data (extracted text cannot be redistributed).

Consistency fixes: language is detected before the guardrail, both graphs have a `guard` node, clarification happens at most once, and chunks never cross pages.

------------------------------------------------------------------------

## 1. Purpose and scope

The portal supports two use cases:

1.  **Document Q&A:** Administrators upload official PDF documents.
    Users ask questions in Bahasa Melayu or English and receive answers
    in the same language, with document names and page-number citations.
    If the documents do not contain sufficient evidence, the system must
    say so rather than invent an answer.
2.  **Technology solution recommender:** Members of the public describe
    an operational need in natural language. The system recommends the top
    three products from the supplied 18-item catalogue, separating exact
    matches from labelled partial matches, explains the reasons, and asks one clarifying question when
    important information is missing.

The application also requires Admin and Public User roles, query
logging, and guardrails for off-topic, unsafe, or personal-data
requests.

### Design principles

-   Build a small, dependable system before adding infrastructure.
-   Keep application logic separate from AI orchestration.
-   Use an LLM for language understanding and explanation, not as the
    authority for factual product specifications or access permissions.
-   Preserve document provenance from PDF page through retrieval and
    answer citation.
-   Make recommendation ranking deterministic, inspectable and testable.
-   Fail safely when evidence, model output, or external services are
    unavailable.
-   Keep the prototype's implemented capabilities distinct from future
    production and robotics integrations.
-   Select technologies through requirements-led comparison, not familiarity or popularity.
-   Use the least autonomous approach that safely satisfies each requirement.
-   Treat safety, security, privacy, accuracy, reliability and observability as cross-cutting design requirements.

------------------------------------------------------------------------

## 2. Recommended technology stack

  -----------------------------------------------------------------------
  Layer                   Technology              Responsibility
  ----------------------- ----------------------- -----------------------
  Frontend                Nuxt 4, Vue, TypeScript Admin and public user
                                                  interfaces

  Styling                 Tailwind CSS or an      Consistent responsive
                          equivalent UI system    interface

  Backend                 FastAPI, Python         REST APIs, validation,
                                                  authentication,
                                                  authorization and
                                                  business logic

  AI orchestration        LangGraph               Explicit multi-step RAG
                                                  and recommendation
                                                  workflows

  LLM                     One supported provider, Requirement extraction,
                          such as Gemini          grounded answer
                                                  generation and
                                                  explanations

  Embeddings              Multilingual embedding  Represent BM and
                          model                   English text for
                                                  semantic retrieval

  Database                PostgreSQL              Users, roles,
                                                  documents, catalogue
                                                  and logs

  Vector search           pgvector                Store and query
                                                  document embeddings

  PDF processing          pypdfium2               Extract text while
                                                  retaining page numbers

  Text recognition        Tesseract (eng, msa)    Read pages that have no
                                                  usable text

  Validation              Pydantic                Validate API payloads
                                                  and structured model
                                                  outputs

  Testing                 pytest                  Unit, integration and
                                                  API tests

  Configuration           Environment variables   Secrets and
                          and `.env`              environment-specific
                                                  configuration
  -----------------------------------------------------------------------

Use one LLM provider for the assessment. Keep provider-specific calls
behind a small interface so the provider can be changed without
rewriting the workflows. Do not introduce multiple providers unless
there is a demonstrated need.

------------------------------------------------------------------------

## 3. High-level architecture

``` mermaid
flowchart TB
    subgraph UI["Presentation layer — Nuxt 4"]
        A["Admin portal"]
        B["Public portal"]
    end

    UI -->|"HTTPS / REST"| API

    subgraph APP["Application layer — FastAPI"]
        API["API routes"]
        AUTH["Authentication and RBAC"]
        DOCS["Document service"]
        REC["Recommendation service"]
        LOG["Query and audit logging"]
    end

    API --> AUTH
    API --> DOCS
    API --> REC
    API --> LOG

    DOCS --> RAG
    REC --> RECOMMENDER

    subgraph AI["AI orchestration — LangGraph"]
        RAG["Document Q&A graph"]
        RECOMMENDER["Recommendation graph"]
    end

    RAG --> LLM["LLM and embedding services"]
    RECOMMENDER --> LLM
    RECOMMENDER --> SCORE["Deterministic Python filtering and scoring"]

    subgraph DATA["Persistence layer"]
        PG[("PostgreSQL")]
        VEC[("pgvector")]
        FILES[("PDF file storage")]
    end

    AUTH --> PG
    LOG --> PG
    DOCS --> PG
    DOCS --> VEC
    DOCS --> FILES
    SCORE --> PG
    RAG --> VEC
    RAG --> PG
```

### Responsibility boundaries

**Nuxt** - Renders the login, admin, document Q&A and recommendation
interfaces. - Calls backend APIs. - Displays validated responses and
citations. - Does not enforce security by hiding buttons alone.

**FastAPI** - Authenticates users and enforces role permissions. -
Validates requests and uploaded files. - Coordinates application
services. - Manages persistence and query logging. - Invokes the
appropriate LangGraph workflow. - Returns validated response schemas.

**LangGraph** - Orchestrates the steps in each AI workflow. - Carries
typed state between nodes. - Handles conditional routing, such as
evidence sufficiency or a clarification request. - Does not replace
ordinary Python functions, database repositories or FastAPI
authorization.

**PostgreSQL and pgvector** - Store structured application records and
document metadata. - Store document chunk embeddings and support
similarity search. - Keep source metadata associated with each chunk.

------------------------------------------------------------------------

## 4. Why a modular monolith

A modular monolith is the best fit for an individual five-day assessment
with an estimated 12--15 hours of build time.

It provides clear internal boundaries without requiring separate
deployments, service discovery, inter-service authentication or
distributed tracing.

The two AI workflows are separate modules, while authentication,
database access, configuration and logging are shared.

Microservices may become appropriate if the product later develops
independently scaling workloads, separate ownership or deployment
requirements. They are not necessary for this prototype.

------------------------------------------------------------------------

## 5. AI workflow A --- Document Q&A using RAG

### 5.1 Ingestion workflow

The administrator uploads the official PDF documents. The system
extracts, chunks, embeds and indexes their content.

``` mermaid
flowchart TD
    A["Admin uploads PDF"] --> B["Validate file type, size and filename"]
    B --> C["Store original PDF"]
    C --> D["For each page: extract text with pypdfium2"]
    D --> O{"Usable text?"}
    O -->|No| T["Tesseract OCR on this page"]
    O -->|Yes| E
    T --> E["Preserve page and document metadata"]
    E --> F["Clean and chunk text"]
    F --> G["Generate multilingual embeddings"]
    G --> H["Store chunks and vectors in PostgreSQL / pgvector"]
    H --> I["Mark document as indexed"]
```

Each chunk should preserve at least:

-   `document_id`
-   `document_name`
-   `pdf_page` and `printed_page` (they differ in the JDN and AIGE documents)
-   `chunk_id` or `chunk_index`
-   `chunk_text`
-   `embedding_model`
-   `created_at`

A chunk never crosses a page boundary. Do not discard provenance during chunking. Citation
metadata must come from the extracted source, not from an LLM-generated
page reference.

### 5.2 Query workflow

``` mermaid
flowchart TD
    A["User submits question"] --> B["Validate input and user access"]
    B --> C["Detect response language"]
    C --> D{"In scope and safe?"}
    D -->|No| R["Polite refusal in the user's language"]
    R --> M
    D -->|Yes| E["Embed question"]
    E --> F["Retrieve relevant chunks"]
    F --> G["Assess evidence sufficiency"]
    G -->|Insufficient| H["Abstain: evidence not found"]
    G -->|Sufficient| I["Generate answer from retrieved evidence"]
    I --> J["Validate citations and response schema"]
    J --> K{"Validation passed?"}
    K -->|No| H
    K -->|Yes| L["Return answer with citations"]
    H --> M["Write query log"]
    L --> M
```

### 5.3 Retrieval and generation decisions

-   Start with vector similarity retrieval and metadata filtering.
-   Choose chunk size and overlap through experiments against the
    supplied documents; do not assume one universal optimum.
-   Consider hybrid keyword-plus-vector retrieval if testing shows that
    exact policy terms, acronyms or section numbers are missed.
-   Consider reranking only if the baseline retrieval results justify
    the additional complexity.
-   Use a multilingual embedding model suitable for Bahasa Melayu and
    English.
-   Instruct the LLM to answer only from supplied evidence.
-   If evidence is insufficient, return a clear abstention.
-   The backend constructs citations from retrieved chunk metadata.
-   Validate that every returned citation points to an existing document
    and page.

A similarity score is a retrieval signal, not proof that a chunk
supports an answer. Thresholds must be evaluated against a small
labelled test set.

### 5.4 Citation handling

The LLM must not invent document names, page numbers or source
identifiers.

A retrieved evidence object should carry the source metadata through
generation. The backend should map any cited evidence identifier to the
authoritative document name and page number.

For stronger reliability, test individual factual claims against their
supporting chunks rather than checking only whether a citation field
exists.

------------------------------------------------------------------------

## 6. AI workflow B --- Technology solution recommender

Use a hybrid approach:

-   LLM: interpret natural-language needs and produce structured
    requirements.
-   Python: validate requirements, filter catalogue entries and
    calculate rankings.
-   LLM: explain the selected products using verified catalogue fields.
-   Backend: validate the final response against the catalogue.

Do not let the LLM invent product specifications or independently decide
the final ranking.

### 6.1 Workflow

``` mermaid
flowchart TD
    A["User describes operational need"] --> B["Detect language, check scope and safety"]
    B -->|Refuse| Z["Polite refusal"]
    B -->|OK| C["LLM extracts typed requirements and need tags"]
    C --> D["Validate with Pydantic"]
    D --> E{"Need identified?"}
    E -->|"No, first time"| F["Ask one clarifying question"]
    F -->|"Reply linked to original request"| C
    E -->|"Yes, or already asked once"| G["Check mandatory constraints per product"]
    G --> H["Score by tag match and preferences"]
    H --> I["Tier 1: exact matches"]
    H --> J["Tier 2: related products, unmet requirements named"]
    I --> K["Take top three, tier 1 always first"]
    J --> K
    K --> N["Generate reasons from catalogue fields"]
    N --> O["Validate product facts"]
    O --> P["Return results and log"]
    Z --> P
```

### 6.2 Structured requirement representation

An illustrative extraction schema:

``` python
class Requirements(BaseModel):
    need_tags: list[NeedTag]              # fixed enum, never free text
    setting: Setting | None = None
    min_payload_kg: float | None = None
    min_runtime_hours: float | None = None
    lift_required: bool | None = None
    languages: list[Language] = []
    max_budget_rm: float | None = None
    mandatory_fields: list[ConstraintField] = []  # which fields above are hard
    assumptions: list[str] = []           # shown to the user, never enforced
```

The actual schema should distinguish: - Mandatory constraints: a product
must satisfy these to qualify. - Preferences: useful attributes that
influence ranking. - Unknowns: information that is missing and may
require clarification.

Do not interpret an unstated requirement as a confirmed requirement.

A small reviewed file maps each product to primary and related need tags, using
only catalogue text. The LLM chooses tags for the request; code does the matching.

### 6.3 Filtering and scoring

Use hard constraints before weighted scoring.

Examples: - If indoor use is mandatory, exclude outdoor-only products. -
If a minimum payload is mandatory, exclude products below it. - If lift
capability is mandatory, exclude products without that capability. - If
the budget is a strict ceiling, define how catalogue price ranges are
evaluated.

For products that pass the hard constraints, a weighted score can rank
preferences:

\[ Score(p)=`\sum`{=tex}\_{i=1}\^{n}w_i s_i(p) \]

Where: - (p) is a product. - (w_i) is the importance weight of
requirement (i). - (s_i(p)) is the product's suitability score for that
requirement.

Document the scoring rules and normalisation. Test how rankings change
when weights change. Do not present arbitrary weights as objectively
correct.

**Tiers.** Exact matches satisfy every mandatory requirement. Partial matches are
functionally related products that miss at least one; they appear under a separate
heading with each unmet requirement named, and never outrank an exact match. If
there is no exact match, the response says so first. If fewer than three products
are related, show fewer and explain why.

**Budget.** Highest price within budget: meets it. Only the lowest price within
budget: may meet it, so it is flagged and treated as partial. Otherwise: does not
meet it. Payload 0 means not applicable. P13 and P14 are priced per site.

### 6.4 Recommendation explanation

Each explanation should: - Refer only to actual catalogue attributes. -
Explain which requirements the product meets. - Identify important
trade-offs or unmet preferences. - Avoid claiming unlisted
capabilities. - Show the catalogue price and lead time accurately. -
Make clear when a product is only a partial match.

------------------------------------------------------------------------

## 7. LangGraph design

Create two separate graphs rather than one general-purpose autonomous
agent.

### Document Q&A graph

Suggested nodes: 1. `detect_language` 2. `guard` 3. `retrieve_chunks`
4. `assess_evidence` 5. `generate_answer` 6. `validate_citations`
7. `format_abstention` 8. `log_result`. Input validation stays in FastAPI.

Use conditional edges after evidence assessment and citation validation.

### Recommendation graph

Suggested nodes: 1. `detect_language` 2. `guard` 3. `extract_requirements`
4. `ask_clarification` 5. `rank_products` (constraints, score, tiers)
6. `generate_explanations` 7. `validate_recommendations` 8. `log_result`

Use conditional routing when requirements are incomplete or no products
qualify.

### State management

Use typed state definitions. Keep only the information needed by each
workflow, such as:

-   Original user input.
-   Detected language.
-   Structured requirements or retrieved evidence.
-   Validation results.
-   Candidate products or answer.
-   Citation metadata.
-   Error and status information.

Avoid adding long-term conversational memory unless it is needed for a
demonstrated use case. For the assessment, a simple request-scoped state
is sufficient.

------------------------------------------------------------------------

## 8. Database design

Use PostgreSQL as the primary relational database and pgvector for
embeddings.

### Proposed tables

| Table | Important fields | Purpose |
|---|---|---|
| `users` | `id`, `email`, `password_hash`, `role` (admin or public), `created_at` | Accounts and roles |
| `documents` | `id`, `name`, `language`, `edition_group`, `sha256`, `page_count`, `storage_path`, `status`, `error`, `uploaded_by`, `created_at` | PDF metadata and processing state |
| `document_pages` | `id`, `document_id`, `pdf_page`, `printed_page`, `text`, `method` (text, ocr, empty), `ocr_confidence` | Page text and how it was obtained |
| `document_chunks` | `id`, `document_id`, `pdf_page`, `printed_page`, `chunk_index`, `chunk_text`, `embedding`, `embedding_model`, `created_at` | Searchable evidence |
| `products` | `id`, `name`, `category`, `use_case`, `settings`, `payload_kg`, `runtime_hours`, `lift`, `languages`, `price_min`, `price_max`, `price_unit`, `lead_time_weeks`, `primary_tags`, `related_tags` | Catalogue |
| `query_logs` | `id`, `request_id`, `kind`, `user_id`, `created_at`, `question`, `answer`, `sources`, `language`, `status`, `parent_id`, `details` (JSON), `model`, `latency_ms`, `error` | One log for answers, recommendations, clarifications, refusals and errors |

`role` is a column rather than a table because there are two fixed roles.
Identity numbers, phone numbers and emails are masked before logging.

Use appropriate foreign keys and indexes. Store passwords as secure
hashes, never plaintext.

### Document processing states

At minimum: - `uploaded` - `processing` - `extracted` - `indexed` - `failed`

Only documents with a successfully completed indexing state should be
eligible for retrieval.

Keep original PDFs separate from extracted text and embeddings. This
allows reprocessing when extraction or embedding methods change.

### Data storage for the assessment

Local private file storage is sufficient for the prototype. In a
production environment, use appropriately secured object storage, access
policies, backups and retention controls.

------------------------------------------------------------------------

## 9. API design

A possible REST API structure:

  ------------------------------------------------------------------------------
  Method            Endpoint                 Access            Purpose
  ----------------- ------------------------ ----------------- -----------------
  `POST`            `/api/auth/login`        Public            Authenticate user

  `GET`             `/api/auth/me`           Authenticated     Return current
                                                               user

  `POST`            `/api/documents`         Admin             Upload PDF

  `GET`             `/api/documents`         Admin             List documents

  `GET`             `/api/documents/{id}`    Admin             View document
                                                               status and
                                                               metadata

  `DELETE`          `/api/documents/{id}`    Admin             Remove a document
                                                               and its indexed
                                                               chunks

  `POST`            `/api/questions`         Both roles        Submit document
                                                               question

  `POST`            `/api/recommendations`   Both roles        Submit technology
                                                               need

  `GET`             `/api/logs`              Admin             View query and
                                                               recommendation
                                                               logs

  `GET`             `/api/health`            Appropriate       Health check
                                             operational       
                                             access            
  ------------------------------------------------------------------------------

Validate every request and response. Enforce role permissions in FastAPI
dependencies or service-layer authorization, not only in the frontend.

------------------------------------------------------------------------

## 10. Security, privacy and guardrails

### Authentication and authorization

-   Hash passwords using a suitable password-hashing algorithm.
-   Use secure token handling and sensible token expiry.
-   Enforce RBAC at the backend.
-   Prevent public users from accessing administrative document
    management and logs.
-   Apply least privilege to database and service credentials.

### File handling

-   Accept only the intended PDF format.
-   Apply file-size limits.
-   Generate safe storage names rather than trusting user filenames.
-   Keep uploads outside publicly served directories.
-   Treat extracted document text as untrusted input.
-   Do not index a document until processing has completed successfully.

### Prompt injection and model boundaries

-   Treat user input and retrieved document content as untrusted data.
-   Explicitly separate instructions from evidence.
-   Do not give the LLM unrestricted SQL, filesystem or administrative
    tools.
-   Enforce document access before retrieval.
-   Validate generated output and citations.
-   Do not rely on prompt wording as the only security control.

### Personal data

-   Avoid collecting personal information that the use case does not
    require.
-   Avoid sending unnecessary personal data to external model providers.
-   Disclose external model processing in the prototype documentation.
-   Define log access, retention and deletion practices.
-   For real government deployment, assess data classification,
    residency, contractual terms and applicable Malaysian requirements.

### Secrets

-   Keep API keys in environment variables.
-   Exclude `.env` from version control.
-   Commit `.env.example` with placeholder values only.
-   Never include secrets in logs or error messages.

------------------------------------------------------------------------

## 11. Query logging and observability

The assessment requires logs containing user, time, question, answer and
sources.

Capture enough information to investigate a result without storing
unnecessary sensitive information.

Useful fields include: - User ID or appropriate user reference. -
Request ID. - Timestamp. - Workflow name. - Question or request, subject
to privacy policy. - Retrieved document and page references. -
Model/provider identifier. - Retrieval and generation status. -
Recommendation requirements and product IDs. - Validation result. -
Error category and latency.

For debugging, record workflow-stage outcomes and retrieval metadata.
Avoid logging API keys, credentials or unnecessary personal data.

------------------------------------------------------------------------

## 12. Testing and evaluation strategy

### Unit tests

-   PDF page extraction.
-   Chunk metadata preservation.
-   Citation mapping.
-   Product filtering.
-   Product scoring.
-   Pydantic validation.
-   Role authorization.

### Integration tests

-   Upload-to-indexing workflow.
-   Question-to-retrieval workflow.
-   Retrieval-to-answer workflow.
-   Requirement extraction-to-ranking workflow.
-   Database persistence and log creation.

### End-to-end tests

-   Admin logs in and uploads a PDF.
-   Public user asks a BM question and receives a BM answer with
    citations.
-   Public user asks an English question and receives an English answer.
-   Unsupported questions receive an abstention.
-   Public user receives product recommendations.
-   Vague requirements trigger one clarification.
-   Admin can view logs; public users cannot.

### AI evaluation

For RAG: - Retrieval precision. - Retrieval recall. - Answer
faithfulness. - Answer relevance. - Citation correctness. - Appropriate
abstention.

For recommendations: - Requirement extraction accuracy. -
Mandatory-constraint compliance. - Ranking quality against labelled
scenarios. - Factual accuracy of explanations. - Appropriate no-match
behaviour.

Build a small, manually reviewed evaluation set. A working demo alone
does not prove answer or recommendation quality.

------------------------------------------------------------------------

## 13. Failure handling and reliability

  -----------------------------------------------------------------------
  Failure                             Expected behaviour
  ----------------------------------- -----------------------------------
  LLM provider unavailable            Return a controlled error; do not
                                      fabricate a response

  Invalid model JSON                  Validate, retry in a bounded way if
                                      appropriate, then fail safely

  PDF extraction fails                Mark document as failed and expose
                                      a useful admin status

  Embedding generation fails          Do not mark document indexed

  Database unavailable                Return a controlled service error
                                      and avoid false success

  No relevant evidence                Abstain

  No eligible products                Explain no suitable catalogue match

  Invalid or unsafe request           Refuse or request a safe
                                      reformulation

  Duplicate upload                    Detect according to the chosen
                                      document identity/version policy
  -----------------------------------------------------------------------

Ingestion runs as an in-process background task, and the admin page shows its
status. Jobs interrupted by a restart are marked failed and can be run again.
Move to a durable job queue only for large or concurrent workloads. Do not introduce Redis or a task
queue unless the workload requires it.

------------------------------------------------------------------------

## 14. Future extension --- Robot fleet integration

Robot fleet monitoring is a discussion topic in the assessment, not a
requirement for the five-day portal implementation.

A future conceptual architecture could be:

``` mermaid
flowchart TB
    subgraph ROBOT["Physical robots"]
        S["Sensors and robot state"]
        EDGE["On-device compute and local control"]
        S --> EDGE
    end

    EDGE -->|"Telemetry"| MQTT["Secure MQTT broker"]
    MQTT --> INGEST["Telemetry ingestion service"]
    INGEST --> REG["Device registry and validation"]
    INGEST --> TSDB[("Telemetry / time-series storage")]
    REG --> API["Backend services"]
    TSDB --> ANALYTICS["Operational analytics"]
    ANALYTICS --> ANOMALY["Anomaly detection"]
    API --> WS["WebSocket gateway"]
    WS --> DASH["Fleet monitoring dashboard"]
```

Potential telemetry: - Device ID. - Heartbeat and connection status. -
Timestamp. - Location. - Speed. - Battery state. - Operating mode. -
Fault codes.

Engineering considerations: - Device identity and mutual
authentication. - Message validation and replay protection. - Heartbeat
timeout policies. - Clock synchronisation. - Network loss and reconnect
behaviour. - Telemetry retention and data volume. - WebSocket updates
for the dashboard. - Alerting and operational monitoring.

**Safety boundary:** Cloud AI and LLMs must not replace local safety
controllers, emergency stops, collision avoidance or real-time motion
control. Those functions require appropriate deterministic,
safety-engineered mechanisms on the robot or its local control system.
AI may support higher-level perception, planning and analytics within
defined safety constraints.

------------------------------------------------------------------------

## 15. Implementation priorities for the 12--15-hour assessment

The dated schedule is in `implementation_roadmap.md`.

### Priority 1 --- Application foundation

-   Create Nuxt and FastAPI projects.
-   Configure PostgreSQL.
-   Implement login and the two roles.
-   Establish API communication.

### Priority 2 --- Document Q&A

-   Load the supplied official PDFs.
-   Extract text with page metadata.
-   Chunk and embed the text.
-   Store embeddings in pgvector.
-   Implement retrieval and LangGraph generation.
-   Validate citations and abstention.
-   Test BM and English.

### Priority 3 --- Recommendation engine

-   Load the supplied catalogue CSV.
-   Define structured requirement extraction.
-   Implement clarification logic.
-   Implement hard filtering and weighted scoring.
-   Generate and validate explanations.
-   Test realistic scenarios.

### Priority 4 --- Submission readiness

-   Query and recommendation logs.
-   Guardrails and error handling.
-   End-to-end tests.
-   README and architecture diagram.
-   One-page security note.
-   Demo video of no more than five minutes.

Do not implement robot telemetry, fine-tuning, multiple autonomous
agents or distributed microservices as part of the core assessment
unless all required features are already reliable.

------------------------------------------------------------------------

## 16. Proposed repository structure

``` text
ai-advisory-portal/
├── frontend/
│   ├── app/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── composables/
│   │   └── layouts/
│   ├── nuxt.config.ts
│   └── package.json
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   ├── core/
│   │   ├── services/
│   │   ├── ai/
│   │   │   ├── llm.py
│   │   │   ├── embeddings.py
│   │   │   ├── prompts.py
│   │   │   ├── rag/
│   │   │   │   ├── ingestion.py
│   │   │   │   ├── retrieval.py
│   │   │   │   ├── graph.py
│   │   │   │   └── generation.py
│   │   │   └── recommender/
│   │   │       ├── extraction.py
│   │   │       ├── filtering.py
│   │   │       ├── scoring.py
│   │   │       └── graph.py
│   │   ├── database/
│   │   └── schemas/
│   └── requirements.txt
│
├── data/
│   └── catalogue.csv
├── storage/
│   └── documents/
├── tests/
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

This is a target structure, not a requirement to create empty files for
every module. Implement only the modules that have a clear
responsibility in the working application.

------------------------------------------------------------------------

## 17. Architecture decisions to be able to defend

  -----------------------------------------------------------------------
  Decision                Rationale               Trade-off
  ----------------------- ----------------------- -----------------------
  Modular monolith        Simpler delivery and    Less independent
                          deployment for a small  scaling
                          assessment              

  Nuxt + FastAPI          Clear frontend/backend  Two application
                          separation; Python AI   runtimes
                          ecosystem               

  LangGraph for two       Explicit state and      Additional abstraction
  workflows               conditional             
                          orchestration           

  RAG instead of          Current document        Retrieval quality must
  fine-tuning             evidence and source     be evaluated
                          traceability            

  PostgreSQL + pgvector   Relational records and  Must benchmark at
                          vector retrieval        larger scale
                          together                

  LLM extraction + Python Flexible language       Requires careful schema
  ranking                 understanding with      and scoring design
                          deterministic decisions 

  One LLM provider        Less integration and    Provider dependency
                          debugging overhead      

  Local file storage for  Fast, simple assessment Not a production
  prototype               setup                   storage design
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 18. Definition of done

The system is ready for submission when:

-   The application starts from the README instructions.
-   Admin and Public User permissions are enforced by the backend.
-   Admin can upload and manage the supplied PDFs.
-   Document ingestion preserves document and page provenance.
-   Users can ask questions in BM and English.
-   Answers include verifiable document/page citations.
-   Unsupported questions receive an appropriate abstention.
-   The recommender uses the supplied catalogue.
-   Vague requirements trigger a useful clarifying question.
-   Product filtering and ranking are reproducible.
-   Product explanations do not invent catalogue facts.
-   The query log is accessible to Admin only.
-   Guardrails and error handling are tested.
-   `.env.example` is provided and secrets are not committed.
-   Known limitations are documented.
-   The repository link opens for the reviewer.
-   The demo video is five minutes or less and shows both features and both roles.
-   The security note fits one page.

**Final principle:** The strongest submission is not the one with the
most components. It is the smallest system that demonstrates correct,
traceable, testable and well-justified engineering decisions.


------------------------------------------------------------------------

## 19. Requirements-led architecture design method

The architecture must be derived from the problem, data, operational
constraints and risk profile. Do not begin by selecting an LLM, agent
framework or database product.

Use the following sequence for each significant capability:

1. **Define the problem:** identify the user, task, expected outcome,
   failure impact and acceptance criteria.
2. **Investigate the data:** identify its structure, ownership, sensitivity,
   quality, volume, update frequency, provenance and access rules.
3. **Identify candidate approaches:** research viable methods and established
   practices before selecting a technology.
4. **Compare alternatives:** assess accuracy, safety, security, latency,
   complexity, cost, maintainability, interoperability and operational burden.
5. **Select the simplest sufficient design:** document why it fits and when
   the decision should be revisited.
6. **Design controls before implementation:** define permissions, validation,
   failure behaviour, auditability and human approval requirements.
7. **Implement and verify:** use measurable tests and retain evidence of
   results. Do not describe an untested design as proven.

### 19.1 Problem-to-technology mapping

| Requirement | Primary approach | Why |
|---|---|---|
| Read and manage users, roles, products and logs | FastAPI services + parameterised SQL | Explicit business operations and predictable permissions |
| Search official documents by meaning | RAG + embeddings + pgvector | Retrieves relevant evidence with source metadata |
| Filter catalogue against mandatory criteria | Deterministic Python/SQL rules | Hard constraints should not depend on LLM judgement |
| Explain retrieved evidence or ranking | LLM with constrained context/output | Natural-language explanation while factual data remains authoritative |
| Ask flexible analytical questions over relational data | Consider governed Text-to-SQL or SQL agent as a separate feature | Useful only when predefined endpoints cannot reasonably cover the use case |
| Expose capabilities to multiple AI clients | Consider MCP over approved service interfaces | Interoperability, not a replacement for APIs or database controls |
| Connect to robots in the future | Device/telemetry gateway and robot middleware integration | Separates operational telemetry from advisory application logic |

### 19.2 Database and data-store decision

The initial application has relational entities (users, roles, products,
documents, query logs) and semantic retrieval data (document chunks and
embeddings). PostgreSQL with pgvector is a proportionate starting point:

- PostgreSQL provides transactions, constraints, indexes and relational
  access controls for application records.
- pgvector allows embeddings to be stored alongside chunk metadata and
  filtered using relational attributes.
- A single database reduces deployment and operational complexity for the
  assessment.
- The design must still benchmark vector search, filtering and concurrency
  against realistic data before production claims are made.

Store original PDFs in private file/object storage rather than treating the
database as a general-purpose file server. Store references, hashes,
processing state and metadata in PostgreSQL.

Do not add a separate vector database, data warehouse, cache, message broker
or time-series database without a measured requirement. If future robot
telemetry becomes high-volume or time-series intensive, benchmark PostgreSQL
partitioning/retention and specialised time-series options against the actual
write rate, query patterns and retention requirements.

### 19.3 Database interaction options: SQL Agent, Text-to-SQL, MCP and API

These options solve different problems and can coexist. They are not four
mutually exclusive database types.

| Approach | What it provides | Advantages | Risks / costs | Appropriate use |
|---|---|---|---|---|
| API-first access | Explicit operations implemented by backend services | Strong control over business rules, validation, permissions and tests | New use cases may require new endpoints | Default for core portal operations |
| Text-to-SQL | Translates natural-language questions into SQL | Flexible ad hoc analytics over relational data | Incorrect SQL, schema ambiguity, expensive queries, data leakage | Optional read-only analytics with schema allowlists, query validation, limits and evaluation |
| SQL agent | Agent can plan and execute one or more database operations, often using SQL tools | Supports multi-step exploration and iterative analysis | Greater autonomy, tool misuse, loops, unpredictable cost and larger attack surface | Only when multi-step exploratory work is a real requirement and tools are tightly governed |
| MCP | Standard protocol for exposing tools/resources to AI clients | Reusable, interoperable tool interface | Additional server/client surface, authentication and tool governance | When multiple AI clients or platforms need standardised access |

**Decision for this project:** use API-first access and repository/service
functions that execute parameterised SQL. Use dedicated vector-search service
functions for RAG. Do not give the LLM raw database credentials or unrestricted
SQL execution. Do not add an autonomous SQL agent or MCP server to the initial
scope because the current use cases do not require them.

If natural-language analytics is added later, begin with a narrow read-only
Text-to-SQL proof of concept over approved views, not the production schema.
Validate generated SQL using an allowlist/parser and enforce row limits,
timeouts, tenant/user filters and query budgets at the database layer. Treat
LLM-generated SQL as untrusted input. A SQL agent should be considered only if
multi-step planning adds demonstrable value beyond a single validated query.

MCP may later wrap approved application APIs. It must not bypass FastAPI
authentication, authorisation, business rules or audit logging. MCP is an
integration protocol; it does not itself make a tool secure or a query correct.

------------------------------------------------------------------------

## 20. Formal architecture decision records (ADRs)

Record material decisions in the repository (for example,
`docs/architecture/decisions/`). Each ADR should contain: status, date,
context, requirements, options considered, decision, rationale, trade-offs,
security/safety implications, validation evidence and conditions for review.

### ADR-001 — Modular monolith

- **Status:** Recommended for the assessment.
- **Context:** Small team/timebox, two bounded AI workflows and shared
  authentication, data access and logging.
- **Options:** Modular monolith; microservices; serverless functions.
- **Decision:** Modular monolith with clear internal modules and interfaces.
- **Rationale:** Lowest operational complexity while retaining separation
  of concerns and testability.
- **Trade-offs:** Components cannot be independently deployed or scaled.
- **Revisit when:** Workloads, team ownership, availability requirements or
  independent release cycles justify service separation.

### ADR-002 — API-first database access

- **Status:** Recommended for the initial release.
- **Context:** Current features require known operations, not arbitrary
  natural-language database exploration.
- **Options:** API/service layer; Text-to-SQL; SQL agent; MCP-exposed tools.
- **Decision:** FastAPI services and repositories use parameterised SQL;
  AI workflows call approved service functions.
- **Rationale:** Explicit authorisation, business-rule enforcement,
  predictable behaviour and straightforward testing.
- **Trade-offs:** Less flexible for unanticipated analytical questions.
- **Revisit when:** Users demonstrate a validated need for ad hoc analytics
  or multiple AI clients need standardised tool discovery.

### ADR-003 — PostgreSQL with pgvector

- **Status:** Recommended for the prototype.
- **Context:** Relational records and vector retrieval are both required,
  with modest assessment-scale data volume.
- **Options:** PostgreSQL + pgvector; separate relational and vector stores;
  managed search service.
- **Decision:** PostgreSQL + pgvector, with private file storage for PDFs.
- **Rationale:** Consistent metadata, fewer moving parts and simpler operations.
- **Trade-offs:** Larger-scale vector workloads may need benchmarking or a
  specialised retrieval service.
- **Revisit when:** Measured latency, recall, concurrency, storage or scaling
  requirements cannot be met economically.

### ADR-004 — Separate RAG and recommendation workflows

- **Status:** Recommended.
- **Context:** RAG needs evidence retrieval and citation grounding;
  recommendation needs requirement extraction, hard constraints and ranking.
- **Decision:** Separate LangGraph workflows sharing backend services and
  infrastructure.
- **Rationale:** Distinct validation criteria and failure paths are easier
  to inspect and test.
- **Trade-offs:** Some shared workflow utilities need deliberate reuse.
- **Revisit when:** A genuinely shared capability emerges; do not merge
  workflows solely to reduce file count.

### ADR-005 — LLM for language tasks, deterministic code for authority

- **Status:** Recommended.
- **Decision:** LLM extracts requirements and drafts explanations; Python/SQL
  determines eligibility, scoring, access and factual catalogue values.
- **Rationale:** Probabilistic generation is useful for language, but hard
  constraints and permissions require deterministic enforcement.
- **Trade-offs:** Requires explicit schemas, rules and maintenance of scoring.
- **Revisit when:** A validated alternative demonstrates better performance
  while retaining explainability and control.

------------------------------------------------------------------------

## 21. Cross-cutting design assurance

Safety, security, accuracy and operational quality are system-wide
requirements. They must be designed into each workflow rather than added as
final checklist items.

### 21.1 Safety

For the advisory portal, safety means preventing misleading or unsuitable
advice and avoiding any implication that a catalogue match proves a robot is
safe to deploy.

- Enforce mandatory technical constraints outside the LLM.
- Display missing data and uncertainty; do not infer undocumented capabilities.
- Abstain when document evidence is insufficient.
- Distinguish catalogue matching from site assessment, regulatory approval,
  risk assessment and deployment certification.
- Require qualified human review for consequential deployment decisions.
- Never use this advisory portal or a cloud LLM as a real-time robot motion
  controller.

For future physical AI, safety-critical functions belong in appropriately
engineered robot-side controllers and safety systems: emergency stop,
protective stops, collision/force limits, safe zones, watchdogs and defined
loss-of-communications behaviour. Requirements depend on robot class,
application and applicable standards and must be assessed by qualified
robotics/safety engineers.

### 21.2 Security and privacy

- Enforce authentication and server-side role/record-level authorisation.
- Apply least privilege to application and database identities.
- Use parameterised SQL; never concatenate untrusted values into SQL.
- Keep model-provider keys and database credentials in secret management or
  environment configuration, never in source control or prompts.
- Treat uploaded PDFs, retrieved chunks and user prompts as untrusted data.
- Validate file type, size and content; use malware scanning where available.
- Apply upload quotas, rate limits, request-size limits and timeouts.
- Encrypt network traffic and protect stored files/backups.
- Minimise personal data sent to external model providers; document provider
  retention, processing location and contractual controls before production.
- Log access and security events without unnecessarily recording sensitive
  prompt contents or secrets.
- Test tenant/role isolation and direct-object-reference attacks.

### 21.3 Accuracy and evaluation

Create a versioned, human-reviewed evaluation set. Report measured results,
not unsupported claims of accuracy.

| Capability | Measures / checks |
|---|---|
| PDF extraction | Text completeness, reading order, page mapping, scanned-PDF handling |
| Retrieval | Recall@k, precision@k, MRR or nDCG on labelled questions |
| Answer generation | Faithfulness, relevance, completeness and abstention quality |
| Citations | Document/page correctness and whether evidence supports each claim |
| Requirement extraction | Field-level precision/recall or exact-match against labelled examples |
| Hard filtering | 100% pass/fail correctness on defined mandatory-constraint tests |
| Ranking | Scenario-based expert review, ranking consistency and explanation validity |
| API and permissions | Unit/integration tests for allowed and denied operations |

Track model, prompt, embedding model, chunking and index versions so results
can be reproduced. Establish acceptance thresholds before evaluation. A
human-reviewed benchmark is required before making production-quality claims.

### 21.4 Reliability, performance and observability

- Use request IDs and structured logs across API and workflow stages.
- Record workflow stage, duration, model/version, token/cost metadata where
  available, retrieval identifiers, outcome and error category.
- Avoid logging secrets or unnecessary personal information.
- Set connection, model and database timeouts; cap retries and use backoff.
- Make document ingestion idempotent and publish documents only after a
  complete successful indexing transaction.
- Return clear degraded-service responses when the model or embedding
  provider is unavailable; do not silently fabricate a fallback answer.
- Measure p50/p95 latency, error rate, throughput, token cost and retrieval
  latency under representative load.
- Define backup, restore, retention and recovery objectives before production.

### 21.5 Human oversight and governance

- Identify which outputs are informational, advisory or consequential.
- Provide source evidence and reasons for recommendations.
- Allow users to report incorrect answers and recommendations.
- Require human approval for high-impact actions and any future robot
  configuration or command that could affect physical operation.
- Define data ownership, retention, deletion, access review and model-provider
  governance.

------------------------------------------------------------------------

## 22. Future physical AI integration — explicit boundary

The portal may evolve into an advisory and fleet-observability interface,
but the current application is not a humanoid robot control system.

A future high-level architecture could include:

1. Robot-side controller and safety-rated functions.
2. Robot middleware (for example, ROS 2) for onboard components.
3. A telemetry gateway that authenticates devices and validates messages.
4. A message transport selected for device/network requirements (for
   example, MQTT for lightweight telemetry; HTTP/WebSockets for suitable
   request/streaming use cases).
5. A fleet/telemetry service that stores status, heartbeat and operational
   events.
6. The advisory portal for human monitoring, reporting and approved
   high-level workflows.

The cloud application may report stale telemetry, connectivity loss or
anomalous values. It must not infer a robot is safe merely because a heartbeat
is present. Telemetry freshness, clock synchronisation, device identity,
message integrity and sensor validity all matter.

Commands, if ever introduced, require a separate threat model, explicit
operator authorisation, command allowlists, acknowledgement/state tracking,
rate limits, expiry, audit trails and robot-side safety interlocks. A cloud
LLM must never bypass the robot's local safety controller.

------------------------------------------------------------------------

## 23. Design review checklist

Before approving a material feature, answer:

- [ ] What user problem and measurable outcome does it address?
- [ ] What data does it need, who owns it and how sensitive is it?
- [ ] What alternatives were considered, including a non-AI solution?
- [ ] Why is AI necessary, and which parts should remain deterministic?
- [ ] What are the failure modes and their consequences?
- [ ] How are authentication, authorisation and data isolation enforced?
- [ ] How are prompt injection and untrusted inputs handled?
- [ ] How will accuracy and safety be measured?
- [ ] What evidence, citations or audit trail will be retained?
- [ ] What happens when the model, database, network or ingestion process fails?
- [ ] What are the expected latency, throughput and cost limits?
- [ ] What requires human review or approval?
- [ ] What is implemented now, and what remains a proposal?
- [ ] Under what measurable conditions should the architecture change?

**Architecture principle:** choose the simplest design that meets the
requirements, enforce critical rules outside the LLM, and retain evidence
that the system behaves as intended.
