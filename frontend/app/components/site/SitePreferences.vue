<script setup lang="ts">
const { lang, t, setLanguage } = useLanguage()
const { theme, toggle } = useTheme()
const languages = [{ code: 'ms', short: 'BM', name: 'Bahasa Melayu' }, { code: 'en', short: 'EN', name: 'English' }] as const
</script>

<template>
  <div class="preferences">
    <div class="languages" role="group" :aria-label="t('language')">
      <button v-for="l in languages" :key="l.code" :lang="l.code" :aria-pressed="lang === l.code" :aria-label="`${l.short}, ${l.name}`" @click="setLanguage(l.code)">{{ l.short }}</button>
    </div>
    <button class="theme" role="switch" :aria-checked="theme === 'dark'" :aria-label="t('theme.dark')" :title="t(theme === 'dark' ? 'theme.light' : 'theme.dark')" @click="toggle">
      <AppIcon :name="theme === 'dark' ? 'sun' : 'moon'" />
    </button>
  </div>
</template>

<style scoped>
.preferences { display: flex; align-items: center; gap: var(--s2); }
.languages { display: flex; border: 1px solid var(--line-control); border-radius: var(--radius-control); overflow: hidden; }
.languages button { min-width: 42px; min-height: 38px; padding: 0 10px; font-size: .88rem; border: 0; border-radius: 0; }
.languages button + button { border-left: 1px solid var(--line-control); }
.languages [aria-pressed='true'] { color: var(--on-accent); background: var(--accent); }
.languages [aria-pressed='true']:hover { color: var(--on-accent); background: var(--accent-strong); }
.languages button:focus-visible { outline-offset: -4px; }
.languages [aria-pressed='true']:focus-visible { outline-color: var(--on-accent); }
.theme { width: 40px; min-height: 40px; padding: 0; }
</style>
