import { Spinner } from '@/shared/design-system'
import useLoadingHook from '@/shared/hook/useLoadingHook'

// Lớp phủ chờ toàn trang (thao tác dùng LoadingContext): trên hộp thoại, dưới toast để vẫn đọc được thông báo lỗi
const GlobalLoading = () => {
  const { isLoading } = useLoadingHook()

  if (!isLoading) return null

  return (
    <div className='fixed inset-0 z-[calc(var(--z-toast)-1)] flex items-center justify-center bg-[var(--surface-overlay)]'>
      <Spinner size={36} label='Đang xử lý' />
    </div>
  )
}

export default GlobalLoading
