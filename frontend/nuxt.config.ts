export default defineNuxtConfig({
  compatibilityDate: '2026-12-01',
  // The public landing page is rendered on the server. Every other page needs a login, so it is
  // rendered in the browser: server rendering would add work without benefit.
  routeRules: {
    '/**': { ssr: false },
    '/': { ssr: true },
  },
  devtools: { enabled: false },
  telemetry: false,
  css: ['@fontsource-variable/manrope/index.css', '@fontsource/instrument-serif/400-italic.css', '~/assets/tokens.css', '~/assets/main.css'],
  runtimeConfig: {
    apiBase: 'http://127.0.0.1:8000', // server only; override with NUXT_API_BASE
  },
  app: {
    head: {
      title: 'AI Advisory Portal',
      htmlAttrs: { lang: 'en' },
      meta: [{ name: 'theme-color', content: '#08080b' }],
      link: [{ rel: 'icon', type: 'image/svg+xml', href: '/favicon.svg' }],
    },
  },
})
