# Deferred Features and Technical Justification

**Date:** 26 December 2026. **Status of every item:** deferred for future development. None is implemented.

## The dividing line

**Required by the brief, so not deferred:** all 24 mandatory rows in the traceability matrix. This includes login, both roles, the query log, guardrails, citations, abstention, both languages, clarification, the README, the video and the security note.

**Kept in a small form, not deferred:** background indexing (in-process), rate limiting (login and AI calls), structured logs with request IDs, token counts, health check, input validation, prompt-injection tests.

**Deferred:** the items below. The brief asks for none of them. R26 asks only for a *discussion* of fleet monitoring.

**Conditionally approved, not included:** a pre-indexed copy of the documents. Redistribution rights are not established, so reviewers index locally. See the roadmap.

## Summary

| ID | Feature | Main trigger to build it |
|---|---|---|
| D01 | Robot fleet monitoring | Real robots to connect |
| D02 | Robot commands | Approved safety case |
| D03 | Local or in-country model | Non-public documents |
| D04 | Single sign-on and MFA | Ministry deployment |
| D05 | Malware scanning | Uploads from outside a trusted admin group |
| D06 | Durable job queue | Many or concurrent uploads |
| D07 | Keyword search and reranking | Eval shows retrieval misses |
| D08 | Vector index or separate vector database | Measured slow search |
| D09 | Monitoring and error-tracking services | Live users |
| D10 | Backup, recovery and high availability | Data that matters |
| D11 | Retention and tamper-evident audit | Ministry deployment |
| D12 | Text-to-SQL or SQL agent | Proven ad hoc analytics need |
| D13 | MCP server | Several AI clients |
| D14 | Multiple agencies | Second agency |
| D15 | Human approval workflow | Actions with real consequences |
| D16 | Catalogue editor | Frequent product changes |
| D17 | Conversation memory | Users need follow-up questions |

## Robotics

### D01. Robot fleet monitoring
- **Description:** live heartbeat, location, speed, battery and faults for connected robots.
- **Not essential because:** the brief lists it as a discussion topic.
- **Deferred because:** there are no robots or telemetry to test with, so any build would be a mock-up.
- **Future benefit:** one view of fleet health; earlier fault detection.
- **Approach:** robot gateway (ROS 2 on board) -> MQTT over TLS with per-device certificates -> ingestion service that checks schema, time and sequence -> PostgreSQL first, a time-series store if measured load needs it -> WebSocket dashboard showing healthy, stale and offline.
- **Dependencies and risks:** device identity, clock sync, network quality. A heartbeat shows a message arrived; it does not show the robot is safe.

### D02. Robot commands
- **Description:** sending tasks or motion instructions from the portal.
- **Not essential because:** the portal only advises.
- **Deferred because:** it needs a separate threat model and qualified safety engineers.
- **Future benefit:** authorised operators could assign high-level tasks.
- **Approach:** separate service with command allow-list, operator approval, expiry, acknowledgement and audit. Safety stays on the robot. The LLM never sends commands.
- **Dependencies and risks:** D01, D15, safety assessment. Failure could cause physical harm.

## Security and governance

### D03. Local or in-country model
- **Description:** running the LLM and embeddings on ministry-controlled infrastructure.
- **Not essential because:** any model is allowed, and the documents are public.
- **Deferred because:** it needs hardware, larger downloads and fresh evaluation.
- **Future benefit:** content stays under ministry control; no free-tier data use by the provider.
- **Approach:** add a provider behind the existing model interface; rerun the same eval; re-index.
- **Dependencies and risks:** GPU capacity, BM quality. Vectors from different models cannot be mixed.

### D04. Single sign-on and MFA
- **Description:** government identity login with a second factor.
- **Not essential because:** the brief asks for two simple roles.
- **Deferred because:** it needs an identity provider a reviewer would not have.
- **Future benefit:** central joiner and leaver control; stronger admin protection.
- **Approach:** OpenID Connect, mapping groups to roles; the server role checks stay.
- **Dependencies and risks:** ministry identity team; wrong group mapping could grant admin access.

### D05. Malware scanning (built on 28 December; see ADR 0011)
- **Description:** scanning uploads before processing.
- **Not essential because:** only the Admin uploads, and the test files are known.
- **Deferred because:** a scanner adds a service and start-up time.
- **Future benefit:** protects staff who download files and the PDF parser.
- **Approach:** quarantine folder, ClamAV or the ministry's scanner, then indexing.
- **Dependencies and risks:** signature updates; false positives. Until then, file type, size and parse checks apply.

### D11. Retention and tamper-evident audit (automatic deletion and an audit trail are built; protection against tampering is not)
- **Description:** automatic log expiry and proof that logs were not altered.
- **Not essential because:** the brief needs a viewable query log.
- **Deferred because:** retention periods are a policy decision for the ministry.
- **Future benefit:** supports investigations; limits stored personal data.
- **Approach:** scheduled deletion by policy; append-only database role; export to the ministry's log system.
- **Dependencies and risks:** agreed periods; deleting too early or keeping too long.

