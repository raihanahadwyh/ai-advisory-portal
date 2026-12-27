<script setup lang="ts">
const { t } = useLanguage()
interface Request { title: string; body: string; action: string; danger?: boolean }

const dialog = useTemplateRef<HTMLDialogElement>('dialog')
const request = ref<Request>()
let settle: ((yes: boolean) => void) | undefined

/** Opens the dialog and resolves to true only if the person confirms. */
function ask(details: Request) {
  request.value = details
  dialog.value!.returnValue = '' // Escape keeps the old value, so clear it first
  dialog.value!.showModal()
  return new Promise<boolean>((resolve) => (settle = resolve))
}
defineExpose({ ask })
</script>

<template>
  <dialog ref="dialog" aria-labelledby="confirm-title" @close="settle?.(dialog!.returnValue === 'yes')">
    <form v-if="request" method="dialog">
      <h2 id="confirm-title">{{ request.title }}</h2>
      <p class="muted">{{ request.body }}</p>
      <div class="actions choices">
        <button value="no" autofocus>{{ t('cancel') }}</button>
        <button value="yes" :class="request.danger ? 'danger' : 'primary'">{{ request.action }}</button>
      </div>
    </form>
  </dialog>
</template>

<style scoped>
form { display: grid; gap: var(--s3); overflow-wrap: anywhere; }
.choices { justify-content: flex-end; margin-top: var(--s3); }
</style>
