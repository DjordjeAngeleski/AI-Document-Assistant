const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  'http://127.0.0.1:8000'
).replace(/\/+$/, '')

export class ApiError extends Error {
  public readonly status: number
  public readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(
      typeof detail === 'string'
        ? detail
        : `Request failed with status ${status}`,
    )

    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

export function getApiUrl(path: string): string {
  return `${API_BASE_URL}/${path.replace(/^\/+/, '')}`
}

export async function apiRequest(
  path: string,
  options: RequestInit = {},
): Promise<Response> {
  const response = await fetch(getApiUrl(path), options)

  if (!response.ok) {
    const body = await response.json().catch(() => null)

    throw new ApiError(
      response.status,
      body?.detail ?? response.statusText,
    )
  }

  return response
}