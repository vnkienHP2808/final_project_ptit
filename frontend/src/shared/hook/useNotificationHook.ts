import { App } from 'antd'

const useNotificationHook = () => {
  const { notification } = App.useApp()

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
}
export default useNotificationHook
