# ADR 0016: Always three products, with honest labels

**Status:** Accepted. In use. **Date:** 28 December 2026. Replaces the match classes of [ADR 0012](0012-honest-match-classes-and-editable-needs.md).

## Why
The brief asks for the top three. ADR 0012 often showed one. It also said that SMS alerts were "not in the catalogue", directly below a description that has them, because only the columns were checked.

## Decisions
- **All 18 products are ranked, and three are shown.** Order: made for the purpose, nearest purpose, fewest gaps, then a score of purpose, wishes, price and delivery time.
- **The label carries the honesty.** *Best match* and *Alternative* are made for the purpose. *Related option* is not, and code stops the AI from calling it a match. Every product shows its count and main gap.
- **Conditions without a column are looked up in the use case text.** Every meaningful word must be there, after a fixed list maps Malay and other word forms. One missing word means "not known", never "met".
- **Unrealistic or uncovered requests get the closest three.** Only off-topic, unsafe and personal data requests get none.
- Four purposes have fewer than two related products. A small table in `ranking.py` names the next nearest purpose.
- Kept from ADR 0012: met, not met and not known; the question about lifts; corrections without AI.

## Cost
Ranks 2 and 3 often meet nothing, and say so. The word list needs new entries when the catalogue changes.
