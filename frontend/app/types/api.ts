// Written by hand to match backend/app/schemas/api.py. Change both together.
export type Role = 'admin' | 'public'
/** notice: the version of the notice that still has to be accepted, or null. */
export interface User { email: string; role: Role; notice: string | null }

export interface ServiceInfo {
  contact_email: string | null
  contact_phone: string | null
  log_retention_days: number
  max_upload_mb: number
  max_pages: number
  products: number
  categories: Record<string, number>
  examples: Text[]
  catalogue_loaded_on: string | null
  purposes: { key: string; ms: string; en: string }[]
}

export type DocumentStatus = 'quarantined' | 'rejected' | 'review' | 'sanitising' | 'ready' | 'processing' | 'searchable' | 'failed'
export type Classification = 'terbuka' | 'terhad'
export interface PortalDocument {
  id: number
  name: string
  original_filename: string
  size_bytes: number
  page_count: number
  status: DocumentStatus
  stage: string | null
  error_code: string | null
  error: string | null
  warning: string | null
  classification: Classification
  issuer: string | null
  version: string | null
  superseded_at: string | null
  created_at: string
  approved_at: string | null
  uploaded_by: string
  pages_by_method: Partial<Record<'text' | 'ocr' | 'empty', number>>
  unread_pages: number[]
  excluded_pages: number[]
  chunks_indexed: number
  chunks_total: number
}
export interface Finding { page: number | null; place: string; kind: string; ocr: boolean; excerpt: string }
export interface AuditEvent { created_at: string; actor: string; event: string; outcome: string; details: Record<string, unknown> }

export interface DocumentRef { id: number; name: string; issuer: string | null; version: string | null }
export interface Citation {
  number: number
  document_id: number
  document: string
  issuer: string | null
  version: string | null
  pdf_page: number
  printed_page: number | null
  passages: { text: string; highlights: [number, number][] }[]
}
export interface Answer {
  saved_at: string | null // the AI service was busy, and this is an earlier answer
  reference: string
  status: 'answered' | 'not_found' | 'refused'
  language: 'ms' | 'en'
  message: string | null
  intro: string | null
  statements: { text: string; citations: number[] }[]
  citations: Citation[]
  not_covered: string[]
  searched: DocumentRef[]
  separate: DocumentRef[]
  verified: boolean
  left_out: boolean
}

export type MatchClass = 'best' | 'alternative' | 'related'
export type CheckResult = 'met' | 'not_met' | 'unknown'
export interface Needs {
  tags: string[]
  any_purpose: boolean
  setting: 'indoor' | 'outdoor' | null
  min_payload_kg: number | null
  min_runtime_hours: number | null
  lift_required: boolean | null
  languages: string[]
  max_budget_rm: number | null
  max_lead_time_weeks: number | null
  preferences: string[]
  unsupported: string[]
  assumed: string[]
  purpose: 'known' | 'not_covered' | 'unclear'
}
export interface Product {
  id: string
  name: string
  category: string
  match: MatchClass
  count: string
  reason: string
  gap: string | null
  criteria: { label: string; result: CheckResult; detail: string; preferred: boolean }[]
  price: string
  // null: the catalogue does not say
  lead_time_weeks: number | null
  use_case: string
  setting: string | null
  payload_kg: number | null
  runtime_hours: number | null
  lift: boolean | null
  languages: string[] | null
  use_case_ms: string | null
  category_ms: string | null
}
export interface Requirement { key: string; tags: string[]; label: string; state: 'stated' | 'preferred' | 'assumed'; basis: string | null }
export interface Recommendation {
  reference: string
  status: 'recommended' | 'clarifying' | 'no_match' | 'refused'
  outcome: string
  language: 'ms' | 'en'
  message: string | null
  lead: string | null
  saved_at: string | null
  request: string | null
  requirements: Requirement[]
  needs: Needs | null
  products: Product[]
  explanation: { kind: string; text: string }[]
  relaxed: Needs | null
  relaxed_without: string[]
  quick_replies: { key: string; label: string }[]
}

type LogSource = { document: string; version?: string | null; pdf_page: number; printed_page: number | null } | { product: string; name: string; match: string }
export interface LogEntry {
  id: number
  created_at: string
  kind: 'question' | 'recommendation'
  user: string
  question: string
  answer: string
  sources: LogSource[]
  language: 'ms' | 'en' | null
  status: 'answered' | 'not_found' | 'recommended' | 'clarifying' | 'no_match' | 'refused' | 'error'
  latency_ms: number
  helpful: boolean | null
  review: 'open' | 'resolved' | null
}

export interface Text { en: string; ms: string }
export interface SearchableDocument extends DocumentRef { example: Text | null }

export interface CatalogueCheck {
  filename: string
  verdict: 'READY' | 'NEEDS APPROVAL' | 'REJECTED'
  rows: number
  rows_valid: number
  missing_values: number
  duplicates: number
  errors: number
  warnings: number
  corrected: number
  issues: { level: 'error' | 'warning' | 'corrected'; code: string; row: number | null; column: string | null; original: string | null; problem: Text; action: Text }[]
}
export interface CatalogueDraft {
  id: number
  check: CatalogueCheck
  ready_products: number
  new_products: { row: number; id: string; name: string; use_case: string; suggested: string | null }[]
  purposes: ({ key: string } & Text)[]
  suggestions: 'complete' | 'partial' | 'failed' | null
}
export interface Catalogue {
  filename: string | null
  loaded_on: string | null
  approved_by: string | null
  products: { id: string; name: string; category: string; category_ms: string | null; use_case: string; use_case_ms: string | null; purposes: Text[] }[]
  draft: CatalogueDraft | null
  rejected: CatalogueCheck | null
}
