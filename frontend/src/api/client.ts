import type { components } from './schema'

export type EvaluationCreate = components['schemas']['EvaluationCreate']
export type EvaluationUpdate = components['schemas']['EvaluationUpdate']

// The backend returns plain dicts (no response_model), so OpenAPI has no response
// schemas; these mirror _detail() and list_evaluations() in routers/v1/evaluations.py.
export interface EvaluationSummary {
  id: string
  name: string
  address: string | null
  current_step: string
  complete: boolean
  updated_at: string | null
  revision: number
}
export interface EvaluationList {
  items: EvaluationSummary[]
  counts: { total: number; incomplete: number }
}
export interface EvaluationDetail {
  id: string
  name: string
  current_step: string
  revision: number
  inputs: Record<string, unknown>
  results: Record<string, unknown>
}

export interface ApiErrorDetail {
  field?: string
  message?: string
  type?: string
  // REVISION_CONFLICT (409)
  code?: string
  expected_revision?: number
  current_revision?: number
  [key: string]: unknown
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly detail: ApiErrorDetail[]

  constructor(status: number, code: string, message: string, detail: ApiErrorDetail[] = []) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.detail = detail
  }
}

const BASE = '/api/v1'

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${BASE}${path}`, {
      method,
      headers: body === undefined ? { Accept: 'application/json' } : { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'NETWORK', 'Could not reach the server.')
  }

  let payload: { success?: boolean; data?: T; error?: { code?: string; message?: string; detail?: ApiErrorDetail[] } | null } | null = null
  try {
    payload = await response.json()
  } catch {
    // Non-JSON body (proxy error page, empty 204, ...): handled below.
  }

  if (!response.ok) {
    const error = payload?.error
    throw new ApiError(
      response.status,
      error?.code ?? `HTTP_${response.status}`,
      error?.message ?? (response.statusText || 'Request failed.'),
      error?.detail ?? [],
    )
  }
  if (!payload || payload.success !== true) {
    throw new ApiError(response.status, 'INVALID_RESPONSE', 'The server returned an unexpected response.')
  }
  return payload.data as T
}

export const listEvaluations = () => request<EvaluationList>('GET', '/evaluations')
export const createEvaluation = (body: EvaluationCreate) => request<EvaluationDetail>('POST', '/evaluations', body)
export const getEvaluation = (id: string) => request<EvaluationDetail>('GET', `/evaluations/${encodeURIComponent(id)}`)
export const updateEvaluation = (id: string, body: EvaluationUpdate) =>
  request<EvaluationDetail>('PUT', `/evaluations/${encodeURIComponent(id)}`, body)
export const duplicateEvaluation = (id: string) =>
  request<EvaluationDetail>('POST', `/evaluations/${encodeURIComponent(id)}/duplicate`)
