import type { LogEntry } from '~/types/api'
import type { Tone } from '~/components/StatusBadge.vue'

/** How each outcome in the query log is worded and shown. */
export const logStatus: Record<LogEntry['status'], { text: string; tone: Tone }> = {
  answered: { text: 'Answered', tone: 'good' },
  not_found: { text: 'Not found', tone: 'plain' },
  recommended: { text: 'Recommended', tone: 'good' },
  clarifying: { text: 'Asked a question', tone: 'plain' },
  no_match: { text: 'No match', tone: 'plain' },
  refused: { text: 'Refused', tone: 'warn' },
  error: { text: 'Error', tone: 'bad' },
}

export const logTime = (value: string) =>
  new Date(value).toLocaleString('en-MY', { dateStyle: 'medium', timeStyle: 'short' })
