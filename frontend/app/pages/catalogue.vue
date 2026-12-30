<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'
import { useCatalogueText } from '~/locales/catalogue'
import type { Catalogue, CatalogueCheck } from '~/types/api'

const { lang, t } = useLanguage()
useHead({ title: () => t('cat.title') })
const { day } = useDates()
const words = useCatalogueText()
const failureText = useFailureText()
const state = ref<Catalogue>()
const failure = ref<Failure>()
const busy = ref<'upload' | 'other'>()
const done = ref(false)
const accepted = ref(false)
const choices = ref<Record<string, string | null>>({})
const input = useTemplateRef<HTMLInputElement>('input')
const confirm = useTemplateRef('confirm')

const draft = computed(() => state.value?.draft)
const usable = computed(() => (draft.value?.ready_products ?? 0) + Object.values(choices.value).filter(Boolean).length)
/** Products without a reviewed purpose have their own table. */
const important = (check: CatalogueCheck) => check.issues.filter((i) => i.level !== 'corrected' && i.code !== 'no_purpose')
const corrected = (check: CatalogueCheck) => check.issues.filter((i) => i.level === 'corrected')

/** Every reply holds the whole state, so the page always shows what the server knows. */
async function attempt(kind: 'upload' | 'other', action: () => Promise<Catalogue>) {
  failure.value = undefined
  done.value = false
  busy.value = kind
  try {
    state.value = await action()
    accepted.value = false
    choices.value = Object.fromEntries(state.value.draft?.new_products.map((p) => [p.id, p.suggested]) ?? [])
    return true
  } catch (e) {
    failure.value = failureOf(e)
  } finally {
    busy.value = undefined
  }
}
async function upload() {
  const file = input.value?.files?.[0]
  if (!file) return
  const body = new FormData()
  body.append('file', file)
  input.value!.value = '' // so that choosing the same file again is noticed
  await attempt('upload', () => $fetch<Catalogue>('/api/catalogue/uploads', { method: 'POST', body }))
}
async function approve() {
  const text = t('cat.approve.text', { n: usable.value, old: state.value!.products.length })
  if (!await confirm.value!.ask({ title: t('cat.approve.title'), body: text, action: t('cat.approve') })) return
  const body = { choices: choices.value, warnings_accepted: accepted.value }
  if (await attempt('other', () => $fetch<Catalogue>(`/api/catalogue/uploads/${draft.value!.id}/approve`, { method: 'POST', body }))) {
    done.value = true
    forgetService()
  }
}
const discard = () => attempt('other', () => $fetch<Catalogue>('/api/catalogue/uploads', { method: 'DELETE' }))
onMounted(() => attempt('other', () => $fetch<Catalogue>('/api/catalogue')))
</script>

