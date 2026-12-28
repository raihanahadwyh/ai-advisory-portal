# Security Note: from prototype to a real ministry

**Today** the portal checks roles on the server, accepts only open (Terbuka) documents, inspects every upload, masks IC numbers, phone numbers and emails, and records each AI request. It is **not** ready for real government data. These are the changes needed.

## 1. Data residency
- **Gap:** questions and passages go to Google Gemini. Google says it uses free-tier content to improve its products.
- **First:** nothing under the Official Secrets Act 1972 may be loaded until the ministry's security officer approves the whole hosting design.
- **Then:** use a contracted service with agreed location, retention and no training use, or run the models on government servers. Only one file, `gemini.py`, calls the provider.
- Keep the database, PDFs and backups encrypted in approved hosting.

## 2. Access control
- **Now:** only open (Terbuka) documents. An administrator confirms this for each upload; the portal cannot detect a marking by itself. No other document is indexed, searched or sent to the AI.
- **Gap:** shared demo accounts with passwords only.
- Government single sign-on with multi-factor login and named accounts. Remove access when staff leave.
- Limit documents by department. Separate the uploader, the approver and the log auditor.
- Give the application a database account that cannot change tables or delete audit records.

## 3. Audit trail
- **Now:** each request with its user, time, sources, model and outcome. Each inspection, review, confirmation and export.
- **Gap:** anyone controlling the database can alter the records. Send them to the ministry's monitoring system in append-only form.

## 4. Personal data
- **Now:** a notice that each user accepts before the AI features open, pattern masking before the AI and the log, and deletion after 90 days. Masking misses names and addresses.
- The ministry must approve the retention period, and offer a way to correct or remove entries. Complete a privacy impact assessment and an incident plan.
- **Law:** the PDPA 2010 (section 3) does not apply to the Federal and State Governments, so "PDPA compliant" is not enough. Check the Data Sharing Act 2025, the Cyber Security Act 2024 and government circulars with the legal adviser.

## 5. AI and document risks
- **Now:** quarantine, malware scan, removal of scripts and attachments, a check for text that gives orders to an AI, and human review. No check finds everything, so the model also has no tools and its output is verified.
- **Next:** open PDFs in a separate container without network access, and use the ministry's scanner.
- The public sector AI guideline (JDN, PDF page 113) lists routine public-service chatbots as limited-risk. Confirm this with its self-assessment.
- Recommendations are not approval to buy or deploy. That needs site, safety and procurement review.

**Before go-live:** independent penetration test, tested backups, HTTPS throughout, limits on public use at the network edge, and a named system owner.

*This is a technical view, not legal advice.*
