export type Role = 'admin' | 'public'

export interface User {
  email: string
  role: Role
}

export type DocumentStatus = 'uploaded' | 'processing' | 'extracted' | 'indexing' | 'indexed' | 'failed'

export interface PortalDocument {
  id: number
  name: string
  original_filename: string
  size_bytes: number
  page_count: number
  status: DocumentStatus
  error: string | null
  warning: string | null
  created_at: string
  pages_by_method: Partial<Record<'text' | 'ocr' | 'empty', number>>
  chunks_indexed: number
  chunks_total: number
}

export interface Citation {
  number: number
  document: string
  pdf_page: number
  printed_page: number | null
  excerpt: string
}

export interface Answer {
  status: 'answered' | 'not_found' | 'refused'
  language: 'ms' | 'en'
  message: string | null
  statements: { text: string; citations: number[] }[]
  citations: Citation[]
}

export interface LogEntry {
  id: number
  created_at: string
  request_id: string | null
  kind: string
  user: string
  question: string
  answer: string
  sources: (Omit<Citation, 'excerpt'> | { product: string; name: string; match: 'exact' | 'partial' })[]
  language: string | null
  status: 'answered' | 'not_found' | 'recommended' | 'clarifying' | 'no_match' | 'refused' | 'error'
  model: string | null
  latency_ms: number
}

export interface Product {
  id: string
  name: string
  category: string
  reason: string
  met: string[]
  price: string
  lead_time_weeks: number
  unmet: string[]
  unmet_preferences: string[]
  use_case: string
  setting: string
  payload_kg: number
  runtime_hours: number
  lift: boolean
  languages: string[]
}

export interface Recommendation {
  status: 'recommended' | 'clarifying' | 'no_match' | 'refused'
  language: 'ms' | 'en'
  message: string | null
  clarification_id: number | null
  understood: string[]
  exact: Product[]
  partial: Product[]
}
