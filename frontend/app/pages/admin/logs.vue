<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'
import type { LogEntry } from '~/types/api'

const { t } = useLanguage()
useHead({ title: () => t('log.title') })
const service = useService()
const { moment } = useDates()
const failureText = useFailureText()
const PAGE_SIZE = 25
const OUTCOMES = ['answered', 'not_found', 'recommended', 'clarifying', 'no_match', 'refused', 'error'] as const
const blank = () => ({ text: '', kind: '', language: '', status: '', review: '', date_from: '', date_to: '' })
const filters = reactive(blank())
const applied = ref<Record<string, string>>({})
const accounts = ref(false)
const entries = ref<LogEntry[]>()
const total = ref(0)
const offset = ref(0)
const failure = ref<Failure>()
const loading = ref(false)
const opened = ref(new Set<number>()) // rows shown in full

async function load() {
  failure.value = undefined
  loading.value = true
  try {
    const page = await $fetch<{ total: number; items: LogEntry[] }>('/api/logs', { query: { ...applied.value, limit: PAGE_SIZE, offset: offset.value, ...(accounts.value ? { show_accounts: true } : {}) } })
    entries.value = page.items
    total.value = page.total
  } catch (e) {
    failure.value = failureOf(e)
  } finally {
    loading.value = false
  }
}
function apply() {
  applied.value = Object.fromEntries(Object.entries(filters).filter(([, v]) => v))
  offset.value = 0
  load()
}
function reset() {
  Object.assign(filters, blank())
  apply()
}
function turnPage(by: number) {
  offset.value += by
  load()
}
async function review(e: LogEntry) {
  const next = e.review === 'open' ? 'resolved' : 'open'
  try {
    await $fetch(`/api/logs/${e.id}/review`, { method: 'POST', body: { review: next } })
    e.review = next
  } catch (error) {
    failure.value = failureOf(error)
  }
}
const exportAddress = computed(() => `/api/logs/export?${new URLSearchParams(applied.value)}`)
const sourceText = (s: LogEntry['sources'][number]) => ('product' in s
  ? `${s.name} (${t(`find.${s.match}` as 'find.exact').toLowerCase()})`
  : `${s.document}, ${s.printed_page === null || s.printed_page === s.pdf_page ? t('ask.page.pdf', { pdf: s.pdf_page }) : t('ask.page.printed', { printed: s.printed_page, pdf: s.pdf_page })}`)
const isLong = (e: LogEntry) => e.answer.length > 260 || e.question.length > 260 || e.sources.length > 2
function toggle(id: number) {
  if (!opened.value.delete(id)) opened.value.add(id)
}
watch(accounts, load)
onMounted(load)
</script>

