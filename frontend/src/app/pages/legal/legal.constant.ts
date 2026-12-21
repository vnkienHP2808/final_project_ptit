import type { IconName, Tone } from '@/shared/design-system'
import type { RoleCode } from '@/shared/types/auth.type'
import type {
  LegalAuditAction,
  LegalChunkStatus,
  LegalEffectiveStatus,
  LegalRelationType,
  LegalStatusFilter,
  LegalVersionStatus
} from '@/shared/types/legal.type'

/** Được tải lên, duyệt, sửa (khớp AiRoutePolicy.REVIEWERS bên Java); chỉ để ẩn/hiện nút, quyền thật do server chặn */
const LEGAL_WRITE_ROLES: RoleCode[] = ['TAX_REVIEWER', 'OWNER']

const PAGE_SIZE = 20

/** Cỡ file tải lên lớn nhất (LEGAL_UPLOAD_MAX_BYTES của AI); Java và nginx phải nhận được cỡ này */
const MAX_LEGAL_FILE_MB = 20

/** Mã loại văn bản mà AI nhận (ingestion/catalog.DOCUMENT_TYPES) */
const DOCUMENT_TYPE_LABELS: Record<string, string> = {
  luat: 'Luật',
  nghi_quyet: 'Nghị quyết',
  nghi_dinh: 'Nghị định',
  thong_tu: 'Thông tư',
  quyet_dinh: 'Quyết định',
  van_ban_hop_nhat: 'Văn bản hợp nhất',
  cong_van: 'Công văn'
}

/** Mã loại thuế/chủ đề (app/tax_codes.py) */
const TAX_TYPE_LABELS: Record<string, string> = {
  VAT: 'GTGT',
  CIT: 'TNDN',
  PIT: 'TNCN',
  SCT: 'TTĐB',
  FEE: 'Phí, lệ phí',
  INVOICE: 'Hóa đơn',
  TAX_ADMIN: 'Quản lý thuế',
  PENALTY: 'Xử phạt',
  HKD: 'Hộ kinh doanh',
  ACCOUNTING: 'Kế toán',
  OTHER: 'Khác'
}

const option = (labels: Record<string, string>) => Object.entries(labels).map(([value, label]) => ({ value, label }))
const DOCUMENT_TYPE_OPTIONS = option(DOCUMENT_TYPE_LABELS)
const TAX_TYPE_OPTIONS = option(TAX_TYPE_LABELS)

interface StatusMeta {
  label: string
  tone: Tone
  icon: IconName
}

const DOCUMENT_STATUS_META: Record<LegalEffectiveStatus, StatusMeta> = {
  active: { label: 'Đang hiệu lực', tone: 'success', icon: 'check-circle' },
  not_yet_effective: { label: 'Chưa có hiệu lực', tone: 'info', icon: 'clock-circle' },
  superseded: { label: 'Bị thay thế', tone: 'warning', icon: 'swap' },
  expired: { label: 'Hết hiệu lực', tone: 'neutral', icon: 'stop' },
  pending: { label: 'Đang nạp', tone: 'info', icon: 'loading' },
  in_review: { label: 'Chờ duyệt', tone: 'attention', icon: 'safety-certificate' },
  failed: { label: 'Nạp lỗi', tone: 'danger', icon: 'close-circle' },
  rejected: { label: 'Bị từ chối', tone: 'danger', icon: 'close-circle' },
  withdrawn: { label: 'Ngừng dùng', tone: 'neutral', icon: 'minus-circle' }
}

const STATUS_FILTER_OPTIONS: Array<{ value: LegalStatusFilter; label: string }> = [
  { value: 'active', label: 'Đang hiệu lực' },
  { value: 'awaiting_review', label: 'Chờ duyệt' },
  { value: 'superseded', label: 'Bị thay thế' },
  { value: 'expired', label: 'Hết hiệu lực' },
  { value: 'not_yet_effective', label: 'Chưa có hiệu lực' },
  { value: 'withdrawn', label: 'Ngừng dùng' },
  { value: 'failed', label: 'Nạp lỗi' },
  { value: 'rejected', label: 'Bị từ chối' }
]

const VERSION_STATUS_META: Record<LegalVersionStatus, StatusMeta> = {
  ingesting: { label: 'Đang nạp', tone: 'info', icon: 'loading' },
  in_review: { label: 'Chờ duyệt', tone: 'attention', icon: 'safety-certificate' },
  published: { label: 'Đã công bố', tone: 'success', icon: 'check-circle' },
  rejected: { label: 'Bị từ chối', tone: 'danger', icon: 'close-circle' },
  failed: { label: 'Nạp lỗi', tone: 'danger', icon: 'close-circle' }
}

