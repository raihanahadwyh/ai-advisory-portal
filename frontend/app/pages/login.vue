<script setup lang="ts">
definePageMeta({ layout: false })
useHead({ title: 'Log in | AI Advisory Portal' })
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
    <aside>
      <NuxtLink to="/" class="brand" aria-label="AI Advisory Portal, home"><BrandLogo /></NuxtLink>
      <ParticleFigure shape="robot" :count="6500" :turn="-0.35" :tilt="0.03" />
      <p class="line">Navigate AI with <span class="serif">clarity and confidence.</span></p>
      <p class="agency">Agensi Teknologi Awam</p>
    </aside>
    <main>
      <form @submit.prevent="submit">
        <div><h1>Log in</h1><p class="muted">Continue to your AI advisory workspace.</p></div>
        <label>Email <input v-model="email" type="email" autocomplete="username" required :aria-invalid="!!error" :aria-describedby="error ? 'login-error' : undefined"></label>
        <label>Password <input v-model="password" type="password" autocomplete="current-password" required :aria-invalid="!!error" :aria-describedby="error ? 'login-error' : undefined"></label>
        <p v-if="error" id="login-error" class="notice bad" role="alert">{{ error }}</p>
        <button class="primary" :disabled="busy">{{ busy ? 'Logging in…' : 'Log in' }}</button>
        <NuxtLink to="/" class="back">Back to the home page</NuxtLink>
      </form>
    </main>
  </div>
</template>

<style scoped>
.split { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); min-height: 100dvh; }
aside { position: relative; display: grid; grid-template-rows: auto 1fr auto auto; gap: var(--s4); padding: var(--s6) var(--s7); overflow: hidden; border-right: 1px solid var(--line); }
.brand { width: fit-content; text-decoration: none; }
.figure { height: 100%; min-height: 300px; }
.line { max-width: 12em; font-size: clamp(1.8rem, 3.2vw, 2.9rem); font-weight: 500; line-height: 1.1; letter-spacing: -.03em; }
.line .serif { display: block; font-size: 1.12em; color: var(--accent); }
.agency { font-size: var(--text-small); color: var(--ink-3); }
main { display: grid; place-items: center; padding: var(--s6) var(--s5); background: var(--surface); }
form { display: grid; gap: var(--s5); width: 100%; max-width: 23rem; }
form > div { display: grid; gap: var(--s2); }
.primary { min-height: 48px; }
.back { justify-self: start; font-size: .92rem; }
@media (max-width: 52rem) {
  .split { grid-template-columns: 1fr; grid-template-rows: auto 1fr; }
  aside { grid-template-rows: auto; padding: 18px var(--s4); border: 0; border-bottom: 1px solid var(--line); }
  aside .figure, .line, .agency { display: none; }
  main { place-items: start center; padding: var(--s7) var(--s4); }
}
</style>
