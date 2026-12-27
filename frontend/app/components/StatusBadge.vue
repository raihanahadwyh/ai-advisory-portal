<script setup lang="ts">
export type Tone = 'good' | 'info' | 'warn' | 'bad' | 'plain'
defineProps<{ tone: Tone }>()
// The shape differs as well as the colour, so the state does not depend on colour alone.
const icons: Record<Tone, string> = {
  good: 'M3 8.5 6.5 12 13 4.5',
  info: 'M8 3.500 13 8l-5 4.500L3 8z',
  warn: 'M8 3v6.500M8 12.800v.2',
  bad: 'M4 4l8 8M12 4l-8 8',
  plain: 'M4 8h8',
}
</script>

<template>
  <span class="badge" :class="tone">
    <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path :d="icons[tone]" /></svg><slot />
  </span>
</template>

<style scoped>
.badge { display: inline-flex; align-items: center; gap: 6px; width: fit-content; padding: 3px 10px 3px 8px; font-size: .875rem; font-weight: 650; line-height: 1.4; color: var(--ink-2); background: var(--sunken); border: 1px solid var(--line-control); border-radius: var(--radius-pill); }
.good { color: var(--good); background: var(--good-soft); border-color: currentColor; }
.info { color: var(--accent); background: var(--accent-soft); border-color: currentColor; }
.warn { color: var(--warn); background: var(--warn-soft); border-color: currentColor; }
.bad { color: var(--bad); background: var(--bad-soft); border-color: currentColor; }
svg { flex: none; }
path { fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
</style>
