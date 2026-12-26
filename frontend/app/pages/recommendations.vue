<script setup lang="ts">
import type { Recommendation } from '~/types/api'

const need = ref('')
const reply = ref('')
const original = ref('')
const result = ref<Recommendation>()
const error = ref('')
const busy = ref(false)
const malay = computed(() => result.value?.language === 'ms')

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
  <h1>Find a technology solution</h1>
  <form class="ask" @submit.prevent="start">
    <label>
      Describe your need, in Bahasa Melayu or English
      <textarea
        v-model="need" minlength="2" maxlength="1000" required
        placeholder="Example: Our hospital needs a robot to deliver medicine across 3 floors"
      />
    </label>
    <button class="primary" :disabled="busy">{{ busy ? 'Working…' : 'Find solutions' }}</button>
  </form>

  <div aria-live="polite">
    <p v-if="error" class="notice bad">{{ error }}</p>
    <section v-if="result" :lang="result.language">
      <form v-if="result.status === 'clarifying'" class="panel ask" @submit.prevent="answerQuestion">
        <p class="muted">{{ original }}</p>
        <label>
          {{ result.message }}
          <input v-model="reply" minlength="2" maxlength="1000" required>
        </label>
        <button class="primary" :disabled="busy">{{ malay ? 'Hantar' : 'Reply' }}</button>
      </form>
      <p v-else-if="result.message" class="notice">{{ result.message }}</p>

      <template v-if="result.status === 'recommended'">
        <h2>{{ malay ? 'Keperluan yang difahami' : 'What I understood' }}</h2>
        <ul class="gaps"><li v-for="line in result.understood" :key="line">{{ line }}</li></ul>

        <template v-if="result.exact.length">
          <h2>{{ malay ? 'Memenuhi semua keperluan' : 'Meets every requirement' }}</h2>
          <div class="products">
            <ProductCard v-for="p in result.exact" :key="p.id" :product="p" :language="result.language" />
          </div>
        </template>
        <template v-if="result.partial.length">
          <h2>{{ malay ? 'Padanan separa' : 'Partial matches' }}</h2>
          <div class="products">
            <ProductCard v-for="p in result.partial" :key="p.id" :product="p" partial :language="result.language" />
          </div>
        </template>
        <p class="muted">{{
          malay
            ? 'Padanan ini berdasarkan katalog sahaja. Penilaian tapak dan keselamatan oleh pihak yang bertauliah masih diperlukan.'
            : 'These matches use catalogue data only. A site and safety assessment by qualified people is still needed.'
        }}</p>
      </template>
    </section>
  </div>
</template>
