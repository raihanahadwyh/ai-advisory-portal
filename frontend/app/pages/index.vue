<script setup lang="ts">
definePageMeta({ layout: 'public', full: true })
const { t } = useLanguage()
const service = useService()
useHead({ title: () => t('home.title') })
useSeoMeta({ description: () => t('home.lead') })
const steps = ['home.step1', 'home.step2', 'home.step3'] as const
const promises = ['home.about1', 'home.about2', 'home.about3', 'home.about4'] as const
</script>

<template>
  <div class="home">
    <LandingHero />

    <section id="how" aria-labelledby="how-title">
      <h2 id="how-title">{{ t('home.how') }}</h2>
      <p class="lead">{{ t('home.how.lead') }}</p>
      <ol>
        <li v-for="step in steps" :key="step"><h3>{{ t(step) }}</h3><p>{{ t(`${step}.text`, { n: service?.products ?? 18 }) }}</p></li>
      </ol>
      <NuxtLink to="/recommendations" class="button primary">{{ t('nav.find') }}</NuxtLink>
    </section>

    <section id="answers" class="answers" aria-labelledby="answers-title">
      <div>
        <h2 id="answers-title">{{ t('home.answers') }}</h2>
        <p class="lead">{{ t('home.answers.lead') }}</p>
        <NuxtLink to="/questions" class="button">{{ t('nav.ask') }}</NuxtLink>
      </div>
      <!-- Fixed text, checked against PDF page 8 of the guideline it names. Update it if the source changes. -->
      <figure class="panel">
        <figcaption class="hint">{{ t('home.example') }}</figcaption>
        <p><strong>{{ t('home.example.q') }}</strong></p>
        <p>{{ t('home.example.a') }}</p>
        <p class="source"><AppIcon name="documents" :size="18" />{{ t('home.example.source') }}</p>
      </figure>
    </section>

    <section id="about" aria-labelledby="about-title">
      <h2 id="about-title">{{ t('home.about') }}</h2>
      <dl>
        <div v-for="p in promises" :key="p"><dt>{{ t(p) }}</dt><dd>{{ t(`${p}.text`) }}</dd></div>
      </dl>
      <p><NuxtLink to="/how-we-match">{{ t('footer.match') }}</NuxtLink></p>
    </section>
  </div>
</template>

<style scoped>
.home { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--s8); padding-bottom: var(--s8); }
section:not(.hero) { width: calc(100% - 2 * var(--s5)); max-width: var(--width); margin-inline: auto; display: grid; gap: var(--s5); justify-items: start; padding-top: var(--s7); border-top: 1px solid var(--line); }
h2 { font-size: clamp(1.5rem, 2.6vw, 1.95rem); letter-spacing: -.02em; }
.lead { max-width: 44rem; font-size: 1.08rem; color: var(--ink-2); }
ol { counter-reset: step; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr)); gap: var(--s5) var(--s6); width: 100%; padding: 0; list-style: none; }
li { counter-increment: step; display: grid; grid-template-columns: 2.2rem minmax(0, 1fr); align-content: start; gap: var(--s1) var(--s3); }
li::before { content: counter(step); grid-row: span 2; display: grid; place-items: center; width: 2.2rem; height: 2.2rem; font-weight: 750; color: var(--on-accent); background: var(--accent); border-radius: 50%; }
li h3 { align-self: center; }
li p, dd { color: var(--ink-2); }
.answers { grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr); align-items: center; gap: var(--s5) var(--s7); }
.answers > div { display: grid; gap: var(--s4); justify-items: start; }
.answers .panel { display: grid; gap: var(--s3); }
.source { display: flex; gap: var(--s2); padding-top: var(--s3); font-size: .95rem; color: var(--ink-2); border-top: 1px solid var(--line); }
.source svg { flex: none; margin-top: 3px; color: var(--accent); }
dl { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr)); gap: var(--s5) var(--s7); }
dt { margin-bottom: var(--s1); font-weight: 700; }
@media (max-width: 56rem) { .home { gap: var(--s7); } .answers { grid-template-columns: minmax(0, 1fr); } }
</style>
