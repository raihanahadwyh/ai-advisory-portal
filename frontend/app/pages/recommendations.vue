<script setup lang="ts">
import type { Recommendation } from '~/types/api'

useHead({ title: 'Find a solution | AI Advisory Portal' })
const need = ref('')
const reply = ref('')
const original = ref('')
const result = ref<Recommendation>()
const error = ref('')
const busy = ref(false)
const malay = computed(() => result.value?.language === 'ms')
const products = computed(() => [
  ...(result.value?.exact ?? []).map((product) => ({ product, partial: false })),
  ...(result.value?.partial ?? []).map((product) => ({ product, partial: true })),
])

async function send(body: { need: string; clarification_of?: number }) {
  busy.value = true
  error.value = ''
  try {
    result.value = await $fetch<Recommendation>('/api/recommendations', { method: 'POST', body })
    reply.value = ''
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}

function start() {
  original.value = need.value.trim()
  result.value = undefined
  send({ need: original.value })
}
function answerQuestion() {
  send({ need: reply.value.trim(), clarification_of: result.value!.clarification_id! })
}
</script>

<template>
  <PageHeader title="Find a solution" description="Describe an operational need in plain language. The portal compares it with the product catalogue and shows up to three matches." />

  <form class="stack ask" @submit.prevent="start">
    <label>
      Describe your need, in Bahasa Melayu or English
      <textarea
        v-model="need" minlength="2" maxlength="1000" required
        placeholder="Example: Our hospital needs a robot to deliver medicine across 3 floors"
      />
    </label>
    <div class="form-actions">
      <button class="primary" :disabled="busy">{{ busy ? 'Working…' : 'Find solutions' }}</button>
      <span class="hint">The task, place, number of floors, load and budget all help.</span>
      <span class="hint count">{{ need.length }} / 1000</span>
    </div>
  </form>

  <div class="result stack" aria-live="polite">
    <LoadingLine v-if="busy">Comparing your need with the catalogue…</LoadingLine>
    <p v-if="error" class="notice bad">{{ error }} What you typed is still in the box.</p>

    <section v-if="result" class="stack" :lang="result.language">
      <form v-if="result.status === 'clarifying'" class="panel stack clarify" @submit.prevent="answerQuestion">
        <p class="muted">{{ original }}</p>
        <label>
          {{ result.message }}
          <input v-model="reply" minlength="2" maxlength="1000" required>
        </label>
        <div><button class="primary" :disabled="busy">{{ malay ? 'Hantar' : 'Reply' }}</button></div>
      </form>
      <p v-else-if="result.message" class="notice">{{ result.message }}</p>

      <template v-if="result.status === 'recommended'">
        <div class="understood">
          <h2>{{ malay ? 'Keperluan yang difahami' : 'What I understood' }}</h2>
          <ul><li v-for="line in result.understood" :key="line">{{ line }}</li></ul>
        </div>
        <h2 class="sr">{{ malay ? 'Produk yang dicadangkan' : 'Recommended products' }}</h2>
        <div class="products">
          <ProductCard v-for="p in products" :key="p.product.id" v-bind="p" :language="result.language" />
        </div>
        <p class="muted small">{{
          malay
            ? 'Padanan ini berdasarkan katalog sahaja. Penilaian tapak dan keselamatan oleh pihak yang bertauliah masih diperlukan.'
            : 'These matches use catalogue data only. A site and safety assessment by qualified people is still needed.'
        }}</p>
      </template>
    </section>
  </div>
</template>

<style scoped>
.ask, .clarify { max-width: 48rem; }
.result { margin-top: var(--s6); }
.understood { display: grid; gap: var(--s2); }
.understood ul { display: flex; flex-wrap: wrap; gap: var(--s1) var(--s5); padding: 0; list-style-position: inside; }
/* The cards share rows, so the same fact sits at the same height in each. */
.products { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 19rem), 1fr)); column-gap: var(--s5); }
.products > * { grid-row: span 4; margin-bottom: var(--s5); }
@media (min-width: 62rem) { .products { grid-template-columns: repeat(3, 1fr); } }
</style>
