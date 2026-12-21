// Kho luật của AI service (GET/POST /api/ai/documents/**, proxy Java). Tên trường giữ snake_case như API.

/** Trạng thái lưu của văn bản */
type LegalDocumentStatus =
  | 'pending'
  | 'in_review'
  | 'active'
  | 'superseded'
  | 'expired'
  | 'failed'
  | 'rejected'
  | 'withdrawn'

/** Trạng thái tính theo ngày hôm nay: văn bản bị thay/bãi bỏ vẫn lưu `active` nhưng hiện `superseded`/`expired` */
type LegalEffectiveStatus = LegalDocumentStatus | 'not_yet_effective'

/** Giá trị lọc của GET /ai/documents?status= */
type LegalStatusFilter = LegalEffectiveStatus | 'awaiting_review'

type LegalVersionStatus = 'ingesting' | 'in_review' | 'published' | 'rejected' | 'failed'
type LegalChunkStatus = 'staged' | 'active' | 'superseded' | 'archived'
type LegalRelationType = 'replaces' | 'amends' | 'repeals'
type LegalAuditAction =
  | 'upload'
  | 'upload_version'
  | 'update_metadata'
  | 'update_relations'
  | 'publish'
  | 'reject'
  | 'restore_version'
  | 'withdraw'
  | 'reinstate'
  | 'delete_draft'

interface LegalPendingVersion {
  version_id: string
  version_no: number
  review_status: LegalVersionStatus
}

interface LegalDocumentSummary {
  document_id: string
  document_number: string
  title: string
  document_type: string
  issuer: string | null
  issued_date: string | null
  effective_from: string | null
  effective_to: string | null
  status: LegalDocumentStatus
  effective_status: LegalEffectiveStatus
  tax_types: string[]
  chunk_count: number
  active_version_id: string | null
  pending_version: LegalPendingVersion | null
  updated_at: string
}

interface LegalPage<T> {
  items: T[]
  page: number
  size: number
  total: number
}

interface LegalRelationView {
  relation_id: string
  relation_type: LegalRelationType
  document_id: string
  document_number: string
  title: string
  status: LegalDocumentStatus
  effective_from: string | null
  affected_paths: string[]
  note: string | null
}

/** Báo cáo khi nạp: số Điều/phụ lục/Khoản/biểu mẫu và cảnh báo (vd. no_article_structure) */
interface LegalIngestReport {
  articles?: number
  appendices?: number
  clauses?: number
  forms?: number
  chunks?: number
  tax_types?: string[]
  warnings?: string[]
  error?: string
  [key: string]: unknown
}

interface LegalPendingRelation {
  relation_type: LegalRelationType
  target_document_id?: string | null
  target_document_number?: string | null
  effective_from?: string | null
  affected_paths?: string[]
  note?: string | null
}

interface LegalVersionView {
  version_id: string
  version_no: number
  review_status: LegalVersionStatus
  file_hash: string | null
  minio_key: string
  uploaded_by: number | null
  created_at: string
  published_at: string | null
  published_by: number | null
  ingest_report: LegalIngestReport
  pending_relations: LegalPendingRelation[]
}

interface LegalDocumentDetail extends LegalDocumentSummary {
  created_at: string
  uploaded_by: number | null
  error: string | null
  chunk_counts: Partial<Record<LegalChunkStatus, number>>
  relations: { incoming: LegalRelationView[]; outgoing: LegalRelationView[] }
  versions: LegalVersionView[]
}

interface LegalChunkView {
  chunk_id: string
  content: string
  document_version_id: string | null
  effective_from: string | null
  effective_to: string | null
  level: string
  order_no: number
  status: LegalChunkStatus
  structure_path: string
  tax_types: string[]
  token_count: number
  replaced_by: { version_id: string | null; documents: Array<Record<string, unknown>> } | null
}

interface LegalVersionPreview {
  document_id: string
  version_id: string
  version_no: number
  review_status: LegalVersionStatus
  against_version_id: string | null
  diff: { added: string[]; changed: string[]; removed: string[] }
  ingest_report: LegalIngestReport
  pending_relations: LegalPendingRelation[]
  structure: LegalPage<LegalChunkView>
}

interface LegalAuditEntry {
  id: string
  action: LegalAuditAction
  actor_id: number
  actor_roles: string[]
  document_id: string
  version_id: string | null
  reason: string | null
  before: Record<string, unknown> | null
  after: Record<string, unknown> | null
  created_at: string
}

interface LegalListQuery {
  q?: string
  tax_type?: string
  status?: LegalStatusFilter
  document_type?: string
  page?: number
  size?: number
}

