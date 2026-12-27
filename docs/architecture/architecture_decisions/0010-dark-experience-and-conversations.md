# ADR 0010: One dark theme, two conversations, and a particle story

**Status:** Accepted. In use. Replaces the light workspace and the static network of [ADR 0009](0009-public-landing-page-and-particle-network.md). Its decisions on routing, server rendering and cleanup still apply.
**Date:** 27 December 2026

## Context and problem

`AI_Advisory_Portal_Premium_Dark_Experience_Implementation_Specification.md` asks for one dark identity, separate conversations for questions and solutions, and particles that become a network and then a humanoid robot. The backend workflows must stay as they are.

## Decisions

| Question | Chosen | Why |
|---|---|---|
| How do particles change shape? | One population. Each particle carries four target positions, and the graphics card mixes two of them | No visible restart, and no positions sent each frame |
| Who decides the timing? | `timeline.ts`, plain arithmetic for a 42.6-second loop | Can be tested without a browser |
| Readable text | The shader dims particles behind the measured text block. The robot is placed below it | Works at every screen size |
| Where do the pictures come from? | Drawn from points in `shapes.ts`, the same source as the robot | One style, no image files, no copied artwork |
| Are the chats new endpoints? | No. `/questions` and `/recommendations` call the same two endpoints through `useConversation` | The workflows are unchanged |
| Memory between questions | None. The page says that each question is answered on its own | The question workflow takes one question. Pretending otherwise would mislead |
| "Refine my requirements" | Sends the earlier text plus the new text as a new request | Uses the real workflow, within its 1,000-character limit |
| "Compare" and "Explain the differences" | A table and a list made from catalogue facts | Exact, and costs no AI request |

## One addition to the API

`ProductOut` gained `met`, `use_case`, `setting`, `payload_kg`, `runtime_hours`, `lift` and `languages`. The cards and details need them. Nothing was removed or renamed, and ranking and prompts did not change.

## Differences from the specification

- **No "Strong Match".** The engine knows exact and partial only.
- **Partial matches are still shown,** in their own group with their gaps, as decided earlier. They are never labelled as meeting the need.
- **No language selector,** because the portal has none.
- **No National AI Roadmap suggestion.** That document is not loaded, so the suggestion would often end in "not found".
- **`#777480` is used for disabled controls only.** For small text its contrast is 3.9 to 4.4, below the 4.5 needed. Small text uses `#8F8B9B`.
- **Two extra colours** for warnings and errors, both muted, and always with words or an icon.
- **A pause button** stays, because the movement lasts longer than five seconds.
- **Illustrations show product types.** The catalogue has no photos, and the page says so.

## Privacy

Conversations are kept in memory while the user moves between pages. They are emptied on sign-in and sign-out, so the next user of the same browser cannot see them.

## Verification

See "Dark experience" in [implementation status](../implementation_status.md).
