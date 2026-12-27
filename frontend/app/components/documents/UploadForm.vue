<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'

const emit = defineEmits<{ started: []; uploaded: [name: string] }>()
const { t } = useLanguage()
const service = useService()
const failureText = useFailureText()
const file = ref<File>()
const input = useTemplateRef<HTMLInputElement>('input')
const over = ref(false)
const MB = 1024 * 1024
const name = ref('')
const issuer = ref('')
const version = ref('')
const open = ref(false) // a person must confirm it for each file, because the portal cannot tell
const progress = ref<number>()
const failure = ref<Failure>()
/** The first sentence says what is wrong, and is shown in bold. */
const message = computed(() => failureText(failure.value).match(/^(.+?[.!?])(?:\s+(.*))?$/s))

/** Checked again by the backend. Here it saves the wait for an upload that would fail. */
async function problem(chosen: File): Promise<Failure | undefined> {
  if (!chosen.name.toLowerCase().endsWith('.pdf')) return { code: 'not_a_pdf' }
  const max = service.value?.max_upload_mb ?? 300
  // Rounded up, so that the size never looks equal to the maximum.
  if (chosen.size > max * MB) return { code: 'too_large', details: { mb: Math.ceil(chosen.size / MB * 10) / 10, max } }
  if (await chosen.slice(0, 5).text() !== '%PDF-') return { code: 'not_a_pdf' } // renamed from another type
}
async function choose(files: FileList | null | undefined) {
  over.value = false
  const chosen = files?.[0]
  if (!chosen || progress.value !== undefined) return
  open.value = false
  failure.value = await problem(chosen)
  file.value = failure.value ? undefined : chosen
  input.value!.value = '' // so that choosing the same file again is noticed
}
function upload() {
  if (!file.value) return
  if (!open.value) {
    failure.value = { code: 'not_confirmed_open' }
    return
  }
  const body = new FormData()
  body.append('file', file.value)
  body.append('confirmed_open', 'true')
  for (const [key, value] of [['name', name.value], ['issuer', issuer.value], ['version', version.value]] as const) if (value.trim()) body.append(key, value.trim())
  const shown = name.value.trim() || file.value.name
  failure.value = undefined
  progress.value = 0
  emit('started')
  // fetch cannot report upload progress, so this one request uses XMLHttpRequest.
  const request = new XMLHttpRequest()
  request.open('POST', '/api/documents')
  request.responseType = 'json'
  request.upload.onprogress = (e) => (progress.value = Math.round((e.loaded / e.total) * 100))
  request.onloadend = () => {
    progress.value = undefined
    if (request.status !== 202) {
      failure.value = failureOf({ data: request.response })
      return
    }
    file.value = undefined
    name.value = issuer.value = version.value = ''
    open.value = false
    emit('uploaded', shown)
  }
  request.send(body)
}
const size = (bytes: number) => `${(bytes / MB).toFixed(1)} MB`
</script>

<template>
  <form id="upload" class="panel" @submit.prevent="upload">
    <h2>{{ t('docs.upload') }}</h2>
    <div class="drop" :class="{ over }" @dragover.prevent="over = true" @dragleave="over = false" @drop.prevent="choose($event.dataTransfer?.files)">
      <input id="file" ref="input" type="file" accept="application/pdf,.pdf" class="sr" :disabled="progress !== undefined" aria-describedby="file-limit" @change="choose(input?.files)">
      <p v-if="file"><strong>{{ file.name }}</strong> <span class="number">({{ size(file.size) }})</span></p>
      <p v-else>{{ t('docs.drop') }}</p>
      <label for="file" class="button compact">{{ t('docs.choose') }}</label>
      <p id="file-limit" class="hint">{{ t('docs.limit', { mb: service?.max_upload_mb ?? '…', pages: service?.max_pages.toLocaleString('en') ?? '…' }) }}</p>
    </div>
    <div class="fields">
      <label>{{ t('docs.name') }} <span class="hint">({{ t('optional') }})</span><input v-model="name" maxlength="200"></label>
      <label>{{ t('docs.issuer') }} <span class="hint">({{ t('optional') }})</span><input v-model="issuer" maxlength="200"></label>
      <label>{{ t('docs.version') }} <span class="hint">({{ t('optional') }})</span><input v-model="version" maxlength="50"></label>
    </div>
    <p><strong>{{ t('docs.open.lead') }}</strong> {{ t('docs.open.rest') }}</p>
    <label class="choice"><input v-model="open" type="checkbox" aria-required="true" :disabled="progress !== undefined"><span>{{ t('docs.open.confirm') }}</span></label>
    <p v-if="message" class="notice bad" role="alert"><strong>{{ message[1] }}</strong> {{ message[2] }}</p>
    <div class="send">
      <button class="primary" :disabled="!file || progress !== undefined">{{ t('docs.send') }}</button>
      <template v-if="progress !== undefined"><progress :value="progress" max="100" :aria-label="t('docs.upload')" /><span role="status" class="number">{{ t('docs.sending', { n: progress }) }}</span></template>
    </div>
  </form>
</template>

<style scoped>
form { display: grid; gap: var(--s4); scroll-margin-top: var(--s4); }
h2 { font-size: 1.15rem; }
.drop { display: grid; justify-items: center; gap: var(--s2); padding: var(--s5) var(--s4); text-align: center; background: var(--sunken); border: 2px dashed var(--line-control); border-radius: var(--radius-control); overflow-wrap: anywhere; }
.drop.over { background: var(--accent-soft); border-color: var(--accent); }
.drop:has(input:focus-visible) label { outline: 3px solid var(--accent); outline-offset: 2px; }
.fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr)); gap: var(--s4); }
.send { display: flex; flex-wrap: wrap; align-items: center; gap: var(--s3); }
progress { width: 12rem; accent-color: var(--accent); }
</style>
