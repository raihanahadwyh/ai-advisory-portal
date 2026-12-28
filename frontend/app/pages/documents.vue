<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'
import { en } from '~/locales/en'
import type { TextKey } from '~/locales/en'
import type { PortalDocument } from '~/types/api'

const { t } = useLanguage()
useHead({ title: () => t('docs.title') })
const { day } = useDates()
const failureText = useFailureText()
const service = useService()
const documents = ref<PortalDocument[]>()
const failure = ref<Failure>()
const received = ref('')
const acting = ref(false)
const confirm = useTemplateRef('confirm')
const details = useTemplateRef('details')
const menu = ref<number>() // the open "More" menu

const inReview = computed(() => documents.value?.filter((d) => d.status === 'review') ?? [])
const working = (d: PortalDocument) => d.stage !== null || ['sanitising', 'processing'].includes(d.status)
/** From before only open documents were accepted. Never searched until someone confirms it. */
const unconfirmed = (d: PortalDocument) => d.classification === 'terhad' && d.status !== 'rejected'
/** It continues by itself. An approved document is "ready" for a moment before its indexing starts. */
const waiting = (d: PortalDocument) => (d.status === 'quarantined' && (!d.error_code || ['scanner_unavailable', 'interrupted'].includes(d.error_code))) || (d.status === 'ready' && !d.error_code && !unconfirmed(d))
/** Only a document that stopped halfway can continue. */
const canContinue = (d: PortalDocument) => !working(d) && !unconfirmed(d) && (['failed', 'ready'].includes(d.status) || (d.status === 'quarantined' && !!d.error_code))

async function load() {
  documents.value = await $fetch<PortalDocument[]>('/api/documents')
}
async function attempt(action: () => Promise<unknown>) {
  failure.value = undefined
  acting.value = true
  menu.value = undefined
  try {
    await action()
    await load()
  } catch (e) {
    failure.value = failureOf(e)
  } finally {
    acting.value = false
  }
}
const post = (d: PortalDocument, path: string, body?: object) => attempt(() => $fetch(`/api/documents/${d.id}/${path}`, { method: 'POST', body }))
const patch = (d: PortalDocument, changes: object) => attempt(() => $fetch(`/api/documents/${d.id}`, { method: 'PATCH', body: changes }))

async function readAgain(d: PortalDocument) {
  menu.value = undefined
  if (await confirm.value!.ask({ title: t('docs.read.title'), body: t('docs.read.text', { name: d.name }), action: t('docs.read') })) post(d, 'process', { scope: 'read' })
}
async function remove(d: PortalDocument) {
  menu.value = undefined
  if (await confirm.value!.ask({ title: t('docs.delete.title'), body: t('docs.delete.text', { name: d.name }), action: t('docs.delete'), danger: true })) attempt(() => $fetch(`/api/documents/${d.id}`, { method: 'DELETE' }))
}
async function decide(d: PortalDocument, decision: 'approve' | 'exclude_pages' | 'reject') {
  if (decision === 'reject' && !await confirm.value!.ask({ title: t('docs.reject.title'), body: t('docs.reject.text', { name: d.name }), action: t('docs.review.reject'), danger: true })) return
  post(d, 'review', { decision })
}
function reason(d: PortalDocument): string {
  const key = `code.${d.error_code}`
  const n = (value: number) => value.toLocaleString('en') // 1,240 in both languages
  return d.error_code ? (key in en ? t(key as TextKey, { pages: n(d.page_count), max: n(service.value?.max_pages ?? 1000) }) : d.error_code) : ''
}
const stage = (d: PortalDocument) => t(d.stage ? (`stage.${d.stage}` as TextKey) : 'stage.waiting')
/** "3, 7 to 9" */
function ranges(pages: number[]): string {
  const parts: [number, number][] = []
  for (const p of pages) {
    const last = parts.at(-1)
    if (last && p === last[1] + 1) last[1] = p
    else parts.push([p, p])
  }
  return parts.map(([a, b]) => (a === b ? `${a}` : `${a}–${b}`)).join(', ')
}
const megabytes = (bytes: number) => `${(bytes / 1024 / 1024).toFixed(1)} MB`
function closeMenu(event: Event) {
  if (!(event.target as HTMLElement).closest?.('.more')) menu.value = undefined
}

