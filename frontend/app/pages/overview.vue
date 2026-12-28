<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'
import type { DocumentRef, LogEntry, PortalDocument } from '~/types/api'

const { t } = useLanguage()
useHead({ title: () => t('nav.overview') })
const { user } = useAuth()
const { moment } = useDates()
const failureText = useFailureText()
const admin = computed(() => user.value?.role === 'admin')
const documents = ref<PortalDocument[]>()
const log = ref<{ total: number; items: LogEntry[] }>()
const flagged = ref(0)
const failure = ref<Failure>()
const readable = ref<DocumentRef[]>() // for the public account
const newest = computed(() => documents.value?.[0])
/** Somebody has to decide or act. Documents that are only being processed are not here. */
const attention = computed(() => documents.value?.filter((d) => d.status === 'review' || d.status === 'failed' || (d.classification === 'terhad' && d.status !== 'rejected')) ?? [])

const count = (...states: PortalDocument['status'][]) => documents.value?.filter((d) => states.includes(d.status)).length ?? 0

async function load() {
  failure.value = undefined
  try {
    if (admin.value) {
      documents.value = await $fetch<PortalDocument[]>('/api/documents')
      const [latest, open] = await Promise.all([
        $fetch<{ total: number; items: LogEntry[] }>('/api/logs', { query: { limit: 5 } }),
        $fetch<{ total: number }>('/api/logs', { query: { limit: 1, review: 'open' } }),
      ])
      log.value = latest
      flagged.value = open.total
    } else {
      readable.value = await $fetch<DocumentRef[]>('/api/documents/searchable')
    }
  } catch (e) {
    failure.value = failureOf(e)
  }
}
onMounted(load)
</script>

<template>
  <PageHeader :title="t('overview.h1')" :accent="t('overview.h1.accent')" />

  <div class="tasks">
    <NuxtLink to="/questions" class="panel task"><AppIcon name="question" :size="26" /><h2>{{ t('nav.ask') }}</h2><p>{{ t('overview.ask') }}</p></NuxtLink>
    <NuxtLink v-if="admin" to="/documents#upload" class="panel task"><AppIcon name="upload" :size="26" /><h2>{{ t('overview.upload') }}</h2><p>{{ t('overview.upload.text') }}</p></NuxtLink>
    <NuxtLink to="/recommendations" class="panel task"><AppIcon name="solution" :size="26" /><h2>{{ t('nav.find') }}</h2><p>{{ t('overview.find') }}</p></NuxtLink>
  </div>

  <section v-if="admin" aria-labelledby="activity-title">
    <h2 id="activity-title">{{ t('overview.activity') }}</h2>
    <div v-if="failure" class="notice bad" role="alert">{{ failureText(failure) }} <div><button class="compact" @click="load">{{ t('try.again') }}</button></div></div>
    <LoadingLine v-else-if="!documents || !log">{{ t('loading') }}</LoadingLine>
    <template v-else>
      <dl>
        <div>
          <dt>{{ t('overview.searchable') }}</dt>
          <dd class="number">{{ t('overview.of', { n: count('searchable'), total: documents.length }) }}</dd>
          <dd class="note">
            <span v-if="newest">{{ t('overview.newest', { name: newest.name, when: moment(newest.created_at) }) }}</span>
            <NuxtLink to="/documents">{{ t('overview.open.documents') }}</NuxtLink>
          </dd>
        </div>
        <div>
          <dt>{{ t('overview.logged') }}</dt>
          <dd class="number">{{ log.total }}</dd>
          <dd class="note">
            <StatusBadge v-if="flagged" tone="warn">{{ t('overview.flagged', { n: flagged }) }}</StatusBadge>
            <NuxtLink to="/admin/logs">{{ t('overview.open.log') }}</NuxtLink>
          </dd>
        </div>
      </dl>
      <div v-if="attention.length" class="notice warn">
        <h3>{{ t('overview.attention') }}</h3>
        <ul><li v-for="d in attention" :key="d.id"><NuxtLink to="/documents">{{ d.name }}</NuxtLink>: {{ d.classification === 'terhad' ? t('docs.unconfirmed') : t(`status.${d.status}`) }}</li></ul>
      </div>

      <p v-if="!log.items.length" class="empty">{{ t('overview.empty') }}</p>
      <div v-else class="table">
        <table>
          <caption class="sr">{{ t('overview.latest') }}</caption>
          <thead><tr><th>{{ t('overview.latest') }}</th><th>{{ t('log.kind') }}</th><th>{{ t('log.when') }}</th><th>{{ t('log.outcome') }}</th></tr></thead>
          <tbody>
            <tr v-for="e in log.items" :key="e.id">
              <td class="request">{{ e.question }}</td>
              <td :data-label="t('log.kind')">{{ t(`log.kind.${e.kind}`) }}</td>
              <td :data-label="t('log.when')" class="number">{{ moment(e.created_at) }}<br><AccountLabel :account="e.user" /></td>
              <td :data-label="t('log.outcome')"><StatusBadge :tone="outcomeTone[e.status]">{{ t(`outcome.${e.status}`) }}</StatusBadge></td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>

  <section v-else aria-labelledby="readable-title">
    <h2 id="readable-title">{{ t('overview.readable') }}</h2>
    <div v-if="failure" class="notice bad" role="alert">{{ failureText(failure) }} <div><button class="compact" @click="load">{{ t('try.again') }}</button></div></div>
    <LoadingLine v-else-if="!readable">{{ t('loading') }}</LoadingLine>
    <p v-else-if="!readable.length" class="empty">{{ t('ask.documents.none') }}</p>
    <ul v-else class="readable"><li v-for="d in readable" :key="d.id"><strong>{{ d.name }}</strong><span class="hint">{{ [d.issuer, d.version].filter(Boolean).join(', ') }}</span></li></ul>
  </section>
</template>

<style scoped>
.tasks { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr)); gap: var(--s4); }
.task { display: grid; grid-template-columns: auto minmax(0, 1fr); align-content: start; align-items: center; gap: var(--s1) var(--s3); color: var(--ink); text-decoration: none; transition: border-color var(--quick); }
.task svg { color: var(--accent); }
.task h2 { font-size: 1.1rem; text-decoration: underline; text-decoration-color: var(--line-control); text-underline-offset: .25em; }
.task p { grid-column: 1 / -1; font-size: .95rem; color: var(--ink-2); }
.task:hover { color: var(--ink); border-color: var(--accent); }
.task:hover h2 { text-decoration-color: currentColor; }
section { display: grid; gap: var(--s4); margin-top: var(--s6); }
dl { display: flex; flex-wrap: wrap; gap: var(--s4) var(--s8); }
dt { font-size: .95rem; color: var(--ink-2); }
dd { font-size: 1.5rem; font-weight: 600; line-height: 1.4; }
.note { display: flex; flex-wrap: wrap; align-items: center; gap: var(--s2) var(--s3); font-size: .95rem; font-weight: 400; }
.notice ul { padding-left: 1.2rem; }
.readable { display: grid; padding: 0; list-style: none; }
.readable li { display: grid; padding: var(--s3) 0; border-top: 1px solid var(--line); }
.request { max-width: 34rem; overflow-wrap: anywhere; }
</style>
