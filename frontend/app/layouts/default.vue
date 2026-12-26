<script setup lang="ts">
const { user, logout } = useAuth()
const route = useRoute()
const open = ref(false) // the menu on narrow screens

const links = computed(() => [
  { to: '/overview', text: 'Overview' },
  { to: '/questions', text: 'Ask' },
  { to: '/recommendations', text: 'Find a solution' },
  ...(user.value?.role === 'admin'
    ? [{ to: '/admin/documents', text: 'Documents' }, { to: '/admin/logs', text: 'Query log' }]
    : []),
])
watch(() => route.path, () => (open.value = false))
</script>

<template>
  <div>
    <a class="skip" href="#main">Skip to content</a>
    <header v-if="user" class="bar" @keydown.esc="open = false">
      <div class="inner">
        <NuxtLink to="/overview" class="brand" aria-label="AI Advisory Portal, overview"><BrandLogo /></NuxtLink>
        <button class="menu compact" :aria-expanded="open" aria-controls="menu" @click="open = !open">
          {{ open ? 'Close' : 'Menu' }}
        </button>
        <div id="menu" class="collapsible" :class="{ open }">
          <nav aria-label="Main">
            <NuxtLink v-for="link in links" :key="link.to" :to="link.to">{{ link.text }}</NuxtLink>
          </nav>
          <div class="account">
            <span>{{ user.email }}<small class="muted">{{ user.role === 'admin' ? 'Admin' : 'Public user' }}</small></span>
            <button class="compact" @click="logout">Sign out</button>
          </div>
        </div>
      </div>
    </header>
    <main id="main" tabindex="-1"><slot /></main>
  </div>
</template>

<style scoped>
.bar { position: sticky; top: 0; z-index: 10; background: var(--surface); border-bottom: 1px solid var(--line); }
.inner { display: flex; align-items: center; gap: var(--s6); max-width: var(--width); min-height: var(--header-height); margin: 0 auto; padding: 0 var(--s5); }
.brand { display: flex; text-decoration: none; }
.menu { display: none; margin-left: auto; }
.collapsible { flex: 1; display: flex; align-items: center; justify-content: space-between; gap: var(--s5); }
nav { display: flex; gap: var(--s5); }
nav a { display: flex; align-items: center; height: var(--header-height); color: var(--ink-2); font-size: .95rem; text-decoration: none; white-space: nowrap; border-block: 3px solid transparent; transition: color var(--quick); }
nav a:hover { color: var(--ink); }
nav a.router-link-active { color: var(--ink); font-weight: 650; border-bottom-color: var(--accent); }
.account { display: flex; align-items: center; gap: var(--s4); font-size: var(--text-small); line-height: 1.35; }
.account small { display: block; }
main { max-width: var(--width); margin: 0 auto; padding: var(--s7) var(--s5) var(--s8); outline: none; }

@media (max-width: 62rem) {
  .menu { display: inline-flex; }
  .collapsible { display: none; }
  .collapsible.open { position: absolute; inset: 100% 0 auto; display: grid; align-items: stretch; justify-content: stretch; gap: var(--s3); padding: var(--s3) var(--s5) var(--s5); background: var(--surface); border-bottom: 1px solid var(--line); box-shadow: var(--shadow-raised); }
  nav { display: grid; gap: 0; }
  nav a { height: 48px; border: 0; border-bottom: 1px solid var(--line); }
  nav a.router-link-active { border-bottom-color: var(--accent); }
  .account { justify-content: space-between; }
}
@media (max-width: 40rem) { main { padding: var(--s6) var(--s4) var(--s7); } .inner { padding: 0 var(--s4); } }
</style>
