import { isAxiosError } from 'axios'
import type { AiErrorBody } from '@/shared/types/ai.type'

// Câu tiếng Việt cho mã lỗi của AI service (hợp đồng P0.7) và của proxy Java (ai_timeout, ai_unavailable…).
// Rẽ nhánh theo `code`, không theo `detail`.
const AI_ERROR_MESSAGES: Record<string, string> = {
  missing_token: 'Phiên làm việc với trợ lý AI không hợp lệ. Vui lòng tải lại trang hoặc đăng nhập lại.',
  invalid_token: 'Phiên làm việc với trợ lý AI không hợp lệ. Vui lòng tải lại trang hoặc đăng nhập lại.',
  token_expired: 'Phiên làm việc với trợ lý AI đã hết hạn. Vui lòng tải lại trang.',
  service_principal_forbidden: 'Tài khoản này không được dùng trợ lý AI.',
  role_forbidden: 'Tài khoản của anh/chị không có quyền dùng chức năng này của trợ lý AI.',
  forbidden: 'Tài khoản của anh/chị không có quyền dùng chức năng này của trợ lý AI.',
  not_session_owner: 'Cuộc trò chuyện này thuộc về tài khoản khác.',
  not_found: 'Không tìm thấy cuộc trò chuyện hoặc tin nhắn.',
  method_not_allowed: 'Trợ lý AI không hỗ trợ thao tác này.',
  conflict: 'Thao tác bị trùng với một thay đổi khác. Vui lòng tải lại cuộc trò chuyện.',
  session_busy: 'Cuộc trò chuyện đang xử lý một câu hỏi khác. Vui lòng chờ câu trả lời rồi hỏi tiếp.',
  request_in_progress: 'Câu hỏi này đang được xử lý. Vui lòng chờ, không cần gửi lại.',
  invalid_input: 'Câu hỏi hoặc sản phẩm đã chọn chưa hợp lệ. Vui lòng kiểm tra lại.',
  idempotency_key_reused: 'Yêu cầu bị trùng với một câu hỏi đã gửi. Vui lòng gửi lại câu hỏi.',
  not_ready: 'Trợ lý AI chưa đọc được dữ liệu sản phẩm. Vui lòng thử lại sau hoặc bỏ sản phẩm đã chọn.',
  application_error: 'Trợ lý AI gặp lỗi khi xử lý. Vui lòng thử lại sau.',
  http_error: 'Trợ lý AI gặp lỗi khi xử lý. Vui lòng thử lại sau.',
  ai_timeout: 'Câu hỏi đang được xử lý lâu hơn bình thường.',
  ai_unavailable: 'Trợ lý AI tạm thời không phản hồi. Vui lòng thử lại sau.',
  ai_bad_gateway: 'Trợ lý AI tạm thời không phản hồi. Vui lòng thử lại sau.',
  ai_config_error: 'Trợ lý AI chưa được cấu hình xong. Vui lòng báo quản trị viên.'
}

const AI_GENERIC_ERROR = 'Trợ lý AI gặp lỗi. Vui lòng thử lại sau.'
const AI_NETWORK_ERROR = 'Không kết nối được máy chủ. Vui lòng thử lại.'
const AI_SLOW_MESSAGE = 'Câu hỏi đang được xử lý lâu hơn bình thường.'
const AI_PROXY_MISSING_MESSAGE = 'Trợ lý AI chưa sẵn sàng.'

/**
 * - timeout: hết 65 s ở FE hoặc 504 từ proxy → báo "đang xử lý lâu" rồi tải lại phiên
 * - in_progress / busy: 409, không gửi lại
 * - proxy_missing: 404 không mang body của AI → backend chưa có proxy /api/ai/**
 * - not_found: 404 `not_found` của AI (phiên chưa có, tin nhắn không tồn tại)
 */
type AiErrorKind = 'timeout' | 'in_progress' | 'busy' | 'proxy_missing' | 'not_found' | 'network' | 'other'

interface AiErrorInfo {
  kind: AiErrorKind
  status?: number
  code?: string
  message: string
}

const isAiErrorBody = (data: unknown): data is AiErrorBody =>
  !!data && typeof data === 'object' && typeof (data as { code?: unknown }).code === 'string'

function describeAiError(error: unknown): AiErrorInfo {
  if (!isAxiosError(error)) return { kind: 'other', message: AI_GENERIC_ERROR }
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') return { kind: 'timeout', message: AI_SLOW_MESSAGE }
  const response = error.response
  if (!response) return { kind: 'network', message: AI_NETWORK_ERROR }

  const status = response.status
  const body = isAiErrorBody(response.data) ? response.data : undefined
  const code = body?.code
  if (status === 504) return { kind: 'timeout', status, code, message: AI_SLOW_MESSAGE }
  if (status === 404 && code !== 'not_found')
    return { kind: 'proxy_missing', status, code, message: AI_PROXY_MISSING_MESSAGE }

  const kind: AiErrorKind =
    code === 'request_in_progress'
      ? 'in_progress'
      : code === 'session_busy'
        ? 'busy'
        : code === 'not_found'
          ? 'not_found'
          : 'other'
  const mapped = code ? AI_ERROR_MESSAGES[code] : undefined
  const detail = typeof body?.detail === 'string' && body.detail.trim() ? body.detail : undefined
  return { kind, status, code, message: mapped ?? detail ?? AI_GENERIC_ERROR }
}

export {
  AI_ERROR_MESSAGES,
  AI_GENERIC_ERROR,
  AI_NETWORK_ERROR,
  AI_SLOW_MESSAGE,
  AI_PROXY_MISSING_MESSAGE,
  describeAiError
}
export type { AiErrorInfo, AiErrorKind }
