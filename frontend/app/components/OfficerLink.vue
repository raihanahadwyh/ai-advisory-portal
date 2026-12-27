<script setup lang="ts">
/** Shown only when the agency has given contact details, so it never leads nowhere. */
const { t } = useLanguage()
const service = useService()
</script>

<template>
  <NuxtLink v-if="service?.contact_email || service?.contact_phone" to="/contact" class="button compact no-print">{{ t('officer.talk') }}</NuxtLink>
</template>
