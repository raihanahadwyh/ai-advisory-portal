<script setup lang="ts">
import type { IconName } from '~/components/AppIcon.vue'

const { user, logout } = useAuth()
const route = useRoute()
const open = ref(false) // the menu on small screens

const groups = computed(() => {
  const advisory: { to: string; text: string; icon: IconName }[] = [
    { to: '/overview', text: 'Overview', icon: 'home' },
    { to: '/questions', text: 'Ask a question', icon: 'question' },
    { to: '/recommendations', text: 'Find a solution', icon: 'solution' },
  ]
  const admin: typeof advisory = [
    { to: '/admin/documents', text: 'Documents', icon: 'documents' },
    { to: '/admin/logs', text: 'Query log', icon: 'log' },
  ]
  return [{ name: 'Advisory', links: advisory }, ...(user.value?.role === 'admin' ? [{ name: 'Administration', links: admin }] : [])]
})
watch(() => route.path, () => (open.value = false))
</script>

<template>
  <div class="frame">
    <a class="skip" href="#main">Skip to content</a>
    <aside v-if="user" class="sidebar" @keydown.esc="open = false">
      <div class="top">
        <NuxtLink to="/overview" class="brand" aria-label="AI Advisory Portal, overview"><BrandLogo /></NuxtLink>
        <button class="menu compact" :aria-expanded="open" aria-controls="menu" @click="open = !open">
          <AppIcon :name="open ? 'close' : 'menu'" :size="16" /> {{ open ? 'Close' : 'Menu' }}
        </button>
      </div>
      <div id="menu" class="collapsible" :class="{ open }">
        <nav aria-label="Main">
          <div v-for="group in groups" :key="group.name">
            <p class="label">{{ group.name }}</p>
            <NuxtLink v-for="link in group.links" :key="link.to" :to="link.to"><AppIcon :name="link.icon" />{{ link.text }}</NuxtLink>
          </div>
        </nav>
        <div class="account">
          <span>{{ user.email }}<small>{{ user.role === 'admin' ? 'Admin' : 'Public user' }}</small></span>
          <button class="compact" @click="logout">Sign out</button>
        </div>
      </div>
    </aside>
    <main id="main" tabindex="-1"><slot /></main>
  </div>
</template>

<style scoped>
.frame { display: grid; grid-template-columns: var(--sidebar) minmax(0, 1fr); min-height: 100dvh; }
.sidebar { position: sticky; top: 0; z-index: 10; display: flex; flex-direction: column; height: 100dvh; background: var(--surface); border-right: 1px solid var(--line); }
.top { padding: 26px var(--s5) var(--s5); }
.brand { display: flex; text-decoration: none; }
.menu { display: none; }
.collapsible { flex: 1; display: flex; flex-direction: column; justify-content: space-between; gap: var(--s6); min-height: 0; overflow-y: auto; }
nav { display: grid; gap: var(--s5); padding: var(--s3) var(--s3) 0; }
nav .label { padding: 0 var(--s3) var(--s2); }
nav a { position: relative; display: flex; align-items: center; gap: var(--s3); min-height: 42px; padding: 0 var(--s3); font-size: .92rem; font-weight: 500; color: var(--ink-2); text-decoration: none; border-radius: var(--radius-panel); transition: background var(--quick), color var(--quick); }
nav a svg { color: var(--accent-2); }
nav a:hover { color: var(--ink); background: var(--raised); }
nav a.router-link-active { font-weight: 650; color: var(--ink); background: var(--hover); }
nav a.router-link-active svg { color: var(--accent); }
nav a.router-link-active::before { content: ''; position: absolute; left: calc(-1 * var(--s3)); width: 2px; height: 22px; background: var(--accent); }
.account { display: grid; gap: var(--s3); padding: var(--s4) var(--s5) var(--s5); font-size: var(--text-small); line-height: 1.45; border-top: 1px solid var(--line); overflow-wrap: anywhere; }
.account small { display: block; color: var(--ink-3); }
.account button { justify-self: start; }
main { width: 100%; max-width: calc(var(--width) + 2 * var(--s7)); margin: 0 auto; padding: var(--s7) var(--s7) var(--s8); outline: none; }

@media (max-width: 62rem) {
  .frame { display: block; }
  .sidebar { display: block; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }
  .top { display: flex; align-items: center; justify-content: space-between; height: var(--topbar); padding: 0 var(--s5); }
  .menu { display: inline-flex; }
  .collapsible { display: none; }
  .collapsible.open { position: absolute; inset: 100% 0 auto; display: flex; max-height: calc(100dvh - var(--topbar)); background: var(--surface); border-bottom: 1px solid var(--line); box-shadow: var(--shadow-raised); }
  nav a { min-height: 46px; }
  .account { grid-template-columns: 1fr auto; align-items: center; }
  main { padding: var(--s6) var(--s5) var(--s7); }
}
@media (max-width: 40rem) { .top { padding: 0 var(--s4); } main { padding: var(--s5) var(--s4) var(--s6); } }
</style>
