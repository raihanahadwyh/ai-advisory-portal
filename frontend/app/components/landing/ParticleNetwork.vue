<script setup lang="ts">
import type { Network, NetworkState } from '~/particles/network'

const props = defineProps<{ paused: boolean }>()
const state = defineModel<NetworkState | 'loading'>('state', { default: 'loading' })
const quality = ref(0)
const host = useTemplateRef<HTMLElement>('host')
let network: Network | null = null // not reactive: Vue has no part in the animation
let gone = false

onMounted(async () => {
  try {
    // Loaded after the page is readable, in its own file, and only on this page.
    const { createNetwork } = await import('~/particles/network')
    if (gone || !host.value) return // the visitor left while it was loading
    network = createNetwork(host.value, (value, level) => {
      state.value = value
      quality.value = level
    })
    if (props.paused) network?.setPaused(true)
  } catch (error) {
    console.warn('The background animation could not start:', error instanceof Error ? error.message : 'unknown reason')
  }
  if (!network && !gone) {
    state.value = 'unavailable'
    console.info('WebGL is unavailable, so the still background is shown.')
  }
})
watch(() => props.paused, (value) => network?.setPaused(value))
onBeforeUnmount(() => {
  gone = true
  network?.destroy()
  network = null
})
</script>

<template>
  <div ref="host" class="network" :class="{ ready: state !== 'loading' && state !== 'unavailable' }" :data-state="state" :data-quality="quality" aria-hidden="true" />
</template>

<style scoped>
/* The gradients are what a visitor sees before the network loads, or if it never does. */
.network { position: absolute; inset: 0; overflow: hidden; pointer-events: none; background: radial-gradient(60% 80% at 82% 45%, rgb(27 101 93 / .3), rgb(27 101 93 / .12) 45%, transparent); }
.network :deep(canvas) { display: block; width: 100%; height: 100%; opacity: 0; transition: opacity 1.2s ease-out; }
.network.ready :deep(canvas) { opacity: 1; }
</style>
