<script setup lang="ts">
const props = withDefaults(defineProps<{ id: string; label: string; placeholder?: string; action: string; busy: boolean; min: number; rows?: number }>(), { placeholder: '', rows: 3 })
const text = defineModel<string>({ required: true })
const emit = defineEmits<{ submit: []; stop: [] }>()
const { t } = useLanguage()
const service = useService()
const MAX = 1000 // the API accepts this many characters
const box = useTemplateRef<HTMLTextAreaElement>('box')
const ready = computed(() => !props.busy && text.value.trim().length >= props.min)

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
  <form class="request" @submit.prevent="submit">
    <label :for="id">{{ label }}</label>
    <textarea :id="id" ref="box" v-model="text" :rows="rows" :maxlength="MAX" :placeholder="placeholder" :aria-describedby="`${id}-note`" @keydown.enter="enter" />
    <div class="below">
      <p :id="`${id}-note`" class="hint">
        {{ t('privacy.near', { days: service?.log_retention_days ?? 90 }) }}
        <NuxtLink to="/privacy">{{ t('privacy.more') }}</NuxtLink>
      </p>
      <div class="actions">
        <span class="hint number" :class="{ near: text.length > MAX * 0.9 }">{{ text.length }} / {{ MAX }}</span>
        <button v-if="busy" type="button" @click="$emit('stop')"><AppIcon name="stop" :size="18" />{{ t('stop') }}</button>
        <button class="primary" :disabled="!ready" :title="t('enter.hint')">{{ action }}</button>
      </div>
    </div>
  </form>
</template>

<style scoped>
.request { display: grid; gap: 6px; }
textarea { margin: 0; min-height: 5.6rem; field-sizing: content; max-height: 18rem; resize: vertical; font-size: 1.05rem; }
.below { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: var(--s3) var(--s5); margin-top: var(--s1); }
.below > p { flex: 1 1 20rem; max-width: 40rem; }
.actions { align-items: center; }
.near { color: var(--warn); font-weight: 650; }
</style>
