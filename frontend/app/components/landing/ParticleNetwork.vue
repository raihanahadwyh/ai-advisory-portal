<script setup lang="ts">
import type { Network, NetworkState } from '~/particles/network'
import type { Stage } from '~/particles/timeline'

const props = defineProps<{ paused: boolean }>()
const state = defineModel<NetworkState | 'loading'>('state', { default: 'loading' })
const quality = ref(0)
const stage = ref<Stage>('field')
const host = useTemplateRef<HTMLElement>('host')
const top = useTemplateRef<HTMLElement>('top') // the scene stays below this
const { theme } = useTheme() // the parent creates this component again when the theme changes
let network: Network | null = null // not reactive: Vue has no part in the animation
let gone = false

onMounted(async () => {
  try {
    // Loaded after the page is readable, in its own file, and only on this page.
    const { createNetwork } = await import('~/particles/network')
    if (gone || !host.value || !top.value) return // the visitor left while it was loading
    network = createNetwork(host.value, top.value, theme.value, (value, level, part) => {
      state.value = value
      quality.value = level
      stage.value = part
    })
    if (props.paused) network?.setPaused(true)
  } catch (error) {
    console.warn('The background animation could not start:', error instanceof Error ? error.message : 'unknown reason')
  }
  if (!network && !gone) {
    state.value = 'unavailable'
    console.info('WebGL is unavailable, so a still picture is shown.')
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
  <div ref="host" class="network" :class="{ ready: state !== 'loading' && state !== 'unavailable' }" :data-state="state" :data-stage="stage" :data-quality="quality" aria-hidden="true">
    <i ref="top" />
    <ParticleFigure v-if="state === 'unavailable'" shape="robot" :count="3500" :turn="-0.2" :tilt="0.02" />
  </div>
</template>

<style scoped>
.network { position: absolute; inset: 0; overflow: hidden; pointer-events: none; mask-image: radial-gradient(closest-side, #000 62%, transparent); }
i { position: absolute; top: 12%; left: 50%; width: 1px; height: 1px; }
.network :deep(> canvas) { display: block; width: 100%; height: 100%; opacity: 0; transition: opacity 1.2s ease-out; }
.network.ready :deep(> canvas) { opacity: 1; }
.figure { position: absolute; inset: 12% 0 0; height: auto; }
</style>
