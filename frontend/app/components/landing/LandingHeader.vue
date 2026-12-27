<script setup lang="ts">
const lifted = ref(false)
const look = () => (lifted.value = scrollY > 24)
onMounted(() => { look(); addEventListener('scroll', look, { passive: true }) })
onBeforeUnmount(() => removeEventListener('scroll', look))
</script>

<template>
  <header :class="{ lifted }">
    <div>
      <a href="#top" class="brand" aria-label="AI Advisory Portal, home"><BrandLogo /></a>
      <nav aria-label="Page sections">
        <a href="#top">Home</a>
        <a href="#advisory">Advisory</a>
        <a href="#technology">Technology</a>
        <a href="#about">About</a>
      </nav>
      <NuxtLink to="/login" class="button compact">Log in</NuxtLink>
    </div>
  </header>
</template>

<style scoped>
header { position: fixed; inset: 0 0 auto; z-index: 20; border-bottom: 1px solid transparent; transition: background var(--calm), border-color var(--calm); }
.lifted { background: rgb(23 22 29 / .82); border-color: var(--line); backdrop-filter: blur(14px); }
header > div { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: var(--s5); max-width: 84rem; min-height: 72px; margin: 0 auto; padding: 0 var(--s6); }
.brand { display: flex; width: fit-content; text-decoration: none; }
nav { display: flex; gap: var(--s6); }
nav a { padding: var(--s2) 0; font-size: .9rem; font-weight: 500; color: var(--ink-2); text-decoration: none; transition: color var(--quick); }
nav a:hover { color: var(--ink); }
.button { justify-self: end; min-height: 38px; }
@media (max-width: 52rem) { header > div { grid-template-columns: 1fr auto; padding: 0 var(--s4); min-height: 64px; } nav { display: none; } }
</style>