<template>
  <PageHeader :title="t('cat.title')" :description="t('cat.text')" />
  <div class="page">
    <section class="panel" aria-labelledby="upload-title">
      <h2 id="upload-title">{{ t('cat.upload') }}</h2>
      <p id="csv-limit" class="muted">{{ t('cat.limit') }}</p>
      <div class="actions">
        <input id="csv" ref="input" type="file" accept=".csv,text/csv" class="sr" :disabled="!!busy" aria-describedby="csv-limit" @change="upload">
        <label for="csv" class="button">{{ t('cat.choose') }}</label>
        <LoadingLine v-if="busy === 'upload'">{{ t('cat.checking') }}</LoadingLine>
      </div>
      <p v-if="failure" class="notice bad" role="alert">{{ failureText(failure) }}</p>
      <p v-if="done" class="notice good" role="status">{{ t('cat.done') }}</p>
      <template v-if="state?.rejected">
        <p class="notice bad" role="alert">{{ t('cat.rejected', { name: state.rejected.filename }) }}</p>
        <CatalogueIssues :issues="important(state.rejected)" />
      </template>
    </section>

    <section v-if="draft" class="panel draft" aria-labelledby="draft-title">
      <h2 id="draft-title">{{ t('cat.waiting', { name: draft.check.filename }) }}</h2>
      <p>{{ t('cat.found', { rows: draft.check.rows, valid: draft.check.rows_valid, errors: draft.check.errors, warnings: draft.check.warnings, corrected: draft.check.corrected }) }}</p>

      <template v-if="draft.new_products.length">
        <h3>{{ t('cat.new') }}</h3>
        <p v-if="draft.suggestions === 'failed'" class="notice warn">{{ t('cat.new.failed') }}</p>
        <p v-else class="muted">{{ t('cat.new.text') }} <template v-if="draft.suggestions === 'partial'">{{ t('cat.new.partial') }}</template></p>
        <div class="table">
          <table>
            <thead><tr><th>{{ t('cat.product') }}</th><th>{{ t('cat.use') }}</th><th>{{ t('cat.purpose') }}</th></tr></thead>
            <tbody>
              <tr v-for="p in draft.new_products" :key="p.id">
                <td><strong>{{ p.name }}</strong><br><span class="hint">{{ p.id }}</span></td>
                <td :data-label="t('cat.use')" lang="en">{{ p.use_case }}</td>
                <td :data-label="t('cat.purpose')">
                  <select v-model="choices[p.id]" :aria-label="t('cat.purpose.of', { name: p.name })" :disabled="!!busy">
                    <option :value="null">{{ t('cat.none') }}</option>
                    <option v-for="purpose in draft.purposes" :key="purpose.key" :value="purpose.key">{{ purpose[lang] }}</option>
                  </select>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>

      <template v-if="important(draft.check).length">
        <h3>{{ t('cat.issues') }}</h3>
        <CatalogueIssues :issues="important(draft.check)" />
      </template>
      <details v-if="corrected(draft.check).length">
        <summary>{{ t('cat.issues.corrected', { n: corrected(draft.check).length }) }}</summary>
        <CatalogueIssues :issues="corrected(draft.check)" />
      </details>
      <label v-if="draft.check.warnings" class="choice"><input v-model="accepted" type="checkbox" :disabled="!!busy"><span>{{ t('cat.accept') }}</span></label>
      <div class="actions">
        <button class="primary" :disabled="!!busy || !usable || (draft.check.warnings > 0 && !accepted)" @click="approve">{{ t('cat.approve') }}</button>
        <button :disabled="!!busy" @click="discard">{{ t('cat.discard') }}</button>
      </div>
    </section>

    <section class="current" aria-labelledby="current-title">
      <h2 id="current-title">{{ t('cat.current') }}</h2>
      <LoadingLine v-if="!state && !failure">{{ t('loading') }}</LoadingLine>
      <p v-else-if="state && !state.products.length" class="empty">{{ t('cat.empty') }}</p>
      <template v-else-if="state">
        <p v-if="state.filename && state.loaded_on" class="muted">{{ t('cat.source', { n: state.products.length, name: state.filename, date: day(state.loaded_on) }) }}</p>
        <div class="table">
          <table>
            <thead><tr><th>{{ t('cat.product') }}</th><th>{{ t('cat.use') }}</th><th>{{ t('cat.purpose') }}</th></tr></thead>
            <tbody>
              <tr v-for="p in state.products" :key="p.id">
                <td><strong>{{ p.name }}</strong><br><span class="hint">{{ p.id }}, {{ words.category(p) }}</span></td>
                <td :data-label="t('cat.use')">{{ words.use(p) }}</td>
                <td :data-label="t('cat.purpose')">{{ p.purposes.map((x) => x[lang]).join(', ') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </section>
  </div>
  <ConfirmDialog ref="confirm" />
</template>

<style scoped>
.page { display: grid; gap: var(--s5); }
.panel, .current { display: grid; gap: var(--s3); min-width: 0; }
.draft { border-color: color-mix(in srgb, var(--accent) 45%, transparent); }
h2 { font-size: 1.2rem; overflow-wrap: anywhere; }
h3 { margin-top: var(--s2); font-size: 1.05rem; }
.actions { align-items: center; }
.sr:focus-visible + label { outline: 3px solid var(--accent); outline-offset: 2px; }
select { width: 100%; min-width: 14rem; }
td { font-size: .95rem; overflow-wrap: anywhere; }
@media (max-width: 56rem) { select { min-width: 0; } }
</style>
