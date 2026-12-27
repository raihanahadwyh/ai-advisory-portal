export default defineNuxtConfig({
  compatibilityDate: '2026-12-01',
  // The landing page is rendered on the server, so visitors can read it at once. The other pages
  // are applications: they are rendered in the browser.
  routeRules: {
    '/**': { ssr: false },
    '/': { ssr: true },
    '/admin/documents': { redirect: '/documents' }, // its earlier address
  },
  devtools: { enabled: false },
  telemetry: false,
  css: ['@fontsource-variable/manrope/index.css', '@fontsource/instrument-serif/400-italic.css', '~/assets/tokens.css', '~/assets/main.css'],
  runtimeConfig: {
    apiBase: 'http://127.0.0.1:8000', // server only; override with NUXT_API_BASE
  },
  app: {
    head: {
      // The phone's keyboard makes the page smaller instead of covering the message box.
      viewport: 'width=device-width, initial-scale=1, interactive-widget=resizes-content',
      htmlAttrs: { lang: 'ms', 'data-theme': 'light' },
      link: [{ rel: 'icon', type: 'image/svg+xml', href: '/favicon.svg' }],
      // Applies a stored choice before the first paint, so a dark page never flashes white.
      script: [{ innerHTML: "for(const[n,a]of[['portal_theme','data-theme'],['portal_lang','lang']]){const v=document.cookie.match('(?:^|; )'+n+'=([a-z]+)');if(v)document.documentElement.setAttribute(a,v[1])}", tagPosition: 'head' }],
    },
  },
})
