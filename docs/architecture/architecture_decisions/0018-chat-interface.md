# ADR 0018: A chat interface, without pretending to be a person

**Status:** Accepted. In use. **Date:** 28 December 2026. Replaces the page layout of [ADR 0014](0014-bilingual-light-first-public-service.md) for both AI features.

## Why
The earlier chat layout was easier to follow. ADR 0014 removed it because each question is answered on its own, and a chat suggests memory. The owner chose to bring it back and to state this limit clearly.

## Decisions
- **Both features share the same parts:** header, message, waiting line and message box. Every state is a message: working, slow, one question, result, not found, refused and failed.
- **Labels and buttons follow the language of the answer**, even when the page is set to the other language.
- **Nothing is shown before its sources are checked.** The waiting line says what is being done. It is timed, because the reply comes in one piece.
- **It is always labelled as AI,** with a light instead of a face, and no typing delay.
- **Memory:** the reply to a clarifying question is joined to the first message. Questions about documents stay independent, and the page says so.
- **A refresh keeps the chat** in that browser tab (session storage) and never sends anything again. Signing in or out, "New chat" and closing the tab remove it.
- **The passage** opens beside the answer from 1,280 pixels, and full-screen below that.

## Cost
The chat text stays in the browser tab until it is closed or cleared. The privacy page says so. The second waiting step appears after five seconds, not at the exact moment.
