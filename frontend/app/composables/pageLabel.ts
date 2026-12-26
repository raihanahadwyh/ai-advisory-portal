/** "p. 39 (PDF page 49)" when the printed number differs from the position in the file. */
export function pageLabel(source: { pdf_page: number; printed_page: number | null }): string {
  if (source.printed_page === null) return `PDF page ${source.pdf_page}`
  if (source.printed_page === source.pdf_page) return `p. ${source.pdf_page}`
  return `p. ${source.printed_page} (PDF page ${source.pdf_page})`
}
