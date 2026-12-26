<script setup lang="ts">
const paused = ref(false)
const state = ref<'loading' | 'running' | 'paused' | 'still' | 'unavailable'>('loading')
</script>

<template>
  <section class="hero" aria-labelledby="headline">
    <LandingParticleNetwork v-model:state="state" :paused="paused" />
    <div class="shade" aria-hidden="true" />
    <LandingHeader />
    <div class="content">
      <h1 id="headline">Advice on public sector AI, with the page to prove it</h1>
      <p>Ask about Malaysia's official AI and digital economy documents, or describe a need and compare technology that fits. In Bahasa Melayu or English.</p>
      <div class="actions">
        <NuxtLink to="/login" class="button start">Sign in to start</NuxtLink>
        <a href="#documents" class="button more">See an example answer</a>
      </div>
    </div>
    <button v-if="state === 'running' || paused" class="motion" @click="paused = !paused">
      {{ paused ? 'Play background' : 'Pause background' }}
    </button>
  </section>
</template>

<style scoped>
.hero { position: relative; isolation: isolate; display: flex; flex-direction: column; min-height: min(100svh, 60rem); background: var(--night); }
.network { z-index: -2; }
.shade { position: absolute; inset: 0; z-index: -1; pointer-events: none; background: linear-gradient(90deg, rgb(8 19 18 / .88) 8%, rgb(8 19 18 / .62) 40%, transparent 68%), linear-gradient(0deg, var(--night), transparent 22%); }
.content { display: grid; gap: var(--s5); align-content: center; flex: 1; width: 100%; max-width: var(--width); margin: 0 auto; padding: var(--s6) var(--s5) 7rem; }
h1 { max-width: 13.5em; font-size: var(--text-display); font-weight: 600; line-height: 1.06; letter-spacing: -.03em; }
p { max-width: 34rem; font-size: 1.15rem; color: #c3d3d0; }
.actions { display: flex; flex-wrap: wrap; gap: var(--s3); margin-top: var(--s2); }
.actions .button { min-height: 48px; padding: 0 var(--s5); font-size: 1rem; }
.start { color: var(--night); background: var(--night-accent); border-color: var(--night-accent); }
.start:hover { color: var(--night); background: var(--night-highlight); border-color: var(--night-highlight); }
.more { color: var(--ink); background: rgb(8 19 18 / .6); border-color: #5d7a75; }
.more:hover { color: var(--ink); background: var(--night-line); }
.motion { position: absolute; right: var(--s5); bottom: var(--s5); min-height: 32px; padding: 0 var(--s3); font-size: var(--text-small); font-weight: 400; color: var(--ink-2); background: rgb(8 19 18 / .7); border-color: var(--night-line); }
.motion:hover:not(:disabled) { color: var(--ink); background: var(--night-line); }
@media (max-width: 48rem) { .shade { background: linear-gradient(180deg, rgb(8 19 18 / .1), rgb(8 19 18 / .62) 35%, rgb(8 19 18 / .55) 65%, transparent), linear-gradient(0deg, var(--night), transparent 22%); } }
@media (max-width: 40rem) { .content { padding-inline: var(--s4); } p { font-size: 1.05rem; } .motion { right: var(--s4); } }
</style>
