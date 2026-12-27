<script setup lang="ts">
import type { Answer, DocumentRef } from '~/types/api'

definePageMeta({ chat: true })
const { lang, t } = useLanguage()
useHead({ title: () => t('ask.title') })
const { turns, busy, slow, send, stop, retry, clear } = useRequests<{ question: string; document_ids?: number[] }, Answer>('questions', '/api/questions')
const failureText = useFailureText()
useThread(turns)
const question = ref('')
const form = useTemplateRef('form')
const scope = useTemplateRef<HTMLDetailsElement>('scope')
const documents = ref<DocumentRef[]>()
const chosen = ref<number[]>([])
const comparisons = ref<Record<number, { document: DocumentRef; reply?: Answer; failure?: ReturnType<typeof failureOf> }[]>>({})

const examples = computed(() => lang.value === 'ms'
  ? ['Apakah prinsip AI yang bertanggungjawab untuk sektor awam?', 'Apakah sasaran Rangka Tindakan Ekonomi Digital Malaysia?', 'Siapakah aktor AI dan apakah tanggungjawab mereka?']
  : ['What are the key responsible AI principles?', 'What are the targets of the Malaysia Digital Economy Blueprint?', 'Who are the AI actors and what are they responsible for?'])
const waiting = (sent: { document_ids?: number[] }) => {
  const n = sent.document_ids?.length ?? documents.value?.length ?? 0
  return [n === 1 ? t('ask.busy.search.one') : t('ask.busy.search', { n }), t('ask.busy.check')]
}

onMounted(async () => {
  documents.value = await $fetch<DocumentRef[]>('/api/documents/searchable').catch(() => undefined)
  chosen.value = documents.value?.map((d) => d.id) ?? []
})
function ask(text = question.value) {
  const asked = text.trim()
  const some = documents.value && chosen.value.length > 0 && chosen.value.length < documents.value.length
  send(asked, { question: asked, ...(some ? { document_ids: [...chosen.value] } : {}) })
  question.value = ''
  if (scope.value) scope.value.open = false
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
  question.value = ''
  form.value?.focus()
}
</script>

<template>
  <div class="conversation">
    <ChatHeader :lead="t('ask.h1')" :accent="t('ask.h1.accent')" :description="t('ask.text')" :started="turns.length > 0" @restart="clearAll" />

    <div class="thread" role="log" aria-live="polite" :aria-label="t('chat.log')">
      <ChatMessage from="assistant">
        <p>{{ t('ask.hello') }}</p>
        <ul v-if="!turns.length" class="suggestions"><li v-for="e in examples" :key="e"><button class="compact" @click="ask(e)">{{ e }}</button></li></ul>
        <p v-if="documents?.length === 0" class="notice warn">{{ t('ask.documents.none') }}</p>
      </ChatMessage>

      <template v-for="turn in turns" :key="turn.id">
        <ChatMessage :id="`turn-${turn.id}`" from="user"><p>{{ turn.text }}</p></ChatMessage>
        <ChatMessage :id="`reply-${turn.id}`" from="assistant" :busy="!turn.reply && !turn.failure" :wide="Boolean(turn.reply?.citations.length)" :reply="turn.reply?.language">
          <ChatWaiting v-if="!turn.reply && !turn.failure" :steps="waiting(turn.sent)" :slow="slow" @stop="stop" />
          <template v-else-if="turn.failure">
            <p>{{ failureText(turn.failure) }}</p>
            <div class="actions"><button class="compact" :disabled="busy" @click="retry(turn.id)">{{ t('try.again') }}</button></div>
          </template>
          <template v-else-if="turn.reply">
            <AskAnswerView :id="`answer-${turn.id}`" :reply="turn.reply" @compare="compare(turn.id, turn.text, turn.reply, $event)" @rephrase="rephrase(turn.text)" />
            <AskComparison v-if="comparisons[turn.id]" :id="`compare-${turn.id}`" :sides="comparisons[turn.id]!" @rephrase="rephrase(turn.text)" />
          </template>
        </ChatMessage>
      </template>
    </div>

    <ChatComposer id="question" ref="form" v-model="question" :label="t('ask.label')" :placeholder="t('ask.placeholder')" :busy="busy" :min="3" @submit="ask()" @stop="stop">
      <div class="scope">
        <details v-if="documents?.length" ref="scope" @keydown.esc="scope!.open = false">
          <summary>{{ t('ask.documents') }}: {{ chosen.length === documents.length ? t('ask.documents.all', { n: documents.length }) : t('ask.documents.some', { n: chosen.length, total: documents.length }) }}</summary>
          <fieldset>
            <legend class="sr">{{ t('ask.documents') }}</legend>
            <label v-for="d in documents" :key="d.id" class="choice"><input v-model="chosen" type="checkbox" :value="d.id" :disabled="chosen.length === 1 && chosen[0] === d.id"><span>{{ d.name }}<span class="hint"> {{ [d.issuer, d.version].filter(Boolean).join(', ') }}</span></span></label>
          </fieldset>
        </details>
        <span v-if="turns.length" class="hint">{{ t('ask.each') }}</span>
      </div>
    </ChatComposer>
  </div>
</template>

<style scoped>
.scope { position: relative; display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 0 var(--s4); padding: 0 var(--s4) var(--s2); }
summary { width: fit-content; min-height: 28px; font-size: var(--text-small); font-weight: 600; color: var(--accent); cursor: pointer; }
fieldset { position: absolute; bottom: calc(100% - var(--s1)); left: 0; z-index: 6; width: min(34rem, 100%); max-height: 50dvh; padding: var(--s3) var(--s4); overflow-y: auto; background: var(--raised); border: 1px solid var(--line-control); border-radius: var(--radius-panel); box-shadow: var(--shadow-raised); }
</style>
