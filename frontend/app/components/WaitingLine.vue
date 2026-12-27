<script setup lang="ts">
defineProps<{ slow: boolean }>()
const { t } = useLanguage()
</script>

<template>
  <div>
    <LoadingLine><slot /></LoadingLine>
    <p v-if="slow" class="notice warn" role="status">{{ t('slow') }}</p>
  </div>
</template>
