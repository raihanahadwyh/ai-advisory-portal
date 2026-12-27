<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'
import type { Classification } from '~/types/api'

const emit = defineEmits<{ started: []; uploaded: [name: string] }>()
const { t } = useLanguage()
const { user } = useAuth()
const service = useService()
const failureText = useFailureText()
const file = ref<File>()
const input = useTemplateRef<HTMLInputElement>('input')
const over = ref(false)
const name = ref('')
const issuer = ref('')
const version = ref('')
const classification = ref<Classification>('terhad') // the stricter one, until someone decides otherwise
const progress = ref<number>()
const failure = ref<Failure>()

function choose(files: FileList | null | undefined) {
  over.value = false
  const chosen = files?.[0]
  if (!chosen || progress.value !== undefined) return
  failure.value = undefined
  if (!chosen.name.toLowerCase().endsWith('.pdf')) failure.value = { code: 'not_a_pdf' }
  else if (service.value && chosen.size > service.value.max_upload_mb * 1024 * 1024) failure.value = { code: 'too_large' }
  else file.value = chosen
}
function upload() {
  if (!file.value) return
  const body = new FormData()
  body.append('file', file.value)
  body.append('classification', classification.value)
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
    name.value = issuer.value = version.value = input.value!.value = ''
    emit('uploaded', shown)
  }
  request.send(body)
}
const size = (bytes: number) => `${(bytes / 1024 / 1024).toFixed(1)} MB`
</script>

<template>
  <form id="upload" class="panel" @submit.prevent="upload">
    <h2>{{ t('docs.upload') }}</h2>
    <div class="drop" :class="{ over }" @dragover.prevent="over = true" @dragleave="over = false" @drop.prevent="choose($event.dataTransfer?.files)">
      <input id="file" ref="input" type="file" accept="application/pdf,.pdf" class="sr" :disabled="progress !== undefined" aria-describedby="file-limit" @change="choose(input?.files)">
      <p v-if="file"><strong>{{ file.name }}</strong> <span class="number">({{ size(file.size) }})</span></p>
      <p v-else>{{ t('docs.drop') }}</p>
      <label for="file" class="button compact">{{ t('docs.choose') }}</label>
      <p id="file-limit" class="hint">{{ t('docs.limit', { mb: service?.max_upload_mb ?? '…', pages: service?.max_pages ?? '…' }) }}</p>
    </div>
    <div class="fields">
      <label>{{ t('docs.name') }} <span class="hint">({{ t('optional') }})</span><input v-model="name" maxlength="200"></label>
      <label>{{ t('docs.issuer') }} <span class="hint">({{ t('optional') }})</span><input v-model="issuer" maxlength="200"></label>
      <label>{{ t('docs.version') }} <span class="hint">({{ t('optional') }})</span><input v-model="version" maxlength="50"></label>
    </div>
    <fieldset v-if="user?.role === 'admin'">
      <legend>{{ t('docs.class') }}</legend>
      <label v-for="c in (['terhad', 'terbuka'] as const)" :key="c" class="choice"><input v-model="classification" type="radio" name="classification" :value="c"><span>{{ t(`docs.class.${c}`) }}</span></label>
    </fieldset>
    <p v-else>{{ t('docs.class.officer') }}</p>
    <p class="warning"><strong>{{ t('docs.class.note') }}</strong></p>
    <p v-if="failure" class="notice bad" role="alert">{{ failureText(failure) }}</p>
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
