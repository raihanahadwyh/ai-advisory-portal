<script setup lang="ts">
import type { LogEntry, PortalDocument } from '~/types/api'

useHead({ title: 'Overview | AI Advisory Portal' })
const { user } = useAuth()
const admin = computed(() => user.value?.role === 'admin')
const active = ref('') // the task under the pointer
const tasks = [
  { to: '/questions', title: 'Ask a Question', text: 'Explore AI policy, official guidance and digital economy information through evidence-grounded AI conversations.', action: 'Start a conversation', shape: 'documents', count: 2600, turn: -0.5, tilt: 0.24 },
  { to: '/recommendations', title: 'Find a Solution', text: 'Describe your requirements and discover AI technologies that align with your needs, priorities and constraints.', action: 'Explore solutions', shape: 'robot', count: 4200, turn: -0.3, tilt: 0.04 },
] as const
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
  <header class="welcome">
    <div>
      <p class="label">Your AI advisory workspace</p>
      <h1>What would you like to <span class="serif">explore today?</span></h1>
      <p class="muted">Ask about AI policy and guidance, or describe a challenge to discover suitable technology.</p>
    </div>
  </header>

  <div class="tasks">
    <NuxtLink v-for="task in tasks" :key="task.to" :to="task.to" class="task" @pointerenter="active = task.to" @pointerleave="active = ''" @focus="active = task.to" @blur="active = ''">
      <ParticleFigure :shape="task.shape" :count="task.count" :turn="task.turn" :tilt="task.tilt" :active="active === task.to" />
      <div>
        <h2>{{ task.title }}</h2>
        <p>{{ task.text }}</p>
        <span class="go">{{ task.action }} <AppIcon name="arrow" :size="17" /></span>
      </div>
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

      <p v-if="!log.items.length" class="notice">No requests yet. The latest will appear here.</p>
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
.welcome { display: grid; gap: var(--s4); padding: var(--s5) 0 var(--s7); }
.welcome > div { display: grid; gap: var(--s4); }
.welcome h1 { max-width: 13em; font-size: clamp(2rem, 4.4vw, 3.3rem); line-height: 1.08; }
.welcome .muted { max-width: 34rem; font-size: 1.05rem; }
.tasks { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 22rem), 1fr)); gap: var(--s5); }
.task { display: grid; grid-template-rows: auto 1fr; overflow: hidden; color: var(--ink); text-decoration: none; background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-panel); transition: border-color var(--calm), background var(--calm); }
.task .figure { height: 270px; background: radial-gradient(60% 75% at 50% 55%, rgb(145 128 197 / .15), transparent), var(--page); border-bottom: 1px solid var(--line); }
.task > div:last-child { display: grid; gap: var(--s3); align-content: start; padding: var(--s6); }
.task h2 { font-size: 1.7rem; font-weight: 500; letter-spacing: -.03em; }
.task p { max-width: 32rem; color: var(--ink-2); }
.go { display: inline-flex; align-items: center; gap: var(--s2); margin-top: var(--s3); font-weight: 600; color: var(--accent); }
.go svg { transition: transform var(--quick); }
.task:hover { background: var(--raised); border-color: rgb(195 177 242 / .5); }
.task:hover .go svg { transform: translateX(4px); }
.activity { display: grid; gap: var(--s5); margin-top: var(--s8); }
dl { display: flex; flex-wrap: wrap; gap: var(--s5) var(--s8); }
dt { font-size: .9rem; color: var(--ink-3); }
dd { font-size: 1.9rem; font-weight: 500; letter-spacing: -.03em; line-height: 1.35; font-variant-numeric: tabular-nums; }
.note { display: flex; align-items: center; gap: var(--s4); font-size: .9rem; letter-spacing: 0; }
.request { max-width: 32rem; overflow-wrap: anywhere; }
@media (max-width: 40rem) { .welcome { padding: var(--s3) 0 var(--s6); } .task .figure { height: 210px; } .task > div:last-child { padding: var(--s5); } }
</style>
