# ADR 0013: Public recommendations, and access applied before retrieval

**Status:** Partly replaced by [ADR 0015](0015-two-roles-and-login-for-both-features.md). Use without login, visitors and the officer account are gone. The two classifications were replaced by [ADR 0017](0017-open-documents-only.md). Applying the document list before the search is in use. **Date:** 28 December 2026

## Decisions
- **Find a Solution needs no login.** Everything else does, checked by the backend for each route.
- **Visitors** get a random cookie that ends with the browser session. Only its hash is stored. A request can be continued only by the same browser, through a random reference. "Not yours" and "does not exist" give the same reply.
- **Limits:** 5 requests a minute for each browser, 20 for each address, and 200 a day for all visitors, so officers keep a share of the AI quota.
- **Two classifications.** Terbuka: every signed-in account. Terhad: officers and administrators. Higher classifications must not be uploaded. Only an administrator can make a document open. The default is Terhad.
- **Where it is enforced:** the list of allowed documents is part of the search query, so a forbidden passage never reaches the model, the citations or the reply.
- **Superseded** documents are kept but never searched.
- **An optional officer account** can upload but not approve.

## Needs an agency decision
Who may classify, the 90-day log retention, contact details, and whether uploader and approver must be different people.