const CHUNK_STATUS_LABELS: Record<LegalChunkStatus, string> = {
  staged: 'Bản nháp',
  active: 'Đang dùng',
  superseded: 'Đã được thay',
  archived: 'Bản cũ'
}

/** Quan hệ nhìn từ văn bản đang xem: đi = văn bản này làm gì với văn bản kia; đến = văn bản kia làm gì với văn bản này */
const RELATION_LABELS: Record<LegalRelationType, { outgoing: string; incoming: string }> = {
  replaces: { outgoing: 'Thay thế', incoming: 'Bị thay thế bởi' },
  amends: { outgoing: 'Sửa đổi, bổ sung', incoming: 'Được sửa đổi bởi' },
  repeals: { outgoing: 'Bãi bỏ', incoming: 'Bị bãi bỏ bởi' }
}

const AUDIT_ACTION_LABELS: Record<LegalAuditAction, string> = {
  upload: 'Tải văn bản lên',
  upload_version: 'Tải phiên bản mới',
  update_metadata: 'Sửa thông tin',
  update_relations: 'Sửa quan hệ',
  publish: 'Công bố',
  reject: 'Từ chối bản nháp',
  restore_version: 'Khôi phục phiên bản',
  withdraw: 'Ngừng dùng',
  reinstate: 'Dùng lại',
  delete_draft: 'Xóa bản nháp'
}

/** Cảnh báo khi nạp (pipeline.ingest_report.warnings), dạng "mã" hoặc "mã:số" */
const INGEST_WARNING_LABELS: Record<string, string> = {
  no_article_structure: 'Không nhận ra cấu trúc Điều/Khoản: trợ lý sẽ khó trích dẫn đúng chỗ.',
  split_oversized_units: 'Có {n} Điều/Khoản quá dài nên bị chia nhỏ.',
  ocr_transcribed:
    'Văn bản là PDF scan: {n} trang được model chép lại từ ảnh. Đối chiếu số hiệu, ngày tháng, số liệu với bản gốc trước khi công bố.'
}

/** Lỗi của AI ({code, detail} tiếng Anh) đổi sang câu cho người dùng */
const LEGAL_ERROR_MESSAGES: Record<string, string> = {
  pending_version_exists: 'Văn bản này đang có một bản nháp chờ duyệt. Duyệt hoặc từ chối bản đó trước.',
  duplicate_file: 'File này giống hệt một phiên bản đã tải lên trước đó.',
  empty_file: 'File rỗng.',
  file_too_large: `File quá lớn (tối đa ${MAX_LEGAL_FILE_MB} MB).`,
  invalid_dates: 'Ngày không hợp lệ: ngày hết hiệu lực phải sau ngày bắt đầu hiệu lực.',
  invalid_relation: 'Quan hệ với văn bản khác không hợp lệ (kiểm tra số hiệu và ngày áp dụng).',
  ambiguous_relation_target: 'Có nhiều văn bản cùng số hiệu: hãy ghi số hiệu đầy đủ hơn.',
  reason_required: 'Cần ghi lý do.',
  stale_active_version: 'Văn bản vừa được người khác thay đổi. Tải lại rồi thử lại.',
  version_not_ready: 'Bản nháp còn đang nạp, chưa duyệt được.',
  document_published: 'Văn bản đã từng công bố nên không xóa được; dùng "Ngừng dùng".',
  invalid_state: 'Thao tác này không làm được ở trạng thái hiện tại của văn bản.',
  unsupported_format: 'Chỉ nhận file .pdf, .docx hoặc .html.',
  conflict: 'Số hiệu văn bản đã có trong kho.',
  not_found: 'Không tìm thấy văn bản (có thể đã bị xóa).'
}

export {
  AUDIT_ACTION_LABELS,
  CHUNK_STATUS_LABELS,
  DOCUMENT_STATUS_META,
  DOCUMENT_TYPE_LABELS,
  DOCUMENT_TYPE_OPTIONS,
  INGEST_WARNING_LABELS,
  LEGAL_ERROR_MESSAGES,
  LEGAL_WRITE_ROLES,
  MAX_LEGAL_FILE_MB,
  PAGE_SIZE,
  RELATION_LABELS,
  STATUS_FILTER_OPTIONS,
  TAX_TYPE_LABELS,
  TAX_TYPE_OPTIONS,
  VERSION_STATUS_META
}
export type { StatusMeta }
