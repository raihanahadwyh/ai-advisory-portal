<script setup lang="ts">
export type Tone = 'good' | 'warn' | 'bad' | 'plain'
defineProps<{ tone: Tone }>()
// The shape differs as well as the colour, so the state does not depend on colour alone.
const icons: Record<Tone, string> = {
  good: 'M3 8.5 6.5 12 13 4.5',
  warn: 'M8 3v6.5M8 12.8v.2',
  bad: 'M4 4l8 8M12 4l-8 8',
  plain: 'M4 8h8',
}
</script>

<template>
  <span class="badge" :class="tone">
    <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path :d="icons[tone]" /></svg>
    <slot />
  </span>
</template>

<style scoped>
.badge { display: inline-flex; align-items: center; gap: 6px; padding: 3px 11px 3px 8px; font-size: .78rem; font-weight: 600; white-space: nowrap; color: var(--ink-2); border: 1px solid var(--line-control); border-radius: var(--radius-pill); }
.good { color: var(--good); border-color: rgb(195 177 242 / .45); }
.warn { color: var(--warn); border-color: rgb(227 197 143 / .4); }
.bad { color: var(--bad); border-color: rgb(240 163 168 / .45); }
path { fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
</style>
