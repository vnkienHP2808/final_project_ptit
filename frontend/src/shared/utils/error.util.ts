import { isAxiosError } from 'axios'
import { HTTP_STATUS } from '@/shared/types/http.type'

// Lấy thông báo tiếng Việt của backend để hiện cho người dùng, không bao giờ hiện nguyên object lỗi
const getErrorMessage = (error: unknown) => {
  if (isAxiosError(error)) {
    if (error.response?.status === HTTP_STATUS.FORBIDDEN) return 'Bạn không có quyền thực hiện thao tác này.'
    const message = (error.response?.data as { message?: string } | undefined)?.message
    if (message) return message // backend đã viết sẵn tiếng Việt
    if (!error.response) return 'Không kết nối được máy chủ. Vui lòng thử lại.'
  }
  return 'Có lỗi xảy ra. Vui lòng thử lại.'
}

export { getErrorMessage }