/** Trường của form tải lên (văn bản mới hoặc phiên bản mới); ngày dạng YYYY-MM-DD */
interface LegalUploadForm {
  file: File
  document_number: string
  title: string
  document_type: string
  issuer?: string
  issued_date?: string
  effective_from?: string
  effective_to?: string
  tax_types: string[]
  relations: LegalPendingRelation[]
}

/** Thông tin AI đọc được từ file trước khi tải lên (POST /ai/documents/inspect); mọi ô chỉ là gợi ý */
interface LegalInspection {
  fields: {
    document_number: string | null
    document_type: string | null
    title: string | null
    issuer: string | null
    issued_date: string | null
    effective_from: string | null
    effective_to: string | null
  }
  /** text: đọc từ nội dung; filename: chỉ đọc được tên file (PDF scan, file hỏng); none: không đọc được gì */
  source: 'text' | 'filename' | 'none'
  /** false: tải lên sẽ lỗi (PDF scan không có chữ, sai định dạng) */
  readable: boolean
  reason: string | null
}

interface LegalJobCreated {
  document_id: string
  job_id: string
  version_id: string | null
  status: string
}

interface LegalVersionActionResult {
  document_id: string
  version_id: string | null
  active_version_id: string | null
  status: LegalDocumentStatus
  related_document_ids: string[]
}

interface LegalMetadataPatch {
  reason: string
  document_number?: string
  title?: string
  document_type?: string
  issuer?: string | null
  issued_date?: string | null
  effective_from?: string | null
  effective_to?: string | null
  tax_types?: string[]
}

/** GET /ai/documents/{id}/reading: toàn văn một phiên bản cho trang đọc */
interface LegalReadingAmendment {
  document_id: string
  document_number: string
  relation_type: LegalRelationType
  effective_from: string | null
}

interface LegalReadingBlock {
  /** chapter/section: label + title; article: trọn một Điều (path "Điều N"); text: văn bản không có Điều */
  kind: 'chapter' | 'section' | 'article' | 'text'
  chunk_id: string | null
  path: string | null
  label: string | null
  title: string | null
  content: string | null
  amended_by: LegalReadingAmendment[]
}

interface LegalReadingAppendix {
  chunk_id: string
  label: string
  title: string
  is_form: boolean
  /** Số ký tự; nội dung tải riêng bằng GET /chunks?chunk_id= */
  length: number
}

interface LegalReadingFocus {
  chunk_id: string
  version_id: string | null
  /** Khối chứa đoạn được trích (Điều hoặc phụ lục); null khi đoạn thuộc phiên bản khác */
  block_chunk_id: string | null
  start: number | null
  end: number | null
  status: LegalChunkStatus
  replaced_by: LegalChunkView['replaced_by']
}

interface LegalReading {
  document: LegalDocumentSummary
  relations: { outgoing: LegalRelationView[]; incoming: LegalRelationView[] }
  version: {
    version_id: string
    version_no: number
    review_status: LegalVersionStatus
    is_active: boolean
    published_at: string | null
    file_ext: string | null
  }
  preamble: string[]
  blocks: LegalReadingBlock[]
  appendices: LegalReadingAppendix[]
  /** Số hiệu văn bản khác nhắc trong bài → document_id trong kho */
  references: Record<string, string>
  focus: LegalReadingFocus | null
  /** false: phiên bản này chưa có Chương/Mục và phần mở đầu */
  outline_available: boolean
}

type CorpusSuggestionStatus = 'open' | 'dismissed' | 'ingested'

/** Văn bản trợ lý gặp khi tìm web mà kho chưa có (spec 2026-11-20-web-search §4.5), chỉ người duyệt xem */
interface CorpusSuggestion {
  id: string
  document_number: string
  title: string
  url: string
  domain: string
  kind: 'official' | 'secondary'
  seen_count: number
  first_seen_at: string
  last_seen_at: string
  status: CorpusSuggestionStatus
  handled_by: number | null
  handled_at: string | null
  note: string | null
}

export type {
  CorpusSuggestion,
  CorpusSuggestionStatus,
  LegalReading,
  LegalReadingAmendment,
  LegalReadingAppendix,
  LegalReadingBlock,
  LegalReadingFocus,
  LegalAuditAction,
  LegalAuditEntry,
  LegalChunkStatus,
  LegalChunkView,
  LegalDocumentDetail,
  LegalDocumentStatus,
  LegalDocumentSummary,
  LegalEffectiveStatus,
  LegalIngestReport,
  LegalJobCreated,
  LegalListQuery,
  LegalMetadataPatch,
  LegalPage,
  LegalPendingRelation,
  LegalPendingVersion,
  LegalRelationType,
  LegalRelationView,
  LegalStatusFilter,
  LegalInspection,
  LegalUploadForm,
  LegalVersionActionResult,
  LegalVersionPreview,
  LegalVersionStatus,
  LegalVersionView
}
