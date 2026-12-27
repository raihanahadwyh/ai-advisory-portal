<script setup lang="ts">
import type { LogEntry } from '~/types/api'

useHead({ title: 'Query log | AI Advisory Portal' })
const PAGE_SIZE = 25
const entries = ref<LogEntry[]>()
const total = ref(0)
const offset = ref(0)
const error = ref('')

const opened = ref(new Set<number>()) // rows shown in full
const loading = ref(false)

async function load() {
  error.value = ''
  loading.value = true
  try {
    const page = await $fetch<{ total: number; items: LogEntry[] }>('/api/logs', {
      query: { limit: PAGE_SIZE, offset: offset.value },
    })
    entries.value = page.items
    total.value = page.total
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
const sourceText = (s: LogEntry['sources'][number]) =>
  'product' in s ? `${s.product} ${s.name}${s.match === 'partial' ? ' (partial)' : ''}` : `${s.document}, ${pageLabel(s)}`
/** Long enough that the row is shortened until someone opens it. */
const isLong = (e: LogEntry) => e.answer.length > 220 || e.question.length > 220 || e.sources.length > 3
function toggle(id: number) {
  if (!opened.value.delete(id)) opened.value.add(id)
}

watch(offset, load)
onMounted(load)
</script>

<template>
  <PageHeader label="Administration" title="Query log" description="Every question and need, with the answer given and its sources. Identity card numbers, emails and phone numbers are masked before saving." />

  <p v-if="error" class="notice bad" role="alert">{{ error }} <button class="compact" @click="load">Try again</button></p>
  <LoadingLine v-if="!entries && !error">Loading the log…</LoadingLine>
  <div v-else-if="entries?.length === 0" class="empty"><ParticleFigure shape="software" :count="900" /><p>No requests yet. Questions and needs will appear here.</p></div>
  <template v-else-if="entries">
    <div class="table" :aria-busy="loading">
      <table>
        <thead><tr><th>Time and user</th><th>Question or need</th><th>Answer</th><th>Sources</th><th>Outcome</th></tr></thead>
        <tbody>
          <tr v-for="e in entries" :key="e.id" :class="{ short: isLong(e) && !opened.has(e.id) }">
            <td data-label="Time and user" class="when number">{{ logTime(e.created_at) }}<small>{{ e.user }}</small></td>
            <td data-label="Question or need" class="question"><div class="clip">{{ e.question }}</div></td>
            <td data-label="Answer" class="answer">
              <div class="clip">{{ e.answer }}</div>
              <button v-if="isLong(e)" class="quiet compact" :aria-expanded="opened.has(e.id)" @click="toggle(e.id)">{{ opened.has(e.id) ? 'Show less' : 'Show all' }}</button>
            </td>
            <td data-label="Sources" class="sources"><div class="clip"><small v-for="(s, i) in e.sources" :key="i">{{ sourceText(s) }}</small><small v-if="!e.sources.length">None</small></div></td>
            <td data-label="Outcome"><StatusBadge :tone="logStatus[e.status].tone">{{ logStatus[e.status].text }}</StatusBadge><small class="number">{{ (e.latency_ms / 1000).toFixed(1) }} s</small></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="total > PAGE_SIZE" class="pager">
      <button :disabled="offset === 0" @click="offset -= PAGE_SIZE">Newer</button>
      <span class="number">{{ offset + 1 }}–{{ Math.min(offset + PAGE_SIZE, total) }} of {{ total }}</span>
      <button :disabled="offset + PAGE_SIZE >= total" @click="offset += PAGE_SIZE">Older</button>
    </div>
  </template>
</template>

<style scoped>
td { font-size: .9rem; }
.when { min-width: 11.5rem; }
.question { min-width: 13rem; max-width: 19rem; }
.answer { min-width: 17rem; max-width: 27rem; }
.sources { min-width: 12rem; max-width: 17rem; }
.clip { line-height: 1.6; white-space: pre-line; overflow-wrap: anywhere; }
.short .clip { max-height: 6.4em; overflow: hidden; }
.answer button { padding: 0; }
.sources small + small { margin-top: var(--s2); }
.pager { display: flex; gap: var(--s4); align-items: center; margin-top: var(--s5); }
@media (max-width: 52rem) { .question, .answer, .sources { max-width: none; } }
</style>
