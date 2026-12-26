# ADR 0009: Public landing page, mixed rendering and a WebGL particle network

**Status:** Accepted. In use.
**Date:** 26 December 2026

## Context and problem

The redesign adds a public landing page with an animated particle network, while the signed-in pages stay light and calm. Two things in the existing frontend conflicted with this: `/` was the signed-in home page, and server rendering was off for the whole app.

## Requirements

`UI_UX_Redesign_Implementation_Specification.md` and `AI_Advisory_Portal_Abstract_Particle_Intelligence_Implementation_Specification.md`. No change to the backend, prompts, ranking or API.

## Decisions

| Question | Options | Chosen |
|---|---|---|
| What is at `/`? | Redirect by login state; landing page for everyone | Landing page for everyone. It needs no account and calls no API. The signed-in home moved to `/overview` |
| Server rendering | On everywhere; on for `/` only | On for `/` only, through route rules. Other pages need a login and are rendered in the browser as before |
| How do particles move? | JavaScript sends new positions each frame; the graphics card calculates them | The graphics card. Lines use the same formula as the particles at their ends, so they stay attached |
| When are links found? | Every frame; once | Once, with a grid search. Each node has at most three links |
| Dialogs | Browser `confirm()`; styled `<dialog>` | The native `<dialog>` element, which handles focus and Escape |

## How the network works

- `app/particles/config.ts` holds every setting. `field.ts` places particles and finds links (no Three.js, unit tested). `shaders.ts` moves and colours them. `network.ts` runs the loop. `ParticleNetwork.vue` starts and stops it.
- **Particles:** 14,000 on desktop, 7,000 on tablets and 3,000 on phones. About one in five can be linked.
- **Slow devices:** if frames stay slow for two checks in a row, quality drops one step, down to about 20 frames a second. It never rises again, so it cannot flicker between levels.
- **Stops when** the tab is hidden, the hero is off screen, or the visitor presses *Pause background*.
- **Reduced motion:** one still frame, with no pointer response.
- **No WebGL:** the dark gradient stays, and the page works normally.
- **Loading:** Three.js is in its own file (135 KB compressed), requested after the page is readable and only on the landing page.

## Differences from the specifications

- The suggested accent `#258F82` gives white text a contrast of 3.9 to 1, below the 4.5 needed. Buttons and links use the suggested hover colour, `#1E766D` (5.4 to 1). Warning, error and muted text are darker for the same reason.
- A pause button was added, because WCAG asks for one when movement lasts more than five seconds.
- No separate `BaseButton`, `BaseInput` or `BaseCard` components. Shared CSS classes do the same with less code.
- No show-password control, since the existing form had none.

## Consequences and trade-offs

Two small runtime dependencies were added: `three` and a self-hosted font (Atkinson Hyperlegible Next, SIL Open Font License). No page contacts another website. The landing page examples are fixed text and must be updated if the catalogue or cited guideline changes.

## Verification

See "Redesign" in [implementation status](../implementation_status.md).
