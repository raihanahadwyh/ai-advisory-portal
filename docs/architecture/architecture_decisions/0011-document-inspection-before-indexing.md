# ADR 0011: Inspect every document before indexing

**Status:** Accepted. In use. **Date:** 28 December 2026

## Context
Uploaded PDFs are untrusted, whoever sends them. They can carry malware, active content, or text that gives orders to an AI. The owner made inspection mandatory.

## Decisions
| Question | Chosen | Why |
|---|---|---|
| Scanner | ClamAV in its own container, over its network protocol | Free and replaceable: one small class |
| No answer from the scanner | Stay in quarantine, try again automatically | An outage must never look like a pass. There is no switch to skip it |
| Files above the scanner's limits | Treated as not scanned (`AlertExceedsMax yes`) | By default ClamAV skips them and says OK. The JDN guideline is 252 MB |
| Attachments | Unpacked and scanned one by one | ClamAV did not detect a test virus in a compressed attachment |
| Active content | Removed from a copy; the original is kept | Page numbers stay correct, and the original can be examined |
| Orders to an AI | Pattern check, then a person decides | Guidelines may quote attacks honestly. Removing text silently would change an official document |
| Opening PDFs | A separate process with limits and no secrets | A parser fault cannot stop the portal or read its keys from the environment |
| Last line of defence | A database rule, and a second check before the model reads | One mistake in the code is not enough to expose a document |

## Consequences
Docker needs more memory, and the first start takes longer. Documents from earlier versions are inspected once after the upgrade, and keep their embeddings.

## Rejected
A setting to skip scanning for demonstrations: someone would leave it on. An AI model as the only injection check: it reads the attack too.
