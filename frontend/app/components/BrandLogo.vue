<template>
  <span class="logo">
    <!-- Three linked points: the particle network at its smallest. -->
    <svg viewBox="6 5 21 21" width="28" height="28" aria-hidden="true">
      <path d="M9 23 L13 10 L24 15 Z" fill="none" stroke="currentColor" stroke-width="1.6" />
      <circle cx="13" cy="10" r="4" fill="currentColor" />
      <circle cx="24" cy="15" r="2.4" fill="currentColor" />
      <circle cx="9" cy="23" r="2.4" fill="currentColor" />
    </svg>
    <span>AI Advisory Portal</span>
  </span>
</template>

<style scoped>
.logo { display: inline-flex; align-items: center; gap: var(--s2); font-weight: 700; font-size: 1.05rem; color: var(--ink); white-space: nowrap; }
svg { color: var(--accent); }
.night svg { color: var(--night-accent); }
</style>
