<script setup lang="ts">
const { t } = useLanguage()
const route = useRoute()
</script>

<template>
  <div class="site">
    <a class="skip" href="#main">{{ t('skip') }}</a>
    <SiteHeader />
    <main id="main" tabindex="-1" :class="{ full: route.meta.full }"><slot /></main>
    <SiteFooter />
  </div>
</template>

<style scoped>
.site { display: flex; flex-direction: column; min-height: 100dvh; }
main { flex: 1; width: 100%; max-width: calc(var(--width) + 2 * var(--s5)); margin: 0 auto; padding: var(--s6) var(--s5) var(--s8); outline: none; }
@media (max-width: 40rem) { main { padding: var(--s5) var(--s4) var(--s7); } }
main.full { max-width: none; padding: 0; } /* the page decides its own width */
</style>
