<script setup lang="ts">
import type { AuditEvent, PortalDocument } from '~/types/api'

const emit = defineEmits<{ save: [document: PortalDocument, changes: object] }>()
const { t } = useLanguage()
const { moment } = useDates()
const dialog = useTemplateRef<HTMLDialogElement>('dialog')
const document = ref<PortalDocument>()
const events = ref<AuditEvent[]>() // set when the history is shown, not the form
const form = reactive({ name: '', issuer: '', version: '', classification: 'terhad' })

function edit(d: PortalDocument) {
  document.value = d
  events.value = undefined
  Object.assign(form, { name: d.name, issuer: d.issuer ?? '', version: d.version ?? '', classification: d.classification })
  dialog.value!.showModal()
}
async function history(d: PortalDocument) {
  document.value = d
  events.value = await $fetch<AuditEvent[]>(`/api/documents/${d.id}/history`).catch(() => [])
  dialog.value!.showModal()
}
defineExpose({ edit, history })
function save() {
  emit('save', document.value!, { ...form, issuer: form.issuer.trim() || null, version: form.version.trim() || null })
  dialog.value!.close()
}
const words = (code: string) => code.replaceAll('_', ' ')
const detail = (d: Record<string, unknown>) => Object.entries(d).filter(([, v]) => v !== null && v !== '').map(([k, v]) => `${words(k)}: ${typeof v === 'object' ? JSON.stringify(v) : v}`).join('; ')
</script>

<template>
  <dialog ref="dialog" :class="{ wide: events }" aria-labelledby="document-title">
    <template v-if="document">
      <header>
        <div><h2 id="document-title">{{ t(events ? 'docs.history' : 'docs.edit') }}</h2><p class="muted">{{ document.name }}</p></div>
        <button class="icon" :aria-label="t('close')" @click="dialog!.close()"><AppIcon name="close" /></button>
      </header>
      <ol v-if="events" lang="en">
        <li v-for="(e, i) in events" :key="i"><strong>{{ words(e.event) }}: {{ words(e.outcome) }}</strong><span class="hint">{{ moment(e.created_at) }}, <AccountLabel :account="e.actor" /></span><span class="small muted">{{ detail(e.details) }}</span></li>
      </ol>
      <form v-else @submit.prevent="save">
        <label>{{ t('docs.name') }}<input v-model="form.name" required maxlength="200"></label>
        <label>{{ t('docs.issuer') }}<input v-model="form.issuer" maxlength="200"></label>
        <label>{{ t('docs.version') }}<input v-model="form.version" maxlength="50"></label>
        <fieldset>
          <legend>{{ t('docs.class') }}</legend>
          <label v-for="c in (['terhad', 'terbuka'] as const)" :key="c" class="choice"><input v-model="form.classification" type="radio" name="class" :value="c"><span>{{ t(`docs.class.${c}`) }}</span></label>
        </fieldset>
        <footer><button type="button" @click="dialog!.close()">{{ t('cancel') }}</button><button class="primary">{{ t('save') }}</button></footer>
      </form>
    </template>
  </dialog>
</template>

<style scoped>
.wide { width: min(46rem, calc(100vw - 2rem)); }
form { display: grid; gap: var(--s4); }
ol { display: grid; gap: var(--s3); padding: 0; list-style: none; }
li { display: grid; gap: 2px; padding-top: var(--s3); border-top: 1px solid var(--line); }
li strong::first-letter { text-transform: uppercase; }
</style>
