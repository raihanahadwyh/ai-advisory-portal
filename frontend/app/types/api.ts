export type Role = 'admin' | 'public'

export interface User {
  email: string
  role: Role
}

export type DocumentStatus = 'uploaded' | 'processing' | 'extracted' | 'failed'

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
}
