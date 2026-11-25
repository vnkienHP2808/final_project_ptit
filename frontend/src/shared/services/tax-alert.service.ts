import http from '@/shared/services/http.service'
import type {
  AiJob,
  TaxAlertDetail,
  TaxAlertFeedbackRequest,
  TaxAlertFeedbackResponse,
  TaxAlertListQuery,
  TaxAlertPage,
  TaxCheckProduct,
  TaxCheckResponse,
  TaxScanCreated,
  TaxScanRequest,
  TaxScanResult
} from '@/shared/types/tax-alert.type'

const alert = (id: string) => `/ai/alerts/${encodeURIComponent(id)}`

// Luồng 2 qua proxy Java: /api/ai/** → AI /ai/**; chỉ ACCOUNTANT, OWNER (vai trò khác nhận 403 role_forbidden)
const taxAlertService = {
  // GET /ai/alerts – mức cao trước, mới phát hiện trước
  list: (query: TaxAlertListQuery) =>
    http.get<TaxAlertPage>('/ai/alerts', {
      params: Object.fromEntries(Object.entries(query).filter(([, v]) => v !== undefined && v !== ''))
    }),
  /** Chỉ cần tổng số cho thẻ đếm */
  count: async (query: TaxAlertListQuery) => {
    const { data } = await taxAlertService.list({ ...query, page: 1, size: 1 })
    return data.total
  },
  // GET /ai/alerts/{id} – thêm citations
  get: (id: string) => http.get<TaxAlertDetail>(alert(id)),
  // POST /ai/alerts/{id}/feedback – Java áp loại thuế mới cho sản phẩm khi được (applied)
  feedback: (id: string, body: TaxAlertFeedbackRequest) =>
    http.post<TaxAlertFeedbackResponse>(`${alert(id)}/feedback`, body),
  // POST /ai/tax/scan – xếp hàng một lượt quét, theo dõi qua GET /ai/jobs/{job_id}
  scan: (body: TaxScanRequest = {}) => http.post<TaxScanCreated>('/ai/tax/scan', body),
  getJob: (jobId: string) => http.get<AiJob<TaxScanResult>>(`/ai/jobs/${encodeURIComponent(jobId)}`),
  // POST /ai/tax/check – kiểm tra tức thì trong form sản phẩm, không gọi model
  check: (product: TaxCheckProduct) => http.post<TaxCheckResponse>('/ai/tax/check', { product })
}

export default taxAlertService
