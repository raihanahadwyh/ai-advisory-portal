<script setup lang="ts">
const { login } = useAuth()
const email = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  busy.value = true
  error.value = ''
  try {
    await login(email.value, password.value)
    await navigateTo('/')
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="narrow" @submit.prevent="submit">
    <h1>AI Advisory Portal</h1>
    <p class="muted">Agensi Teknologi Awam</p>
    <label>Email <input v-model="email" type="email" autocomplete="username" required></label>
    <label>Password <input v-model="password" type="password" autocomplete="current-password" required></label>
    <p v-if="error" class="notice bad" role="alert">{{ error }}</p>
    <button class="primary" :disabled="busy">{{ busy ? 'Signing in…' : 'Sign in' }}</button>
  </form>
</template>
