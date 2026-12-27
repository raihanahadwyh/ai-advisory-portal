<script setup lang="ts">
const { t } = useLanguage()
const { user } = useAuth()
const route = useRoute()
const open = ref(false) // the menu on small screens
const toggleButton = useTemplateRef<HTMLButtonElement>('toggle')

const links = computed(() => [
  { to: '/recommendations', text: t('nav.find') },
  { to: '/#how', text: t('nav.how') },
  { to: '/#answers', text: t('nav.answers') },
  { to: '/#about', text: t('nav.about') },
])
// On the home page the header lies on the first screen until the page is scrolled.
const scrolled = ref(false)
const look = () => (scrolled.value = window.scrollY > 24)
onMounted(() => {
  look()
  window.addEventListener('scroll', look, { passive: true })
})
onBeforeUnmount(() => window.removeEventListener('scroll', look))
watch(() => route.fullPath, () => (open.value = false))
function escape() {
  if (!open.value) return
  open.value = false
  toggleButton.value?.focus()
}
</script>

<template>
  <header class="no-print" :class="{ clear: route.meta.full && !scrolled && !open }" @keydown.esc="escape">
    <div class="bar">
      <NuxtLink to="/" class="brand" :aria-label="t('portal.home')"><BrandLogo /></NuxtLink>
      <button ref="toggle" class="toggle" :aria-expanded="open" aria-controls="site-menu" @click="open = !open">
        <AppIcon :name="open ? 'close' : 'menu'" /><span>{{ t('menu') }}</span>
      </button>
      <div id="site-menu" class="menu" :class="{ open }">
        <nav :aria-label="t('nav.main')"><NuxtLink v-for="l in links" :key="l.to" :to="l.to">{{ l.text }}</NuxtLink></nav>
        <SitePreferences />
        <NuxtLink :to="user ? '/overview' : '/login'" class="button compact login">{{ t(user ? 'nav.workspace' : 'nav.login') }}</NuxtLink>
      </div>
    </div>
  </header>
</template>

<style scoped>
header { position: sticky; top: 0; z-index: 20; background: var(--surface); border-bottom: 1px solid var(--line); transition: background var(--calm), border-color var(--calm); }
header.clear { background: transparent; border-color: transparent; }
.bar { display: flex; align-items: center; justify-content: space-between; gap: var(--s5); max-width: calc(var(--width) + 2 * var(--s5)); min-height: 76px; margin: 0 auto; padding: 0 var(--s5); }
.brand { text-decoration: none; }
.toggle { display: none; }
.menu { display: flex; align-items: center; gap: var(--s4); }
nav { display: flex; gap: var(--s1); }
nav a { padding: 9px 11px; font-size: .95rem; font-weight: 600; color: var(--ink-2); text-decoration: none; border-radius: var(--radius-control); }
nav a:hover { color: var(--ink); background: var(--hover); }
nav a[aria-current='page']:not([href*='#']) { color: var(--accent); box-shadow: inset 0 -2px var(--accent); border-radius: 0; }
.login { min-height: 40px; white-space: nowrap; }
@media (max-width: 70rem) {
  .toggle { display: inline-flex; min-height: 42px; padding: 0 14px; }
  .menu { display: none; }
  .menu.open { position: absolute; inset: 100% 0 auto; display: grid; gap: var(--s4); padding: var(--s4) var(--s5) var(--s5); background: var(--surface); border-bottom: 1px solid var(--line); box-shadow: var(--shadow-raised); }
  nav { display: grid; }
  nav a { padding: 12px; font-size: 1.05rem; }
  .login { min-height: 46px; }
}
@media (max-width: 40rem) { .bar { min-height: 68px; padding: 0 var(--s4); } }
@media (max-width: 24rem) { .toggle { width: 44px; padding: 0; } .toggle span { position: absolute; clip-path: inset(50%); } }
</style>
