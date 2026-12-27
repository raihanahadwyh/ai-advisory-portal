# ADR 0012: Match classes from checks, and needs the user can correct

**Status:** Partly replaced by [ADR 0016](0016-always-three-with-honest-labels.md): the match classes and the "never padded" rule are gone. The rest is in use. Extends [ADR 0007](0007-deterministic-recommender.md). **Date:** 28 December 2026

## Context
A canteen robot that met neither requirement was shown as a "partial match", and "3 floors" silently became "uses lifts".

## Decisions
- Each condition is **met**, **not met** or **not known**. Not known never counts as met.
- **Exact:** every mandatory condition is met. **Partial:** designed for a purpose asked for, with a gap. **Alternative:** made for a related purpose, but meets a condition that most of the catalogue does not. **Everything else is excluded.**
- Price, delivery time and common features cannot make an alternative. Otherwise a cheap indoor robot would "match" almost anything.
- The list is never padded to three. Excluded products are named separately, with the reason.
- "3 floors" becomes a question about lifts. Numbers and settings that the user did not write are dropped.
- Corrections are recalculated by rules, without AI. They are quick, repeatable and free.
- If nothing in the whole catalogue can meet a condition, the result is "no match", with the reason and a search without that limit.

## Trade-off
The assessment brief asks for the top three. A request may now show one or two recommendations, with the others under "Considered, not recommended". The review asked for this, because one good match is better than three weak ones.
