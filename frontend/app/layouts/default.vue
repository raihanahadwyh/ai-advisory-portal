<script setup lang="ts">
import type { IconName } from '~/components/AppIcon.vue'

const { t } = useLanguage()
const { user, logout } = useAuth()
const route = useRoute()
const open = ref(false) // the menu on small screens
const toggleButton = useTemplateRef<HTMLButtonElement>('toggle')

const groups = computed(() => {
  const services: { to: string; text: string; icon: IconName }[] = [
    { to: '/overview', text: t('nav.overview'), icon: 'home' },
    { to: '/questions', text: t('nav.ask'), icon: 'question' },
    { to: '/recommendations', text: t('nav.find'), icon: 'solution' },
  ]
  const manage: typeof services = [
    ...(user.value?.role === 'admin'
      ? [{ to: '/documents', text: t('nav.documents'), icon: 'documents' as const }, { to: '/catalogue', text: t('nav.catalogue'), icon: 'catalogue' as const }, { to: '/admin/logs', text: t('nav.log'), icon: 'log' as const }]
      : []),
  ]
  return [{ name: t('nav.services'), links: services }, ...(manage.length ? [{ name: t('nav.manage'), links: manage }] : [])]
})
watch(() => route.path, () => (open.value = false))
function escape() {
  if (!open.value) return
  open.value = false
  toggleButton.value?.focus()
}
</script>

<template>
  <div class="frame">
    <a class="skip" href="#main">{{ t('skip') }}</a>
    <header v-if="user" class="sidebar no-print" @keydown.esc="escape">
      <div class="top">
        <NuxtLink to="/" class="brand" :aria-label="t('portal.home')"><BrandLogo /></NuxtLink>
        <button ref="toggle" class="toggle" :aria-expanded="open" aria-controls="menu" @click="open = !open">
          <AppIcon :name="open ? 'close' : 'menu'" /><span>{{ t('menu') }}</span>
        </button>
      </div>
      <div id="menu" class="collapsible" :class="{ open }">
        <nav :aria-label="t('nav.main')">
          <div v-for="group in groups" :key="group.name">
            <p>{{ group.name }}</p>
            <NuxtLink v-for="link in group.links" :key="link.to" :to="link.to"><AppIcon :name="link.icon" />{{ link.text }}</NuxtLink>
          </div>
        </nav>
        <div class="account">
          <SitePreferences />
          <p><strong>{{ t(`role.${user.role}`) }}</strong><br>{{ user.email }}</p>
          <button class="compact" @click="logout">{{ t('nav.logout') }}</button>
        </div>
      </div>
    </header>
    <div class="content">
      <main id="main" tabindex="-1" :class="{ chat: route.meta.chat }"><slot /></main>
      <!-- In a chat the message box takes the bottom of the page. -->
      <SiteFooter v-if="!route.meta.chat" />
    </div>
  </div>
</template>

<style scoped>
.frame { display: grid; grid-template-columns: var(--sidebar) minmax(0, 1fr); min-height: 100dvh; }
.sidebar { position: sticky; top: 0; z-index: 10; display: flex; flex-direction: column; height: 100dvh; background: var(--surface); border-right: 1px solid var(--line); }
.top { padding: var(--s5) var(--s4) var(--s4); }
.brand { text-decoration: none; }
.toggle { display: none; }
.collapsible { flex: 1; display: flex; flex-direction: column; justify-content: space-between; gap: var(--s5); min-height: 0; overflow-y: auto; }
nav { display: grid; gap: var(--s5); padding: var(--s2) var(--s3); }
nav p { padding: 0 var(--s3) var(--s1); font-size: var(--text-label); font-weight: 650; color: var(--ink-3); }
nav a { display: flex; align-items: center; gap: var(--s3); min-height: 44px; padding: 0 var(--s3); font-size: .97rem; font-weight: 550; color: var(--ink-2); text-decoration: none; border-radius: var(--radius-control); }
nav a:hover { color: var(--ink); background: var(--hover); }
nav a.router-link-active { font-weight: 700; color: var(--accent); background: var(--accent-soft); }
.account { display: grid; gap: var(--s3); justify-items: start; padding: var(--s4); font-size: var(--text-small); color: var(--ink-2); border-top: 1px solid var(--line); overflow-wrap: anywhere; }
.account strong { color: var(--ink); }
.content { display: flex; flex-direction: column; min-width: 0; }
main { flex: 1; width: 100%; max-width: calc(var(--width) + 2 * var(--s6)); margin: 0 auto; padding: var(--s6) var(--s6) var(--s7); outline: none; }

main.chat { display: flex; flex-direction: column; padding-bottom: 0; }
@media (max-width: 64rem) {
  .frame { display: flex; flex-direction: column; }
  .content { flex: 1; }
  .sidebar { display: block; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }
  .top { display: flex; align-items: center; justify-content: space-between; min-height: 68px; padding: 0 var(--s5); }
  .toggle { display: inline-flex; min-height: 42px; padding: 0 14px; }
  .collapsible { display: none; }
  .collapsible.open { position: absolute; inset: 100% 0 auto; display: flex; max-height: calc(100dvh - 68px); background: var(--surface); border-bottom: 1px solid var(--line); box-shadow: var(--shadow-raised); }
  main { padding: var(--s5); }
  main.chat { padding-bottom: 0; }
}
@media (max-width: 40rem) { .top { padding: 0 var(--s4); } main { padding: var(--s5) var(--s4) var(--s6); } main.chat { padding: var(--s4) var(--s4) 0; } }
@media (max-width: 24rem) { .toggle { width: 44px; padding: 0; } .toggle span { position: absolute; clip-path: inset(50%); } }
@media print { .frame { display: block; } }
</style>
