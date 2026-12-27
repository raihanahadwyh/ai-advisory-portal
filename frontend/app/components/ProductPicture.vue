<script setup lang="ts">
import { useCatalogueText } from '~/locales/catalogue'

/** A plain symbol for the type of product, with its label on the picture itself. */
defineProps<{ category: string }>()
const { t } = useLanguage()
const words = useCatalogueText()
</script>

<template>
  <figure><AppIcon :name="words.icon(category)" :size="34" /><figcaption>{{ t('find.illustration') }}</figcaption></figure>
</template>

<style scoped>
figure { align-self: start; display: grid; justify-items: center; align-content: center; gap: 4px; flex: none; width: 92px; min-height: 84px; padding: var(--s2) 4px; color: var(--accent); background: var(--accent-soft); border-radius: var(--radius-control); }
figcaption { font-size: .8rem; line-height: 1.2; text-align: center; color: var(--ink-2); }
</style>
