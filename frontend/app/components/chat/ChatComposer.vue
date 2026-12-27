<script setup lang="ts">
const props = defineProps<{ label: string; placeholder: string; busy: boolean; min: number; max: number; send: string }>()
const text = defineModel<string>({ required: true })
const emit = defineEmits<{ submit: [] }>()
const box = useTemplateRef<HTMLTextAreaElement>('box')
const ready = computed(() => !props.busy && text.value.trim().length >= props.min && text.value.length <= props.max)

function submit() {
  if (ready.value) emit('submit')
}
function enter(event: KeyboardEvent) {
  // Shift+Enter adds a line. On a touch keyboard Enter does too, and the button sends.
  if (event.shiftKey || event.isComposing || matchMedia('(pointer: coarse)').matches) return
  event.preventDefault()
  submit()
}
defineExpose({ focus: () => box.value?.focus() })
</script>

<template>
  <form class="composer" @submit.prevent="submit">
    <slot />
    <div class="field">
      <label class="sr" :for="`composer-${send}`">{{ label }}</label>
      <textarea :id="`composer-${send}`" ref="box" v-model="text" rows="1" :maxlength="max" :placeholder="placeholder" @keydown.enter="enter" />
      <button class="primary" :disabled="!ready" :aria-label="busy ? 'Working' : send"><AppIcon name="send" /></button>
    </div>
    <p class="hint"><span>Enter to send, Shift + Enter for a new line</span><span class="number">{{ text.length }} / {{ max }}</span></p>
  </form>
</template>

<style scoped>
.composer { position: sticky; bottom: 0; z-index: 5; margin-top: auto; padding: var(--s5) 0 var(--s4); background: linear-gradient(transparent, var(--page) 20px); }
.field { display: flex; align-items: flex-end; gap: var(--s2); padding: 8px; background: var(--surface); border: 1px solid var(--line-control); border-radius: 22px; transition: border-color var(--quick); }
.field:focus-within { border-color: var(--accent); }
textarea { flex: 1; min-width: 0; min-height: 44px; max-height: 11rem; margin: 0; padding: 10px 14px; background: none; border: 0; outline: none; resize: none; field-sizing: content; }
button { width: 44px; min-height: 44px; padding: 0; }
.hint { display: flex; justify-content: space-between; gap: var(--s4); padding: var(--s2) var(--s4) 0; }
@media (pointer: coarse) { .hint span:first-child { visibility: hidden; } }
</style>
