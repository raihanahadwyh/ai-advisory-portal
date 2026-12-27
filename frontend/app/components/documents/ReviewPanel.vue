<script setup lang="ts">
import type { Finding, PortalDocument } from '~/types/api'

const props = defineProps<{ document: PortalDocument; admin: boolean; busy: boolean }>()
defineEmits<{ decide: [decision: 'approve' | 'exclude_pages' | 'reject'] }>()
const { t } = useLanguage()
const findings = ref<Finding[]>()
const pages = computed(() => findings.value?.some((f) => f.page))
const everywhere = computed(() => findings.value?.every((f) => f.page)) // leaving out pages helps only if nothing else is suspicious
onMounted(async () => {
  if (props.admin) findings.value = await $fetch<Finding[]>(`/api/documents/${props.document.id}/findings`).catch(() => [])
})
</script>

<template>
  <section class="notice warn">
    <h3>{{ document.name }}</h3>
    <p>{{ t('docs.review.text') }}</p>
    <p v-if="!admin"><strong>{{ t('docs.review.officer') }}</strong></p>
    <template v-else>
      <!-- Shown as plain text. Vue escapes it, so nothing in it can run. -->
      <ul>
        <li v-for="(f, i) in findings" :key="i">
          <strong>{{ t(`kind.${f.kind}` as 'kind.exfiltrate') }}</strong>{{ ' ' }}
          <span class="hint">{{ f.page ? t('docs.found.page', { n: f.page }) : f.place }}<template v-if="f.ocr">, {{ t('docs.found.ocr') }}</template></span>
          <q>{{ f.excerpt }}</q>
        </li>
      </ul>
      <div class="actions">
        <button v-if="pages && everywhere" class="compact primary" :disabled="busy" @click="$emit('decide', 'exclude_pages')">{{ t('docs.review.exclude') }}</button>
        <button class="compact" :disabled="busy" @click="$emit('decide', 'approve')">{{ t('docs.review.approve') }}</button>
        <button class="compact danger" :disabled="busy" @click="$emit('decide', 'reject')">{{ t('docs.review.reject') }}</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
ul { display: grid; gap: var(--s3); padding: 0; list-style: none; }
q { display: block; margin-top: 2px; padding: var(--s2) var(--s3); background: var(--surface); border-radius: var(--radius-control); }
</style>