<template>
  <PageHeader :title="t('log.title')" :description="t('log.text', { days: service?.log_retention_days ?? '…' })" />

  <form class="panel filters" role="search" @submit.prevent="apply">
    <label class="text">{{ t('log.search') }}<input v-model="filters.text" type="search" maxlength="200"></label>
    <label>{{ t('log.kind') }}<select v-model="filters.kind"><option value="">{{ t('log.any') }}</option><option value="question">{{ t('log.kind.question') }}</option><option value="recommendation">{{ t('log.kind.recommendation') }}</option></select></label>
    <label>{{ t('log.outcome') }}<select v-model="filters.status"><option value="">{{ t('log.any') }}</option><option v-for="o in OUTCOMES" :key="o" :value="o">{{ t(`outcome.${o}`) }}</option></select></label>
    <label>{{ t('log.language') }}<select v-model="filters.language"><option value="">{{ t('log.any') }}</option><option value="ms">{{ t('lang.BM') }}</option><option value="en">{{ t('lang.EN') }}</option></select></label>
    <label>{{ t('log.review') }}<select v-model="filters.review"><option value="">{{ t('log.any') }}</option><option value="open">{{ t('log.review.open') }}</option><option value="resolved">{{ t('log.review.resolved') }}</option></select></label>
    <label>{{ t('log.from') }}<input v-model="filters.date_from" type="date"></label>
    <label>{{ t('log.to') }}<input v-model="filters.date_to" type="date"></label>
    <div class="actions">
      <button class="primary">{{ t('log.apply') }}</button>
      <button type="button" @click="reset">{{ t('log.reset') }}</button>
      <a class="button" :href="exportAddress" download>{{ t('log.export') }}</a>
    </div>
  </form>
  <div class="bar">
    <p role="status">{{ entries ? t('log.found', { n: total }) : '' }}</p>
    <label class="choice"><input v-model="accounts" type="checkbox"><span>{{ t('log.accounts') }}</span></label>
  </div>

  <div v-if="failure" class="notice bad" role="alert">{{ failureText(failure) }}<div><button class="compact" @click="load">{{ t('try.again') }}</button></div></div>
  <LoadingLine v-if="!entries && !failure">{{ t('loading') }}</LoadingLine>
  <p v-else-if="entries?.length === 0" class="empty">{{ t('log.empty') }}</p>
  <template v-else-if="entries">
    <div class="table" :aria-busy="loading">
      <table>
        <caption class="sr">{{ t('log.title') }}</caption>
        <thead><tr><th>{{ t('log.when') }}</th><th>{{ t('log.request') }}</th><th>{{ t('log.answer') }}</th><th>{{ t('log.outcome') }}</th></tr></thead>
        <tbody>
          <tr v-for="e in entries" :key="e.id" :class="{ short: isLong(e) && !opened.has(e.id) }">
            <td :data-label="t('log.when')" class="when number">{{ moment(e.created_at) }}<br><AccountLabel :account="e.user" /></td>
            <td :data-label="t('log.request')" class="question"><p class="clip" :lang="e.language ?? undefined">{{ e.question }}</p><span class="hint">{{ t(`log.kind.${e.kind}`) }}</span></td>
            <td :data-label="t('log.answer')" class="answer">
              <p class="clip" :lang="e.language ?? undefined">{{ e.answer }}</p>
              <ul v-if="e.sources.length"><li v-for="(s, i) in opened.has(e.id) ? e.sources : e.sources.slice(0, 2)" :key="i">{{ sourceText(s) }}</li></ul>
              <button v-if="isLong(e)" class="quiet compact" :aria-expanded="opened.has(e.id)" @click="toggle(e.id)">{{ t(opened.has(e.id) ? 'log.less' : 'log.more') }}<template v-if="!opened.has(e.id) && e.sources.length > 2"> ({{ t('log.sources.more', { n: e.sources.length - 2 }) }})</template></button>
            </td>
            <td :data-label="t('log.outcome')" class="outcome">
              <StatusBadge :tone="outcomeTone[e.status]">{{ t(`outcome.${e.status}`) }}</StatusBadge>
              <span class="hint number">{{ t('log.seconds', { n: (e.latency_ms / 1000).toFixed(1) }) }}</span>
              <span v-if="e.helpful !== null">{{ t(e.helpful ? 'log.helpful' : 'log.unhelpful') }}</span>
              <StatusBadge v-if="e.review" :tone="e.review === 'open' ? 'warn' : 'plain'">{{ t(`log.review.${e.review}`) }}</StatusBadge>
              <button class="quiet compact" @click="review(e)">{{ t(e.review === 'open' ? 'log.resolve' : 'log.flag') }}</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="total > PAGE_SIZE" class="pager">
      <button :disabled="offset === 0 || loading" @click="turnPage(-PAGE_SIZE)">{{ t('log.newer') }}</button>
      <span class="number">{{ t('log.range', { from: offset + 1, to: Math.min(offset + PAGE_SIZE, total), total }) }}</span>
      <button :disabled="offset + PAGE_SIZE >= total || loading" @click="turnPage(PAGE_SIZE)">{{ t('log.older') }}</button>
    </div>
  </template>
</template>

<style scoped>
.filters { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 11rem), 1fr)); gap: var(--s3) var(--s4); align-items: end; }
.text { grid-column: span 2; }
.filters .actions { grid-column: 1 / -1; }
.bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--s2) var(--s5); margin: var(--s3) 0; }
td { font-size: .95rem; }
.when { min-width: 10rem; }
.question { min-width: 13rem; max-width: 20rem; overflow-wrap: anywhere; white-space: pre-line; }
.answer { min-width: 18rem; overflow-wrap: anywhere; }
.answer p { white-space: pre-line; }
.answer ul { margin-top: var(--s2); padding-left: 1.1rem; font-size: var(--text-small); color: var(--ink-2); }
.short .clip { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 4; overflow: hidden; }
.outcome > * { display: flex; margin-bottom: 6px; }
.outcome .quiet { text-align: left; padding-inline: 0; }
.pager { display: flex; align-items: center; justify-content: center; gap: var(--s4); margin-top: var(--s5); }
@media (max-width: 40rem) { .text { grid-column: auto; } .question, .answer { min-width: 0; } }
</style>
