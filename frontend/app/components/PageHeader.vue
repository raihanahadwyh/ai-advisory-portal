<script setup lang="ts">
defineProps<{ title: string; description?: string }>()
</script>

<template>
  <header class="page-header">
    <h1>{{ title }}</h1>
    <p v-if="description" class="muted">{{ description }}</p>
  </header>
</template>

<style scoped>
.page-header { display: grid; gap: var(--s2); margin-bottom: var(--s6); }
.page-header p { max-width: 44rem; }
</style>