let timer: ReturnType<typeof setInterval>
onMounted(() => {
  attempt(async () => {})
  document.addEventListener('click', closeMenu)
  // Refresh only while something is in progress.
  timer = setInterval(() => {
    if (documents.value?.some((d) => working(d) || waiting(d))) load().catch((e) => (failure.value = failureOf(e)))
  }, 2500)
})
onBeforeUnmount(() => {
  clearInterval(timer)
  document.removeEventListener('click', closeMenu)
})
</script>

<template>
  <PageHeader :title="t('docs.title')" :description="t('docs.text')" />
  <div class="page">
    <DocumentsUploadForm @started="received = ''" @uploaded="(name) => { received = name; attempt(async () => {}) }" />
    <p v-if="received" class="notice good" role="status">{{ t('docs.received', { name: received }) }}</p>
    <p v-if="failure" class="notice bad" role="alert">{{ failureText(failure) }}</p>

    <section v-if="inReview.length" class="review" aria-labelledby="review-title">
      <h2 id="review-title">{{ t('docs.review') }}</h2>
      <DocumentsReviewPanel v-for="d in inReview" :key="d.id" :document="d" :busy="acting" @decide="decide(d, $event)" />
    </section>

    <LoadingLine v-if="!documents && !failure">{{ t('loading') }}</LoadingLine>
    <p v-else-if="documents?.length === 0" class="empty">{{ t('docs.empty') }}</p>
    <div v-else-if="documents" class="table">
      <table>
        <caption class="sr">{{ t('docs.title') }}</caption>
        <thead><tr><th>{{ t('docs.document') }}</th><th>{{ t('docs.pages') }}</th><th>{{ t('docs.status') }}</th><th>{{ t('docs.uploaded') }}</th><th><span class="sr">{{ t('docs.actions') }}</span></th></tr></thead>
        <tbody>
          <tr v-for="d in documents" :key="d.id">
            <td class="name"><div>
              <strong>{{ d.name }}</strong>
              <span>{{ [d.issuer, d.version].filter(Boolean).join(', ') || t('not.provided') }}</span>
            </div></td>
            <td :data-label="t('docs.pages')" class="number">
              {{ d.page_count || '–' }}
              <span v-if="d.pages_by_method.ocr" class="hint">{{ d.pages_by_method.ocr === 1 ? t('docs.scanned.one') : t('docs.scanned', { n: d.pages_by_method.ocr }) }}</span>
              <span class="hint">{{ megabytes(d.size_bytes) }}</span>
            </td>
            <td :data-label="t('docs.status')" class="status">
              <StatusBadge v-if="d.superseded_at" tone="plain">{{ t('docs.superseded') }}</StatusBadge>
              <StatusBadge v-else-if="unconfirmed(d)" tone="warn">{{ t('docs.unconfirmed') }}</StatusBadge>
              <StatusBadge v-else :tone="statusTone[d.status]">{{ t(`status.${d.status}`) }}</StatusBadge>
              <span v-if="d.superseded_at">{{ t('docs.superseded.note') }}</span>
              <span v-else-if="unconfirmed(d)">{{ t('docs.unconfirmed.note') }}</span>
              <span v-if="working(d) || (waiting(d) && !d.error_code)" role="status">{{ stage(d) }}…</span>
              <template v-if="d.stage === 'embedding'"><progress :value="d.chunks_indexed" :max="d.chunks_total || 1" :aria-label="stage(d)" /><span class="number">{{ t('docs.passages', { done: d.chunks_indexed, total: d.chunks_total }) }}</span></template>
              <span v-if="reason(d)">{{ reason(d) }}</span>
              <span v-if="d.error" class="hint" lang="en">{{ d.error }}</span>
              <div v-if="d.unread_pages.length && !working(d) && d.status !== 'rejected'" class="unread">
                <StatusBadge :tone="d.unread_pages.length > d.page_count * 0.05 ? 'warn' : 'plain'">{{ d.unread_pages.length === 1 ? t('docs.unread.one') : t('docs.unread', { n: d.unread_pages.length }) }}</StatusBadge>
                <span>{{ t(d.unread_pages.length === 1 ? 'docs.unread.pages.one' : 'docs.unread.pages', { list: ranges(d.unread_pages) }) }}</span>
                <span class="actions"><button class="compact" :disabled="acting" @click="post(d, 'blank-pages', { pages: d.unread_pages })">{{ t(d.unread_pages.length === 1 ? 'docs.unread.blank.one' : 'docs.unread.blank') }}</button><button class="compact" :disabled="acting" @click="post(d, 'process', { scope: 'unread' })">{{ t(d.unread_pages.length === 1 ? 'docs.unread.retry.one' : 'docs.unread.retry') }}</button></span>
              </div>
              <span v-if="d.excluded_pages.length">{{ t('docs.excluded', { list: ranges(d.excluded_pages) }) }}</span>
            </td>
            <td :data-label="t('docs.uploaded')">{{ day(d.created_at) }}<br><AccountLabel :account="d.uploaded_by" /></td>
            <td class="tools">
              <button v-if="canContinue(d)" class="compact" :disabled="acting" :aria-label="`${t('docs.continue')}: ${d.name}`" @click="post(d, 'process', { scope: 'continue' })">{{ t('docs.continue') }}</button>
              <div class="more" @keydown.esc="menu = undefined">
                <button class="compact" :aria-expanded="menu === d.id" :aria-label="t('docs.more.of', { name: d.name })" @click="menu = menu === d.id ? undefined : d.id">{{ t('docs.more') }}</button>
                <ul v-if="menu === d.id">
                  <li><button @click="menu = undefined; details!.edit(d)">{{ t('docs.edit') }}</button></li>
                  <li><button @click="menu = undefined; details!.history(d)">{{ t('docs.history') }}</button></li>
                  <li v-if="d.status !== 'rejected'"><button :disabled="working(d)" @click="post(d, 'process', { scope: 'inspect' })">{{ t('docs.inspect') }}</button></li>
                  <li v-if="d.status !== 'rejected'"><button :disabled="working(d)" @click="readAgain(d)">{{ t('docs.read') }}</button></li>
                  <li v-if="d.status !== 'rejected'"><button @click="patch(d, { superseded: !d.superseded_at })">{{ t(d.superseded_at ? 'docs.unsupersede' : 'docs.supersede') }}</button></li>
                  <li class="last"><button class="danger" :disabled="working(d)" @click="remove(d)">{{ t('docs.delete') }}</button></li>
                </ul>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
  <ConfirmDialog ref="confirm" />
  <DocumentsDetailsDialog ref="details" @save="patch" />
