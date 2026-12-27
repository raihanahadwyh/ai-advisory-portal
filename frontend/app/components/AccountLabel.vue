<script setup lang="ts">
/** "admin-3" from the API becomes "Administrator 3". An email is shown as it is. */
const props = defineProps<{ account: string }>()
const { t } = useLanguage()
const text = computed(() => {
  const [, role, number] = /^(admin|public)-(\d+)$/.exec(props.account) ?? []
  if (role) return `${t(`role.${role as 'admin' | 'public'}`)} ${number}`
  return props.account === 'visitor' ? t('log.visitor') : props.account === 'system' ? 'Portal' : props.account
})
</script>

<template><span class="hint">{{ text }}</span></template>
