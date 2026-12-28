<script setup lang="ts">
import type { InfoName } from '~/locales/pages'
import { pages } from '~/locales/pages'

const props = defineProps<{ name: InfoName }>()
const { lang } = useLanguage()
const service = useService()
const { day } = useDates()
const page = computed(() => pages[props.name][lang.value])
const complete = (text: string) => fill(text, {
  days: service.value?.log_retention_days ?? '…', n: service.value?.products ?? '…', date: service.value?.catalogue_loaded_on ? day(service.value.catalogue_loaded_on) : '…',
})
useHead({ title: () => page.value.title })
</script>

<template>
  <article>
    <h1>{{ page.title }}</h1>
    <p class="lead">{{ page.lead }}</p>
    <section v-for="s in page.sections" :key="s.title">
      <h2>{{ s.title }}</h2>
      <p v-for="text in s.text" :key="text">{{ complete(text) }}</p>
      <ul v-if="s.list"><li v-for="item in s.list" :key="item">{{ item }}</li></ul>
    </section>
  </article>
</template>

<style scoped>
article { display: grid; gap: var(--s5); max-width: 46rem; }
.lead { font-size: 1.1rem; color: var(--ink-2); }
section { display: grid; gap: var(--s2); }
h2 { font-size: 1.2rem; }
ul { display: grid; gap: var(--s1); padding-left: 1.3rem; }
</style>
