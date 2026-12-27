<script setup lang="ts">
/** Its own component, so that the button speaks the language of the message around it. */
defineEmits<{ rephrase: [] }>()
const { t } = useLanguage()
</script>

<template>
  <div class="actions"><button class="compact" @click="$emit('rephrase')">{{ t('ask.rephrase') }}</button><OfficerLink /></div>
</template>
