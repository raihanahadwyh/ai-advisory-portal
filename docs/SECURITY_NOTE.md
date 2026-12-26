# Security Note: from prototype to a real ministry

**Today** the portal has two roles checked on the server, hashed passwords, a protected login cookie, masking of IC numbers, phone numbers and emails, and one log entry per AI request. It is **not** ready for real government data. These are the changes needed.

## 1. Data residency
- **Gap:** questions and passages go to Google Gemini. Google says it uses free-tier content to improve its products.
- **First:** classify the documents. Nothing under the Official Secrets Act 1972 may be loaded until the ministry's security officer approves the whole hosting design.
- **Then:** use a contracted service with agreed location, retention and no training use, or run the models on government-controlled servers. Only one file, `gemini.py`, calls the provider.
- Keep the database, PDFs and backups encrypted in approved hosting.

## 2. Access control
- **Gap:** two shared demo accounts with passwords only.
- Government single sign-on with multi-factor login and named accounts. Remove access when staff leave.
- Separate the document manager from the log auditor.
- Limit documents by department, and apply that limit **before** search, so the model never sees a page the user may not read.
- Give the application a database account that cannot change tables or delete logs.

## 3. Audit trail
- **Now:** user, time, question, answer, sources, model, prompt version and outcome, including refusals and errors.
- **Gap:** the log can be altered by anyone controlling the database, and it does not cover document changes or log views.
- Send logs to the ministry's monitoring system in append-only form. Record uploads, deletions, role changes and log access.

## 4. Personal data
- **Now:** pattern masking. It misses names, addresses and unusual formats, so it is a safety net and not a guarantee.
- Tell users not to enter personal data, and why the log exists. Set a retention period with automatic deletion, and a way to correct or remove entries.
- Complete a privacy impact assessment and an incident plan before launch.
- **Law:** the PDPA 2010 (section 3) does not apply to the Federal and State Governments, so "PDPA compliant" is not enough. Check the Data Sharing Act 2025, the Cyber Security Act 2024 and government circulars with the legal adviser.

## 5. AI risks
- The public sector AI guideline (JDN, PDF page 113) lists routine public-service chatbots as limited-risk. The ministry should confirm this with the guideline's self-assessment.
- Text in a PDF may try to instruct the model. The model has no tools or database access, and code checks its output. Wrong paraphrases remain possible, so users see the source page.
- Recommendations are not approval to buy or deploy. That needs site, safety and procurement review.

## Before go-live
Independent penetration test, malware scanning of uploads, tested backups, HTTPS throughout, and a named owner for the system.

*This is a technical view, not legal advice.*
