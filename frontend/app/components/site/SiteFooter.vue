<script setup lang="ts">
const { t } = useLanguage()
</script>

<template>
  <footer class="no-print">
    <div>
      <p><strong>{{ t('agency') }}</strong><br>{{ t('footer.note') }}</p>
      <nav :aria-label="t('footer.links')">
        <NuxtLink to="/contact">{{ t('footer.contact') }}</NuxtLink>
        <NuxtLink to="/privacy">{{ t('footer.privacy') }}</NuxtLink>
        <NuxtLink to="/accessibility">{{ t('footer.accessibility') }}</NuxtLink>
        <NuxtLink to="/how-we-match">{{ t('footer.match') }}</NuxtLink>
      </nav>
    </div>
  </footer>
</template>

<style scoped>
footer { margin-top: auto; background: var(--surface); border-top: 1px solid var(--line); }
footer > div { display: flex; flex-wrap: wrap; justify-content: space-between; gap: var(--s4) var(--s7); max-width: calc(var(--width) + 2 * var(--s5)); margin: 0 auto; padding: var(--s5); font-size: var(--text-small); color: var(--ink-2); }
strong { color: var(--ink); }
nav { display: flex; flex-wrap: wrap; gap: var(--s1) var(--s5); align-content: center; }
nav a { display: inline-flex; align-items: center; min-height: 32px; }
@media (max-width: 40rem) { footer > div { padding: var(--s5) var(--s4); } }
</style>
