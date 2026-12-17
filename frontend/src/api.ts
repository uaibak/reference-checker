import type {
  ConfigStatus,
  DashboardStats,
  ImportResult,
  PreviewResult,
  Reference,
  ReferenceDetail,
  Review,
  Run,
  SourceInfo,
} from './types'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, options)
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const body = await response.json()
      detail = body.detail || detail
    } catch {
      // non-JSON error body
    }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  configStatus: () => request<ConfigStatus>('/config/status'),
  sources: () => request<SourceInfo[]>('/sources'),
  dashboard: () => request<DashboardStats>('/dashboard'),
  references: () => request<Reference[]>('/references'),
  reference: (id: number) => request<ReferenceDetail>(`/references/${id}`),
  previewText: (text: string) =>
    request<PreviewResult>('/references/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    }),
  importText: (text: string, sourceFile = 'pasted text') =>
    request<ImportResult>('/references', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, source_file: sourceFile }),
    }),
  importFile: async (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<ImportResult>('/references/upload', { method: 'POST', body: form })
  },
  startRun: (referenceIds: number[], sources: string[]) =>
    request<Run>('/verification/runs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reference_ids: referenceIds, sources }),
    }),
  updateReference: (id: number, payload: Partial<Reference>) =>
    request<Reference>(`/references/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  createReview: (id: number, payload: { source?: string | null; candidate_id?: number | null; decision: string; note?: string | null; reviewer?: string | null }) =>
    request<Review>(`/references/${id}/reviews`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteReview: (reviewId: number) =>
    request<void>(`/reviews/${reviewId}`, { method: 'DELETE' }),
  run: (id: number) => request<Run>(`/verification/runs/${id}`),
  cancelRun: (id: number) =>
    request<Run>(`/verification/runs/${id}/cancel`, { method: 'POST' }),
  exportReport: (format: 'json' | 'csv' | 'xlsx') => {
    const link = document.createElement('a')
    link.href = `/api/reports/export?format=${format}`
    link.download = `verification-report.${format}`
    link.click()
  },
}
