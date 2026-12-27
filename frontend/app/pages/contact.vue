<script setup lang="ts">
import { contact } from '~/locales/pages'

definePageMeta({ layout: 'public' })
const { lang } = useLanguage()
const service = useService()
const text = computed(() => contact[lang.value])
useHead({ title: () => text.value.title })
</script>

<template>
  <article>
    <h1>{{ text.title }}</h1>
    <p class="muted">{{ text.lead }}</p>
    <dl v-if="service?.contact_email || service?.contact_phone" class="panel">
      <template v-if="service.contact_email"><dt>{{ text.email }}</dt><dd><a :href="`mailto:${service.contact_email}`">{{ service.contact_email }}</a></dd></template>
      <template v-if="service.contact_phone"><dt>{{ text.phone }}</dt><dd><a :href="`tel:${service.contact_phone}`">{{ service.contact_phone }}</a></dd></template>
    </dl>
    <p v-else-if="service" class="notice">{{ text.none }}</p>
    <div><p>{{ text.tell }}</p><ul><li v-for="item in text.list" :key="item">{{ item }}</li></ul></div>
    <p>{{ text.warn }}</p>
  </article>
</template>

<style scoped>
article { display: grid; gap: var(--s5); max-width: 46rem; }
dl { display: grid; grid-template-columns: auto 1fr; gap: var(--s2) var(--s5); }
dt { font-weight: 650; }
ul { padding-left: 1.3rem; }
</style>
