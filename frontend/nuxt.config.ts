export default defineNuxtConfig({
  compatibilityDate: '2026-12-01',
  // Every page is behind a login, so server rendering would add work without benefit.
  ssr: false,
  devtools: { enabled: false },
  telemetry: false,
  css: ['~/assets/main.css'],
  runtimeConfig: {
    apiBase: 'http://127.0.0.1:8000', // server only; override with NUXT_API_BASE
  },
  app: {
    head: { title: 'AI Advisory Portal', htmlAttrs: { lang: 'en' } },
  },
})
