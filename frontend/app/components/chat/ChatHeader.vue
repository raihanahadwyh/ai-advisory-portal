<script setup lang="ts">
defineProps<{ lead: string; accent: string; description: string; started: boolean }>()
defineEmits<{ restart: [] }>()
const { t } = useLanguage()
</script>

<template>
  <header :class="{ started }" class="no-print">
    <div>
      <h1>{{ lead }} <em class="serif">{{ accent }}</em></h1>
      <p v-if="!started" class="muted">{{ description }}</p>
    </div>
    <button v-if="started" class="compact" @click="$emit('restart')">{{ t('chat.new') }}</button>
  </header>
</template>

<style scoped>
header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--s2) var(--s4); padding-bottom: var(--s4); }
header > div { display: grid; gap: var(--s2); max-width: 48rem; }
h1 { font-weight: 550; }
.started h1 { font-size: 1.35rem; }
/* On a computer "New chat" stays in reach. On a phone the space is needed for the messages. */
@media (min-width: 64rem) { .started { position: sticky; top: 0; z-index: 4; margin-top: calc(-1 * var(--s6)); padding: var(--s4) 0; background: linear-gradient(var(--page) 85%, transparent); } }
</style>
