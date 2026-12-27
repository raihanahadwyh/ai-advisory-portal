<script setup lang="ts">
/** "officer-3" from the API becomes "Officer 3". An email is shown as it is. */
const props = defineProps<{ account: string }>()
const { t } = useLanguage()
const text = computed(() => {
  const [, role, number] = /^(admin|officer|public)-(\d+)$/.exec(props.account) ?? []
  if (role) return `${t(`role.${role as 'admin' | 'officer' | 'public'}`)} ${number}`
  return props.account === 'visitor' ? t('log.visitor') : props.account === 'system' ? 'Portal' : props.account
})
</script>

<template><span class="hint">{{ text }}</span></template>
