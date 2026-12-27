<template>
  <span class="logo">
    <!-- Three linked points: the particle network at its smallest. -->
    <svg viewBox="6 5 21 21" width="26" height="26" aria-hidden="true">
      <path d="M9 23 L13 10 L24 15 Z" fill="none" stroke="var(--accent-2)" stroke-width="1.4" />
      <circle cx="13" cy="10" r="4" fill="var(--ink)" />
      <circle cx="24" cy="15" r="2.4" fill="var(--accent)" />
      <circle cx="9" cy="23" r="2.4" fill="var(--ink)" />
    </svg>
    <span>AI Advisory Portal</span>
  </span>
</template>

<style scoped>
.logo { display: inline-flex; align-items: center; gap: 10px; font-weight: 650; font-size: .98rem; letter-spacing: -.015em; color: var(--ink); white-space: nowrap; }
</style>
