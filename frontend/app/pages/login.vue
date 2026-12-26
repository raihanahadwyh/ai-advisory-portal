<script setup lang="ts">
definePageMeta({ layout: false })
useHead({ title: 'Sign in | AI Advisory Portal' })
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
    await navigateTo('/overview')
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="split">
    <!-- The dark side belongs to the landing page, the light side to the workspace. -->
    <aside class="night">
      <NuxtLink to="/" class="brand" aria-label="AI Advisory Portal, home"><BrandLogo /></NuxtLink>
      <p class="line">Advice on public sector AI, with the page to prove it</p>
      <p class="agency">Agensi Teknologi Awam</p>
    </aside>
    <main>
      <form @submit.prevent="submit">
        <h1>Sign in</h1>
        <label>Email <input v-model="email" type="email" autocomplete="username" required :aria-invalid="!!error" :aria-describedby="error ? 'login-error' : undefined"></label>
        <label>Password <input v-model="password" type="password" autocomplete="current-password" required :aria-invalid="!!error" :aria-describedby="error ? 'login-error' : undefined"></label>
        <p v-if="error" id="login-error" class="notice bad" role="alert">{{ error }}</p>
        <button class="primary" :disabled="busy">{{ busy ? 'Signing in…' : 'Sign in' }}</button>
        <NuxtLink to="/" class="back">Back to the home page</NuxtLink>
      </form>
    </main>
  </div>
</template>

<style scoped>
.split { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); min-height: 100svh; }
aside { display: grid; grid-template-rows: auto 1fr auto; padding: var(--s6) var(--s7); background: radial-gradient(70% 55% at 75% 70%, rgb(27 101 93 / .45), transparent) var(--night); }
.brand { width: fit-content; text-decoration: none; }
.line { align-self: center; max-width: 13em; font-size: clamp(1.7rem, 3vw, 2.6rem); font-weight: 600; line-height: 1.12; letter-spacing: -.025em; text-wrap: balance; }
.agency { font-size: var(--text-small); color: var(--ink-2); }
main { display: grid; place-items: center; padding: var(--s6) var(--s5); }
form { display: grid; gap: var(--s5); width: 100%; max-width: 23rem; }
.primary { min-height: 46px; }
.back { justify-self: start; font-size: .95rem; }
@media (max-width: 48rem) {
  .split { grid-template-columns: 1fr; grid-template-rows: auto 1fr; }
  aside { grid-template-rows: auto; padding: var(--s5) var(--s4); }
  .line, .agency { display: none; }
  main { place-items: start center; padding: var(--s7) var(--s4); }
}
</style>
