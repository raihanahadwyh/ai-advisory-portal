import type { Product } from '~/types/api'

const SPOKEN: Record<string, string> = { BM: 'Bahasa Melayu', EN: 'English', ZH: 'Chinese', TA: 'Tamil' }

/** The catalogue's facts in words, for the details view and the comparison. Nothing here is written by AI. */
export function productFacts(p: Product): { name: string; value: string }[] {
  return [
    { name: 'Designed for', value: p.use_case },
    { name: 'Setting', value: p.setting },
    { name: 'Load capacity', value: p.payload_kg ? `${p.payload_kg} kg` : 'None listed' },
    { name: 'Runtime', value: `${p.runtime_hours} hours` },
    { name: 'Uses lifts', value: p.lift ? 'Yes' : 'No' },
    { name: 'Languages', value: p.languages.map((code) => SPOKEN[code] ?? code).join(', ') },
    { name: 'Price', value: p.price },
    { name: 'Lead time', value: `${p.lead_time_weeks} weeks` },
  ]
}
