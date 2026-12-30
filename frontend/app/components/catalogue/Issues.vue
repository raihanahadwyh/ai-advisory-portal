<script setup lang="ts">
import { en } from '~/locales/en'
import type { TextKey } from '~/locales/en'
import type { CatalogueCheck } from '~/types/api'

/** Row numbers are those of the original file. Values from the file are shown as plain text. */
defineProps<{ issues: CatalogueCheck['issues'] }>()
const { lang, t } = useLanguage()
/** An unknown column keeps the name it has in the file. */
const column = (name: string | null) => (name === null ? '–' : `column.${name}` in en ? t(`column.${name}` as TextKey) : name)
</script>

<template>
  <div class="table">
    <table>
      <thead><tr><th>{{ t('cat.problem') }}</th><th>{{ t('cat.row') }}</th><th>{{ t('cat.column') }}</th><th>{{ t('cat.value') }}</th><th>{{ t('cat.action') }}</th></tr></thead>
      <tbody>
        <tr v-for="(i, n) in issues" :key="n">
          <td><StatusBadge v-if="i.level !== 'corrected'" :tone="i.level === 'error' ? 'bad' : 'warn'">{{ t(i.level === 'error' ? 'cat.error' : 'cat.warning') }}</StatusBadge> {{ i.problem[lang] }}</td>
          <td :data-label="t('cat.row')" class="number">{{ i.row ?? '–' }}</td>
          <td :data-label="t('cat.column')">{{ column(i.column) }}</td>
          <td :data-label="t('cat.value')">{{ i.original?.trim() || '–' }}</td>
          <td :data-label="t('cat.action')">{{ i.action[lang] }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
td { font-size: .95rem; overflow-wrap: break-word; }
td:first-child { min-width: 14rem; }
@media (max-width: 56rem) { td:first-child { min-width: 0; } }
</style>
