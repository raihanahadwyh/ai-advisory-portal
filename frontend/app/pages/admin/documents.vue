<script setup lang="ts">
import type { DocumentStatus, PortalDocument } from '~/types/api'

const documents = ref<PortalDocument[]>()
const error = ref('')
const uploading = ref(false)
const fileInput = useTemplateRef<HTMLInputElement>('file')
const name = ref('')

const statusText: Record<DocumentStatus, string> = {
  uploaded: 'Waiting',
  processing: 'Reading pages',
  extracted: 'Not searchable',
  indexing: 'Indexing',
  indexed: 'Searchable',
  failed: 'Failed',
}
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
  await attempt(async () => {
    const body = new FormData()
    body.append('file', file)
    if (name.value.trim()) body.append('name', name.value.trim())
    await $fetch('/api/documents', { method: 'POST', body })
    name.value = ''
    fileInput.value!.value = ''
  })
  uploading.value = false
}

function remove(d: PortalDocument) {
  if (confirm(`Delete "${d.name}"? This cannot be undone.`)) {
    attempt(() => $fetch(`/api/documents/${d.id}`, { method: 'DELETE' }))
  }
}
function processAgain(d: PortalDocument) {
  // Rebuilding repeats every AI call, so an accidental click would waste quota.
  const rebuild = d.status === 'indexed'
  if (rebuild && !confirm(`Rebuild "${d.name}"? It cannot be searched until this finishes.`)) return
  attempt(() => $fetch(`/api/documents/${d.id}/process`, { method: 'POST' }))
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
  <h1>Documents</h1>
  <form class="panel upload" @submit.prevent="upload">
    <label>PDF file <input ref="file" type="file" accept="application/pdf,.pdf" required></label>
    <label>Name shown in citations <input v-model="name" maxlength="200" placeholder="Uses the filename if empty"></label>
    <button class="primary" :disabled="uploading">{{ uploading ? 'Uploading…' : 'Upload' }}</button>
  </form>
  <p v-if="error" class="notice bad" role="alert">{{ error }}</p>

  <p v-if="documents?.length === 0" class="muted">No documents yet.</p>
  <div v-else-if="documents" class="scroll">
    <table>
      <thead><tr><th>Name</th><th>Pages</th><th>Size</th><th>Status</th><th><span class="sr">Actions</span></th></tr></thead>
      <tbody>
        <tr v-for="d in documents" :key="d.id">
          <td>{{ d.name }}<small>{{ d.original_filename }}</small></td>
          <td>{{ d.page_count }}<small>{{ pageSummary(d) }}</small></td>
          <td>{{ megabytes(d.size_bytes) }}</td>
          <td>
            <span class="status" :class="d.status">{{ statusText[d.status] }}</span>
            <small v-if="d.status === 'indexing'">{{ d.chunks_indexed }} of {{ d.chunks_total }} passages</small>
            <small v-if="d.error || d.warning">{{ d.error || d.warning }}</small>
          </td>
          <td class="actions">
            <button :disabled="isBusy(d)" @click="processAgain(d)">{{ d.status === 'indexed' ? 'Rebuild' : 'Continue' }}</button>
            <button :disabled="isBusy(d)" @click="remove(d)">Delete</button>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
