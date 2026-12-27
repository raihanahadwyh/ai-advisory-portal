<script setup lang="ts">
const { t } = useLanguage()
const { theme } = useTheme()
const paused = ref(false)
const state = ref<'loading' | 'running' | 'paused' | 'still' | 'unavailable'>('loading')
</script>

<template>
  <section class="hero" aria-labelledby="headline">
    <div class="words">
      <h1 id="headline">{{ t('home.title') }}</h1>
      <p class="lead">{{ t('home.lead') }}</p>
      <div class="actions">
        <NuxtLink to="/recommendations" class="button primary">{{ t('nav.find') }} <AppIcon name="arrow" /></NuxtLink>
        <NuxtLink to="/login" class="button">{{ t('nav.login') }}</NuxtLink>
      </div>
      <p class="muted">{{ t('home.free') }}</p>
    </div>
    <div class="scene">
      <ClientOnly><LandingParticleNetwork :key="theme" v-model:state="state" :paused="paused" /></ClientOnly>
      <!-- Always present once the animation can move, at every screen size. -->
      <button v-if="state === 'running' || paused" class="compact motion" @click="paused = !paused">{{ t(paused ? 'home.play' : 'home.pause') }}</button>
    </div>
  </section>
</template>

<style scoped>
.hero { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); align-items: center; gap: var(--s5) var(--s7); min-height: 27rem; }
.words { display: grid; gap: var(--s5); }
h1 { font-size: var(--text-display); font-weight: 750; line-height: 1.12; letter-spacing: -.03em; }
.lead { max-width: 34rem; font-size: 1.2rem; line-height: 1.55; color: var(--ink-2); }
.actions { gap: var(--s3); }
.actions .button { min-height: 52px; padding: 0 24px; font-size: 1.05rem; }
.scene { position: relative; align-self: stretch; min-height: 23rem; }
.motion { position: absolute; right: 0; bottom: 0; white-space: nowrap; }
@media (max-width: 56rem) {
  .hero { grid-template-columns: minmax(0, 1fr); }
  .scene { min-height: 15rem; }
}
</style>
