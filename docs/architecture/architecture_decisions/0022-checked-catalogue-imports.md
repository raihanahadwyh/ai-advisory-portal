# ADR 0022: A catalogue is checked before it is used

**Status:** Accepted. In use. **Date:** 28 December 2026

## Why
The catalogue was read again at every start. The supplied file is clean, but another one could stop the portal, and a file that reused an ID such as P01 would keep the old product's purposes and Malay description.

## Decisions
- **General checks and catalogue rules are separate,** so another CSV can use the same checks.
- **Any error rejects the whole file,** and the catalogue in use stays.
- **A warning needs a person.** The first catalogue loads by itself only if it is clean. A replacement always needs a command.
- **Purposes belong to one description.** If the description changes, the product is held back until its purposes are reviewed.
- **Unknown stays unknown** in the database, the checks, the ranking and the page.
- **One source for the recommender:** the `products` table, written in one transaction with a record of where it came from.

## Not done
An upload page for CSV files. The catalogue changes rarely, and the brief does not ask for one.
