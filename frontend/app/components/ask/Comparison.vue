<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'
import type { Answer, DocumentRef } from '~/types/api'

/** The same question asked of each document alone. */
defineProps<{ id: string; sides: { document: DocumentRef; reply?: Answer; failure?: Failure }[] }>()
defineEmits<{ rephrase: [] }>()
const { t } = useLanguage()
const failureText = useFailureText()
</script>

<template>
  <section class="compare" :aria-label="t('ask.compare.title')">
    <h2>{{ t('ask.compare.title') }}</h2>
    <div v-for="side in sides" :key="side.document.id" class="panel">
      <h3>{{ side.document.name }}</h3>
      <AskAnswerView v-if="side.reply" :id="`${id}-${side.document.id}`" :reply="{ ...side.reply, separate: [], searched: [] }" @rephrase="$emit('rephrase')" />
      <p v-else-if="side.failure" class="notice bad">{{ failureText(side.failure) }}</p>
      <p v-else class="muted">{{ t('ask.busy.search.one') }}</p>
    </div>
  </section>
</template>

<style scoped>
.compare, .panel { display: grid; gap: var(--s4); }
</style>
