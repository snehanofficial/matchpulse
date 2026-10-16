export class ApiError extends Error {
  public status: number
  public details?: unknown

  constructor(message: string, status: number, details?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.details = details
  }
}

export function parseErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (typeof error.details === 'string') return error.details
    if (error.details && typeof error.details === 'object' && 'detail' in error.details) {
      const detail = (error.details as { detail: unknown }).detail
      if (typeof detail === 'string') return detail
      if (Array.isArray(detail)) {
        return detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join('; ')
      }
    }
    return error.message
  }
  if (error instanceof Error) {
    return error.message
  }
  return 'An unexpected error occurred.'
}
