import { useMemo } from 'react'
import { useToast } from '@/shared/design-system'

// Giữ nguyên API cũ (showSuccess/showInfo/showError) nhưng hiển thị bằng toast của design system,
// nhờ vậy mọi trang đang gọi hook này đổi giao diện thông báo mà không phải sửa trang.
const useNotificationHook = () => {
  const toast = useToast()

  // Giữ identity ổn định để các useEffect chỉ phụ thuộc vào hàm thông báo không bị chạy lại mỗi lần render.
  return useMemo(
    () => ({
      showSuccess: (message: string) => toast.success(message),
      showInfo: (message: string) => toast.info(message),
      // Toast lỗi tự để lâu hơn (6 s) cho người dùng kịp đọc
      showError: (message: string) => toast.danger(message)
    }),
    [toast]
  )
}
export default useNotificationHook
