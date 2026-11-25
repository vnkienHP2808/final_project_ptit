// Luồng 2 – Cảnh báo thuế suất (AI service, qua proxy Java /api/ai/**). Body trả về nguyên, không bọc ApiResponse.

/** Mức thuế suất theo phần trăm (10 = 10%); DECIMAL của ERP có thể đến dạng chuỗi "10.00" */
type TaxRateValue = number | string

/** Cách tính thuế GTGT của một loại thuế trong ERP (tax_categories.treatment) */
type TaxTreatment = 'TAXABLE' | 'ZERO_RATED' | 'EXEMPT' | 'NOT_SUBJECT' | 'UNCLASSIFIED'

type TaxAlertStatus = 'open' | 'confirmed' | 'dismissed' | 'overridden' | 'stale'
type TaxAlertSeverity = 'high' | 'medium' | 'low'
/** rule: luật cố định trong code; llm: AI đối chiếu văn bản luật */
type TaxAlertSource = 'rule' | 'llm'
/** Mã luật cố định; null khi nguồn là llm */
type TaxAlertRuleCode = 'unclassified' | 'value_domain' | 'category_mapping'

interface TaxLegalBasis {
  label?: string
  document_number?: string
  structure_path?: string
  chunk_id?: string | null
  quote?: string
  legal_document_id?: string
}

interface TaxAlert {
  id: string
  product_id: number
  product_name: string | null
  category: string | null
  current_tax_category_id: number | null
  current_rate: TaxRateValue | null
  current_treatment: TaxTreatment | string | null
  suggested_rate: TaxRateValue | null
  suggested_treatment: TaxTreatment | string | null
  suggested_tax_category_id: number | null
  severity: TaxAlertSeverity
  source: TaxAlertSource
  rule_code: TaxAlertRuleCode | string | null
  confidence: number | null
  reasoning: string | null
  legal_basis: TaxLegalBasis[]
  status: TaxAlertStatus
  job_id: string | null
  first_detected_at: string
  last_detected_at: string
  resolved_at: string | null
}

interface TaxAlertCitation {
  chunk_id: string
  quote: string
}

/** GET /ai/alerts/{id} */
interface TaxAlertDetail extends TaxAlert {
  citations?: TaxAlertCitation[]
}

/** GET /ai/alerts – page đếm từ 1, size ≤ 100; bỏ status thì server lấy "open" */
interface TaxAlertListQuery {
  status?: TaxAlertStatus
  severity?: TaxAlertSeverity
  product_id?: number
  page?: number
  size?: number
}

interface TaxAlertPage {
  items: TaxAlert[]
  page: number
  size: number
  total: number
}

type TaxAlertAction = 'confirm' | 'dismiss' | 'override'

/** dismiss bắt buộc reason; override bắt buộc chosen_tax_category_id */
interface TaxAlertFeedbackRequest {
  action: TaxAlertAction
  chosen_tax_category_id?: number
  reason?: string
}

/** applied=true: Java đã đổi loại thuế của sản phẩm; applied=false kèm apply_error: chỉ ghi nhận, sản phẩm chưa đổi */
interface TaxAlertFeedbackResponse {
  alert_id: string
  status: TaxAlertStatus | string
  apply: { product_id: number; tax_category_id: number } | null
  applied: boolean
  apply_error?: string
}

/** POST /ai/tax/scan */
interface TaxScanRequest {
  product_ids?: number[]
}

interface TaxScanCreated {
  job_id: string
  status: string
}

/** result_summary của job tax_scan khi xong */
interface TaxScanResult {
  scanned: number
  rule_ok: number
  model_evaluated: number
  model_ok: number
  alerts_created: number
  alerts_updated: number
  alerts_stale: number
  unsure: Array<{ product_id: number; reason?: string }>
  errors: Array<Record<string, unknown>>
  summary: string
}

/** GET /ai/jobs/{job_id} (app/infrastructure/messaging/jobs.job_payload) */
type AiJobStatus = 'queued' | 'running' | 'done' | 'partial_failed' | 'failed'

interface AiJobError {
  code: string
  message?: string
}

interface AiJob<TResult = Record<string, unknown>> {
  job_id: string
  job_type: string
  status: AiJobStatus
  progress: number | null
  /** {} khi chưa xong hoặc bị lỗi */
  result_summary: Partial<TResult>
  errors: AiJobError[]
  created_at: string
  updated_at: string
  started_at: string | null
  finished_at: string | null
}

/** POST /ai/tax/check – kiểm tra tức thì sản phẩm đang nhập (luật cố định, không gọi model) */
interface TaxCheckProduct {
  id?: number | null
  name: string
  description?: string | null
  category?: string | null
  category_id?: number | null
  tax_category_id?: number | null
  hs_code?: string | null
}

type TaxCheckVerdict = 'ok' | 'mismatch' | 'pending'

interface TaxCheckResponse {
  verdict: TaxCheckVerdict
  rule_code: string | null
  severity: TaxAlertSeverity | null
  suggested_rate: TaxRateValue | null
  suggested_treatment: TaxTreatment | string | null
  suggested_tax_category_id: number | null
  reasoning: string | null
  legal_basis: TaxLegalBasis[]
  job_id: string | null
}

export type {
  AiJob,
  AiJobError,
  AiJobStatus,
  TaxAlert,
  TaxAlertAction,
  TaxAlertCitation,
  TaxAlertDetail,
  TaxAlertFeedbackRequest,
  TaxAlertFeedbackResponse,
  TaxAlertListQuery,
  TaxAlertPage,
  TaxAlertRuleCode,
  TaxAlertSeverity,
  TaxAlertSource,
  TaxAlertStatus,
  TaxCheckProduct,
  TaxCheckResponse,
  TaxCheckVerdict,
  TaxLegalBasis,
  TaxRateValue,
  TaxScanCreated,
  TaxScanRequest,
  TaxScanResult,
  TaxTreatment
}
