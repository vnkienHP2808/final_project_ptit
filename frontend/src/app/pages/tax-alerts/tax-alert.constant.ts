import type { IconName, Tone } from '@/shared/design-system'
import type { AiJobStatus, TaxAlertSeverity, TaxAlertSource, TaxAlertStatus } from '@/shared/types/tax-alert.type'

/** Số cảnh báo mỗi trang (AI nhận tối đa 100) */
const PAGE_SIZE = 20
const DEFAULT_STATUS: TaxAlertStatus = 'open'

/** Theo dõi lượt quét: hỏi job mỗi 2 s, tối đa 5 phút (quét có thể gọi model cho nhiều sản phẩm) */
const SCAN_POLL_MS = 2000
const SCAN_TIMEOUT_MS = 5 * 60_000

/** Lý do gửi kèm cảnh báo, giới hạn của AI (AlertFeedbackRequest.reason) */
const REASON_MAX_LENGTH = 2000

/** Danh mục loại thuế đủ dùng cho tên hiển thị và hộp chọn mức khác */
const TAX_CATEGORY_FETCH_SIZE = 50 // GET /api/tax-categories nhận size tối đa 50 (@Max(50)), lớn hơn trả 400

interface Meta {
  label: string
  tone: Tone
  icon: IconName
}

const SEVERITY_META: Record<TaxAlertSeverity, Meta> = {
  high: { label: 'Cao', tone: 'danger', icon: 'warning' },
  medium: { label: 'Trung bình', tone: 'warning', icon: 'exclamation-circle' },
  low: { label: 'Thấp', tone: 'info', icon: 'info-circle' }
}
const SEVERITY_ORDER: TaxAlertSeverity[] = ['high', 'medium', 'low']

const STATUS_META: Record<TaxAlertStatus, Meta> = {
  open: { label: 'Chờ xử lý', tone: 'attention', icon: 'clock-circle' },
  confirmed: { label: 'Đã xác nhận', tone: 'success', icon: 'check-circle' },
  dismissed: { label: 'Đã bỏ qua', tone: 'neutral', icon: 'minus-circle' },
  overridden: { label: 'Đã chọn mức khác', tone: 'info', icon: 'swap' },
  stale: { label: 'Không còn đúng', tone: 'neutral', icon: 'stop' }
}

const STATUS_OPTIONS = (Object.keys(STATUS_META) as TaxAlertStatus[]).map((value) => ({
  value,
  label: STATUS_META[value].label
}))
const SEVERITY_OPTIONS = SEVERITY_ORDER.map((value) => ({ value, label: SEVERITY_META[value].label }))

const SOURCE_LABELS: Record<TaxAlertSource, string> = {
  rule: 'Luật cố định',
  llm: 'AI đối chiếu luật'
}

/** Luật cố định đã phát hiện (rule_code); nguồn AI không có mã */
const RULE_LABELS: Record<string, string> = {
  unclassified: 'Loại thuế chưa phân loại',
  value_domain: 'Mức không phải thuế suất GTGT hợp lệ',
  category_mapping: 'Lệch bảng luật theo nhóm hàng'
}

const JOB_ACTIVE_STATUSES: AiJobStatus[] = ['queued', 'running']

/** Lỗi của job quét (errors[].code) */
const SCAN_ERROR_MESSAGES: Record<string, string> = {
  HANDLER_NOT_IMPLEMENTED: 'Máy chủ chưa bật quét thuế.',
  LLM_UNAVAILABLE: 'Mô hình AI tạm thời không phản hồi. Phần luật cố định vẫn đã chạy; thử quét lại sau.',
  PROVIDER_ERROR: 'Mô hình AI tạm thời không phản hồi. Thử quét lại sau.',
  JOB_FAILED: 'Lượt quét bị lỗi. Thử quét lại sau.'
}
const SCAN_TIMEOUT_MESSAGE = 'Lượt quét chạy lâu hơn bình thường. Danh sách sẽ cập nhật khi quét xong, hãy tải lại sau.'
const SCAN_GENERIC_ERROR = 'Lượt quét bị lỗi. Thử quét lại sau.'

/** Lỗi của AI ({code, detail}) khi trả lời cảnh báo, đổi sang câu cho người dùng */
const TAX_ALERT_ERROR_MESSAGES: Record<string, string> = {
  no_suggestion: 'Cảnh báo này không có mức đề xuất nên không xác nhận được. Hãy chọn mức khác.',
  no_matching_tax_category:
    'Chưa có loại thuế nào khớp mức đề xuất. Hãy tạo loại thuế đó ở trang Mức thuế VAT hoặc chọn mức khác.',
  unknown_tax_category: 'Loại thuế đã chọn không còn trong danh mục. Tải lại trang rồi chọn lại.',
  not_found: 'Không tìm thấy cảnh báo (có thể đã bị xóa).',
  conflict: 'Cảnh báo này đã được xử lý hoặc không còn mở. Danh sách đã được tải lại.'
}
const TAX_ALERT_INVALID_INPUT = 'Thông tin gửi đi chưa hợp lệ, kiểm tra lại lý do hoặc loại thuế đã chọn.'

export {
  DEFAULT_STATUS,
  JOB_ACTIVE_STATUSES,
  PAGE_SIZE,
  REASON_MAX_LENGTH,
  RULE_LABELS,
  SCAN_ERROR_MESSAGES,
  SCAN_GENERIC_ERROR,
  SCAN_POLL_MS,
  SCAN_TIMEOUT_MESSAGE,
  SCAN_TIMEOUT_MS,
  SEVERITY_META,
  SEVERITY_OPTIONS,
  SEVERITY_ORDER,
  SOURCE_LABELS,
  STATUS_META,
  STATUS_OPTIONS,
  TAX_ALERT_ERROR_MESSAGES,
  TAX_ALERT_INVALID_INPUT,
  TAX_CATEGORY_FETCH_SIZE
}
