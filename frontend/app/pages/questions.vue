<script setup lang="ts">
import type { Answer, DocumentRef } from '~/types/api'

const { lang, t } = useLanguage()
useHead({ title: () => t('ask.title') })
const { turns, busy, slow, send, stop, retry, clear } = useRequests<{ question: string; document_ids?: number[] }, Answer>('questions', '/api/questions')
const failureText = useFailureText()
const question = ref('')
const form = useTemplateRef('form')
const documents = ref<DocumentRef[]>()
const chosen = ref<number[]>([])
const comparisons = ref<Record<number, { document: DocumentRef; reply?: Answer; failure?: ReturnType<typeof failureOf> }[]>>({})

const examples = computed(() => lang.value === 'ms'
  ? ['Apakah prinsip AI yang bertanggungjawab untuk sektor awam?', 'Apakah sasaran Rangka Tindakan Ekonomi Digital Malaysia?', 'Siapakah aktor AI dan apakah tanggungjawab mereka?']
  : ['What are the key responsible AI principles?', 'What are the targets of the Malaysia Digital Economy Blueprint?', 'Who are the AI actors and what are they responsible for?'])
const newestFirst = computed(() => [...turns.value].reverse())
const latest = computed(() => turns.value.at(-1))
const announcement = computed(() => (latest.value?.reply ? t(`outcome.${latest.value.reply.status}`) : ''))

onMounted(async () => {
  documents.value = await $fetch<DocumentRef[]>('/api/documents/searchable').catch(() => undefined)
  chosen.value = documents.value?.map((d) => d.id) ?? []
})
function ask(text = question.value) {
  const asked = text.trim()
  const some = documents.value && chosen.value.length > 0 && chosen.value.length < documents.value.length
  send(asked, { question: asked, ...(some ? { document_ids: [...chosen.value] } : {}) })
  question.value = ''
}
function rephrase(text: string) {
  question.value = text
  form.value?.focus()
}
/** Asks the same question of each document alone, so that two frameworks are never merged. */
async function compare(id: number, text: string, reply: Answer, others: DocumentRef[]) {
  const used = reply.searched.filter((d) => reply.citations.some((c) => c.document_id === d.id))
  comparisons.value[id] = [...used, ...others].slice(0, 3).map((document) => ({ document }))
  for (const side of comparisons.value[id]!) {
    try {
      side.reply = await $fetch<Answer>('/api/questions', { method: 'POST', body: { question: text, document_ids: [side.document.id] } })
    } catch (e) {
      side.failure = failureOf(e)
    }
  }
}
function clearAll() {
  clear()
  comparisons.value = {}
  form.value?.focus()
}
</script>

<template>
  <PageHeader :title="t('ask.title')" :description="t('ask.text')">
    <button v-if="turns.length" class="compact" @click="clearAll">{{ t('ask.again') }}</button>
  </PageHeader>

  <div class="panel start">
    <RequestForm id="question" ref="form" v-model="question" :label="t('ask.label')" :placeholder="t('ask.placeholder')" :action="t('send')" :busy="busy" :min="3" @submit="ask()" @stop="stop" />
    <details v-if="documents?.length" class="scope">
      <summary>{{ t('ask.documents') }}: {{ chosen.length === documents.length ? t('ask.documents.all', { n: documents.length }) : t('ask.documents.some', { n: chosen.length, total: documents.length }) }}</summary>
      <fieldset>
        <legend class="sr">{{ t('ask.documents') }}</legend>
        <label v-for="d in documents" :key="d.id" class="choice"><input v-model="chosen" type="checkbox" :value="d.id" :disabled="chosen.length === 1 && chosen[0] === d.id"><span>{{ d.name }}<span class="hint"> {{ [d.issuer, d.version].filter(Boolean).join(', ') }}<template v-if="d.restricted">, {{ t('ask.restricted') }}</template></span></span></label>
      </fieldset>
    </details>
    <p v-else-if="documents" class="notice warn">{{ t('ask.documents.none') }}</p>
    <div v-if="!turns.length" class="examples">
      <p class="hint">{{ t('ask.examples') }}</p>
      <ul><li v-for="e in examples" :key="e"><button class="compact" @click="ask(e)">{{ e }}</button></li></ul>
    </div>
  </div>

  <p class="sr" role="status">{{ announcement }}</p>
  <article v-for="turn in newestFirst" :key="turn.id" class="turn">
    <h2>{{ turn.text }}</h2>
    <WaitingLine v-if="!turn.reply && !turn.failure" :slow="slow">{{ t('ask.busy') }}</WaitingLine>
    <div v-else-if="turn.failure" class="notice" :class="turn.failure.code === 'stopped' ? '' : 'bad'" role="alert">
      <p>{{ failureText(turn.failure) }}</p>
      <div><button class="compact" :disabled="busy" @click="retry(turn.id)">{{ t('try.again') }}</button></div>
    </div>
    <template v-else-if="turn.reply">
      <AskAnswerView :id="`answer-${turn.id}`" :reply="turn.reply" @compare="compare(turn.id, turn.text, turn.reply, $event)" @rephrase="rephrase(turn.text)" />
      <section v-if="comparisons[turn.id]" class="compare" :aria-label="t('ask.compare.title')">
        <h3>{{ t('ask.compare.title') }}</h3>
        <div v-for="side in comparisons[turn.id]" :key="side.document.id" class="panel">
          <h4>{{ side.document.name }}</h4>
          <AskAnswerView v-if="side.reply" :id="`compare-${turn.id}-${side.document.id}`" :reply="{ ...side.reply, separate: [], searched: [] }" @rephrase="rephrase(turn.text)" />
          <p v-else-if="side.failure" class="notice bad" role="alert">{{ failureText(side.failure) }}</p>
          <LoadingLine v-else>{{ t('ask.busy') }}</LoadingLine>
        </div>
      </section>
    </template>
  </article>
</template>

<style scoped>
.start { display: grid; gap: var(--s4); }
.scope { padding-top: var(--s3); border-top: 1px solid var(--line); }
summary { width: fit-content; min-height: 28px; font-weight: 600; color: var(--accent); cursor: pointer; }
.examples { display: grid; gap: var(--s2); }
.examples ul { display: flex; flex-wrap: wrap; gap: var(--s2); padding: 0; list-style: none; }
.examples button { min-height: 40px; padding: 8px 14px; font-weight: 550; text-align: left; }
.turn { display: grid; gap: var(--s4); margin-top: var(--s6); padding-top: var(--s5); border-top: 1px solid var(--line); }
.turn > h2 { max-width: 50rem; white-space: pre-line; overflow-wrap: anywhere; }
.compare { display: grid; gap: var(--s4); }
.compare .panel { display: grid; gap: var(--s4); }
</style>
