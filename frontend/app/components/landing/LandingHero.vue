<script setup lang="ts">
const { t } = useLanguage()
const paused = ref(false)
const state = ref<'loading' | 'running' | 'paused' | 'still' | 'unavailable'>('loading')
const copy = useTemplateRef<HTMLElement>('copy')
</script>

<template>
  <section class="hero" aria-labelledby="headline">
    <div ref="copy" class="copy">
      <h1 id="headline">{{ t('home.h1') }} <em class="serif">{{ t('home.h1.accent') }}</em></h1>
      <p>{{ t('home.lead') }}</p>
      <div class="actions">
        <NuxtLink to="/login" class="button primary">{{ t('home.start') }} <AppIcon name="arrow" /></NuxtLink>
        <a href="#how" class="button">{{ t('home.how') }}</a>
      </div>
    </div>
    <ClientOnly><LandingParticleNetwork v-if="copy" v-model:state="state" :paused="paused" :text="copy" /></ClientOnly>
    <!-- Present once the animation can move, at every screen size. -->
    <button v-if="state === 'running' || paused" class="compact motion" @click="paused = !paused">{{ t(paused ? 'home.play' : 'home.pause') }}</button>
  </section>
</template>

<style scoped>
/* The whole first screen, also behind the header. */
.hero { position: relative; isolation: isolate; overflow: hidden; display: grid; justify-items: center; align-content: start; min-height: 100svh; margin-top: calc(-1 * var(--site-header)); padding: clamp(100px, 14vh, 180px) var(--s5) 32vh; text-align: center; }
.copy { display: grid; justify-items: center; gap: var(--s5); max-width: 760px; }
h1 { font-size: var(--text-display); font-weight: 500; line-height: 1.1; letter-spacing: -.03em; }
.copy > p { max-width: 44rem; font-size: 1.15rem; line-height: 1.5; color: var(--ink-2); }
.actions { justify-content: center; gap: var(--s3); }
.actions .button { min-height: 50px; padding: 0 26px; font-size: 1.02rem; border-radius: var(--radius-pill); }
.network { z-index: -1; }
.motion { position: absolute; right: var(--s5); bottom: var(--s5); border-radius: var(--radius-pill); }
@media (max-width: 40rem) { .hero { padding: 104px var(--s4) 32vh; } .copy { gap: var(--s4); } .copy > p { font-size: 1.05rem; } .actions .button { padding: 0 20px; } .motion { right: var(--s4); bottom: var(--s4); } }
</style>
