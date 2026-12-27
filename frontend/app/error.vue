<script setup lang="ts">
const props = defineProps<{ error: { statusCode: number } }>()
const { lang, t } = useLanguage()
const { theme } = useTheme()
const missing = computed(() => props.error.statusCode === 404)
useHead({ title: () => t(missing.value ? 'missing.title' : 'down.title'), htmlAttrs: { lang, 'data-theme': theme } })
</script>

<template>
  <main>
    <BrandLogo />
    <h1>{{ t(missing ? 'missing.title' : 'down.title') }}</h1>
    <p class="muted">{{ t(missing ? 'missing.text' : 'error.unreachable') }}</p>
    <button class="primary" @click="clearError({ redirect: '/' })">{{ t('go.home') }}</button>
    <SitePreferences />
  </main>
</template>

<style scoped>
main { display: grid; justify-items: start; gap: var(--s5); max-width: 32rem; margin: 12vh auto 0; padding: 0 var(--s5) var(--s6); }
</style>
