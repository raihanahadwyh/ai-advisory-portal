<script setup lang="ts">
import type { LogEntry } from '~/types/api'

const PAGE_SIZE = 25
const entries = ref<LogEntry[]>()
const total = ref(0)
const offset = ref(0)
const error = ref('')

const statusText: Record<LogEntry['status'], string> = {
  answered: 'Answered',
  not_found: 'Not found',
  recommended: 'Recommended',
  clarifying: 'Asked a question',
  no_match: 'No match',
  refused: 'Refused',
  error: 'Error',
}

async function load() {
  error.value = ''
  try {
    const page = await $fetch<{ total: number; items: LogEntry[] }>('/api/logs', {
      query: { limit: PAGE_SIZE, offset: offset.value },
    })
    entries.value = page.items
    total.value = page.total
  } catch (e) {
    error.value = errorMessage(e)
  }
}
const sourceText = (s: LogEntry['sources'][number]) =>
  'product' in s ? `${s.product} ${s.name}${s.match === 'partial' ? ' (partial)' : ''}` : `${s.document}, ${pageLabel(s)}`
const time = (value: string) => new Date(value).toLocaleString('en-MY', { dateStyle: 'medium', timeStyle: 'short' })

watch(offset, load)
onMounted(load)
</script>

<template>
  <h1>Query log</h1>
  <p v-if="error" class="notice bad" role="alert">{{ error }}</p>
  <p v-if="entries?.length === 0" class="muted">No requests yet.</p>
  <template v-else-if="entries">
    <div class="scroll">
      <table>
        <thead><tr><th>Time and user</th><th>Question or need</th><th>Answer</th><th>Sources</th><th>Outcome</th></tr></thead>
        <tbody>
          <tr v-for="e in entries" :key="e.id">
            <td>{{ time(e.created_at) }}<small>{{ e.user }}</small></td>
            <td class="long">{{ e.question }}</td>
            <td class="long">{{ e.answer }}</td>
            <td class="long"><small v-for="(s, i) in e.sources" :key="i">{{ sourceText(s) }}</small></td>
            <td><span class="status" :class="e.status">{{ statusText[e.status] }}</span><small>{{ (e.latency_ms / 1000).toFixed(1) }} s</small></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="total > PAGE_SIZE" class="pager">
      <button :disabled="offset === 0" @click="offset -= PAGE_SIZE">Newer</button>
      <span>{{ offset + 1 }}–{{ Math.min(offset + PAGE_SIZE, total) }} of {{ total }}</span>
      <button :disabled="offset + PAGE_SIZE >= total" @click="offset += PAGE_SIZE">Older</button>
    </div>
  </template>
</template>
