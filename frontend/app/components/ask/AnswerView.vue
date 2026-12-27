<script setup lang="ts">
import type { Answer, Citation } from '~/types/api'

const props = defineProps<{ reply: Answer; id: string }>()
defineEmits<{ compare: [names: Answer['separate']]; rephrase: [] }>()
const { t } = useLanguage()
const open = ref<number>() // the citation whose passage is shown
const panel = useTemplateRef<HTMLElement>('panel')
let opener: HTMLElement | null = null
const shown = computed(() => props.reply.citations.find((c) => c.number === open.value))

function pageText(c: Citation) {
  return c.printed_page === null || c.printed_page === c.pdf_page
    ? t('ask.page.pdf', { pdf: c.pdf_page })
    : t('ask.page.printed', { printed: c.printed_page, pdf: c.pdf_page })
}
const about = (d: { issuer: string | null; version: string | null }) =>
  [d.issuer, d.version && t('ask.version', { v: d.version })].filter(Boolean).join(', ')

async function show(number: number, event: Event) {
  opener = event.currentTarget as HTMLElement
  if (open.value === number) return hide()
  open.value = number
  await nextTick()
  panel.value?.focus()
}
/** Closes the passage and returns the keyboard to where it was. */
function hide() {
  open.value = undefined
  opener?.focus()
}
/** Splits a passage into plain and highlighted parts. Vue escapes both, so text from a PDF cannot become markup. */
function parts(passage: Citation['passages'][number]) {
  const result: { text: string; marked: boolean }[] = []
  let at = 0
  for (const [start, end] of passage.highlights) {
    result.push({ text: passage.text.slice(at, start), marked: false }, { text: passage.text.slice(start, end), marked: true })
    at = end
  }
  result.push({ text: passage.text.slice(at), marked: false })
  return result.map((p) => ({ ...p, text: p.text.replace(/([^\n.:;!?])\n(?=[^\n•\-\d])/g, '$1 ') })) // join lines that a column broke
}
</script>

<template>
  <div class="answer" :class="{ split: shown }">
    <div class="main">
      <p v-if="reply.message" class="notice" :class="{ warn: reply.status === 'not_found' }" :lang="reply.language">{{ reply.message }}</p>
      <template v-if="reply.statements.length">
        <p v-if="!reply.verified" class="notice warn">{{ t('ask.unverified') }}</p>
        <div :lang="reply.language" class="text">
          <p v-if="reply.intro">{{ reply.intro }}</p>
          <component :is="reply.statements.length > 1 ? 'ol' : 'div'" class="statements">
            <component :is="reply.statements.length > 1 ? 'li' : 'p'" v-for="(s, i) in reply.statements" :key="i">
              {{ s.text }}
              <button v-for="n in s.citations" :key="n" class="cite" :aria-expanded="open === n" :aria-controls="`${id}-passage`" :aria-label="t('ask.source.n', { n })" @click="show(n, $event)">{{ n }}</button>
            </component>
          </component>
        </div>
        <div v-if="reply.not_covered.length" class="notice warn">
          <p><strong>{{ t('ask.missing') }}</strong> {{ reply.not_covered.join('; ') }}.</p>
          <p>{{ t('ask.missing.note') }}</p>
        </div>
        <div v-if="reply.separate.length" class="notice">
          <p>{{ t('ask.separate', { names: reply.separate.map((d) => d.name).join('; ') }) }}</p>
          <div><button class="compact" @click="$emit('compare', reply.separate)">{{ t('ask.compare') }}</button></div>
        </div>
        <section>
          <h3>{{ t('ask.sources') }}</h3>
          <ol class="sources">
            <li v-for="c in reply.citations" :key="c.number" :class="{ current: open === c.number }">
              <span class="badge" aria-hidden="true">{{ c.number }}</span>
              <div>
                <strong>{{ c.document }}</strong>
                <span>{{ pageText(c) }}</span>
                <span v-if="about(c)" class="hint">{{ about(c) }}</span>
              </div>
              <button class="quiet compact" :aria-expanded="open === c.number" :aria-controls="`${id}-passage`" :aria-label="`${t(open === c.number ? 'ask.hide' : 'ask.show')}, ${t('ask.source.n', { n: c.number })}`" @click="show(c.number, $event)">{{ t(open === c.number ? 'ask.hide' : 'ask.show') }}</button>
            </li>
          </ol>
        </section>
        <p class="hint">{{ t('ai.notice') }}</p>
      </template>
      <div v-if="reply.status === 'not_found'" class="actions"><button class="compact" @click="$emit('rephrase')">{{ t('ask.rephrase') }}</button><OfficerLink /></div>
      <details v-if="reply.searched.length">
        <summary>{{ t('ask.searched', { n: reply.searched.length }) }}</summary>
        <ul><li v-for="d in reply.searched" :key="d.id">{{ d.name }}<span v-if="about(d)" class="hint"> ({{ about(d) }})</span></li></ul>
      </details>
      <ResultFeedback v-if="reply.status !== 'refused'" :reference="reply.reference" />
    </div>

    <aside v-if="shown" :id="`${id}-passage`" ref="panel" tabindex="-1" class="evidence" :aria-label="`${t('ask.passage')}, ${t('ask.source.n', { n: shown.number })}`" @keydown.esc="hide">
      <header>
        <div><h3>{{ shown.document }}</h3><p>{{ pageText(shown) }}</p></div>
        <button class="icon" :aria-label="t('ask.hide')" @click="hide"><AppIcon name="close" /></button>
      </header>
      <p class="hint">{{ t('ask.highlight') }}</p>
      <!-- eslint-disable-next-line vue/no-v-for-template-key -->
      <blockquote v-for="(p, i) in shown.passages" :key="i"><template v-for="(part, j) in parts(p)" :key="j"><mark v-if="part.marked">{{ part.text }}</mark><template v-else>{{ part.text }}</template></template></blockquote>
      <a class="button compact" :href="`/api/documents/${shown.document_id}/file#page=${shown.pdf_page}`" target="_blank" rel="noopener">{{ t('ask.open', { n: shown.pdf_page }) }} <AppIcon name="external" :size="16" /></a>
    </aside>
  </div>
