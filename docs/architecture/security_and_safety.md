# Security and Safety: what is built

For what a ministry would still need, see the [security note](../SECURITY_NOTE.md).

| Risk | Control | Test |
|---|---|---|
| Public user reaches admin functions | Role read from the database on every request | Every document route and the log |
| Forged or expired login | Signed token, 60 minutes, HttpOnly and SameSite=Strict cookie | Forged, expired and unsigned tokens |
| Password guessing | Argon2; five failures block an email for five minutes | Yes |
| Weak setup | Refuses to start with placeholder secrets | Yes |
| Harmful upload | Type, size, page count and readability checks; random file name; Admin only | Yes. No malware scan |
| Database injection | Bound parameters only; the model never writes SQL | By design |
| Instructions hidden in a PDF or question | Sent as data; no tools; output checked by code | Data separation tested; one attack in the evaluation set |
| Invented facts | Evidence, figure and language checks; "not found" | Yes. Wrong paraphrases can still pass |
| Unsuitable product shown as suitable | Exact and partial groups; shortfalls written by code | Yes |
| Personal data in logs or sent to Gemini | IC, phone and email masking | Yes. Names and addresses are not masked |
| Leaks through errors | Safe messages with a request ID; input never repeated | Yes |
| Overuse | 10 AI requests a minute per user | Yes |

**Safety boundary.** A catalogue match is not a site, safety or procurement approval, and the page says so. The portal does not connect to or control any robot.