</template>

<style scoped>
.page { display: grid; gap: var(--s5); }
.review { display: grid; gap: var(--s3); }
.table { overflow: visible; }
td { font-size: .95rem; }
td > span:not(.badge) { display: block; }
.name { min-width: 13rem; overflow-wrap: anywhere; }
.name > div { display: grid; gap: 6px; }
.name strong { font-size: 1rem; }
.status { min-width: 14rem; max-width: 24rem; }
.status > * + *, .unread > * + * { margin-top: 6px; }
.unread { display: grid; justify-items: start; }
progress { display: block; width: 10rem; accent-color: var(--accent); }
.tools { white-space: nowrap; }
.tools > button { margin-right: var(--s2); }
.more { position: relative; display: inline-block; }
.more ul { position: absolute; right: 0; z-index: 5; min-width: 15rem; margin-top: 4px; padding: var(--s1); list-style: none; background: var(--raised); border: 1px solid var(--line-control); border-radius: var(--radius-control); box-shadow: var(--shadow-raised); }
.more li button { width: 100%; justify-content: flex-start; min-height: 42px; padding: 0 var(--s3); font-weight: 550; border-color: transparent; background: none; }
.more .last { margin-top: var(--s1); padding-top: var(--s1); border-top: 1px solid var(--line); }
@media (max-width: 56rem) { .name { min-width: 0; } .status { max-width: none; } .more ul { right: auto; left: 0; } }
</style>
