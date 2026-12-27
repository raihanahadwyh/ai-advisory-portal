<script setup lang="ts">
import type { CheckResult } from '~/types/api'

defineProps<{ result: CheckResult; detail?: string }>()
const { t } = useLanguage()
const icons = { met: 'check', not_met: 'cross', unknown: 'unknown' } as const
</script>

<template>
  <span class="mark" :class="result"><AppIcon :name="icons[result]" :size="18" /><span><strong>{{ t(`find.${result}`) }}</strong><template v-if="detail">: {{ detail }}</template></span></span>
</template>

<style scoped>
.mark { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: var(--s2); }
.mark > svg { margin-top: 3px; }
.met strong, .met > svg { color: var(--good); }
.not_met strong, .not_met > svg { color: var(--bad); }
.unknown strong, .unknown > svg { color: var(--warn); }
</style>
