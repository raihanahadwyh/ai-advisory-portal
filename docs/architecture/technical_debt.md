# Technical Debt

Known shortcuts in the code that exists today.

| ID | Shortcut | Consequence | Proper fix |
|---|---|---|---|
| T1 | Background jobs run inside the API process | A restart fails running jobs (marked, and can be retried). Only one backend process may run | Durable job queue (D06) |
| T2 | Login limit is held in memory, per email | Resets on restart. Someone can lock an account for five minutes on purpose | Shared store, plus limits by network address |
| T3 | Logout does not cancel a copied token | It works until it expires, at most 60 minutes | Server-side session list, or single sign-on (D04) |
| T4 | The app's database role owns its tables | A severe bug could alter the schema | Separate roles for migrations and for running |
| T5 | Documents are inspected one after another | Several uploads wait for each other | Job queue with several workers (D06) |
| T6 | A PDF is held in FastAPI's temporary file, then copied | A 258 MB upload briefly needs twice that disk space | Stream straight to storage |
| T7 | Advisories in Nuxt's build tools: `minimatch` (moderate) and `tar` (high) | Both need crafted input, and the portal passes them no user input that I found. `tar` is used only to install a build tool | Update Nuxt when fixed. The offered fix is a downgrade |
| T8 | Docker images are pinned by version tag, not digest | Rebuilds may differ slightly | Pin digests |
| T9 | Request limits count in memory | Same limits as T2 | Shared store |
| T10 | The second check of an answer uses the same model that wrote it | Both can make the same mistake | A different model, or sampled human review |
| T12 | Browser tests of the redesign were scripts run by hand | A later interface change could break a page unnoticed | Add them to the repository and run them in CI |
| T11 | The indexing command and the web app are separate processes | Restarting the app during the command marks that document failed; run the command again | Job queue (D06) |
| T13 | The PDF process shares the system user and network of the API | A serious parser bug could reach more than the file | A separate container without network access |
| T14 | Malay product wording is kept in `frontend/app/locales/catalogue.ts` | A changed catalogue shows English until it is updated | Malay columns in the catalogue |
| T15 | API types and interface texts for codes are matched by hand | A new code shows a general message | Generate them from the API |
| T16 | An abandoned visitor cookie leaves its requests without an owner | Nobody can continue them; they are deleted with the log | None needed |
