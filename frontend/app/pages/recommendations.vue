<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'
import type { Needs, Recommendation } from '~/types/api'

interface Need { need: string; clarification_of?: string; category?: string }

definePageMeta({ chat: true })
const { lang, t } = useLanguage()
useHead({ title: () => t('find.title') })
const { turns, busy, slow, send, stop, retry, clear } = useRequests<Need, Recommendation>('solutions', '/api/recommendations')
const failureText = useFailureText()
useThread(turns)
const text = ref('')
const form = useTemplateRef('form')
const changing = ref(false)
const changeFailure = ref<{ id: number; failure: Failure }>()
const printing = ref<number>() // only this result is printed

const examples = computed(() => lang.value === 'ms'
  ? ['Orang ramai beratur terlalu lama di kaunter kami. Kami mahu sistem giliran dengan makluman SMS.', 'Kami mahu mendigitalkan dan mencari rekod kerajaan yang lama.', 'Hospital kami memerlukan robot untuk menghantar ubat ke wad di tiga tingkat.']
  : ['People queue too long at our counter. We want a queue system with SMS alerts.', 'We want to digitise and search old government records.', 'Our hospital needs a robot to deliver medicine across 3 floors.'])
const last = computed(() => turns.value.at(-1))
/** The question that the next message answers, if there is one. */
const question = computed(() => (last.value?.reply?.status === 'clarifying' ? last.value.reply : undefined))
/** The first message, for a reply. It is also kept when sending the reply failed. */
const first = computed(() => question.value?.reference ?? (last.value?.failure ? last.value.sent.clarification_of : undefined))

/** A reply to the clarifying question is joined to the first message by the backend. Anything else is a new need. */
function ask(words = text.value, category?: string) {
  const need = words.trim()
  send(need, first.value ? { need, clarification_of: first.value, category } : { need })
  text.value = ''
}
/** Rules only, no AI: the backend checks the corrected requirements again. */
async function change(id: number, needs: Needs) {
  const turn = turns.value.find((x) => x.id === id)!
  changing.value = true
  changeFailure.value = undefined
  try {
    turn.reply = await $fetch<Recommendation>(`/api/recommendations/${turn.reply!.reference}/requirements`, { method: 'POST', body: { needs } })
  } catch (e) {
    changeFailure.value = { id, failure: failureOf(e) }
  } finally {
    changing.value = false
  }
}
function rephrase(words: string) {
  text.value = words
  form.value?.focus()
}
function restart() {
  clear()
  rephrase('')
}
async function print(id: number) {
  printing.value = id
  await nextTick()
  window.print()
  printing.value = undefined
}
</script>

<template>
  <div class="conversation">
    <ChatHeader :lead="t('find.h1')" :accent="t('find.h1.accent')" :description="t('find.text')" :started="turns.length > 0" @restart="restart" />

    <div class="thread" role="log" aria-live="polite" :aria-label="t('chat.log')">
      <ChatMessage from="assistant" class="no-print">
        <p>{{ t('find.hello') }}</p>
        <ul v-if="!turns.length" class="suggestions"><li v-for="e in examples" :key="e"><button class="compact" @click="ask(e)">{{ e }}</button></li></ul>
      </ChatMessage>

      <div v-for="turn in turns" :key="turn.id" class="thread" :class="{ 'no-print': printing !== undefined && printing !== turn.id }">
        <ChatMessage :id="`turn-${turn.id}`" from="user"><p>{{ turn.text }}</p></ChatMessage>
        <ChatMessage :id="`reply-${turn.id}`" from="assistant" :busy="!turn.reply && !turn.failure" :wide="Boolean(turn.reply?.products.length)" :reply="turn.reply?.language">
          <ChatWaiting v-if="!turn.reply && !turn.failure" :steps="[t('find.busy')]" :slow="slow" @stop="stop" />
          <template v-else-if="turn.failure">
            <p>{{ failureText(turn.failure) }}</p>
            <div class="actions"><button class="compact" :disabled="busy" @click="retry(turn.id)">{{ t('try.again') }}</button></div>
          </template>
          <template v-else-if="turn.reply!.products.length">
            <FindResultView :reply="turn.reply!" :busy="changing" @change="change(turn.id, $event)" @print="print(turn.id)" />
            <p v-if="changeFailure?.id === turn.id" class="notice bad" role="alert">{{ failureText(changeFailure.failure) }}</p>
          </template>
          <template v-else>
            <p>{{ turn.reply!.message }}</p>
            <!-- One short question. The next message, or one of these buttons, answers it. -->
            <div v-if="turn === last && question" class="actions">
              <button v-for="q in question.quick_replies" :key="q.key" class="compact" @click="ask(q.label, q.key)">{{ q.label }}</button>
            </div>
            <FindRephrase v-else-if="turn.reply!.status === 'refused'" @rephrase="rephrase(turn.text)" />
          </template>
        </ChatMessage>
      </div>
    </div>

    <ChatComposer id="need" ref="form" v-model="text" :label="t(first ? 'find.reply' : 'find.label')" :placeholder="t(first ? 'find.reply' : 'find.placeholder')" :busy="busy" :min="2" @submit="ask()" @stop="stop" />
  </div>
</template>
