import { en } from '~/locales/en'
import type { TextKey } from '~/locales/en'

/** What went wrong, kept as a code so that it can be shown in either language. */
export interface Failure { code: string; id?: string; details?: Record<string, string | number> }

export function failureOf(error: unknown): Failure {
  const body = (error as { data?: { error?: { code?: string; request_id?: string; details?: Failure['details'] } } })?.data?.error
  if (body?.code) return { code: body.code, id: body.request_id, details: body.details }
  return { code: 'unreachable' }
}

export function useFailureText() {
  const { t } = useLanguage()
  return (failure: Failure | undefined): string => {
    if (!failure) return ''
    if (failure.code === 'stopped') return t('stopped')
    const key = `error.${failure.code}`
    const known = key in en ? (key as TextKey) : 'error.general'
    return t(known, { id: failure.id?.slice(0, 8) ?? '-', ...failure.details })
  }
}
