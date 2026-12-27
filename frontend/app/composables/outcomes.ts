import type { Tone } from '~/components/StatusBadge.vue'
import type { DocumentStatus, LogEntry, MatchClass } from '~/types/api'

export const outcomeTone: Record<LogEntry['status'], Tone> = {
  answered: 'good', recommended: 'info', not_found: 'warn', no_match: 'warn', clarifying: 'plain', refused: 'plain', error: 'bad',
}
export const statusTone: Record<DocumentStatus, Tone> = {
  searchable: 'good', review: 'warn', rejected: 'bad', failed: 'bad', quarantined: 'plain', sanitising: 'plain', ready: 'info', processing: 'plain',
}
export const matchTone: Record<MatchClass, Tone> = { exact: 'good', partial: 'warn', alternative: 'info', excluded: 'plain' }
