<script setup lang="ts">
const paused = ref(false)
const state = ref<'loading' | 'running' | 'paused' | 'still' | 'unavailable'>('loading')
const words = useTemplateRef<HTMLElement>('words')
</script>

<template>
  <section id="top" class="hero" aria-labelledby="headline">
    <LandingParticleNetwork v-model:state="state" :paused="paused" :text="words" />
    <div class="content">
      <div ref="words" class="words">
        <p class="label">AI intelligence · Policy · Technology</p>
        <h1 id="headline">Navigate AI with <span class="serif">clarity and confidence.</span></h1>
        <p class="lead">Understand Malaysia's AI landscape, explore authoritative guidance, and discover technology aligned with your needs — all in one intelligent advisory platform.</p>
        <div class="actions">
          <NuxtLink to="/login" class="button primary">Get started <AppIcon name="arrow" /></NuxtLink>
          <a href="#landscape" class="button">Learn more</a>
        </div>
      </div>
    </div>
    <a href="#landscape" class="scroll" ><i /><span>Scroll</span></a>
    <button v-if="state === 'running' || paused" class="motion" @click="paused = !paused">{{ paused ? 'Play background' : 'Pause background' }}</button>
  </section>
</template>

<style scoped>
.hero { position: relative; isolation: isolate; display: flex; min-height: max(100svh, 54rem); }
.network { z-index: -1; }
.hero::after { content: ''; position: absolute; inset: auto 0 0; z-index: -1; height: 24%; pointer-events: none; background: linear-gradient(transparent, var(--page)); }
.content { flex: 1; display: grid; justify-items: center; align-content: start; padding: clamp(7.5rem, 17svh, 10.5rem) var(--s5) 0; }
.words { display: grid; justify-items: center; gap: var(--s5); text-align: center; }
.label { letter-spacing: .2em; color: var(--ink-2); }
h1 { font-size: var(--text-display); font-weight: 400; line-height: 1; letter-spacing: -.045em; }
h1 .serif { display: block; margin-top: .04em; font-size: 1.16em; line-height: 1; letter-spacing: -.02em; color: var(--accent); }
.lead { max-width: 35rem; font-size: 1.05rem; color: var(--ink-2); }
.actions { display: flex; flex-wrap: wrap; justify-content: center; gap: var(--s3); }
.actions .button { min-height: 50px; padding: 0 26px; font-size: .98rem; }
.actions .primary svg { transition: transform var(--quick); }
.actions .primary:hover svg { transform: translateX(4px); }
.scroll { position: absolute; bottom: 22px; left: var(--s5); display: flex; align-items: center; gap: var(--s3); min-height: 32px; font-size: .78rem; font-weight: 500; color: var(--ink-2); text-decoration: none; }
.scroll::before { content: ''; width: 20px; height: 32px; border: 1px solid var(--line-control); border-radius: var(--radius-pill); }
.scroll i { position: absolute; top: 7px; left: 9px; width: 2px; height: 6px; background: var(--ink); border-radius: 2px; animation: hint 2.6s ease-in-out infinite; }
@keyframes hint { 0%, 100% { opacity: .9; } 55% { opacity: 0; transform: translateY(11px); } 56% { transform: none; } }
.motion { position: absolute; right: var(--s5); bottom: 22px; min-height: 32px; padding: 0 14px; font-size: .78rem; font-weight: 500; color: var(--ink-2); background: rgb(8 8 11 / .7); border-color: var(--line); }
@media (max-width: 40rem) { .content { padding-inline: var(--s4); } .label { letter-spacing: .12em; } .lead { font-size: 1rem; } .motion { right: var(--s4); } .scroll { left: var(--s4); } }
</style>
