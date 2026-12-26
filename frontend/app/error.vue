<script setup lang="ts">
const props = defineProps<{ error: { statusCode: number } }>()
const missing = computed(() => props.error.statusCode === 404)
</script>

<template>
  <main class="failure">
    <BrandLogo />
    <h1>{{ missing ? 'Page not found' : 'The portal is unavailable' }}</h1>
    <p class="muted">{{ missing ? 'Check the address, or start from the home page.' : 'The service could not be reached. Try again shortly.' }}</p>
    <button class="primary" @click="clearError({ redirect: '/' })">Go to the home page</button>
  </main>
</template>

<style scoped>
.failure { display: grid; justify-items: start; gap: var(--s4); max-width: 26rem; margin: 18vh auto 0; padding: 0 var(--s5); }
</style>
