<script setup lang="ts">
import type { LogEntry, PortalDocument } from '~/types/api'

useHead({ title: 'Overview | AI Advisory Portal' })
const { user } = useAuth()
const admin = computed(() => user.value?.role === 'admin')
const documents = ref<PortalDocument[]>()
const log = ref<{ total: number; items: LogEntry[] }>()
const error = ref('')

const searchable = computed(() => documents.value?.filter((d) => d.status === 'indexed').length ?? 0)
const failed = computed(() => documents.value?.filter((d) => d.status === 'failed').length ?? 0)

async function load() {
  error.value = ''
  try {
    [documents.value, log.value] = await Promise.all([
      $fetch<PortalDocument[]>('/api/documents'),
      $fetch<{ total: number; items: LogEntry[] }>('/api/logs', { query: { limit: 5, offset: 0 } }),
    ])
  } catch (e) {
    error.value = errorMessage(e)
  }
}
onMounted(() => { if (admin.value) load() })
</script>

<template>
  <PageHeader title="Overview" description="Two ways to get advice, in Bahasa Melayu or English." />

  <div class="tasks">
    <NuxtLink to="/questions" class="panel task">
      <h2>Ask the documents</h2>
      <p>Get an answer from the official AI and digital economy documents, with the document and page for each statement.</p>
      <span class="go">Ask a question</span>
    </NuxtLink>
    <NuxtLink to="/recommendations" class="panel task">
      <h2>Find a solution</h2>
      <p>Describe an operational need and compare up to three products from the catalogue, including what each does not meet.</p>
      <span class="go">Describe a need</span>
    </NuxtLink>
  </div>

  <section v-if="admin" class="activity" aria-labelledby="activity-title">
    <h2 id="activity-title">Portal activity</h2>
    <div v-if="error" class="notice bad" role="alert">{{ error }} <button class="compact" @click="load">Try again</button></div>
    <LoadingLine v-else-if="!documents || !log">Loading activity…</LoadingLine>
    <template v-else>
      <dl>
        <div>
          <dt>Searchable documents</dt>
          <dd>{{ searchable }} of {{ documents.length }}</dd>
          <dd class="note">
            <StatusBadge v-if="failed" tone="bad">{{ failed }} failed</StatusBadge>
            <NuxtLink to="/admin/documents">Manage documents</NuxtLink>
          </dd>
        </div>
        <div>
          <dt>Requests logged</dt>
          <dd>{{ log.total }}</dd>
          <dd class="note"><NuxtLink to="/admin/logs">Open the query log</NuxtLink></dd>
        </div>
      </dl>

      <p v-if="!log.items.length" class="empty">No requests yet. The latest will appear here.</p>
      <div v-else class="table">
        <table>
          <caption class="sr">Latest requests</caption>
          <thead><tr><th>Latest requests</th><th>User</th><th>Time</th><th>Outcome</th></tr></thead>
          <tbody>
            <tr v-for="e in log.items" :key="e.id">
              <td class="request">{{ e.question }}</td>
              <td data-label="User">{{ e.user }}</td>
              <td data-label="Time" class="number">{{ logTime(e.created_at) }}</td>
              <td data-label="Outcome"><StatusBadge :tone="logStatus[e.status].tone">{{ logStatus[e.status].text }}</StatusBadge></td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>

<style scoped>
.tasks { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 20rem), 1fr)); gap: var(--s5); }
.task { display: grid; gap: var(--s3); align-content: start; padding: var(--s6); color: var(--ink); text-decoration: none; transition: border-color var(--quick); }
.task:hover { color: var(--ink); border-color: var(--accent); }
.task p { max-width: 34rem; color: var(--ink-2); }
.go { margin-top: var(--s2); font-weight: 600; color: var(--accent); }
.task:hover .go { text-decoration: underline; text-underline-offset: .2em; }
.activity { display: grid; gap: var(--s5); margin-top: var(--s7); }
dl { display: flex; flex-wrap: wrap; gap: var(--s5) var(--s8); }
dt { color: var(--ink-2); font-size: .925rem; }
dd { font-size: 1.6rem; font-weight: 650; line-height: 1.35; }
.note { display: flex; gap: var(--s4); font-size: .925rem; font-weight: 400; }
.request { max-width: 32rem; overflow-wrap: anywhere; }
@media (max-width: 40rem) { .task { padding: var(--s5); } }
</style>
