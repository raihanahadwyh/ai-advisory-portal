<script setup lang="ts">
import type { DocumentStatus, PortalDocument } from '~/types/api'
import type { Tone } from '~/components/StatusBadge.vue'

useHead({ title: 'Documents | AI Advisory Portal' })
const documents = ref<PortalDocument[]>()
const error = ref('')
const uploading = ref(false)
const fileInput = useTemplateRef<HTMLInputElement>('file')
const name = ref('')
const uploaded = ref('') // confirms the last upload
const dialog = useTemplateRef('dialog')

const statusText: Record<DocumentStatus, string> = {
  uploaded: 'Waiting',
  processing: 'Reading pages',
  extracted: 'Not searchable',
  indexing: 'Indexing',
  indexed: 'Searchable',
  failed: 'Failed',
}
const statusTone = (s: DocumentStatus): Tone => (s === 'indexed' ? 'good' : s === 'failed' ? 'bad' : s === 'extracted' ? 'warn' : 'plain')
const isBusy = (d: PortalDocument) => ['uploaded', 'processing', 'indexing'].includes(d.status)

async function load() {
  documents.value = await $fetch<PortalDocument[]>('/api/documents')
}

async function attempt(action: () => Promise<unknown>) {
  error.value = ''
  try {
    await action()
    await load()
  } catch (e) {
    error.value = errorMessage(e)
  }
}

async function upload() {
  const file = fileInput.value?.files?.[0]
  if (!file) return
  uploading.value = true
  uploaded.value = ''
  await attempt(async () => {
    const body = new FormData()
    body.append('file', file)
    if (name.value.trim()) body.append('name', name.value.trim())
    await $fetch('/api/documents', { method: 'POST', body })
    uploaded.value = name.value.trim() || file.name
    name.value = ''
    fileInput.value!.value = ''
  })
  uploading.value = false
}

async function remove(d: PortalDocument) {
  const yes = await dialog.value!.ask({
    title: 'Delete this document?', body: `"${d.name}" and its search index will be removed. This cannot be undone.`, action: 'Delete', danger: true,
  })
  if (yes) attempt(() => $fetch(`/api/documents/${d.id}`, { method: 'DELETE' }))
}
async function processAgain(d: PortalDocument) {
  // Rebuilding repeats every AI call, so an accidental click would waste quota.
  const yes = d.status !== 'indexed' || await dialog.value!.ask({
    title: 'Rebuild this document?', body: `"${d.name}" cannot be searched until this finishes, and it uses AI quota.`, action: 'Rebuild',
  })
  if (yes) attempt(() => $fetch(`/api/documents/${d.id}/process`, { method: 'POST' }))
}

function pageSummary(d: PortalDocument) {
  const { text = 0, ocr = 0, empty = 0 } = d.pages_by_method
  if (!text && !ocr && !empty) return ''
  return `${text} text, ${ocr} OCR, ${empty} without text`
}
const megabytes = (bytes: number) => `${(bytes / 1024 / 1024).toFixed(1)} MB`

let timer: ReturnType<typeof setInterval>
onMounted(() => {
  attempt(async () => {})
  // Refresh only while something is being processed.
  timer = setInterval(() => {
    if (documents.value?.some(isBusy)) load().catch((e) => (error.value = errorMessage(e)))
  }, 2000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <PageHeader label="Administration" title="Documents" description="Upload the PDFs that answers are drawn from. A document can be used once its status is Searchable." />

  <form class="panel upload" @submit.prevent="upload">
    <label>PDF file <input ref="file" type="file" accept="application/pdf,.pdf" required></label>
    <label>Name shown in citations <input v-model="name" maxlength="200" placeholder="Uses the filename if empty"></label>
    <button class="primary" :disabled="uploading">{{ uploading ? 'Uploading…' : 'Upload' }}</button>
  </form>
  <div class="messages">
    <p v-if="error" class="notice bad" role="alert">{{ error }}</p>
    <p v-if="uploaded" class="notice good" role="status">Uploaded "{{ uploaded }}". Its progress is shown below.</p>
  </div>

  <LoadingLine v-if="!documents && !error">Loading documents…</LoadingLine>
  <div v-else-if="documents?.length === 0" class="empty"><ParticleFigure shape="documents" :count="900" /><p>No documents yet. Upload a PDF to start answering questions.</p></div>
  <div v-else-if="documents" class="table">
    <table>
      <thead><tr><th>Name</th><th>Pages</th><th>Size</th><th>Status</th><th><span class="sr">Actions</span></th></tr></thead>
      <tbody>
        <tr v-for="d in documents" :key="d.id">
          <td class="name"><strong>{{ d.name }}</strong><small>{{ d.original_filename }}</small></td>
          <td data-label="Pages" class="number">{{ d.page_count }}<small>{{ pageSummary(d) }}</small></td>
          <td data-label="Size" class="number size">{{ megabytes(d.size_bytes) }}</td>
          <td data-label="Status">
            <StatusBadge :tone="statusTone(d.status)">{{ statusText[d.status] }}</StatusBadge>
            <template v-if="d.status === 'indexing'">
              <progress :value="d.chunks_indexed" :max="d.chunks_total || 1" :aria-label="`Indexing ${d.name}`" />
              <small>{{ d.chunks_indexed }} of {{ d.chunks_total }} passages</small>
            </template>
            <small v-if="d.error || d.warning">{{ d.error || d.warning }}</small>
          </td>
          <td>
            <div class="actions">
              <button class="compact" :disabled="isBusy(d)" :aria-label="`${d.status === 'indexed' ? 'Rebuild' : 'Continue'} ${d.name}`" @click="processAgain(d)">{{ d.status === 'indexed' ? 'Rebuild' : 'Continue' }}</button>
              <button class="compact danger" :disabled="isBusy(d)" :aria-label="`Delete ${d.name}`" @click="remove(d)">Delete</button>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <ConfirmDialog ref="dialog" />
</template>

<style scoped>
.upload { display: grid; grid-template-columns: 1fr 1fr auto; gap: var(--s5); align-items: end; }
.messages { display: grid; gap: var(--s3); margin: var(--s5) 0; }
.name { max-width: 24rem; }
.size { white-space: nowrap; }
.actions { display: flex; justify-content: flex-end; gap: var(--s2); }
progress { appearance: none; display: block; width: 9rem; height: 5px; margin: var(--s3) 0 var(--s1); overflow: hidden; background: var(--hover); border: 0; border-radius: var(--radius-pill); }
progress::-webkit-progress-bar { background: var(--hover); }
progress::-webkit-progress-value { background: var(--accent); }
progress::-moz-progress-bar { background: var(--accent); }
@media (max-width: 52rem) { .upload { grid-template-columns: 1fr; } .actions { justify-content: flex-start; } }
</style>
