<script setup lang="ts">
const props = defineProps<{ id: string; label: string; placeholder: string; busy: boolean; min: number }>()
const text = defineModel<string>({ required: true })
const emit = defineEmits<{ submit: []; stop: [] }>()
const { t } = useLanguage()
const service = useService()
const MAX = 1000 // the API accepts this many characters
const LINES = 5
const box = useTemplateRef<HTMLTextAreaElement>('box')
const keyboard = ref(0) // how much of the page the phone's keyboard covers
const ready = computed(() => !props.busy && text.value.trim().length >= props.min)

function submit() {
  if (!ready.value) return
  emit('submit')
  box.value?.focus()
}
function enter(event: KeyboardEvent) {
  // Shift+Enter adds a line. On a touch keyboard Enter does too, and the button sends.
  if (event.shiftKey || event.isComposing || matchMedia('(pointer: coarse)').matches) return
  event.preventDefault()
  submit()
}
/** Grows with the text, up to five lines. After that it scrolls. */
function grow() {
  const el = box.value
  if (!el) return
  const style = getComputedStyle(el)
  el.style.height = 'auto'
  const most = parseFloat(style.lineHeight) * LINES + parseFloat(style.paddingTop) * 2
  el.style.height = `${Math.min(el.scrollHeight, most)}px`
  // scrollHeight is a whole number, so at some zoom levels the box is a little too low and showed a scroll bar.
  el.style.overflowY = el.scrollHeight > most + 1 ? 'auto' : 'hidden'
}
function measure() {
  const view = window.visualViewport
  keyboard.value = view ? Math.max(0, Math.round(window.innerHeight - view.height - view.offsetTop)) : 0
}
watch(text, () => nextTick(grow))
onMounted(() => {
  grow()
  measure()
  window.visualViewport?.addEventListener('resize', measure)
  window.visualViewport?.addEventListener('scroll', measure)
})
onBeforeUnmount(() => {
  window.visualViewport?.removeEventListener('resize', measure)
  window.visualViewport?.removeEventListener('scroll', measure)
})
defineExpose({ focus: () => box.value?.focus() })
</script>

<template>
  <form class="composer no-print" :style="{ bottom: `${keyboard}px` }" @submit.prevent="submit">
    <slot />
    <div class="field">
      <label class="sr" :for="id">{{ label }}</label>
      <textarea :id="id" ref="box" v-model="text" rows="1" :maxlength="MAX" :placeholder="placeholder" :aria-describedby="`${id}-note`" @keydown.enter="enter" />
      <button v-if="busy" type="button" :aria-label="t('stop')" :title="t('stop')" @click="$emit('stop')"><AppIcon name="stop" /></button>
      <button v-else class="primary" :disabled="!ready" :aria-label="t('send')" :title="t('enter.hint')"><AppIcon name="send" /></button>
    </div>
    <p :id="`${id}-note`" class="hint">
      <span>{{ t('privacy.near', { days: service?.log_retention_days ?? 90 }) }} <NuxtLink to="/privacy">{{ t('privacy.more') }}</NuxtLink></span>
      <span v-if="text.length > MAX * 0.8" class="number" :class="{ near: text.length > MAX * 0.9 }">{{ text.length }} / {{ MAX }}</span>
    </p>
  </form>
</template>

<style scoped>
.composer { position: sticky; z-index: 5; margin-top: auto; padding: var(--s5) 0 max(var(--s3), env(safe-area-inset-bottom)); background: linear-gradient(transparent, var(--page) 20px); }
.field { display: flex; align-items: flex-end; gap: var(--s2); padding: 7px; background: var(--surface); border: 1px solid var(--line-control); border-radius: 24px; box-shadow: var(--shadow); transition: border-color var(--quick); }
.field:focus-within { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent); }
textarea { flex: 1; min-width: 0; min-height: 44px; margin: 0; padding: 10px 14px; font-size: 1.05rem; background: none; border: 0; outline: none; resize: none; }
.field button { width: 44px; min-height: 44px; padding: 0; border-radius: 50%; }
.hint { display: flex; justify-content: space-between; gap: var(--s4); padding: var(--s2) var(--s4) 0; }
.near { color: var(--warn); font-weight: 650; }
</style>
