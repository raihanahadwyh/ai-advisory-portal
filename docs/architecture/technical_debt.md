# Technical Debt

Known shortcuts in the code that exists today.

| ID | Shortcut | Consequence | Proper fix |
|---|---|---|---|
| T1 | Background jobs run inside the API process | A restart fails running jobs (marked, and can be retried). Only one backend process may run | Durable job queue (D06) |
| T2 | Login limit is held in memory, per email | Resets on restart. Someone can lock an account for five minutes on purpose | Shared store, plus limits by network address |
| T3 | Logout does not cancel a copied token | It works until it expires, at most 60 minutes | Server-side session list, or single sign-on (D04) |
| T4 | The app's database role owns its tables | A severe bug could alter the schema | Separate roles for migrations and for running |
| T5 | One lock covers all PDF reading | Two documents extract no faster than one | Worker processes (D06) |
| T6 | A PDF is held in FastAPI's temporary file, then copied | A 258 MB upload briefly needs twice that disk space | Stream straight to storage |
| T7 | Moderate advisories in `minimatch`, pulled in by Nuxt's build tools | Denial of service through crafted patterns; the portal passes it no user input that I found | Update Nuxt when fixed. The offered fix is a downgrade |
| T8 | Docker images are pinned by version tag, not digest | Rebuilds may differ slightly | Pin digests |
| T9 | The rate limit for questions counts per user, in memory | Same limits as T2 | Shared store |
| T10 | The citation check covers evidence numbers, figures and language | A wrong paraphrase without figures can pass | A second model check, if the evaluation shows it is needed |
| T11 | The indexing command and the web app are separate processes | Restarting the app during the command marks that document failed; run the command again | Job queue (D06) |
