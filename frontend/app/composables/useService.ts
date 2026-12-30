import type { ServiceInfo } from '~/types/api'

/** Public facts from the backend: retention, limits, catalogue and contact details. Loaded once. */
export function useService() {
  const service = useState<ServiceInfo | null>('service', () => null)
  const asked = useState('service-asked', () => false)
  onMounted(async () => {
    if (service.value || asked.value) return
    asked.value = true
    service.value = await $fetch<ServiceInfo>('/api/service').catch(() => null)
    asked.value = service.value !== null // try again on the next page if it failed
  })
  return service
}

/** After the catalogue changed, so that its examples and purposes are loaded again. */
export function forgetService() {
  useState<ServiceInfo | null>('service').value = null
  useState('service-asked').value = false
}

/** "26 Disember 2026" or "26 December 2026" */
export function useDates() {
  const { lang } = useLanguage()
  const locale = computed(() => (lang.value === 'ms' ? 'ms-MY' : 'en-GB'))
  return {
    day: (value: string) => new Date(value).toLocaleDateString(locale.value, { day: 'numeric', month: 'long', year: 'numeric' }),
    moment: (value: string) => new Date(value).toLocaleString(locale.value, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false }),
  }
}
