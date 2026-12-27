<script setup lang="ts">
const props = defineProps<{ reference: string }>()
const { t } = useLanguage()
const given = ref<boolean>()
const failure = ref<{ code: string }>()
const failureText = useFailureText()

async function give(helpful: boolean) {
  failure.value = undefined
  try {
    await $fetch('/api/feedback', { method: 'POST', body: { reference: props.reference, helpful } })
    given.value = helpful
  } catch (e) {
    failure.value = failureOf(e)
  }
}
watch(() => props.reference, () => (given.value = undefined))
</script>

<template>
  <div class="feedback no-print">
    <p v-if="given !== undefined" role="status">{{ t(given ? 'helpful.thanks' : 'helpful.review') }}</p>
    <template v-else>
      <span>{{ t('helpful') }}</span>
      <button class="compact" @click="give(true)">{{ t('yes') }}</button>
      <button class="compact" @click="give(false)">{{ t('no') }}</button>
    </template>
    <p v-if="failure" role="alert">{{ failureText(failure) }}</p>
  </div>
</template>

<style scoped>
.feedback { display: flex; flex-wrap: wrap; align-items: center; gap: var(--s2) var(--s3); min-height: 36px; font-size: .95rem; }
</style>
