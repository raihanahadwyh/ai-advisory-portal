# Security and Safety: what is built

For what a ministry would still need, see the [security note](../SECURITY_NOTE.md).

| Risk | Control | Test |
|---|---|---|
| Public user reaches admin functions | Role read from the database on every request | Every document route and the log |
| Forged or expired login | Signed token, 60 minutes, HttpOnly and SameSite=Strict cookie | Forged, expired and unsigned tokens |
| Password guessing | Argon2; five failures block an email for five minutes | Yes |
| Weak setup | Refuses to start with placeholder secrets | Yes |
| Harmful upload | Quarantine; ClamAV on the file and on each attachment; scripts and attachments removed from a copy; PDFs opened in a separate process with limits and no secrets | Yes, also with the real ClamAV engine |
| Oversized upload filling the disk | Refused from its stated length before it is stored, then measured again. The browser checks first | Yes, with a 301 MB file |
| Scanner missing, slow or over its limits | The document stays in quarantine. A database rule also refuses "searchable" without an approval | Yes, eight kinds of failure |
| Database injection | Bound parameters only; the model never writes SQL | By design |
| Orders to an AI hidden in a PDF | Text, OCR, metadata, notes, bookmarks and names are checked; a person decides. Checked again before the model reads. Passages are marked as untrusted data; the model has no tools | Yes. Unknown wording can still pass the pattern check |
| Restricted text reaching the AI provider | Only open (Terbuka) documents are accepted, with a confirmation for each upload that the backend also requires. An older unconfirmed document is not indexed, listed, opened or searched by either role | Yes. The marking on the page itself cannot be checked |
| One user using up the AI quota, or continuing another user's request | Login for both features and a limit for each account. A request continues only for the user who made it | Yes |
| Invented facts | Each statement needs a quote that is really in the passage; figures must match; a second model call checks support | Yes. A model check can also be wrong |
| Unsuitable product shown as suitable | Classes come from rules; unknown never counts as met; no padding to three | Yes, for every purpose in the catalogue |
| Users not knowing what is recorded | A notice after the first login. The AI routes answer 403 until it is accepted | Yes, for both roles |
| Sample passwords in a real system | Production refuses the values from `.env.example` | Yes |
| Personal data in logs or sent to Gemini | IC, phone and email masking | Yes. AI requests, server logs and a database export were also searched by hand. Names and addresses are not masked |
| Leaks through errors | Safe messages with a request ID; database values and error texts kept out of the server log | Yes |
| Records kept too long | Deleted after 90 days, at start and daily | Yes |
| Untraceable decisions | Inspection, review, classification, and export are recorded, without document text | Yes |
| Overuse | 10 AI requests a minute per user | Yes |

## How a document is approved

1. **Quarantine.** The upload is saved, hashed and recorded. It is not opened.
2. **Validate.** A separate process checks structure, encryption and page count. Damaged or encrypted files are rejected.
3. **Scan.** ClamAV checks the file and every attachment. Malware is rejected and deleted. No answer means it stays in quarantine and is tried again automatically.
4. **Remove active content.** Scripts, launch actions, forms that send data, attachments and media are removed from a copy. Pages keep their numbers. The original is kept for audit.
5. **Read** text, with OCR for scanned pages.
6. **Look for orders to an AI.** If any are found, an administrator approves, approves without those pages, or rejects.
7. **Approve,** then cut passages and create embeddings.

**Why attachments are scanned one by one.** In a test, ClamAV reported a PDF as OK although a test virus was attached to it in compressed form. Scanned on its own, the attachment was detected.

**What this does not do.** The PDF process has limits and no secrets, but it runs as the same system user and its network is not cut off. Pictures inside a page that has enough text are not read, so text in them is neither checked nor searchable.

**Safety boundary.** A catalogue match is not a site, safety or procurement approval, and the page says so. The portal does not connect to or control any robot.
