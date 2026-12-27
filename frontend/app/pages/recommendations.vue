<script setup lang="ts">
import type { Product, Recommendation } from '~/types/api'

useHead({ title: 'Find a solution | AI Advisory Portal' })
interface Need { need: string; clarification_of?: number }
const LIMIT = 1000 // the API accepts this many characters
const { turns, busy, send, retry, restart } = useConversation<Need, Recommendation>('solutions', '/api/recommendations')
const text = ref('')
const refining = ref('') // the request being added to
const views = ref<Record<number, 'all' | 'differences' | undefined>>({}) // which comparison is open, for each turn
const composer = useTemplateRef('composer')
const details = useTemplateRef('details')

const examples = [
  { lang: 'en', text: 'Our hospital needs a robot to deliver medicine across 3 floors.' },
  { lang: 'en', text: 'We want to digitise and search old government records.' },
  { lang: 'ms', text: 'Kami perlukan robot untuk rondaan malam di dalam bangunan pejabat.' },
]

/** Everything said for one request. A clarified request includes the first message, as the backend does. */
function fullRequest(index: number): string {
  const turn = turns.value[index]!
  const before = turn.sent.clarification_of ? turns.value.findLastIndex((t, i) => i < index && t.reply?.clarification_id === turn.sent.clarification_of) : -1
  return before >= 0 ? `${fullRequest(before)}\n${turn.sent.need}` : turn.sent.need
}
function submit(words = text.value) {
  const said = words.trim()
  const last = turns.value.at(-1)?.reply
  if (refining.value) send(said, { need: `${refining.value}\n${said}` })
  else if (last?.status === 'clarifying' && last.clarification_id) send(said, { need: said, clarification_of: last.clarification_id })
  else send(said, { need: said })
  text.value = ''
  refining.value = ''
}
function refine(index: number) {
  refining.value = fullRequest(index)
  composer.value?.focus()
}
function startAgain() {
  restart()
  views.value = {}
  refining.value = ''
  composer.value?.focus()
}
const groups = (reply: Recommendation) => [
  { partial: false, from: 1, products: reply.exact },
  { partial: true, from: reply.exact.length + 1, products: reply.partial },
].filter((g) => g.products.length)
const ranked = (reply: Recommendation) => groups(reply).flatMap((g) => g.products.map((product: Product) => ({ product, partial: g.partial })))
const ms = (reply: Recommendation) => reply.language === 'ms'
</script>

<template>
  <div class="chat">
    <ChatHeader title="Find a solution" description="Describe what you need. The portal compares it with the product catalogue, and fixed rules decide which products match." shape="robot" :count="3200" :started="turns.length > 0" @restart="startAgain">
      Let's find the <span class="serif">right solution.</span>
    </ChatHeader>

    <div class="thread" role="log" aria-label="Conversation">
      <ChatMessage from="assistant" name="AI Solution Advisor">
        <p>Hello! I'm your AI Solution Advisor.</p>
        <p>Tell me about the challenge you're trying to solve, your objectives and any requirements or constraints. You can write in Bahasa Melayu or English.</p>
        <p>I'll help identify suitable AI technologies and explain how they match your needs.</p>
        <ul v-if="!turns.length" class="suggestions">
          <li v-for="e in examples" :key="e.text"><button :lang="e.lang" @click="submit(e.text)">{{ e.text }}</button></li>
        </ul>
      </ChatMessage>

      <template v-for="(turn, index) in turns" :key="turn.id">
        <ChatMessage :id="`turn-${turn.id}`" from="user">{{ turn.text }}</ChatMessage>

        <ChatMessage v-if="turn.error" from="assistant" name="AI Solution Advisor">
          <p class="notice bad">{{ turn.error }}</p>
          <div><button class="compact" :disabled="busy" @click="retry(turn.id)">Try again</button></div>
        </ChatMessage>
        <ChatMessage v-else-if="!turn.reply" from="assistant" name="AI Solution Advisor" busy>
          <LoadingLine>Comparing your need with the catalogue…</LoadingLine>
        </ChatMessage>
        <ChatMessage v-else-if="turn.reply.status !== 'recommended'" from="assistant" name="AI Solution Advisor">
          <p :lang="turn.reply.language" :class="{ notice: turn.reply.status !== 'clarifying' }">{{ turn.reply.message }}</p>
        </ChatMessage>

        <ChatMessage v-else from="assistant" name="AI Solution Advisor" wide>
          <div class="results" :lang="turn.reply.language">
            <div class="understood">
              <h2 class="label">{{ ms(turn.reply) ? 'Keperluan yang difahami' : 'What I understood' }}</h2>
              <ul><li v-for="line in turn.reply.understood" :key="line">{{ line }}</li></ul>
            </div>
            <div class="intro">
              <h2>{{ ms(turn.reply) ? 'Penyelesaian untuk keperluan anda' : 'Solutions selected for your needs' }}</h2>
              <p class="muted">{{ ms(turn.reply) ? 'Berikut ialah teknologi yang paling hampir dengan keperluan yang anda berikan.' : 'Here are the technologies that best align with the requirements you provided.' }}</p>
              <p v-if="turn.reply.message" class="notice">{{ turn.reply.message }}</p>
            </div>
            <div class="cards">
              <section v-for="g in groups(turn.reply)" :key="String(g.partial)" :style="{ '--span': g.products.length }">
                <h3 class="group">{{ g.partial ? (ms(turn.reply) ? 'Hampir sesuai, dengan kekurangan' : 'Close, with gaps') : ms(turn.reply) ? 'Memenuhi semua keperluan' : 'Meets every requirement' }}</h3>
                <SolutionCard v-for="(p, i) in g.products" :key="p.id" :product="p" :partial="g.partial" :position="g.from + i" :language="turn.reply.language" :style="{ animationDelay: `${(g.from + i - 1) * 110}ms` }" @details="details!.open(p)" />
              </section>
            </div>
            <p class="hint">{{
              ms(turn.reply)
                ? 'Padanan ini berdasarkan katalog sahaja. Gambar menunjukkan jenis produk, bukan produk sebenar. Penilaian tapak dan keselamatan oleh pihak yang bertauliah masih diperlukan.'
                : 'These matches use catalogue data only. Pictures show the type of product, not the product itself. A site and safety assessment by qualified people is still needed.'
            }}</p>
            <div class="follow">
              <p>{{ ms(turn.reply) ? 'Mahu memperincikan keperluan anda atau meneliti penyelesaian ini?' : 'Would you like to refine your requirements or explore one of these solutions further?' }}</p>
              <div>
                <button class="compact" :disabled="busy || fullRequest(index).length > LIMIT - 20" @click="refine(index)">{{ ms(turn.reply) ? 'Perincikan keperluan saya' : 'Refine my requirements' }}</button>
                <template v-if="ranked(turn.reply).length > 1">
                  <button class="compact" :aria-pressed="views[turn.id] === 'all'" @click="views[turn.id] = views[turn.id] === 'all' ? undefined : 'all'">{{ ms(turn.reply) ? 'Bandingkan penyelesaian ini' : 'Compare these solutions' }}</button>
                  <button class="compact" :aria-pressed="views[turn.id] === 'differences'" @click="views[turn.id] = views[turn.id] === 'differences' ? undefined : 'differences'">{{ ms(turn.reply) ? 'Terangkan perbezaannya' : 'Explain the differences' }}</button>
                </template>
              </div>
            </div>
            <div v-if="views[turn.id]" class="comparison" lang="en"><SolutionCompare :products="ranked(turn.reply)" :only="views[turn.id]!" /></div>
          </div>
        </ChatMessage>
      </template>
    </div>

    <ChatComposer ref="composer" v-model="text" label="Describe your need, in Bahasa Melayu or English" :placeholder="refining ? 'Add a detail, such as a budget, a setting or a delivery time' : 'Describe the task, the place and any limits'" :busy="busy" :min="2" :max="refining ? LIMIT - refining.length - 1 : LIMIT" send="Send need" @submit="submit()">
      <p v-if="refining" class="refining"><span>Adding to: {{ refining }}</span><button type="button" class="quiet compact" @click="refining = ''">Cancel</button></p>
    </ChatComposer>
    <SolutionDetails ref="details" />
  </div>
