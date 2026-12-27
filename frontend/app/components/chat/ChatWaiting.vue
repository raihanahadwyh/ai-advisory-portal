<script setup lang="ts">
/** What is being done, never a part of the answer: nothing is shown before its sources are checked. */
const props = defineProps<{ steps: string[]; slow: boolean }>()
defineEmits<{ stop: [] }>()
const { t } = useLanguage()
const NEXT = 5000 // the reply comes in one piece, so the second step starts after a typical search
const step = ref(0)
const timer = setTimeout(() => (step.value = props.steps.length - 1), NEXT)
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <p class="working">{{ steps[step] }}</p>
  <div v-if="slow" class="slow"><p>{{ t('slow') }}</p><button class="compact" @click="$emit('stop')"><AppIcon name="stop" :size="18" />{{ t('stop') }}</button></div>
</template>

<style scoped>
.working { color: var(--ink-2); }
.slow { display: flex; flex-wrap: wrap; align-items: center; gap: var(--s2) var(--s4); }
</style>
