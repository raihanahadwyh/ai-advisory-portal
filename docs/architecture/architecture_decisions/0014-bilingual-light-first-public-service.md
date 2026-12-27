# ADR 0014: Bahasa Melayu first, light first

**Status:** Accepted. In use. Replaces the look of [ADR 0010](0010-dark-experience-and-conversations.md). Its particle animation stays, smaller. **Date:** 28 December 2026

## Decisions
- **Light is the default for everyone,** even if the device prefers dark. Dark is a switch. Both use the same tokens in `tokens.css`; only colours differ.
- **Bahasa Melayu is the default,** with BM | EN on every page. All words are in two dictionaries. The type checker and a test fail if one is missing or a page writes its own words.
- **Results keep the language of the request.** Labels follow the switch.
- **The backend sends codes,** and the interface words them, so errors work in both languages.
- **ATA has its own mark.** No government crest, and the footer says that this is a prototype for a fictional agency.
- **Not a chat.** Each question is independent, so the page no longer looks like a conversation with memory. *Replaced by [ADR 0018](0018-chat-interface.md).*
- **The robot** appears only in a small part of the landing page. Work pages use simple symbols. *The landing page part is replaced by [ADR 0019](0019-centred-home-page.md).*

## Rejected
An internationalisation library: two languages and about 330 short texts do not need one.
