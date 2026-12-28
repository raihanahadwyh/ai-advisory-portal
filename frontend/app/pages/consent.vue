<script setup lang="ts">
import type { Failure } from '~/composables/errorMessage'

/** Shown once after the first login, and again only when the notice changes. The backend enforces it. */
definePageMeta({ layout: 'public' })
const { t } = useLanguage()
useHead({ title: () => `${t('consent.h1')} ${t('consent.h1.accent')}` })
const { agree, logout } = useAuth()
const service = useService()
const failureText = useFailureText()
const route = useRoute()
const failure = ref<Failure>()
const busy = ref(false)
const points = ['consent.record', 'consent.ai', 'consent.personal', 'consent.mistakes'] as const

async function accept() {
  busy.value = true
  failure.value = undefined
  try {
    await agree()
    await navigateTo(nextPage(route.query.next))
  } catch (e) {
    failure.value = failureOf(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="panel" aria-labelledby="consent-title">
    <h1 id="consent-title">{{ t('consent.h1') }} <em class="serif">{{ t('consent.h1.accent') }}</em></h1>
    <ul><li v-for="p in points" :key="p">{{ t(p, { days: service?.log_retention_days ?? '…' }) }}</li></ul>
    <p><NuxtLink to="/privacy">{{ t('consent.more') }}</NuxtLink></p>
    <p v-if="failure" class="notice bad" role="alert">{{ failureText(failure) }}</p>
    <!-- Not before the number of days is known, because it is part of what the person agrees to. -->
    <div class="actions">
      <button class="primary" :disabled="busy || !service" @click="accept">{{ t('consent.agree') }}</button>
      <button :disabled="busy" @click="logout">{{ t('nav.logout') }}</button>
    </div>
  </section>
</template>

<style scoped>
section { display: grid; gap: var(--s5); max-width: 38rem; margin: var(--s5) auto 0; padding: var(--s6); }
ul { display: grid; gap: var(--s3); padding-left: 1.2rem; line-height: 1.6; }
.actions { gap: var(--s3); }
@media (max-width: 40rem) { section { margin-top: 0; padding: var(--s5) var(--s4); } }
</style>
