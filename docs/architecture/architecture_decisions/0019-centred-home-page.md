# ADR 0019: Centred home page with full-screen particles

**Status:** Accepted. In use. **Date:** 28 December 2026. Replaces the landing page layout of [ADR 0014](0014-bilingual-light-first-public-service.md).

## Decisions
- **One canvas covers the first screen,** behind the header and the text. The robot stands below the buttons, 35 to 42% of the screen wide, and may run off the bottom edge.
- **The text stays readable.** Particles behind it are dimmed. A test measures the worst pixel in every stage against the text colours: at least 4.5:1 in both themes.
- **The robot comes first.** The story opens on a moment of drifting, and the robot is complete after about seven seconds.
- **The theme** changes the colours of the running animation. It does not start again.
- **Light on the first visit,** whatever the device prefers. The choice is kept in a cookie, not in local storage, because the server can then send the right theme with the page. A small script in the head applies it to the other pages before they are drawn.
- **Kept:** the pause button, a still robot for reduced motion, a still picture without WebGL, fewer particles on phones, and no drawing when the tab or the first screen is out of sight.
