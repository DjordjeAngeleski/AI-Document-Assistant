import { apiRequest } from '@/api/client'
import type {
  QueryRequest,
  QueryResponse,
} from '@/types/api'

export async function askQuestion(
  request: QueryRequest,
): Promise<QueryResponse> {
  const response = await apiRequest('/query', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(request),
  })

  return response.json()
}