import { apiRequest } from '@/api/client'
import type { HealthResponse } from '@/types/api'

export async function getHealth(
  signal?: AbortSignal,
): Promise<HealthResponse> {
  const response = await apiRequest('/health', { signal })
  const data: unknown = await response.json()

  if (
    typeof data !== 'object' ||
    data === null ||
    !('status' in data) ||
    data.status !== 'ok'
  ) {
    throw new Error('Invalid health response')
  }

  return { status: 'ok' }
}