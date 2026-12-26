<script setup lang="ts">
defineProps<{ error: { statusCode: number } }>()
</script>

<template>
  <main class="narrow">
    <h1>{{ error.statusCode === 404 ? 'Page not found' : 'The portal is unavailable' }}</h1>
    <p>{{ error.statusCode === 404 ? 'Check the address.' : 'The service could not be reached. Try again shortly.' }}</p>
    <button class="primary" @click="clearError({ redirect: '/' })">Go to the home page</button>
  </main>
</template>
