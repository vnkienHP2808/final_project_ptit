import { Spin } from 'antd'
import useLoadingHook from '@/shared/hook/useLoadingHook'

const GlobalLoading = () => {
  const { isLoading } = useLoadingHook()

  if (!isLoading) return null

  return (
    <div className='fixed inset-0 z-[9999] flex items-center justify-center bg-black/35'>
      <Spin size='large' />
    </div>
  )
}

export default GlobalLoading
