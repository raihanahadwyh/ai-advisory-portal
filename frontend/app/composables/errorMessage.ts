/** The API's safe message, or a general one when the server could not be reached. */
export function errorMessage(error: unknown): string {
  const body = (error as { data?: { error?: { message?: string } } })?.data
  return body?.error?.message ?? 'The service could not be reached. Try again shortly.'
}
