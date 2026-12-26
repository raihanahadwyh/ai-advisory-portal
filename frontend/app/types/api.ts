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
  sources: Omit<Citation, 'excerpt'>[]
  language: string | null
  status: 'answered' | 'not_found' | 'refused' | 'error'
  model: string | null
  latency_ms: number
}
