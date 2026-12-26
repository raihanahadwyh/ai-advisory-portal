<template>
  <header>
    <NuxtLink to="/" class="brand" aria-label="AI Advisory Portal, home"><BrandLogo /></NuxtLink>
    <nav aria-label="Page sections">
      <a href="#documents">Document answers</a>
      <a href="#solutions">Solutions</a>
      <a href="#safeguards">Safeguards</a>
    </nav>
    <NuxtLink to="/login" class="button">Sign in</NuxtLink>
  </header>
</template>

<style scoped>
header { position: relative; z-index: 2; display: flex; align-items: center; gap: var(--s6); width: 100%; max-width: var(--width); min-height: 80px; margin: 0 auto; padding: 0 var(--s5); }
.brand { display: flex; text-decoration: none; }
nav { display: flex; gap: var(--s5); margin: 0 auto 0 var(--s4); }
nav a { padding: var(--s2) 0; font-size: .95rem; color: var(--ink-2); text-decoration: none; transition: color var(--quick); }
nav a:hover { color: var(--ink); }
.button { color: var(--ink); background: rgb(8 19 18 / .6); border-color: #5d7a75; }
.button:hover { color: var(--night); background: var(--night-highlight); border-color: var(--night-highlight); }
@media (max-width: 48rem) { nav { display: none; } header { justify-content: space-between; } }
@media (max-width: 40rem) { header { padding: 0 var(--s4); } }
</style>
