<script setup lang="ts">
defineProps<{ title: string; accent?: string; description?: string }>()
</script>

<template>
  <header class="page-header">
    <div>
      <h1>{{ title }}<template v-if="accent">{{ ' ' }}<em class="serif">{{ accent }}</em></template></h1>
      <p v-if="description" class="muted">{{ description }}</p>
    </div>
    <slot />
  </header>
</template>

<style scoped>
.page-header { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: var(--s3) var(--s5); margin-bottom: var(--s5); }
.page-header > div:first-child { display: grid; gap: var(--s1); max-width: 48rem; }
</style>
