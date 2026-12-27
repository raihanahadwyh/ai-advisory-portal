<script setup lang="ts">
const { lang, t } = useLanguage()
const { theme } = useTheme()
useHead({
  titleTemplate: (title) => (title ? `${title} | ${t('portal')}, ATA` : `${t('portal')}, ATA`),
  htmlAttrs: { lang, 'data-theme': theme },
  meta: [{ name: 'theme-color', content: () => (theme.value === 'dark' ? '#17161d' : '#ffffff') }],
})
</script>

<template>
  <NuxtLayout>
    <NuxtPage />
  </NuxtLayout>
</template>
