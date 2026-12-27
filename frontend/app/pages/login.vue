<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'

definePageMeta({ layout: 'public' })
const { t } = useLanguage()
useHead({ title: () => t('login.title') })
const { login } = useAuth()
const failureText = useFailureText()
const route = useRoute()
const email = ref('')
const password = ref('')
const visible = ref(false)
const failure = ref<Failure>()
const busy = ref(false)

async function submit() {
  busy.value = true
  failure.value = undefined
  try {
    await login(email.value, password.value)
    // Only a path inside this portal, never an address from outside.
    const next = String(route.query.next ?? '')
    await navigateTo(/^\/[a-z]/.test(next) ? next : '/overview')
  } catch (e) {
    failure.value = failureOf(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="panel" @submit.prevent="submit">
    <div><h1>{{ t('login.title') }}</h1><p class="muted">{{ t('login.text') }}</p></div>
    <label>{{ t('login.email') }} <input v-model="email" type="email" autocomplete="username" required :aria-invalid="!!failure" :aria-describedby="failure ? 'login-error' : undefined"></label>
    <div>
      <label for="password">{{ t('login.password') }}</label>
      <div class="secret">
        <input id="password" v-model="password" :type="visible ? 'text' : 'password'" autocomplete="current-password" required :aria-invalid="!!failure" :aria-describedby="failure ? 'login-error' : undefined">
        <button type="button" class="compact" :aria-pressed="visible" @click="visible = !visible">{{ t(visible ? 'login.hide' : 'login.show') }}</button>
      </div>
    </div>
    <p v-if="failure" id="login-error" class="notice bad" role="alert">{{ failureText(failure) }}</p>
    <button class="primary" :disabled="busy">{{ t(busy ? 'login.busy' : 'login.go') }}</button>
    <details>
      <summary>{{ t('login.help') }}</summary>
      <p>{{ t('login.help.text') }} <NuxtLink to="/contact">{{ t('footer.contact') }}</NuxtLink></p>
    </details>
  </form>
</template>

<style scoped>
form { display: grid; gap: var(--s5); max-width: 30rem; margin: var(--s5) auto 0; padding: var(--s6); }
form > div:first-child { display: grid; gap: var(--s2); }
.secret { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: var(--s2); margin-top: 6px; }
.secret input { margin: 0; }
.secret button { min-height: 46px; }
.primary { min-height: 50px; }
summary { width: fit-content; min-height: 28px; font-weight: 650; color: var(--accent); cursor: pointer; }
details p { margin-top: var(--s2); color: var(--ink-2); }
@media (max-width: 40rem) { form { padding: var(--s5) var(--s4); margin-top: 0; } }
</style>
