<script setup lang="ts">
import type { Needs } from '~/types/api'

const emit = defineEmits<{ apply: [needs: Needs] }>()
const { lang, t } = useLanguage()
const service = useService()
const dialog = useTemplateRef<HTMLDialogElement>('dialog')
const draft = ref<Needs>()
const kept = ref<string[]>([])
const LANGUAGES = ['BM', 'EN', 'ZH', 'TA'] as const
const numbers = [
  ['min_payload_kg', 'find.f.payload', 'payload'], ['min_runtime_hours', 'find.f.runtime', 'runtime'],
  ['max_budget_rm', 'find.f.budget', 'budget'], ['max_lead_time_weeks', 'find.f.lead', 'lead_time'],
] as const

function open(needs: Needs) {
  draft.value = JSON.parse(JSON.stringify(needs)) as Needs
  if (draft.value.assumed.includes('lift')) draft.value.lift_required = null // not a requirement until the person says so
  kept.value = [...needs.unsupported]
  dialog.value!.showModal()
}
defineExpose({ open })

function apply() {
  const d = draft.value!
  // An empty number field gives an empty string, which means "no limit".
  for (const [field] of numbers) d[field] = Number(d[field]) || null
  const present = (key: string) => ({ lift: d.lift_required, setting: d.setting, languages: d.languages.length } as Record<string, unknown>)[key] ?? numbers.some(([f, , k]) => k === key && d[f])
  emit('apply', { ...d, any_purpose: d.any_purpose && d.tags.length > 1, unsupported: kept.value, assumed: [], preferences: d.preferences.filter(present) })
  dialog.value!.close()
}
</script>

<template>
  <dialog ref="dialog" aria-labelledby="editor-title">
    <form v-if="draft" @submit.prevent="apply">
      <header>
        <div><h2 id="editor-title">{{ t('find.edit') }}</h2><p class="hint">{{ t('find.edit.text') }}</p></div>
        <button type="button" class="icon" :aria-label="t('close')" @click="dialog!.close()"><AppIcon name="close" /></button>
      </header>
      <fieldset>
        <legend>{{ t('find.f.purpose') }}</legend>
        <div class="purposes"><label v-for="p in service?.purposes" :key="p.key" class="choice"><input v-model="draft.tags" type="checkbox" :value="p.key"><span>{{ p[lang] }}</span></label></div>
        <label v-if="draft.tags.length > 1" class="choice any"><input v-model="draft.any_purpose" type="checkbox"><span>{{ t('find.f.any') }}</span></label>
      </fieldset>
      <div class="fields">
        <label v-for="[field, text] in numbers" :key="field">{{ t(text) }}<input v-model="draft[field]" type="number" min="0" step="any" inputmode="decimal"></label>
        <label>{{ t('find.f.setting') }}
          <select v-model="draft.setting"><option :value="null">{{ t('find.f.setting.any') }}</option><option value="indoor">{{ t('find.f.setting.indoor') }}</option><option value="outdoor">{{ t('find.f.setting.outdoor') }}</option></select>
        </label>
        <label class="choice lift"><input type="checkbox" :checked="!!draft.lift_required" @change="draft.lift_required = ($event.target as HTMLInputElement).checked || null"><span>{{ t('find.f.lift') }}</span></label>
      </div>
      <fieldset class="inline">
        <legend>{{ t('find.f.languages') }}</legend>
        <label v-for="code in LANGUAGES" :key="code" class="choice"><input v-model="draft.languages" type="checkbox" :value="code"><span>{{ t(`lang.${code}`) }}</span></label>
      </fieldset>
      <fieldset v-if="draft.unsupported.length">
        <legend>{{ t('find.f.unsupported') }}</legend>
        <label v-for="u in draft.unsupported" :key="u" class="choice"><input v-model="kept" type="checkbox" :value="u"><span>{{ u }}</span></label>
      </fieldset>
      <footer>
        <button type="button" @click="dialog!.close()">{{ t('cancel') }}</button>
        <button class="primary" :disabled="!draft.tags.length">{{ t('find.apply') }}</button>
      </footer>
    </form>
  </dialog>
</template>

<style scoped>
dialog { width: min(46rem, calc(100vw - 2rem)); }
form { display: grid; gap: var(--s5); }
header { margin: 0; }
.purposes { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 17rem), 1fr)); gap: 0 var(--s4); max-height: 15rem; margin-top: var(--s2); padding: var(--s2) var(--s3); overflow-y: auto; border: 1px solid var(--line); border-radius: var(--radius-control); }
.any { margin-top: var(--s2); }
.fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr)); gap: var(--s4); }
.lift { align-self: end; padding-bottom: 11px; }
.inline { display: flex; flex-wrap: wrap; gap: 0 var(--s5); }
.inline legend { float: left; width: 100%; }
footer { margin: 0; }
</style>
