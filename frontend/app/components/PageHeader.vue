<script setup lang="ts">
defineProps<{ title: string; description?: string; label?: string }>()
</script>

<template>
  <header class="page-header">
    <p v-if="label" class="label">{{ label }}</p>
    <h1>{{ title }}</h1>
    <p v-if="description" class="muted">{{ description }}</p>
  </header>
</template>

<style scoped>
.page-header { display: grid; gap: var(--s3); margin-bottom: var(--s6); }
.page-header p:last-child { max-width: 44rem; }
</style>
