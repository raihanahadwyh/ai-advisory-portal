<script setup lang="ts">
defineProps<{ from: 'user' | 'assistant'; name?: string; busy?: boolean; wide?: boolean }>()
</script>

<template>
  <div class="message" :class="[from, { wide }]">
    <AssistantOrb v-if="from === 'assistant'" :busy="busy" />
    <div class="body">
      <p class="name" :class="{ sr: from === 'user' }">{{ from === 'user' ? 'You' : name }}</p>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.message { display: grid; animation: arrive var(--calm); scroll-margin-top: 90px; }
.assistant { grid-template-columns: auto minmax(0, 1fr); gap: var(--s4); }
.assistant .body { display: grid; gap: var(--s4); max-width: 46rem; padding-top: 4px; }
.wide .body { max-width: none; }
.name { font-size: .85rem; font-weight: 650; }
.user { justify-items: end; }
.user .body { max-width: min(38rem, 88%); padding: 12px 18px; white-space: pre-line; overflow-wrap: anywhere; background: var(--hover); border-radius: 18px 18px 4px 18px; }
@media (max-width: 40rem) { .assistant { grid-template-columns: minmax(0, 1fr); gap: var(--s2); } }
</style>
