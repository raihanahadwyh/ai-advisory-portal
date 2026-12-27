// The story as one loop of time: the robot gathers, dissolves, becomes a network, and drifts apart again.
// Each stage is a set of target positions. This file only says which two are being mixed, and how far.

export const TARGETS = ['field', 'network', 'dispersed', 'robot'] as const
export type Stage = (typeof TARGETS)[number]

/** Seconds to travel to a stage, then to stay there. */
const STORY: { to: Stage; travel: number; stay: number }[] = [
  { to: 'robot', travel: 5.5, stay: 9 },
  { to: 'dispersed', travel: 4, stay: 0.6 },
  { to: 'network', travel: 5, stay: 6 },
  { to: 'field', travel: 5, stay: 4 },
]
export const LOOP_SECONDS = STORY.reduce((sum, step) => sum + step.travel + step.stay, 0)
/** The page opens on a moment of drifting, so the robot is there within about seven seconds. */
export const FIRST_MOMENT = LOOP_SECONDS - 1.5
/** A moment in the middle of the robot stage, used for the still picture. */
export const STILL_MOMENT = 5.5 + 4

export interface Moment {
  from: Stage
  to: Stage
  progress: number // 0 to 1
  links: number // how visible the connections are, 0 to 1
}

export function momentAt(seconds: number): Moment {
  let left = ((seconds % LOOP_SECONDS) + LOOP_SECONDS) % LOOP_SECONDS
  let from: Stage = 'field'
  for (const { to, travel, stay } of STORY) {
    if (left < travel + stay) {
      const progress = Math.min(1, left / travel)
      return { from, to, progress, links: links(from, to, progress) }
    }
    left -= travel + stay
    from = to
  }
  return { from: 'field', to: 'field', progress: 1, links: 0 }
}

function links(from: Stage, to: Stage, progress: number) {
  if (to === 'network') return Math.max(0, (progress - 0.45) / 0.55)
  if (from === 'network') return Math.max(0, 1 - progress / 0.6)
  if (from === 'robot') return 0.55 * Math.sin(Math.PI * progress) ** 2 // a few brief links as the robot dissolves
  return 0
}
