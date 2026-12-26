<script setup lang="ts">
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
      <div class="choices">
        <button value="no" autofocus>Cancel</button>
        <button value="yes" :class="request.danger ? 'danger' : 'primary'">{{ request.action }}</button>
      </div>
    </form>
  </dialog>
</template>

<style scoped>
dialog { width: min(27rem, calc(100vw - 2rem)); padding: var(--s5); color: var(--ink); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-panel); box-shadow: var(--shadow-raised); }
dialog::backdrop { background: rgb(8 19 18 / .5); }
form { display: grid; gap: var(--s3); overflow-wrap: anywhere; }
.choices { display: flex; justify-content: flex-end; gap: var(--s3); margin-top: var(--s3); }
</style>
