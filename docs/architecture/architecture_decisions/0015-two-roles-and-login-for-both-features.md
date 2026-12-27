# ADR 0015: Two roles, and a login for both features

**Status:** Accepted. In use. **Date:** 28 December 2026. Replaces part of ADR 0013.

## Why
The brief asks for a login with two roles, Admin and Public user, and a log with the user, time, question, answer and sources. ADR 0013 followed a design review instead: Find a solution worked without login, a third Officer role could upload, and the log hid the emails. Requests without login had no user to record.

## Decisions
- **Two roles.** Public asks questions and gets recommendations. Admin does the same, manages documents and reads the log.
- **Both features need a login.** The backend checks this on every route. Hiding a menu item is not the protection.
- **The log shows the account email** in every row. The CSV export uses account numbers such as `public-2`, because a file leaves the portal's control.
- **Migration 0006** turns officers into administrators and removes the visitor column. Old visitor entries stay, without a user, until they expire.

## Cost
A person must have an account before trying the portal. An officer account gains administrator rights, so check the user list after upgrading.
