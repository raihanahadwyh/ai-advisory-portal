<script setup lang="ts">
import type { ShapeName } from '~/particles/shapes'
defineProps<{ title: string; description: string; shape: ShapeName; count?: number; started: boolean }>()
defineEmits<{ restart: [] }>()
</script>

<template>
  <header :class="{ started }">
    <div>
      <h1><slot>{{ title }}</slot></h1>
      <p class="muted">{{ description }}</p>
    </div>
    <ParticleFigure v-if="!started" :shape="shape" :count="count" />
    <button v-else class="compact" @click="$emit('restart')">New conversation</button>
  </header>
</template>

<style scoped>
header { display: grid; grid-template-columns: minmax(0, 1fr) 270px; align-items: center; gap: var(--s6); padding-bottom: var(--s5); margin-bottom: var(--s6); border-bottom: 1px solid var(--line); }
header > div:first-child { display: grid; gap: var(--s3); }
header p { max-width: 40rem; }
.started { grid-template-columns: minmax(0, 1fr) auto; }
.started p { display: none; }
.figure { height: 190px; }
@media (max-width: 48rem) { header:not(.started) { grid-template-columns: minmax(0, 1fr); } .figure { display: none; } }
</style>
