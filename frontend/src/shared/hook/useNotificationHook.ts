import { App } from 'antd'
import { useMemo } from 'react'

const useNotificationHook = () => {
  const { notification } = App.useApp()

  // Giữ identity ổn định để các useEffect chỉ phụ thuộc vào hàm thông báo không bị chạy lại mỗi lần render.
  return useMemo(() => {
    const showSuccess = (message: string) => {
      notification.success({
        message: message,
        placement: 'top',
        duration: 2
      })
    }

    const showInfo = (message: string) => {
      notification.info({
        message: message,
        placement: 'top',
        duration: 3
      })
    }

    // Lỗi để lâu hơn cho người dùng kịp đọc
    const showError = (message: string) => {
      notification.error({
        message: message,
        placement: 'top',
        duration: 4
      })
    }
    return { showSuccess, showInfo, showError }
  }, [notification])
}
export default useNotificationHook
