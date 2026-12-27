# ADR 0017: Open (Terbuka) documents only

**Status:** Accepted. In use. **Date:** 28 December 2026. Replaces the two classifications of [ADR 0013](0013-public-access-and-document-classification.md).

## Why
Administrators could upload Terhad (restricted) documents. Their text was then sent to Google Gemini for indexing and answers, so restricted text left the agency. The brief only uses public documents.

## Decisions
- **Only Terbuka is accepted.** Each upload needs a ticked confirmation. The backend refuses an upload without it.
- **Older entries marked Terhad are kept but never used:** not indexed, listed, opened or searched. An administrator confirms them as open, or deletes them. The portal does not relabel them by itself.
- **The command line** adds only the four official files, recognised by their content, because it asks nobody.
- **Size is checked three times:** in the browser when the file is chosen, from the stated length before the body is stored, and by measuring the file. The limits stay at 300 MB and 1,000 pages, because the JDN guideline is 252 MB.

## Limit
The portal trusts the confirmation. It cannot read a classification marking reliably.
