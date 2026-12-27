<script setup lang="ts">
const { t } = useLanguage()
</script>

<template>
  <span class="logo">
    <!-- ATA's own mark: three linked points, for need, evidence and solution. Not a government crest. -->
    <svg viewBox="0 0 40 40" width="40" height="40" aria-hidden="true">
      <rect width="40" height="40" rx="8" fill="var(--accent)" />
      <path d="M11 29 L20 10 L29 29 Z" fill="none" stroke="var(--on-accent)" stroke-width="2" stroke-linejoin="round" />
      <g fill="var(--on-accent)"><circle cx="20" cy="10.5" r="4" /><circle cx="11" cy="28.5" r="4" /><circle cx="29" cy="28.5" r="4" /></g>
    </svg>
    <span><strong>{{ t('agency') }}</strong><small>{{ t('portal') }}</small></span>
  </span>
</template>

<style scoped>
.logo { display: inline-flex; align-items: center; gap: var(--s3); color: var(--ink); }
svg { flex: none; }
.logo > span { display: grid; line-height: 1.25; }
strong { font-size: 1rem; font-weight: 750; letter-spacing: -.01em; }
small { font-size: .84rem; font-weight: 500; color: var(--ink-2); }
</style>
