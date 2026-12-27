import type { ComputedRef, InjectionKey } from 'vue'
import { en } from '~/locales/en'
import type { TextKey } from '~/locales/en'
import { ms } from '~/locales/ms'

export type Language = 'ms' | 'en'
export type Theme = 'light' | 'dark'
export type Translate = (key: TextKey, values?: Record<string, string | number>) => string

/** Set by a chat message, so that its labels and buttons match the language of its answer. */
export const MESSAGE_LANGUAGE: InjectionKey<ComputedRef<Language | undefined>> = Symbol('message language')

const YEAR = 60 * 60 * 24 * 365
const texts = { ms, en }

export function fill(text: string, values: Record<string, string | number> = {}): string {
  return text.replace(/\{(\w+)\}/g, (whole, name: string) => String(values[name] ?? whole))
}

export const translate = (lang: Language): Translate => (key, values) => fill(texts[lang][key], values)

/** Bahasa Melayu first. The choice is kept in a cookie, so the server can already render the right language. */
export function useLanguage() {
  const lang = useCookie<Language>('portal_lang', { default: () => 'ms', maxAge: YEAR, sameSite: 'lax' })
  const message = hasInjectionContext() ? inject(MESSAGE_LANGUAGE, undefined) : undefined
  const current = computed<Language>(() => message?.value ?? (lang.value === 'en' ? 'en' : 'ms'))
  const t: Translate = (key, values) => translate(current.value)(key, values)
  return { lang: current, t, setLanguage: (value: Language) => { lang.value = value } }
}

/** Light first, whatever the device prefers. Dark is the visitor's own choice. */
export function useTheme() {
  const cookie = useCookie<Theme>('portal_theme', { default: () => 'light', maxAge: YEAR, sameSite: 'lax' })
  const theme = computed<Theme>(() => (cookie.value === 'dark' ? 'dark' : 'light'))
  return { theme, toggle: () => { cookie.value = theme.value === 'dark' ? 'light' : 'dark' } }
}