### D15. Human approval workflow
- **Description:** a person approves an output before it takes effect.
- **Not essential because:** the portal takes no actions; results carry a site-assessment notice.
- **Deferred because:** there is nothing to approve yet.
- **Future benefit:** accountability for procurement or deployment decisions.
- **Approach:** draft, reviewed and approved states with named reviewers.
- **Dependencies and risks:** D04; approval can become a rubber stamp.

## Search and AI

### D07. Keyword search and reranking
- **Description:** combining exact-word search with vector search, then reordering.
- **Not essential because:** vector search may already meet the targets.
- **Deferred because:** it adds tuning. **This is the first item to bring forward** if the Day 3 eval misses acronyms or section names.
- **Future benefit:** better results on exact terms such as MAMPU.
- **Approach:** PostgreSQL full-text search merged by rank; reranker only after that.
- **Dependencies and risks:** PostgreSQL has no built-in Malay stemming that I plan to rely on; slower answers with a reranker.

### D12. Text-to-SQL or SQL agent
- **Description:** answering free-form questions about database records.
- **Not essential because:** every current query is known in advance.
- **Deferred because:** it adds wrong-query and data-exposure risk for no brief requirement.
- **Future benefit:** ad hoc usage analysis for administrators.
- **Approach:** single read-only query over approved views, parsed and limited. An agent only if one query proves insufficient.
- **Dependencies and risks:** labelled test set; data leakage; expensive queries.

### D13. MCP server
- **Description:** offering portal functions to other AI clients through a standard protocol.
- **Not essential because:** the web app is the only client.
- **Deferred because:** it adds another entry point to secure.
- **Future benefit:** reuse by other government assistants.
- **Approach:** thin wrapper over the existing API, with the same login, roles and logs.
- **Dependencies and risks:** D04; a wrapper that bypasses API checks.

### D17. Conversation memory
- **Description:** follow-up questions that rely on earlier ones.
- **Not essential because:** the brief needs single questions and one clarification, which is built.
- **Deferred because:** it complicates grounding and stores more personal data.
- **Future benefit:** more natural use.
- **Approach:** rewrite the follow-up as a full question, then run the same pipeline.
- **Dependencies and risks:** a wrong rewrite retrieves the wrong evidence.

## Scale and operations

### D06. Durable job queue
- **Description:** separate workers for indexing.
- **Not essential because:** four documents are indexed once.
- **Deferred because:** it adds services. In-process jobs marked failed on restart are enough.
- **Future benefit:** survives restarts; handles many uploads.
- **Approach:** PostgreSQL-backed queue first; Redis only if measured load needs it.
- **Dependencies and risks:** repeatable indexing steps; duplicate jobs.

### D08. Vector index or separate vector database
- **Description:** approximate search for large collections.
- **Not essential because:** there are about 990 chunks.
- **Deferred because:** approximate search can miss results that exact search finds.
- **Future benefit:** fast search across far larger collections.
- **Approach:** pgvector HNSW index first; a separate service only if that fails.
- **Dependencies and risks:** latency and recall benchmarks; two stores can drift apart.

### D09. Monitoring and error-tracking services
- **Description:** dashboards, alerts and error collection.
- **Not essential because:** logs and request IDs let one reviewer trace a problem.
- **Deferred because:** extra services make the README run harder.
- **Future benefit:** problems found before users report them.
- **Approach:** OpenTelemetry export to the ministry's platform; alerts on errors, latency and cost.
- **Dependencies and risks:** hosting; personal data leaking into traces.

### D10. Backup, recovery and high availability
- **Description:** scheduled backups, tested restores, redundant servers.
- **Not essential because:** the prototype can be rebuilt from its files.
- **Deferred because:** it depends on the ministry's hosting and recovery targets.
- **Future benefit:** protects audit records and service continuity.
- **Approach:** encrypted database and file backups, point-in-time recovery, restore drills.
- **Dependencies and risks:** agreed recovery targets; untested backups give false comfort.

### D14. Multiple agencies
- **Description:** separate documents, users and logs per agency.
- **Not essential because:** the brief has one agency.
- **Deferred because:** isolation affects every table and test.
- **Future benefit:** one shared platform for several agencies.
- **Approach:** agency ID on each record, PostgreSQL row-level security, isolation tests.
- **Dependencies and risks:** D04; one missed filter exposes another agency's data.

### D16. Catalogue editor
- **Description:** admin screens to add products and their tags.
- **Not essential because:** the catalogue is a fixed CSV.
- **Deferred because:** it needs validation and approval screens.
- **Future benefit:** updates without a developer.
- **Approach:** form with tag selection, preview of affected test scenarios, version history.
- **Dependencies and risks:** a wrong tag silently changes rankings.
