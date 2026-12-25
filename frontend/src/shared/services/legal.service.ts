import http from '@/shared/services/http.service'
import type {
  CorpusSuggestion,
  CorpusSuggestionStatus,
  LegalAuditEntry,
  LegalChunkView,
  LegalDocumentDetail,
  LegalDocumentSummary,
  LegalInspection,
  LegalJobCreated,
  LegalListQuery,
  LegalMetadataPatch,
  LegalPage,
  LegalReading,
  LegalUploadForm,
  LegalVersionActionResult,
  LegalVersionPreview
} from '@/shared/types/legal.type'

// Tải file lên: AI chỉ nhận rồi xếp hàng nạp (worker), nhưng file lớn qua proxy Java có thể mất vài chục giây
const UPLOAD_TIMEOUT_MS = 120_000

const doc = (id: string) => `/ai/documents/${encodeURIComponent(id)}`
const version = (id: string, versionId: string) => `${doc(id)}/versions/${encodeURIComponent(versionId)}`

/** multipart như hợp đồng AI: tax_types và relations là chuỗi JSON, ngày trống thì bỏ trường */
function uploadBody(form: LegalUploadForm, withSourceType: boolean): FormData {
  const body = new FormData()
  body.append('file', form.file)
  body.append('document_number', form.document_number.trim())
  body.append('title', form.title.trim())
  body.append('document_type', form.document_type)
  if (withSourceType) body.append('source_type', 'legal')
  for (const key of ['issuer', 'issued_date', 'effective_from', 'effective_to'] as const) {
    const value = form[key]?.trim()
    if (value) body.append(key, value)
  }
  if (form.tax_types.length) body.append('tax_types', JSON.stringify(form.tax_types))
  if (form.relations.length) body.append('relations', JSON.stringify(form.relations))
  return body
}

const legalService = {
  list: (query: LegalListQuery) =>
    http.get<LegalPage<LegalDocumentSummary>>('/ai/documents', {
      params: Object.fromEntries(Object.entries(query).filter(([, v]) => v !== undefined && v !== ''))
    }),
  /** Chỉ cần tổng số cho thẻ đếm */
  count: async (status: LegalListQuery['status']) => {
    const { data } = await http.get<LegalPage<LegalDocumentSummary>>('/ai/documents', { params: { status, size: 1 } })
    return data.total
  },
  get: (id: string) => http.get<LegalDocumentDetail>(doc(id)),
  chunks: (
    id: string,
    params: {
      structure_path?: string
      status?: string
      chunk_id?: string
      /** Bỏ đoạn Khoản đã nằm trong đoạn Điều của nó (đọc liền mạch) */
      reading?: boolean
      page?: number
      size?: number
    }
  ) => http.get<LegalPage<LegalChunkView>>(`${doc(id)}/chunks`, { params }),
  preview: (id: string, versionId: string, page = 1, size = 50) =>
    http.get<LegalVersionPreview>(`${version(id, versionId)}/preview`, { params: { page, size } }),
  /** Toàn văn một phiên bản (mặc định bản đang dùng); chunkId: đoạn trích dẫn cần tô */
  reading: (id: string, params: { versionId?: string | null; chunkId?: string | null } = {}) =>
    http.get<LegalReading>(`${doc(id)}/reading`, {
      params: { version_id: params.versionId || undefined, chunk_id: params.chunkId || undefined }
    }),
  /** File gốc của một phiên bản (proxy Java bỏ tên file: trang tự đặt tên) */
  originalFile: (id: string, versionId: string) =>
    http.get<Blob>(`${version(id, versionId)}/file`, { responseType: 'blob', timeout: UPLOAD_TIMEOUT_MS }),
  audit: (documentId: string, page = 1, size = 50) =>
    http.get<LegalPage<LegalAuditEntry>>('/ai/admin/audit', { params: { document_id: documentId, page, size } }),

  /** Đọc số hiệu, tên, cơ quan, ngày từ file để điền sẵn form; không lưu gì */
  inspect: (file: File) => {
    const body = new FormData()
    body.append('file', file)
    return http.post<LegalInspection>('/ai/documents/inspect', body, { timeout: UPLOAD_TIMEOUT_MS })
  },
  upload: (form: LegalUploadForm) =>
    http.post<LegalJobCreated>('/ai/documents/upload', uploadBody(form, true), { timeout: UPLOAD_TIMEOUT_MS }),
  uploadVersion: (id: string, form: LegalUploadForm) =>
    http.post<LegalJobCreated>(`${doc(id)}/versions`, uploadBody(form, false), { timeout: UPLOAD_TIMEOUT_MS }),
  publish: (id: string, versionId: string, expectedActiveVersionId: string | null) =>
    http.post<LegalVersionActionResult>(`${version(id, versionId)}/publish`, {
      expected_active_version_id: expectedActiveVersionId
    }),
  reject: (id: string, versionId: string, reason: string) =>
    http.post<LegalVersionActionResult>(`${version(id, versionId)}/reject`, { reason }),
  restore: (id: string, versionId: string, reason: string, expectedActiveVersionId: string | null) =>
    http.post<LegalVersionActionResult>(`${version(id, versionId)}/restore`, {
      reason,
      expected_active_version_id: expectedActiveVersionId
    }),
  withdraw: (id: string, reason: string) => http.post<LegalVersionActionResult>(`${doc(id)}/withdraw`, { reason }),
  reinstate: (id: string, reason: string) => http.post<LegalVersionActionResult>(`${doc(id)}/reinstate`, { reason }),
  update: (id: string, patch: LegalMetadataPatch) => http.patch<unknown>(doc(id), patch),
  remove: (id: string) => http.delete<void>(doc(id)),

  /** Đề xuất bổ sung kho (chỉ người duyệt): văn bản trợ lý gặp trên web mà kho chưa có */
  suggestions: (status: CorpusSuggestionStatus | 'all', page = 1, size = 20) =>
    http.get<LegalPage<CorpusSuggestion>>('/ai/documents/suggestions', { params: { status, page, size } }),
  closeSuggestion: (id: string, status: Exclude<CorpusSuggestionStatus, 'open'>, note?: string) =>
    http.patch<CorpusSuggestion>(`/ai/documents/suggestions/${encodeURIComponent(id)}`, {
      status,
      note: note?.trim() || null
    })
}

export default legalService
