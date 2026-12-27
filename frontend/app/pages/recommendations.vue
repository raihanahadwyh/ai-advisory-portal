<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'
import type { Needs, Recommendation } from '~/types/api'

definePageMeta({ layout: false })
interface Need { need: string; clarification_of?: string; category?: string }

const { lang, t } = useLanguage()
useHead({ title: () => t('find.title') })
const { user } = useAuth()
const { turns, busy, slow, send, stop, retry, clear } = useRequests<Need, Recommendation>('solutions', '/api/recommendations')
const failureText = useFailureText()
const text = ref('')
const answer = ref('') // the reply to the clarifying question
const form = useTemplateRef('form')
const replyForm = useTemplateRef('replyForm')
const changing = ref(false)
const changeFailure = ref<Failure>()

const examples = computed(() => lang.value === 'ms'
  ? ['Orang ramai beratur terlalu lama di kaunter kami. Kami mahu sistem giliran dengan makluman SMS.', 'Kami mahu mendigitalkan dan mencari rekod kerajaan yang lama.', 'Hospital kami memerlukan robot untuk menghantar ubat ke wad di tiga tingkat.']
  : ['People queue too long at our counter. We want a queue system with SMS alerts.', 'We want to digitise and search old government records.', 'Our hospital needs a robot to deliver medicine across 3 floors.'])
const last = computed(() => turns.value.at(-1))
const announcement = computed(() => (last.value?.reply ? last.value.reply.message ?? t(`outcome.${last.value.reply.status}`) : ''))

function ask(words = text.value) {
  send(words.trim(), { need: words.trim() })
  text.value = ''
}
function reply(words: string, category?: string) {
  const parent = last.value!.reply!.reference
  send(words.trim(), { need: words.trim(), clarification_of: parent, category })
  answer.value = ''
}
/** Rules only, no AI: the backend checks the corrected requirements again. */
async function change(needs: Needs) {
  const turn = last.value!
  changing.value = true
  changeFailure.value = undefined
  try {
    turn.reply = await $fetch<Recommendation>(`/api/recommendations/${turn.reply!.reference}/requirements`, { method: 'POST', body: { needs } })
  } catch (e) {
    changeFailure.value = failureOf(e)
  } finally {
    changing.value = false
  }
}
async function startAgain(keep = '') {
  clear()
  text.value = keep
  await nextTick()
  form.value?.focus()
}
</script>

<template>
  <NuxtLayout :name="user ? 'default' : 'public'">
    <PageHeader :title="t('find.title')" :description="turns.length ? undefined : t('find.text')">
      <button v-if="turns.length" class="compact no-print" @click="startAgain()">{{ t('find.again') }}</button>
    </PageHeader>

    <div v-if="!turns.length" class="panel start">
      <RequestForm id="need" ref="form" v-model="text" :label="t('find.label')" :placeholder="t('find.placeholder')" :action="t('find.go')" :busy="busy" :min="2" :rows="4" @submit="ask()" />
      <div class="examples">
        <p class="hint">{{ t('ask.examples') }}</p>
        <ul><li v-for="e in examples" :key="e"><button class="compact" @click="ask(e)">{{ e }}</button></li></ul>
      </div>
    </div>

    <p class="sr" role="status">{{ announcement }}</p>
    <div class="turns">
      <template v-for="turn in turns" :key="turn.id">
        <p v-if="!turn.reply?.needs" class="said"><span class="hint">{{ t(turn.sent.clarification_of ? 'find.reply' : 'find.request') }}:</span> {{ turn.text }}</p>

        <div v-if="!turn.reply && !turn.failure" class="waiting">
          <WaitingLine :slow="slow">{{ t('find.busy') }}</WaitingLine>
          <button class="compact" @click="stop"><AppIcon name="stop" :size="18" />{{ t('stop') }}</button>
        </div>
        <div v-else-if="turn.failure" class="notice" :class="turn.failure.code === 'stopped' ? '' : 'bad'" role="alert">
          <p>{{ failureText(turn.failure) }}</p>
          <div class="actions"><button class="compact" :disabled="busy" @click="retry(turn.id)">{{ t('try.again') }}</button><button class="compact" @click="startAgain(turn.text)">{{ t('ask.rephrase') }}</button></div>
        </div>

        <!-- One short question, then a result. The answer stays with the original request. -->
        <div v-else-if="turn.reply!.quick_replies.length" class="panel clarify" :lang="turn.reply!.language">
          <h2>{{ turn.reply!.message }}</h2>
          <template v-if="turn === last && turn.reply!.status === 'clarifying'">
            <div class="actions">
              <button v-for="q in turn.reply!.quick_replies" :key="q.key" class="compact" @click="reply(q.label, q.key)">{{ q.label }}</button>
              <button class="compact" @click="replyForm![0]?.focus()">{{ t('find.other') }}</button>
            </div>
            <RequestForm :id="`reply-${turn.id}`" ref="replyForm" v-model="answer" :label="t('find.reply')" :action="t('send')" :busy="busy" :min="2" :rows="2" @submit="reply(answer)" @stop="stop" />
          </template>
          <div v-else-if="turn === last" class="actions"><button @click="startAgain()">{{ t('find.again') }}</button><OfficerLink /></div>
        </div>

        <!-- Declined, or nothing in the catalogue for this purpose -->
        <div v-else-if="!turn.reply!.needs" class="notice" :class="{ warn: turn.reply!.status === 'no_match' }">
          <p :lang="turn.reply!.language">{{ turn.reply!.message }}</p>
          <div class="actions"><button class="compact" @click="startAgain(turn.text)">{{ t('ask.rephrase') }}</button><OfficerLink /></div>
        </div>

        <template v-else>
          <FindRequirementReview :reply="turn.reply!" :busy="changing" @change="change" />
          <p v-if="changeFailure" class="notice bad" role="alert">{{ failureText(changeFailure) }}</p>
          <FindResultView :reply="turn.reply!" :busy="changing" @change="change" @again="startAgain()" />
        </template>
      </template>
    </div>
  </NuxtLayout>
</template>

<style scoped>
.start { display: grid; gap: var(--s5); }
.examples { display: grid; gap: var(--s2); }
.examples ul { display: grid; gap: var(--s2); justify-items: start; padding: 0; list-style: none; }
.examples button { min-height: 40px; padding: 8px 14px; font-weight: 550; text-align: left; }
.turns { display: grid; gap: var(--s4); }
.said { font-weight: 600; white-space: pre-line; overflow-wrap: anywhere; }
.said .hint { font-weight: 400; }
.waiting { display: grid; gap: var(--s2); justify-items: start; }
.clarify { display: grid; gap: var(--s4); }
.clarify h2 { font-size: 1.2rem; }
</style>
