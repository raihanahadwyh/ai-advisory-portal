<script setup lang="ts">
import type { Language } from '~/composables/usePreferences'

/** One message. With `reply`, everything inside speaks that language, whatever the page is set to. */
const props = defineProps<{ from: 'user' | 'assistant'; busy?: boolean; wide?: boolean; reply?: Language }>()
provide(MESSAGE_LANGUAGE, computed(() => props.reply))
const { lang } = useLanguage()
const spoken = computed(() => props.reply ?? lang.value)
const t = computed(() => translate(spoken.value))
</script>

<template>
  <div class="message" :class="[from, { wide }]" :lang="from === 'assistant' ? spoken : undefined">
    <AssistantOrb v-if="from === 'assistant'" :busy="busy" />
    <div class="body">
      <p class="name" :class="{ sr: from === 'user' }">{{ t(from === 'user' ? 'chat.you' : 'chat.assistant') }}</p>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.message { display: grid; scroll-margin-top: 5.5rem; animation: arrive var(--calm); }
.assistant { grid-template-columns: auto minmax(0, 1fr); gap: var(--s4); }
.assistant .body { display: grid; gap: var(--s3); max-width: 50rem; padding-top: 5px; }
.wide .body { max-width: none; }
.name { font-size: var(--text-small); font-weight: 650; color: var(--ink-2); }
.user { justify-items: end; }
.user .body { max-width: min(38rem, 88%); padding: 12px 18px; white-space: pre-line; overflow-wrap: anywhere; background: var(--accent-soft); border-radius: 18px 18px 4px 18px; }
@media (max-width: 40rem) {
  .assistant { grid-template-columns: minmax(0, 1fr); gap: var(--s2); }
  .assistant .body { grid-column: 1; padding-top: 0; }
  .assistant > .orb { position: absolute; }
  .assistant .name { display: flex; align-items: center; min-height: 34px; padding-left: 46px; }
}
@media print { .user .body { padding: 0; } .assistant { display: block; } .orb, .name { display: none; } }
</style>