</template>

<style scoped>
.chat { display: flex; flex-direction: column; min-height: calc(100dvh - var(--s7)); margin-bottom: calc(-1 * var(--s8)); }
.thread { display: grid; gap: var(--s6); }
.suggestions { display: flex; flex-wrap: wrap; gap: var(--s2); padding: var(--s2) 0 0; list-style: none; }
.suggestions button { min-height: 40px; padding: 9px 16px; font-weight: 500; font-size: .88rem; text-align: left; color: var(--ink-2); }
.suggestions button:hover { color: var(--ink); border-color: var(--accent); }
.results { display: grid; gap: var(--s5); min-width: 0; }
.understood { display: grid; gap: var(--s2); }
.understood ul { display: flex; flex-wrap: wrap; gap: var(--s2); padding: 0; list-style: none; }
.understood li { padding: 4px 13px; font-size: .86rem; color: var(--ink-2); border: 1px solid var(--line-control); border-radius: var(--radius-pill); }
.intro { display: grid; gap: var(--s2); }
.intro h2 { font-size: 1.6rem; font-weight: 500; letter-spacing: -.03em; }
.intro .notice { margin-top: var(--s2); }
.cards { display: grid; gap: var(--s6) var(--s5); }
.cards section { display: grid; gap: var(--s4) var(--s5); }
.group { padding-bottom: var(--s2); font-size: .9rem; font-weight: 600; color: var(--ink-2); border-bottom: 1px solid var(--line); }
.cards :deep(.card) { grid-row: span 7; }
@media (min-width: 78rem) {
  /* One grid for all cards: the groups sit side by side, and the same part has the same height in each card. */
  .cards { grid-template-columns: repeat(3, minmax(0, 1fr)); grid-template-rows: repeat(8, auto); row-gap: 0; }
  .cards section { grid-row: 1 / -1; grid-column: span var(--span); grid-template: subgrid / subgrid; }
  .group { grid-column: 1 / -1; margin-bottom: var(--s4); }
}
.follow { display: grid; gap: var(--s3); padding-top: var(--s5); border-top: 1px solid var(--line); }
.follow > div { display: flex; flex-wrap: wrap; gap: var(--s2); }
[aria-pressed='true'] { color: var(--accent); border-color: var(--accent); }
.comparison { display: grid; gap: var(--s4); min-width: 0; animation: arrive var(--calm); }
.refining { display: flex; align-items: center; justify-content: space-between; gap: var(--s4); padding: 0 var(--s4) var(--s1); font-size: var(--text-small); color: var(--ink-2); }
.refining span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (max-width: 62rem) { .chat { min-height: calc(100dvh - var(--topbar) - var(--s6)); margin-bottom: calc(-1 * var(--s6)); } }
</style>