</template>

<style scoped>
.answer { display: grid; gap: var(--s5) var(--s6); align-items: start; }
@media (min-width: 80rem) { .split { grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr); } }
.main { display: grid; gap: var(--s4); max-width: 50rem; }
.text { display: grid; gap: var(--s3); font-size: 1.05rem; line-height: 1.7; }
ol.statements { display: grid; gap: var(--s2); padding-left: 1.7rem; }
ol.statements li::marker { font-weight: 700; color: var(--ink-2); }
.cite { display: inline-flex; min-width: 28px; min-height: 28px; margin-left: 4px; padding: 0 6px; font-size: .88rem; font-weight: 750; vertical-align: baseline; color: var(--accent); background: var(--accent-soft); border-color: var(--accent); }
.cite[aria-expanded='true'] { color: var(--on-accent); background: var(--accent); }
section { display: grid; gap: var(--s2); }
.sources { display: grid; padding: 0; list-style: none; }
.sources li { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: var(--s3); padding: var(--s3) 0; border-top: 1px solid var(--line); }
.sources li > div { display: grid; font-size: .95rem; line-height: 1.45; }
.badge { display: grid; place-items: center; width: 28px; height: 28px; font-size: .88rem; font-weight: 750; color: var(--accent); background: var(--accent-soft); border-radius: var(--radius-control); }
.current .badge { color: var(--on-accent); background: var(--accent); }
summary { width: fit-content; min-height: 28px; font-weight: 600; color: var(--accent); cursor: pointer; }
details ul { padding: var(--s2) 0 0 1.3rem; }
.evidence { position: sticky; top: var(--s4); display: grid; gap: var(--s3); justify-items: start; max-height: calc(100dvh - 2 * var(--s4)); padding: var(--s5); overflow-y: auto; background: var(--surface); border: 1px solid var(--accent); border-radius: var(--radius-panel); }
.evidence header { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--s4); width: 100%; }
blockquote { width: 100%; margin: 0; padding: var(--s4); line-height: 1.75; white-space: pre-line; overflow-wrap: anywhere; background: var(--sunken); border-radius: var(--radius-control); }
@media (max-width: 40rem) { .sources li { grid-template-columns: auto minmax(0, 1fr); } .sources button { grid-column: 2; justify-self: start; } .evidence { padding: var(--s4); } }
</style>
